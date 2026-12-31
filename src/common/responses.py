"""Small helpers for building API Gateway proxy responses."""

import json


def json_response(status_code, payload):
    """Return a proxy response dict with a JSON body."""
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }
