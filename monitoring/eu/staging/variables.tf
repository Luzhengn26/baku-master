variable "aws_region" {
  description = "The AWS region in which to create the resources"
  type        = string
  default     = "eu-central-1"
}

variable "assume_role" {
  description = "The assume role object that provides account_id, role_name, and role_path"
  type        = any
  default = {
    account_id = 995043411658
    role_name  = "ControlPlaneObservabilityLiveMacRole"
    role_path  = "fortknox26"
  }
}

variable "environment" {
  type    = string
  default = "staging"
}

variable "region" {
  type    = string
  default = "fra"
}
