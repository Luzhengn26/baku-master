# Test fixture: Sharded database with multiple provisioned RDS instances

module "sunstone0007_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 00-07
  db_name              = "sunstone"
  instance_identifier  = "sunstone0007"
  allocated_storage    = 100
  instance_class       = "db.r5.xlarge"
}

module "sunstone0815_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 08-15
  db_name              = "sunstone"
  instance_identifier  = "sunstone0815"
  allocated_storage    = 100
  instance_class       = "db.r5.xlarge"
}

module "sunstone1623_provisioned_rds_instance" {
  source = "../../../../../../../modules/rds/provisioned_rds_instance"

  # Configuration for shards 16-23
  db_name              = "sunstone"
  instance_identifier  = "sunstone1623"
  allocated_storage    = 100
  instance_class       = "db.r5.xlarge"
}

# Other non-provisioned_rds_instance modules (should be ignored)
module "sunstone_security_group" {
  source = "../../../../../../../modules/security_group"

  name = "sunstone-sg"
}

module "sunstone_parameter_group" {
  source = "../../../../../../../modules/parameter_group"

  name = "sunstone-params"
}
