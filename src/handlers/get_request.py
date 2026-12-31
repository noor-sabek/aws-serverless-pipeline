"""Lambda handler: fetch a single service request by id."""

from common import service, storage
from common.responses import json_response


def handler(event, context):
    params = event.get("pathParameters") or {}
    request_id = params.get("id", "")
    item = service.get_request(storage.requests_table(), request_id)
    if item is None:
        return json_response(404, {"error": "request not found"})
    return json_response(200, item)
