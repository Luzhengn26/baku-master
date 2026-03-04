locals {
  tags = [
    "service:baku",
    "environment:staging",
    "created_by:terraform",
    "region:fra"
  ]

  channels = [
    "@live-dwh-alerts"
  ]
}
