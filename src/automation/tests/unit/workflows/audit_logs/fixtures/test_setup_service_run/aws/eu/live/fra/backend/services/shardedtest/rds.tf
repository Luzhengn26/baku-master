# Test fixture: Sharded database for setup_service_run test

module "shardedtest0001_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-01
  db_name              = "shardedtest"
  instance_identifier  = "shardedtest0001"
  allocated_storage    = 100
  instance_class       = "db.r5.large"
}

module "shardedtest_security_group" {
  source = "../../../../../../../modules/security_group"

  name = "shardedtest-sg"
}
