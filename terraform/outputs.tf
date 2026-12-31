# Outputs printed after a terraform apply, useful for testing the
# deployed API and for wiring the values into other tooling.

output "api_base_url" {
  description = "Base URL of the deployed stage. Append /requests to call the API."
  value       = aws_api_gateway_stage.env.invoke_url
}

output "requests_table" {
  description = "Name of the DynamoDB table holding service requests."
  value       = aws_dynamodb_table.requests.name
}

output "reports_bucket" {
  description = "Name of the S3 bucket receiving the daily CSV reports."
  value       = aws_s3_bucket.reports.bucket
}
