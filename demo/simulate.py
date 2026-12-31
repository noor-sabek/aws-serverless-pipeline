"""Local end to end simulation.

This script plays the role of the whole deployed system on one machine.
moto stands in for DynamoDB and S3 in memory, sample API Gateway events
are handed to the real Lambda handlers, and the scheduled report Lambda
runs at the end and writes its CSV summary. The CSV is then read back
out of the mocked bucket and saved next to this script, so the output
of the run can be inspected as a file.

Run it with:  python demo/simulate.py
No AWS account and no network access are involved.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
os.environ["REQUESTS_TABLE"] = "service-requests-demo"
os.environ["REPORTS_BUCKET"] = "service-requests-reports-demo"

import boto3  # noqa: E402
from moto import mock_aws  # noqa: E402

from handlers import create_request, get_request, list_requests, report  # noqa: E402

SAMPLE_REQUESTS = [
    {"title": "Laptop will not boot", "category": "it",
     "description": "Blue screen on startup since Monday."},
    {"title": "New starter needs accounts", "category": "it",
     "description": "Starts next week, needs laptop and mailbox."},
    {"title": "Meeting room projector is broken", "category": "facilities",
     "description": "Room 3B, HDMI cable also missing."},
    {"title": "Update emergency contact", "category": "hr",
     "description": "Phone number changed."},
]


def _event(body=None, path=None, query=None):
    return {
        "body": json.dumps(body) if body is not None else None,
        "pathParameters": path,
        "queryStringParameters": query,
    }


def main():
    with mock_aws():
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=os.environ["REQUESTS_TABLE"],
            KeySchema=[{"AttributeName": "request_id", "KeyType": "HASH"}],
            AttributeDefinitions=[
                {"AttributeName": "request_id", "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST",
        )
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=os.environ["REPORTS_BUCKET"])

        print("== Creating service requests through the create handler ==")
        created_ids = []
        for payload in SAMPLE_REQUESTS:
            response = create_request.handler(_event(payload), None)
            body = json.loads(response["body"])
            created_ids.append(body["request_id"])
            print(f"  [{response['statusCode']}] {body['title']} "
                  f"({body['category']}, {body['status']})")

        print("\n== Listing requests through the list handler ==")
        response = list_requests.handler(_event(), None)
        body = json.loads(response["body"])
        print(f"  [{response['statusCode']}] count = {body['count']}")
        for item in body["requests"]:
            print(f"    - {item['title']} [{item['category']}/{item['status']}]")

        print("\n== Fetching one request through the get handler ==")
        response = get_request.handler(
            _event(path={"id": created_ids[0]}), None
        )
        body = json.loads(response["body"])
        print(f"  [{response['statusCode']}] {body['title']}: "
              f"{body['description']}")

        print("\n== Running the scheduled report Lambda ==")
        result = report.handler({}, None)
        print(f"  summarized {result['requests_summarized']} requests")
        print(f"  wrote s3://{result['bucket']}/{result['key']}")

        csv_text = (
            s3.get_object(Bucket=result["bucket"], Key=result["key"])["Body"]
            .read()
            .decode("utf-8")
        )
        out_path = os.path.join(os.path.dirname(__file__), "sample_report.csv")
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(csv_text)
        print(f"  saved a copy of the report to demo/sample_report.csv")
        print("\n== Report contents ==")
        print(csv_text)


if __name__ == "__main__":
    main()
