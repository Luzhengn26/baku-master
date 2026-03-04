locals {
  tags = [
    "service:baku",
    "environment:live",
    "created_by:terraform",
    "region:fra"
  ]

  channels = [
    "@live-dwh-alerts"
  ]
}
