"""Shared pytest fixtures.

The whole suite runs against moto, an in memory mock of AWS. No network
calls leave the machine and no real AWS account is involved. The
fixture below creates a fresh DynamoDB table and S3 bucket for every
test and points the application at them through the same environment
variables the Lambda functions use in production.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ["REQUESTS_TABLE"] = "service-requests-test"
os.environ["REPORTS_BUCKET"] = "service-requests-reports-test"

import boto3  # noqa: E402
import pytest  # noqa: E402
from moto import mock_aws  # noqa: E402


@pytest.fixture()
def aws():
    """Yield the requests table inside a mocked AWS environment."""
    with mock_aws():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        table = dynamodb.create_table(
            TableName=os.environ["REQUESTS_TABLE"],
            KeySchema=[{"AttributeName": "request_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "request_id", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        boto3.client("s3", region_name="us-east-1").create_bucket(
            Bucket=os.environ["REPORTS_BUCKET"]
        )
        yield table
