variable "service" {
  type    = string
  default = "baku"
}

variable "environment" {
  type = string
}

variable "region" {
  type = string
}

variable "notification_channels" {
  type = list(string)
}

variable "min_instances_count" {
  type    = string
  default = "2"
}

variable "common_tags" {
  type = list(string)
}

variable "supported_regions" {
  type = map(string)

  default = {
    "fra" = "de"
  }
}

variable "supported_domains" {
  type = map(string)

  default = {
    "fra" = "eu"
  }
}

variable "extra_addresses" {
  type = map(string)

  default = {
    "dev-fra"     = "dev-"
    "staging-fra" = ""
    "live-fra"    = ""
  }
}

data "template_file" "message" {
  template = file("${path.module}/message_template.tpl")

  vars = {
    service       = var.service
    environment   = var.environment
    region        = var.region
    region_tld    = var.supported_regions[var.region]
    domain        = var.supported_domains[var.region]
    extra_address = var.extra_addresses[format("%s-%s", var.environment, var.region)]
  }
}

variable "rds_config" {
  description = "Configuration options specific for the RDS monitoring module."
  type = object({
    delay_type         = optional(string, null)
    ignore             = optional(list(string), [])
    opsgenie_handle    = optional(string, null)
    recurring_downtime = optional(any, null)
    selectors          = optional(map(string), {})
    sets               = optional(list(string), ["rds"])
    template_overrides = optional(any, {})
  })
  default = {}
}
