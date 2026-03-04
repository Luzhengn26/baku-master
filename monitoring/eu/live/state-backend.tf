terraform {

  backend "s3" {
    assume_role = {
      role_arn = "arn:aws:iam::995043411658:role/fortknox26/ControlPlaneObservabilityLiveMacRole"
    }

    bucket       = "n26-terraform-monitoring-state-live-fra"
    key          = "n26-terraform-monitoring-state-baku-live-fra"
    region       = "eu-central-1"
    use_lockfile = true
  }

  required_version = "~> 1.13"
}