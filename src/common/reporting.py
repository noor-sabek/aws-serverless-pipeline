"""Report building with pandas.

The 2022 course project printed a tiny pandas table from a Lambda. This
module is the grown up version of that idea: it reads every stored
service request, groups the rows with pandas, and produces a summary
table as CSV text, ready to be written to S3.
"""

import io

import pandas as pd

COLUMNS = ["request_id", "title", "category", "status", "created_at"]


def build_summary_csv(items):
    """Return a CSV summary counting requests by category and status."""
    frame = pd.DataFrame(items, columns=COLUMNS)
    if frame.empty:
        summary = pd.DataFrame(columns=["category", "status", "requests"])
    else:
        summary = (
            frame.groupby(["category", "status"])
            .size()
            .reset_index(name="requests")
            .sort_values(["category", "status"])
        )
    buffer = io.StringIO()
    summary.to_csv(buffer, index=False)
    return buffer.getvalue()
