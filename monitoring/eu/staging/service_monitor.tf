terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }

    datadog = {
      source  = "DataDog/datadog"
      version = "~> 3.0"
    }

    vault = {
      source  = "hashicorp/vault"
      version = "~> 2.0"
    }
  }
}

provider "vault" {
  address = "https://svault.tech26.de:443"

  auth_login {
    path   = "auth/aws-iam-auth/login"
    method = "aws"
    parameters = {
      role       = "machine-atlantis-mac"
      sts_region = "us-east-1"
    }
  }
}

data "vault_generic_secret" "datadog_key" {
  path = "static/external_services/datadog/MAC"
}

provider "datadog" {
  api_key = data.vault_generic_secret.datadog_key.data["datadog_api_key"]
  app_key = data.vault_generic_secret.datadog_key.data["datadog_app_key"]
}

provider "aws" {
  region              = var.aws_region
  allowed_account_ids = [var.assume_role.account_id]

  assume_role {
    role_arn = "arn:aws:iam::${var.assume_role.account_id}:role/${var.assume_role.role_path}/${var.assume_role.role_name}"
  }
}

module "service-monitors" {
  source      = "../../modules/service-monitors"
  environment = var.environment
  region      = var.region
  common_tags = local.tags

  notification_channels = local.channels
}
