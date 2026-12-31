"""A pluggable in memory stand in for the DynamoDB table.

The business logic in common.service was written against a narrow
slice of the DynamoDB resource interface: put_item, get_item, and
scan. This class offers exactly that slice, backed by a plain
dictionary, so the very same service code runs in a container, on a
laptop, or anywhere else, with no AWS account involved.

The container version of the API uses this store by default. Set the
REQUESTS_TABLE environment variable and the server uses the real
DynamoDB table through common.storage instead. Nothing else changes,
because the business logic never knew which store it was talking to.
That is the point of keeping the storage behind a small interface.
"""

import threading


class InMemoryTable:
    """A thread safe, dictionary backed table with a DynamoDB accent."""

    def __init__(self):
        self._items = {}
        self._lock = threading.Lock()

    def put_item(self, Item):
        with self._lock:
            self._items[Item["request_id"]] = dict(Item)
        return {}

    def get_item(self, Key):
        with self._lock:
            item = self._items.get(Key["request_id"])
        if item is None:
            return {}
        return {"Item": dict(item)}

    def scan(self, **kwargs):
        # The real table paginates through LastEvaluatedKey. Here
        # everything fits in memory, so a single page is the whole
        # table and there is never a next page to ask for.
        with self._lock:
            return {"Items": [dict(item) for item in self._items.values()]}
