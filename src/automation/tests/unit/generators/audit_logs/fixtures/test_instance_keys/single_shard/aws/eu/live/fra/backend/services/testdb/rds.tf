# Test fixture: Database with a single shard range (shards 00-03)

module "testdb0003_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-03
  db_name              = "testdb"
  instance_identifier  = "testdb0003"
  allocated_storage    = 50
  instance_class       = "db.t3.medium"
}

# Other modules (should be ignored)
module "testdb_monitoring" {
  source = "../../../../../../../modules/monitoring"

  name = "testdb-monitoring"
}
