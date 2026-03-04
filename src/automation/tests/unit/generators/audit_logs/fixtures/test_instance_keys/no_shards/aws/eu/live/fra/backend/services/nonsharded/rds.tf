# Test fixture: Non-sharded database (no provisioned_rds_instance modules)

module "nonsharded_rds_instance" {
  source = "../../../../../../../modules/rds/regular_rds_instance"

  # Standard RDS instance (not provisioned_rds_instance)
  db_name              = "nonsharded"
  instance_identifier  = "nonsharded-main"
  allocated_storage    = 50
  instance_class       = "db.t3.medium"
}

module "nonsharded_backup" {
  source = "../../../../../../../modules/rds/backup"

  name = "nonsharded-backup"
}
