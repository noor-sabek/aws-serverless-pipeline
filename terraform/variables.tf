# Variables for the aws-serverless-cicd project.
# Everything environment specific arrives through these, so the same
# configuration can describe a dev, staging, or production copy of the
# system without edits to main.tf.

variable "project" {
  description = "Short project name used as a prefix for every resource."
  type        = string
  default     = "aws-serverless-cicd"
}

variable "environment" {
  description = "Environment name, for example dev or prod."
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS region to deploy into."
  type        = string
  default     = "eu-west-1"
}

variable "report_schedule" {
  description = "EventBridge schedule expression for the report Lambda."
  type        = string
  default     = "rate(1 day)"
}
