# Test fixture: Sharded database that is not configured

module "sharded_not_configured0002_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-02
  db_name              = "sharded_not_configured"
  instance_identifier  = "sharded_not_configured0002"
  allocated_storage    = 100
  instance_class       = "db.r5.large"
}

module "sharded_not_configured_security_group" {
  source = "../../../../../../../modules/security_group"

  name = "sharded_not_configured-sg"
}
