"""Business logic for the service requests API.

The Lambda handlers stay thin: they translate API Gateway events into
calls into this module and translate results back into HTTP responses.
Every rule about what a valid service request looks like lives here, so
the rules can be tested directly, with no HTTP plumbing in the way.
"""

import uuid
from datetime import datetime, timezone

VALID_STATUSES = ("open", "in_progress", "done")
VALID_CATEGORIES = ("it", "facilities", "hr", "other")


class ValidationError(ValueError):
    """Raised when a new request is missing something it must have."""


def _now_iso():
    # Microsecond precision matters: list_requests sorts by this value,
    # and second precision made items created in the same second tie.
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def create_request(table, payload):
    """Validate a payload, store a new request item, and return it."""
    payload = payload or {}
    title = str(payload.get("title", "")).strip()
    if not title:
        raise ValidationError("title is required")
    category = payload.get("category", "other")
    if category not in VALID_CATEGORIES:
        raise ValidationError(
            "category must be one of: " + ", ".join(VALID_CATEGORIES)
        )
    item = {
        "request_id": uuid.uuid4().hex,
        "title": title,
        "description": str(payload.get("description", "")).strip(),
        "category": category,
        "status": "open",
        "created_at": _now_iso(),
    }
    table.put_item(Item=item)
    return item


def list_requests(table, status=None):
    """Return all requests, optionally filtered to a single status."""
    items = []
    scan_kwargs = {}
    while True:
        response = table.scan(**scan_kwargs)
        items.extend(response.get("Items", []))
        if "LastEvaluatedKey" not in response:
            break
        scan_kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
    if status is not None:
        if status not in VALID_STATUSES:
            raise ValidationError(
                "status must be one of: " + ", ".join(VALID_STATUSES)
            )
        items = [item for item in items if item["status"] == status]
    return sorted(items, key=lambda item: item["created_at"])


def get_request(table, request_id):
    """Return one request by id, or None when it does not exist."""
    response = table.get_item(Key={"request_id": request_id})
    return response.get("Item")
