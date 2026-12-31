"""Tests for the scheduled report Lambda and its pandas summary."""

import boto3

from common import service
from handlers import report


def test_report_writes_summary_csv_to_s3(aws):
    service.create_request(aws, {"title": "A", "category": "it"})
    service.create_request(aws, {"title": "B", "category": "it"})
    service.create_request(aws, {"title": "C", "category": "hr"})

    result = report.handler({}, None)

    assert result["requests_summarized"] == 3
    s3 = boto3.client("s3", region_name="us-east-1")
    body = (
        s3.get_object(Bucket=result["bucket"], Key=result["key"])["Body"]
        .read()
        .decode("utf-8")
    )
    assert "category,status,requests" in body
    assert "it,open,2" in body
    assert "hr,open,1" in body


def test_report_handles_an_empty_table(aws):
    result = report.handler({}, None)
    assert result["requests_summarized"] == 0
    s3 = boto3.client("s3", region_name="us-east-1")
    body = (
        s3.get_object(Bucket=result["bucket"], Key=result["key"])["Body"]
        .read()
        .decode("utf-8")
    )
    assert "category,status,requests" in body
