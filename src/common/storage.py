"""Storage access helpers.

Every AWS call in this project goes through boto3, and every resource
name comes from an environment variable. That keeps the exact same code
working in two places without changes: a real AWS account, and the local
test suite and demo simulation, where moto provides in memory stand ins
for DynamoDB and S3.

No clients are cached at module level. Creating a boto3 resource per
call is a little slower in a warm Lambda container, but it keeps the
code honest and testable, and it avoids the classic bug where a client
created before a test mock starts keeps talking to the real network.
"""

import os

import boto3


def requests_table():
    """Return the DynamoDB Table resource for service requests."""
    dynamodb = boto3.resource("dynamodb")
    return dynamodb.Table(os.environ["REQUESTS_TABLE"])


def reports_bucket_name():
    """Return the name of the S3 bucket that receives report files."""
    return os.environ["REPORTS_BUCKET"]


def s3_client():
    """Return a boto3 S3 client."""
    return boto3.client("s3")
