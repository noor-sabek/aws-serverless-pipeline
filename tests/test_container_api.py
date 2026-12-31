"""Tests for the container shape of the API: the plain HTTP server.

The server is started per test on an ephemeral port with a fresh in
memory store, then exercised with real HTTP calls through
http.client, the same way a client, or a Kubernetes probe, would
talk to it. No AWS is involved at all. The in memory store is the
whole point of the container shape, and these tests prove the shared
business logic behaves identically behind HTTP plumbing.
"""

import http.client
import json
import os
import sys
import threading

import pytest

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "containers", "api")
)

import app as api_app  # noqa: E402
from common import service  # noqa: E402
from store import InMemoryTable  # noqa: E402


@pytest.fixture()
def port():
    """Run the API server in a thread and yield its port."""
    server = api_app.create_server("127.0.0.1", 0, table=InMemoryTable())
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def _call(port, method, path, body=None, raw_body=None):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    payload = raw_body
    headers = {}
    if body is not None:
        payload = json.dumps(body)
        headers["Content-Type"] = "application/json"
    connection.request(method, path, body=payload, headers=headers)
    response = connection.getresponse()
    data = response.read()
    connection.close()
    return response.status, json.loads(data) if data else {}


def test_health_and_readiness_probes_answer(port):
    for path in ("/healthz", "/readyz"):
        status, body = _call(port, "GET", path)
        assert status == 200
        assert body == {"status": "ok"}


def test_create_then_get_round_trip(port):
    status, created = _call(
        port,
        "POST",
        "/requests",
        body={"title": "Projector is broken", "category": "facilities"},
    )
    assert status == 201
    assert created["title"] == "Projector is broken"
    assert created["status"] == "open"
    status, fetched = _call(port, "GET", f"/requests/{created['request_id']}")
    assert status == 200
    assert fetched["title"] == "Projector is broken"


def test_create_rejects_bad_json(port):
    status, body = _call(port, "POST", "/requests", raw_body="{not json")
    assert status == 400
    assert "valid JSON" in body["error"]


def test_create_rejects_missing_title(port):
    status, body = _call(port, "POST", "/requests", body={"category": "it"})
    assert status == 400
    assert "title" in body["error"]


def test_list_returns_created_and_filters_by_status(port):
    _call(port, "POST", "/requests", body={"title": "One"})
    _call(port, "POST", "/requests", body={"title": "Two"})
    status, body = _call(port, "GET", "/requests")
    assert status == 200
    assert body["count"] == 2
    assert [r["title"] for r in body["requests"]] == ["One", "Two"]
    status, body = _call(port, "GET", "/requests?status=open")
    assert status == 200
    assert body["count"] == 2
    status, body = _call(port, "GET", "/requests?status=done")
    assert status == 200
    assert body["count"] == 0
    status, body = _call(port, "GET", "/requests?status=nope")
    assert status == 400


def test_get_unknown_id_returns_404(port):
    status, body = _call(port, "GET", "/requests/does-not-exist")
    assert status == 404
    assert body["error"] == "request not found"


def test_in_memory_store_speaks_the_service_language():
    table = InMemoryTable()
    item = service.create_request(table, {"title": "Stored in memory"})
    assert service.get_request(table, item["request_id"])["title"] == (
        "Stored in memory"
    )
    titles = [i["title"] for i in service.list_requests(table)]
    assert titles == ["Stored in memory"]
