"""Lambda handler: create a service request.

Thin by design. This file only translates between API Gateway events
and the business logic in common.service.
"""

import json

from common import service, storage
from common.responses import json_response


def handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return json_response(400, {"error": "request body must be valid JSON"})
    try:
        item = service.create_request(storage.requests_table(), body)
    except service.ValidationError as exc:
        return json_response(400, {"error": str(exc)})
    return json_response(201, item)
