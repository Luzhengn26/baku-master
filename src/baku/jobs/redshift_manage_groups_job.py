# Python Standard Library
import itertools
from collections import defaultdict

# Baku Dependencies
from baku import exceptions
from baku.jobs import JobInterface


class RedshiftManageGroupsJob(JobInterface):
    """
    Specialized job type for synchronizing Redshift security groups and their members
    """

    type = "redshift-manage-groups-job"
    schema = {
        "$id": "remove-users-from-groups",
        "type": "object",
        "properties": {
            "job_type": {"const": "RedshiftManageGroupsJob"},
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
                "description": "Parameters for group and user membership management",
                "properties": {
                    "groups-users": {
                        "type": "object",
                        "description": "Mapping of group names to lists of user names that should be members",
                    },
                    "dry_run": {
                        "type": "boolean",
                        "description": "If true, log intended changes without applying them to the cluster",
                    },
                },
                "required": ["dry_run"],
            },
        },
        "required": ["job_type", "depends_on", "database", "params"],
    }

    # Throttle execution of queries in seconds
    EXECUTION_THROTTLING = 0.5

    def _parse_input(self):
        if len(self.params["params"]) < 1:
            raise exceptions.InvalidArgumentError("RemoveUsersFromGroupsJob requires at least one input param.")

        self.service = self.params["database"]["service_name"]
        self.db_labels = self.params["database"].get("labels", {})
        self.desired_groups_users = self.params["params"]["groups-users"]

        self.dry_run = self.params["params"]["dry_run"]
        self.is_consumer_cluster = self.params["params"].get("consumer_cluster", False)

    def _get_users_in_groups(self, handler):
        """
        Queries the catalogue to retrieve all user-group combinations.

            Parameters:
                handler (PostgreSQLHandler): Database handler

            Returns:
                users_in_groups (list(dict(group_name, user_name)): All users and all their groups
        """
        sql_statement = """
            SELECT groname, usename
            FROM pg_user, pg_group
            WHERE pg_user.usesysid = ANY(pg_group.grolist);
        """

        groups_users = defaultdict(list)
        chunks = handler.execute(sql_statement, statement_timeout=None)
        for chunk in chunks:
            for user_group in chunk:
                group = user_group[0]
                user = user_group[1]
                groups_users[group].append(user)
        return groups_users

    def _get_users_not_in_group(self, handler):
        """
        Query which will return users who are not a part of any group in Redshift

            Parameters:
                handler (PostgreSQLHandler): Database handler

            Returns:
                List of all users who are not a part of any group in Redshift
        """
        sql_statement = """
            SELECT DISTINCT usename AS users
            FROM pg_user u
            WHERE NOT EXISTS (
                SELECT 1 FROM pg_group g
                WHERE u.usesysid = any(g.grolist)
            ) AND usename NOT IN ('rdsdb', 'IAMR:machine-cockpit-live-fra');
        """
        chunks = handler.execute(sql_statement, statement_timeout=None)
        users_list = itertools.chain.from_iterable(chunks)
        return users_list

    def _get_revoke_ddl(self, handler, user):
        """
        Query the catalogue to retrieve all DDL to revoke object level access for a given user

            Parameters:
                handler (PostgreSQLHandler): Database handler
                user: Current user for which revoke statements needs to be generated
                dry_run (bool): Log DROP intention only

            Returns: revoke_sql: Returns list of SQL statement to revoke access of the current user from a given object

        """
        sql_statement = (
            f"SELECT ddl FROM admin.v_generate_user_grant_revoke_ddl "
            f"WHERE ddltype='revoke' AND grantee='{user}' ORDER BY objseq, grantseq DESC;"
        )
        chunks = handler.execute(sql_statement, statement_timeout=None)
        revoke_sql = itertools.chain.from_iterable(chunks)
        return revoke_sql

    def _drop_undefined_users_from_groups(self, handler, desired_groups_users, dry_run):
        """
        Drops user membership from the cluster that is no longer present according to the desired_groups_users
        parameter.
        The method:
            a. finds user groups not present on the cluster anymore and proceeds with all users group
               membership dropping
            b. finds users no longer being members of groups according to the desired_groups_users parameter and
               proceeds to dropping their membership

        Parameters:
            handler (PostgreSQLHandler): Database handler
            desired_groups_users (dict[list]): Group - users dictionary of the desired state
            dry_run (bool): Log DROP intention only

        Returns:
            query_log (list[str]): List of performed operations
        """
        query_log = []
        dropped_users = defaultdict(list)

        current_groups_users = self._get_users_in_groups(handler)

        # Go through the current cluster's Groups-Users entries
        for current_group, current_users in current_groups_users.items():
            # Check whether the currently present group on the cluster is in the desired state
            if desired_groups_users.get(current_group):
                for current_user in current_users:
                    # Check if user's group membership on the cluster is in the desired Groups-Users entries
                    if current_user in desired_groups_users[current_group]:
                        self.logger.debug(f"No changes for user {current_user} in {current_group} requried.")
                    else:
                        self.logger.warning(
                            f"Dropping user {current_user} from the {current_group} group."
                            + "The user was removed from the group's desired state or manually added to the cluster"
                        )
                        sql_statement = f"ALTER GROUP {current_group} DROP USER {current_user};"
                        if not dry_run:
                            handler.execute(
                                sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                            )
                        query_log.append(sql_statement)
                        dropped_users[current_group].append(current_user)

            else:
                # Cluster has a group that is not present in the desired Groups-Users entries, dropping all its users
                for current_user in current_users:
                    self.logger.info(
                        f"Dropping user {current_user} from the {current_group} group."
                        + "The group doesn't exist in the desired state anymore."
                    )
                    sql_statement = f"ALTER GROUP {current_group} DROP USER {current_user};"
                    if not dry_run:
                        handler.execute(
                            sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                        )
                    query_log.append(sql_statement)
                    dropped_users[current_group].append(current_user)

        return query_log, dropped_users

    def _revoke_users_without_groups(self, handler, dry_run):
        """
        Revokes access of all users who are not assigned to any group in Redshift
                Parameters:
                  handler (PostgreSQLHandler): Database handler
                  dry_run (bool): Log DROP intention only
        """
        query_log = []
        revoked_users = set()
        for current_user in self._get_users_not_in_group(handler):
            for sql_statement in self._get_revoke_ddl(handler, current_user[0]):
                self.logger.info(
                    f"Revoking user {current_user[0]} access. The user is not a part of any group on redshift."
                )
                if not dry_run:
                    self.logger.info(sql_statement[0])
                    handler.execute(
                        sql_statement[0], statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                    )
                query_log.append(sql_statement[0])
                revoked_users.add(current_user[0])
        return query_log, revoked_users

    def _add_missing_users_to_groups(self, handler, desired_groups_users, dry_run):
        """
        Creates user membership on the cluster based on to the desired_groups_users parameter.

        Parameters:
            handler (PostgreSQLHandler): Database handler
            desired_groups_users (dict[list]): Group - users dictionary of the desired state
            dry_run (bool): Log ADD GROUP intention only

        Returns:
            query_log (list[str]): List of performed operations
        """
        query_log = []
        added_users = defaultdict(list)

        current_groups_users = self._get_users_in_groups(handler)

        for desired_group, desired_group_users in desired_groups_users.items():
            current_group_users = current_groups_users.get(desired_group, [])
            users_to_add = set(desired_group_users).difference(set(current_group_users))

            for user in users_to_add:
                self.logger.info(f"Adding {user} to the {desired_group} group.")
                sql_statement = f"ALTER GROUP {desired_group} ADD USER {user};"
                if not dry_run:
                    handler.execute(
                        sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING
                    )
                query_log.append(sql_statement)
                added_users[desired_group].append(user)

        return query_log, added_users

    def _get_groups(self, handler):
        """
        Retrive Redshift groups that are currently present on the cluster.

        Parameters:
            handler (PostgreSQLHandler): Database handler

        Returns:
            groups (set): A set of groups currently on the cluster
        """
        sql_statement = "SELECT groname FROM pg_group;"

        chunks = handler.execute(sql_statement, statement_timeout=None)
        groups = itertools.chain.from_iterable(chunks)
        return groups

    def _create_missing_redshift_groups(self, handler, desired_groups, dry_run):
        """
        Create Redshift groups not present on the cluster.

        Paramters:
            handler (PostgreSQLHandler): Database handler
            desired_groups (set): Group set of the desired state
            dry_run (bool): Log DROP intention only

        Returns:
            query_log (list[str]): List of performed operations
        """
        current_groups = self._get_groups(handler)
        current_group = set()
        for group in current_groups:
            current_group.add(group[0])
        # current_groups = [group[0] for group in current_groups]
        groups_to_create = desired_groups.difference(current_group)
        query_log = []
        created_groups = []

        for group in groups_to_create:
            sql_statement = f"CREATE GROUP {group};"
            self.logger.info(f"Creating {group} group.")
            if not dry_run:
                handler.execute(sql_statement, statement_timeout=None, execution_throttling=self.EXECUTION_THROTTLING)
            query_log.append(sql_statement)
            created_groups.append(group)

        return query_log, created_groups

    def _run(self):
        """
        Orchestrates removal of users from PostgreSQL/Redshift groups.
        """
        handler = self.secrets_handler.get_service(self.service, self.env_config)
        handler.update_labels(
            app="baku",
            pipeline_name=self.pipeline_name,
            pipeline_id=self.pipeline_id,
            job_name=self.name,
            job_id=self.id,
        )
        handler.update_labels(**self.db_labels)

        if self.dry_run:
            self.logger.info(
                "DRY RUN ENABLED: Logging intended changes only, "
                + "no changes are going to be applied to the cluster."
            )
        # Revoke based on the desired Groups-Users entires
        dropped_users_from_groups_log, dropped_users_from_groups = self._drop_undefined_users_from_groups(
            handler, self.desired_groups_users, self.dry_run
        )

        # Create non-existing groups
        created_groups_log, created_groups = self._create_missing_redshift_groups(
            handler, set(self.desired_groups_users.keys()), self.dry_run
        )

        # Grant group memberships
        added_users_to_groups_log, added_users_to_groups = self._add_missing_users_to_groups(
            handler, self.desired_groups_users, self.dry_run
        )

        # Revoke user permission
        if not self.is_consumer_cluster:
            revoked_users_log, revoked_users = self._revoke_users_without_groups(handler, self.dry_run)
        else:
            self.logger.warning("Revokes not implemented yet. Ticket DWH-5093")
            revoked_users = []
            revoked_users_log = []

        self._update_event_info(
            dropped_users_from_groups_count=len(dropped_users_from_groups_log),
            dropped_users_from_groups=dropped_users_from_groups,
            created_groups_count=len(created_groups_log),
            created_groups=created_groups,
            added_users_to_groups_count=len(added_users_to_groups_log),
            added_users_to_groups=added_users_to_groups,
            revoked_users_count=len(revoked_users_log),
            revoked_users=list(revoked_users),
        )
        stats = (
            f"Dropped {len(dropped_users_from_groups_log)} users from groups. "
            + f"Created {len(created_groups_log)} groups. Added {len(added_users_to_groups_log)} users to groups."
            + f"Revoked {len(revoked_users_log)} users"
        )
        self.logger.info(stats)

        self.logger.info("Finished Redshift Group Management")
