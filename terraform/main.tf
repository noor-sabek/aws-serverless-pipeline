# aws-serverless-cicd: infrastructure as code.
#
# This file describes the whole system: a DynamoDB table and an S3
# bucket for storage, four Lambda functions, an API Gateway in front of
# three of them, a scheduled EventBridge rule for the fourth, one IAM
# role per function with only the permissions that function needs, and
# a CloudWatch log group per function.
#
# The Lambda zip files are built by the CI pipeline (see
# .github/workflows/deploy.yml and buildspec.yml) into the build
# folder next to this directory. Terraform only references them.

terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

locals {
  prefix = "${var.project}-${var.environment}"
  common_env = {
    REQUESTS_TABLE = aws_dynamodb_table.requests.name
    REPORTS_BUCKET = aws_s3_bucket.reports.bucket
  }
}

# ---------------------------------------------------------------------
# Storage
# ---------------------------------------------------------------------

resource "aws_dynamodb_table" "requests" {
  name         = "${local.prefix}-requests"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "request_id"

  attribute {
    name = "request_id"
    type = "S"
  }
}

resource "aws_s3_bucket" "reports" {
  bucket = "${local.prefix}-reports"
}

resource "aws_s3_bucket_public_access_block" "reports" {
  bucket                  = aws_s3_bucket.reports.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ---------------------------------------------------------------------
# IAM: one role per function, least privilege each.
# The API functions can each perform exactly one DynamoDB action, and
# only the report function can write to S3. If one function is ever
# compromised, the blast radius stays small.
# ---------------------------------------------------------------------

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "create_request" {
  name               = "${local.prefix}-create-request"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role" "list_requests" {
  name               = "${local.prefix}-list-requests"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role" "get_request" {
  name               = "${local.prefix}-get-request"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role" "report" {
  name               = "${local.prefix}-report"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

# Each role gets the managed policy that allows writing CloudWatch logs.
resource "aws_iam_role_policy_attachment" "logs" {
  for_each = {
    create = aws_iam_role.create_request.name
    list   = aws_iam_role.list_requests.name
    get    = aws_iam_role.get_request.name
    report = aws_iam_role.report.name
  }
  role       = each.value
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

resource "aws_iam_role_policy" "create_request" {
  name = "dynamodb-put"
  role = aws_iam_role.create_request.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action   = ["dynamodb:PutItem"]
      Effect   = "Allow"
      Resource = aws_dynamodb_table.requests.arn
    }]
  })
}

resource "aws_iam_role_policy" "list_requests" {
  name = "dynamodb-scan"
  role = aws_iam_role.list_requests.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action   = ["dynamodb:Scan"]
      Effect   = "Allow"
      Resource = aws_dynamodb_table.requests.arn
    }]
  })
}

resource "aws_iam_role_policy" "get_request" {
  name = "dynamodb-get"
  role = aws_iam_role.get_request.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action   = ["dynamodb:GetItem"]
      Effect   = "Allow"
      Resource = aws_dynamodb_table.requests.arn
    }]
  })
}

resource "aws_iam_role_policy" "report" {
  name = "dynamodb-scan-and-s3-put"
  role = aws_iam_role.report.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action   = ["dynamodb:Scan"]
        Effect   = "Allow"
        Resource = aws_dynamodb_table.requests.arn
      },
      {
        Action   = ["s3:PutObject"]
        Effect   = "Allow"
        Resource = "${aws_s3_bucket.reports.arn}/reports/*"
      },
    ]
  })
}

# ---------------------------------------------------------------------
# Lambda functions
# ---------------------------------------------------------------------

resource "aws_lambda_function" "create_request" {
  function_name = "${local.prefix}-create-request"
  role          = aws_iam_role.create_request.arn
  runtime       = "python3.12"
  handler       = "handlers.create_request.handler"
  filename      = "${path.module}/../build/create_request.zip"

  environment {
    variables = local.common_env
  }
}

resource "aws_lambda_function" "list_requests" {
  function_name = "${local.prefix}-list-requests"
  role          = aws_iam_role.list_requests.arn
  runtime       = "python3.12"
  handler       = "handlers.list_requests.handler"
  filename      = "${path.module}/../build/list_requests.zip"

  environment {
    variables = local.common_env
  }
}

resource "aws_lambda_function" "get_request" {
  function_name = "${local.prefix}-get-request"
  role          = aws_iam_role.get_request.arn
  runtime       = "python3.12"
  handler       = "handlers.get_request.handler"
  filename      = "${path.module}/../build/get_request.zip"

  environment {
    variables = local.common_env
  }
}

resource "aws_lambda_function" "report" {
  function_name = "${local.prefix}-report"
  role          = aws_iam_role.report.arn
  runtime       = "python3.12"
  handler       = "handlers.report.handler"
  filename      = "${path.module}/../build/report.zip"
  timeout       = 120

  environment {
    variables = local.common_env
  }
}

# One log group per function, with a retention policy so logs do not
# accumulate forever.
resource "aws_cloudwatch_log_group" "functions" {
  for_each = {
    create = aws_lambda_function.create_request.function_name
    list   = aws_lambda_function.list_requests.function_name
    get    = aws_lambda_function.get_request.function_name
    report = aws_lambda_function.report.function_name
  }
  name              = "/aws/lambda/${each.value}"
  retention_in_days = 14
}

# ---------------------------------------------------------------------
# API Gateway: POST /requests, GET /requests, GET /requests/{id}
# ---------------------------------------------------------------------

resource "aws_api_gateway_rest_api" "api" {
  name = "${local.prefix}-api"
}

resource "aws_api_gateway_resource" "requests" {
  rest_api_id = aws_api_gateway_rest_api.api.id
  parent_id   = aws_api_gateway_rest_api.api.root_resource_id
  path_part   = "requests"
}

resource "aws_api_gateway_resource" "request_by_id" {
  rest_api_id = aws_api_gateway_rest_api.api.id
  parent_id   = aws_api_gateway_resource.requests.id
  path_part   = "{id}"
}

resource "aws_api_gateway_method" "create" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  resource_id   = aws_api_gateway_resource.requests.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "list" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  resource_id   = aws_api_gateway_resource.requests.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_method" "get" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  resource_id   = aws_api_gateway_resource.request_by_id.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "create" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_resource.requests.id
  http_method             = aws_api_gateway_method.create.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.create_request.invoke_arn
}

resource "aws_api_gateway_integration" "list" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_resource.requests.id
  http_method             = aws_api_gateway_method.list.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.list_requests.invoke_arn
}

resource "aws_api_gateway_integration" "get" {
  rest_api_id             = aws_api_gateway_rest_api.api.id
  resource_id             = aws_api_gateway_resource.request_by_id.id
  http_method             = aws_api_gateway_method.get.http_method
  type                    = "AWS_PROXY"
  integration_http_method = "POST"
  uri                     = aws_lambda_function.get_request.invoke_arn
}

resource "aws_lambda_permission" "api_gateway" {
  for_each = {
    create = aws_lambda_function.create_request.function_name
    list   = aws_lambda_function.list_requests.function_name
    get    = aws_lambda_function.get_request.function_name
  }
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = each.value
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.api.execution_arn}/*/*"
}

resource "aws_api_gateway_deployment" "api" {
  rest_api_id = aws_api_gateway_rest_api.api.id

  depends_on = [
    aws_api_gateway_integration.create,
    aws_api_gateway_integration.list,
    aws_api_gateway_integration.get,
  ]

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_api_gateway_stage" "env" {
  rest_api_id   = aws_api_gateway_rest_api.api.id
  deployment_id = aws_api_gateway_deployment.api.id
  stage_name    = var.environment
}

# ---------------------------------------------------------------------
# Schedule: the report Lambda runs once a day.
# ---------------------------------------------------------------------

resource "aws_cloudwatch_event_rule" "report_schedule" {
  name                = "${local.prefix}-report-schedule"
  schedule_expression = var.report_schedule
}

resource "aws_cloudwatch_event_target" "report" {
  rule = aws_cloudwatch_event_rule.report_schedule.name
  arn  = aws_lambda_function.report.arn
}

resource "aws_lambda_permission" "eventbridge" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.report.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.report_schedule.arn
}
