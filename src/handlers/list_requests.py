"""Lambda handler: list service requests, with an optional status filter."""

from common import service, storage
from common.responses import json_response


def handler(event, context):
    params = event.get("queryStringParameters") or {}
    try:
        items = service.list_requests(
            storage.requests_table(), status=params.get("status")
        )
    except service.ValidationError as exc:
        return json_response(400, {"error": str(exc)})
    return json_response(200, {"requests": items, "count": len(items)})
