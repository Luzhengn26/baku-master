# Python Standard Library
import itertools

# Baku Dependencies
from baku import exceptions
from baku.jobs import JobInterface


class RedshiftManageTablesAccessJob(JobInterface):
    """
    Job to manage access provided to redshift groups and metabase users on Redshift tables.
    """

    type = "redshift-manage-tables-access-job"
    schema = {
        "$id": "manage-tables-access",
        "type": "object",
        "properties": {
            "job_type": {"const": "RedshiftManageTablesAccessJob"},
            "depends_on": {"type": "array", "items": {"type": "string"}},
            "database": {
                "type": "object",
                "description": "Redshift database configuration",
                "properties": {
                    "service_name": {
                        "type": "string",
                        "description": "Service name referencing Redshift cluster in secrets configuration",
                    },
                    "labels": {
                        "type": "object",
                        "default": {},
                        "description": "Additional labels to apply to database connections",
                    },
                },
                "required": ["service_name"],
            },
            "params": {
                "type": "object",
                "description": "Parameters for table access management",
                "properties": {
                    "table_mapping": {
                        "type": "object",
                        "description": "Mapping of principals (groups/users) to lists of tables they should have access to",
                    },
                    "dry_run": {
                        "type": "boolean",
                        "description": "If true, log intended changes without applying them to the cluster",
                    },
                },
                "required": ["table_mapping", "dry_run"],
            },
        },
        "required": ["job_type", "depends_on", "database", "params"],
    }
    # Throttle execution of queries in seconds
    EXECUTION_THROTTLING = 0.2

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.exception_table = []

    def _parse_input(self):
        if len(self.params["params"]) < 1:
            raise exceptions.InvalidArgumentError("RedshiftManageTablesAccessJob requires at least one input param.")

        self.service = self.params["database"]["service_name"]
        self.db_labels = self.params["database"].get("labels", {})
        self.desired_table_mapping = self.params["params"]["table_mapping"]
        self.dry_run = self.params["params"]["dry_run"]

        # TODO - A hardcoded schema list, codesmell, most likely to abandon this construct in the future
        self.schema_name = [
            "dbt_intermediate",
            "dbt_tcs",
            "dbt_data_science_pii",
            "dbt_teleperformance",
            "dbt_pii",
            "dbt_bank_pii",
            "dbt_webhelp",
            "dbt_regulatory_reporting_pii",
            "dbt_staging",
            "dbt_statutory_reporting_pii",
            "etl_reporting",
            "etl_reporting_depr",
            "geneva_statutory_reporting_pii",
            "geneva_pii",
            "private",
            "zurich_bank_pii",
            "zurich_intermediate",
            "zurich_pii",
            "zurich_regulatory_reporting_pii",
        ]

        # TODO: A temporary workaround to skip revokes on certain schemas to give users time to request access with a DAM ticket
        self.schemas_exempt_from_revokes = [
            "dbt_intermediate",
            "dbt_tcs",
            "dbt_data_science_pii",
            "dbt_teleperformance",
            "dbt_webhelp",
            "dbt_staging",
            "etl_reporting_depr",
            "geneva_statutory_reporting_pii",
            "zurich_bank_pii",
            "zurich_intermediate",
            "zurich_pii",
            "zurich_regulatory_reporting_pii",  # https://chat.google.com/room/AAQAmDN1MTI/APFUg7jujcM/APFUg7jujcM?cls=10
        ]

        self.handler = self.secrets_handler.get_service(self.service, self.env_config)
        self.handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
        )
        self.handler.update_labels(**self.db_labels)
        self.is_consumer_cluster = self.params["params"].get("consumer_cluster", False)

    def _get_desired_mapping(self):
        """
        Retrieves desired entity mapping
            Returns:
                user_map (dict): Returns key-value pair of desired user(s) and table(s)
                group_map (dict): Returns key-value pair of desired group(s) and table(s)
        """
        user_map = {}
        group_map = {}
        for principal_name, principal_info in self.desired_table_mapping.items():
            # Store all table in double quotes by default
            if principal_info["identity_type"] == "GROUP":
                group_map[principal_name] = [
                    f'"{table.split(".")[0].strip('"')}"."{table.split(".")[1].strip('"')}"'
                    for table in principal_info["tables"]
                ]
            elif principal_info["identity_type"] == "USER":
                user_map[principal_name] = [
                    f'"{table.split(".")[0].strip('"')}"."{table.split(".")[1].strip('"')}"'
                    for table in principal_info["tables"]
                ]
        return user_map, group_map

    def _get_table_privileges(self, principal_name: str, identity_type: str):
        """
        Query to retrieve table privilege by user or group
            Parameters:
                principal_name (string): Name of entity which can be either a username or groupname
                identity_type (string): Flag to identify whether user or a group
            Returns:
                cluster_tables (iter): Returns iterable list of tables which a given entity has access on.
        """
        if (
            identity_type == "USER"
        ):  # TODO: code smell again, it won't consider tables from schemas outside of self.schema_name ~ it would think those tables need to have permission granted still
            sql_statement = (
                f"SELECT DISTINCT CONCAT(schemaname, CONCAT('.', objectname)) AS table_name "
                f"FROM admin.v_get_obj_priv_by_user u "
                f"WHERE u.usename = '{principal_name}' "
                f"AND schemaname IN {tuple(self.schema_name)} "
                f"AND sel='true' "
                f"AND objectname NOT ILIKE '%\\_\\_dbt\\_backup';"
            )
        if (
            identity_type == "GROUP"
        ):  # TODO: code smell again, it won't consider tables from schemas outside of self.schema_name ~ it would think those tables need to have permission granted still
            sql_statement = (
                f"SELECT DISTINCT CONCAT(schemaname, CONCAT('.', object)) AS table_name "
                f"FROM admin.v_get_tbl_priv_by_group g "
                f"WHERE g.groupname = '{principal_name}' "
                f"AND schemaname IN {tuple(self.schema_name)} "
                f"AND object NOT ILIKE '%\\_\\_dbt\\_backup';"
            )
        chunks = self.handler.execute(sql_statement, statement_timeout=None)
        cluster_tables = itertools.chain.from_iterable(chunks)
        return cluster_tables

    def _get_group_revoke_ddl(self, group: str):
        """
        Query the catalogue to retrieve all DDL to revoke object level access for a given group
            Parameters:
                group (string): Current group for which revoke statements needs to be generated
            Returns:
                revoke_sql: Returns list of SQL statement to revoke access of the current group from a given object
        """
        sql_statement = (
            f"SELECT ddl FROM admin.v_generate_user_grant_revoke_ddl "
            f"WHERE ddltype='revoke' "
            f"AND grantee='group {group}' "
            f"AND schemaname IN {tuple(self.schema_name)} "
            f"ORDER BY objseq, grantseq DESC;"
        )
        chunks = self.handler.execute(sql_statement, statement_timeout=None)
        revoke_sql = itertools.chain.from_iterable(chunks)
        return revoke_sql

    def _get_non_existing_tables(self, table_names: list, query: str):
        """
        Gets list of all non existing tables

        Parameters:
            table_names (list):
            query (string): SQL query to get cluster list of tables from the list of tables

        """
        if not self.dry_run:
            chunks = self.handler.execute(query, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING)
        cluster_tables = {table[0] for table in itertools.chain.from_iterable(chunks)}
        non_existing_tables = set(table_names).difference(cluster_tables)
        return non_existing_tables, cluster_tables

    def _revoke_table_access(self, desired_entity: str, tables: set):
        """
        Revoke access on a given list of tables from a given entity

        Paramters:
            desired_entity (str): Contains list of users or groups
            tables (set): Contains list of tables on which desired entity access needs to be revoked
        Returns:
            query_log (list):  Log which contains list of queries executed
            revoke_entity (dict): Contains key-value pair of entity and tables to which access is revoked.
        """
        query_log = []
        sql_statement = f"REVOKE ALL ON TABLE {','.join(tables)} FROM {desired_entity} ;"

        self.logger.info(sql_statement)
        if not self.dry_run:
            try:
                self.handler.execute(
                    sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                )
                query_log.append(sql_statement)
            except (exceptions.UndefinedTableError, exceptions.SQLQueryError) as e:
                self.logger.error(e)
                if len(tables) > 1:
                    sql_statement = (
                        f"select table_schema||'.'||table_name as object_name "
                        f"from information_schema.tables "
                        f"where table_schema||'.'||table_name in {tuple(tables)}; "
                    )
                    non_existing_tables, cluster_tables = self._get_non_existing_tables(tables, sql_statement)
                    self.exception_table.append(non_existing_tables)
                    self.logger.info(f"Skip entity {desired_entity} for {non_existing_tables}")
                    if cluster_tables:
                        query_log = self._revoke_table_access(desired_entity, cluster_tables)
                else:
                    self.exception_table.append(tables)
                    self.logger.info(f"Skip entity {desired_entity} for {tables}")
        return query_log

    def _grant_table_access(self, desired_entity: str, tables: set):
        """
        Grant select access on a given list of tables to a given desired entity

        Paramters:
            desired_entity (str): User or Group to which access needs to be granted. If it's a group,
                                  it's prefixed with 'GROUP ' string.
            tables (set): Set of objects on which access needs to be granted. They come in `"schema"."table"` format.
        Returns:
            query_log (list): Log which contains list of queries executed
            grant_entity (dict): Contains key-value pair of entity and tables to which access is granted.
        """
        query_log = []

        sql_statement = f"GRANT SELECT ON TABLE {','.join(tables)} TO {desired_entity} ;"
        self.logger.info(sql_statement)

        if not self.dry_run:
            try:
                self.handler.execute(
                    sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                )
                query_log.append(sql_statement)
            except (exceptions.UndefinedTableError, exceptions.SQLQueryError) as e:
                self.logger.error(e)
                if len(tables) > 1:
                    sql_statement = (
                        f"select '\"' || table_schema || '\".\"' || table_name || '\"' as object_name "
                        f"from information_schema.tables "
                        f"where '\"' || table_schema || '\".\"' || table_name || '\"' in {tuple(tables)}; "
                    )
                    non_existing_tables, cluster_tables = self._get_non_existing_tables(tables, sql_statement)
                    self.exception_table.append(non_existing_tables)
                    self.logger.info(f"Skip entity {desired_entity} for {non_existing_tables}")
                    if cluster_tables:
                        query_log = self._grant_table_access(desired_entity, cluster_tables)
                else:
                    self.exception_table.append(tables)
                    self.logger.info(f"Skip entity {desired_entity} for {tables}")
        return query_log

    def _compare_tables(self, desired_entity: str, desired_tables: set, user_group_flag: str):
        """
        Compare tables associated with a given entity in cluster vs desired the state

        Paramters:
            desired_entity (string): Contains list of users or groups
            desired_tables (set): Contains list of tables mapped to given desired entity
            user_group_flag (string): Flag to identity whether user or group
        Returns:
            revoke_tables (set):  Distinct table names associated with a entity whose access needs to be revoked
            grant_tables (set): Distinct table names associated with a entity whose access needs to be granted
        """

        cluster_tables = {table[0] for table in self._get_table_privileges(desired_entity, user_group_flag)}
        # Hotfix to always work with quoted table names
        cluster_tables_quoted = {f'"{table.split(".")[0]}"."{table.split(".")[1]}"' for table in cluster_tables}

        revoke_tables = cluster_tables_quoted.difference(desired_tables)
        grant_tables = desired_tables.difference(cluster_tables_quoted)
        return revoke_tables, grant_tables

    def _get_cluster_groups(self):
        """
        Query which will return groups in Redshift which have access to prod schema tables
        Returns:
            cluster_groups (iterable):  Groups in Redshift
        """
        sql_statement = (
            "SELECT DISTINCT groname FROM pg_group g " "WHERE g.groname NOT IN ('etl','admin_redshift','services');"
        )
        chunks = self.handler.execute(sql_statement, statement_timeout=None)
        cluster_groups = itertools.chain.from_iterable(chunks)
        return cluster_groups

    def _create_missing_redshift_groups(self, groups_to_create: set):
        """
        Create Redshift groups not present on the cluster.

        Paramters:
            groups_to_create (set): Group set of the desired state

        Returns:
            query_log (list): List of performed operations
            created_groups (list): List newly created redshift groups
        """
        query_log = []
        created_groups = []

        for group in groups_to_create:
            sql_statement = f"CREATE GROUP {group};"
            self.logger.info(f"Creating {group} group.")
            if not self.dry_run:
                self.handler.execute(
                    sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                )
            query_log.append(sql_statement)
            created_groups.append(group)

        return query_log, created_groups

    def _revoke_groups_access(self, group_names):
        """
        Revoke access of Group missing from the desired state
            Parameters:
                group_names (set): Contains distinct name of group whose access needs to be revoked
            Returns:
                new_groups (set): Set of new groups to be created
                revoke_groups (set): Set of groups of which access needs to be revoked
        """
        revoke_query_log = []
        revoked_group = []
        for revoke_group_name in group_names:
            for sql_statement in self._get_group_revoke_ddl(revoke_group_name):
                # self.logger.info(f"Revoking group {revoke_group_name} access.")
                self.logger.info(sql_statement[0])
                if not self.dry_run:
                    self.handler.execute(
                        sql_statement[0], statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                    )
                revoke_query_log.append(sql_statement[0])
                revoked_group.append(revoke_group_name)
        return revoke_query_log, revoked_group

    def _apply_permissions(self, desired_mapping: dict, user_group_flag: str, is_consumer_cluster: bool = False):
        """
        Grant / Revoke table access to a given entity (i.e. Group or MB user)
            Parameters:
                desired_mapping (dict): principal - list of tables mapping, tables are in `"schema"."table"` format
                                        when passed to this function.
                user_group_flag (string): Flag to identify if the given entity is user or group.
                is_consumer_cluster (boolean): Flag to identify if the cluster is consumer cluster
            Returns:
                grant_query_log (list): Log of all grant statements
                grant_access (dict): key value pair user/groups of which access needs to be granted
                revoke_query_log (list): Log of all revoke statements
                revoke_access (dict): key value pair user/groups of which access needs to be revoked
        """
        revoke_query_log = []
        grant_query_log = []
        for desired_entity, desired_tables in desired_mapping.items():
            # TODO: this workaround to be resolved by DWH-5082
            if is_consumer_cluster:
                self.logger.warning(
                    "Applying GRANTs to a consumer cluster. Revokes not implemented yet. Ticket DWH-5082"
                )
                revoke_obj = None
                grant_obj = desired_tables
            else:
                revoke_obj, grant_obj = self._compare_tables(desired_entity, set(desired_tables), user_group_flag)

            if grant_obj:
                if user_group_flag == "GROUP":
                    grant_name = "GROUP " + desired_entity
                else:
                    grant_name = desired_entity
                grant_log = self._grant_table_access(grant_name, grant_obj)
                grant_query_log.extend(grant_log)
            if revoke_obj:
                if user_group_flag == "GROUP":
                    revoke_name = "GROUP " + desired_entity
                else:
                    revoke_name = desired_entity

                # Temporary workaround to skip revokes on certain schemas to give users time to request access with a DAM ticket
                tables_to_skip_revokes = {
                    table for table in revoke_obj if table.split(".")[0].strip('"') in self.schemas_exempt_from_revokes
                }
                if tables_to_skip_revokes:
                    self.logger.info(
                        f"Skipping revokes for {revoke_name} on tables: {tables_to_skip_revokes}. "
                        "Please ensure access is requested via DAM ticket if needed."
                    )
                    revoke_obj = revoke_obj.difference(tables_to_skip_revokes)
                    # Continue loop if there are no objects to revoke
                    if not revoke_obj:
                        continue

                revoke_log = self._revoke_table_access(revoke_name, revoke_obj)
                revoke_query_log.extend(revoke_log)
        return grant_query_log, revoke_query_log

    def _compare_groups(self, desired_groups: set, cluster_groups: set):
        """
        Compare desired groups with existing redshift groups.
            Parameters:
                desired_groups (set): Set of groups present on the .yaml file
                cluster_groups (set): Set of groups present on Redshift
            Returns:
                new_groups (set): Set of new groups to be created
                revoke_groups (set): Set of groups of which access needs to be revoked
        """
        revoke_groups = cluster_groups.difference(desired_groups)
        new_groups = desired_groups.difference(cluster_groups)
        return new_groups, revoke_groups

    def _group_actions(self, desired_groups: set):
        """
        Compare desired groups with existing redshift groups
        and take actions to either create new group or revoke
        access of existing group.
        Desired groups in the .yaml will be considered as source of truth.
            Parameters:
                desired_groups (set): Set of groups present on the .yaml file
        """
        revoke_group_query_log = []
        revoked_groups = []
        create_group_query_log = []
        created_groups = []
        db_groups = {group[0] for group in self._get_cluster_groups()}
        create_group, revoke_group = self._compare_groups(desired_groups, db_groups)
        if create_group:
            create_group_query_log, created_groups = self._create_missing_redshift_groups(create_group)
        if revoke_group:
            revoke_group_query_log, revoked_groups = self._revoke_groups_access(revoke_group)
        self._update_event_info(
            revoked_groups_access_count=len(revoke_group_query_log),
            revoked_groups_access=revoked_groups,
            created_groups_count=len(create_group_query_log),
            created_groups=created_groups,
        )
        stats = (
            f"Revoked access of {len(revoke_group_query_log)} groups. "
            + f"Created {len(create_group_query_log)} groups."
        )
        self.logger.info(stats)

    def _run(self):
        """
        Job is written with an understanding and allignment
        that we will only have one .yaml per use case i.e.
        one pipeline for user and one for group.
        """
        if self.dry_run:
            self.logger.info(
                "DRY RUN ENABLED: Logging intended changes only, "
                + "no changes are going to be applied to the cluster."
            )

        desired_user_mapping, desired_group_mapping = self._get_desired_mapping()
        if desired_group_mapping:
            # Creates missing groups and revoke access from all objects for groups missing in the desired state (yaml)
            # Mind that if a group is not specified in yaml (it's undocumented) and schemas are within self.schema_name, it would blast away all permissions
            self._group_actions(set(desired_group_mapping.keys()))
            grant_log, revoke_log = self._apply_permissions(desired_group_mapping, "GROUP", self.is_consumer_cluster)

        if desired_user_mapping:
            grant_log, revoke_log = self._apply_permissions(desired_user_mapping, "USER", self.is_consumer_cluster)
        self._update_event_info(
            revoke_table_access_count=len(revoke_log),
            revoked_table=revoke_log,
            grant_table_access_count=len(grant_log),
            grant_table=grant_log,
        )
        if self.exception_table:
            exit_msg = f"Pipeline has issues with tables. List is as follows: {self.exception_table}"
            self.logger.error(exit_msg)

        """Please Note: No user comparision on cluster vs desired will be done"""
        """Due to GDPR we will not be able to create or drop users"""
        self.logger.info("Finished Redshift manage tables access job")
