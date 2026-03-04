# Test fixture: Sharded database that is fully configured

module "sharded_configured0001_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-01
  db_name              = "sharded_configured"
  instance_identifier  = "sharded_configured0001"
  allocated_storage    = 100
  instance_class       = "db.r5.large"
}

module "sharded_configured_security_group" {
  source = "../../../../../../../modules/security_group"

  name = "sharded_configured-sg"
}
