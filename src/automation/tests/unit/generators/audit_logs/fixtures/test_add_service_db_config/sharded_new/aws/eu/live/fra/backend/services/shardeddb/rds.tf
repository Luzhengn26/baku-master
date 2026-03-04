# Test fixture: Sharded database for add_service_db_config test

module "shardeddb0001_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-01
  db_name              = "shardeddb"
  instance_identifier  = "shardeddb0001"
  allocated_storage    = 100
  instance_class       = "db.r5.large"
}

module "shardeddb0203_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 02-03
  db_name              = "shardeddb"
  instance_identifier  = "shardeddb0203"
  allocated_storage    = 100
  instance_class       = "db.r5.large"
}

# Other non-provisioned_rds_instance modules (should be ignored)
module "shardeddb_security_group" {
  source = "../../../../../../../modules/security_group"

  name = "shardeddb-sg"
}
