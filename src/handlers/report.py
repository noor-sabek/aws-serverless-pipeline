"""Lambda handler: build the summary report and write it to S3.

This function runs on a schedule (an EventBridge rule in the Terraform
configuration), not from API Gateway. It reads every service request,
builds a summary table with pandas, and stores the result as a CSV file
in the reports bucket. It is the direct descendant of the 2022 course
project, which printed a small pandas table from a Lambda and stopped
there. This version puts the table somewhere useful.
"""

from datetime import datetime, timezone

from common import reporting, service, storage


def handler(event, context):
    items = service.list_requests(storage.requests_table())
    csv_text = reporting.build_summary_csv(items)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    key = f"reports/summary-{stamp}.csv"
    storage.s3_client().put_object(
        Bucket=storage.reports_bucket_name(),
        Key=key,
        Body=csv_text.encode("utf-8"),
        ContentType="text/csv",
    )
    return {
        "bucket": storage.reports_bucket_name(),
        "key": key,
        "requests_summarized": len(items),
    }
