module "rds_monitors" {
  count              = var.environment == "dev" ? 0 : 1
  source             = "artifactory.cd-tech26.de/terraform-modules__observability/rds/datadog"
  version            = "2.2.0"
  service            = var.service
  env                = var.environment
  tags               = var.common_tags
  notify             = var.notification_channels
  delay_type         = var.rds_config.delay_type
  ignore             = var.rds_config.ignore
  notify_critical    = var.rds_config.opsgenie_handle
  recurring_downtime = var.rds_config.recurring_downtime
  selectors          = var.rds_config.selectors
  sets               = var.rds_config.sets
  template_overrides = var.rds_config.template_overrides
}
