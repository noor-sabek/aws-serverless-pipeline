"""The service requests API as a plain HTTP server.

This is the container shape of the same system the Lambda functions
serve on AWS. It reuses the business logic in common.service without
changing a line of it. The only difference is the plumbing at the
edges: where a Lambda handler translates API Gateway events, this
server translates real HTTP requests, and it answers with the same
status codes and the same JSON shapes.

Endpoints, matching the Lambda API one for one:

    POST /requests            create a request, answers 201
    GET  /requests            list requests, optional ?status= filter
    GET  /requests/{id}       fetch one request, 404 when unknown
    GET  /healthz             liveness probe for Kubernetes
    GET  /readyz              readiness probe for Kubernetes

The server uses only the Python standard library. Storage is
pluggable: by default requests live in an in memory table
(store.InMemoryTable), which makes the container runnable anywhere,
including a laptop and a Kubernetes cluster with no AWS access at
all. Set the REQUESTS_TABLE environment variable and the server
stores requests in DynamoDB through common.storage instead, exactly
like the Lambda functions do. That mode also needs boto3 installed,
which the default in memory mode does not.

Configuration comes from the environment: HOST (default 0.0.0.0) and
PORT (default 8080). On Kubernetes both arrive from the ConfigMap in
the k8s folder.
"""

import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from common import service
from store import InMemoryTable


def default_table():
    """Pick the storage backend from the environment.

    DynamoDB when REQUESTS_TABLE names a table, in memory otherwise.
    The import of common.storage is lazy on purpose: it pulls in
    boto3, and the in memory mode should not need boto3 at all.
    """
    if os.environ.get("REQUESTS_TABLE"):
        from common import storage

        return storage.requests_table()
    return InMemoryTable()


class ServiceRequestsHandler(BaseHTTPRequestHandler):
    """Translate HTTP requests into calls into common.service.

    The table is attached to the server instance by create_server,
    which is how the tests hand in a fresh store for every test.
    """

    protocol_version = "HTTP/1.1"
    server_version = "ServiceRequestsAPI/1.0"

    @property
    def table(self):
        return self.server.table

    def _send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _path(self):
        return urlparse(self.path).path.rstrip("/") or "/"

    def do_GET(self):
        path = self._path()
        if path in ("/healthz", "/readyz"):
            return self._send_json(200, {"status": "ok"})
        if path == "/requests":
            params = parse_qs(urlparse(self.path).query)
            status = params.get("status", [None])[0]
            try:
                items = service.list_requests(self.table, status=status)
            except service.ValidationError as exc:
                return self._send_json(400, {"error": str(exc)})
            payload = {"requests": items, "count": len(items)}
            return self._send_json(200, payload)
        if path.startswith("/requests/"):
            request_id = path[len("/requests/"):]
            item = service.get_request(self.table, request_id)
            if item is None:
                return self._send_json(404, {"error": "request not found"})
            return self._send_json(200, item)
        return self._send_json(404, {"error": "not found"})

    def do_POST(self):
        if self._path() != "/requests":
            return self._send_json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            body = {}
        else:
            try:
                body = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                message = {"error": "request body must be valid JSON"}
                return self._send_json(400, message)
        try:
            item = service.create_request(self.table, body)
        except service.ValidationError as exc:
            return self._send_json(400, {"error": str(exc)})
        return self._send_json(201, item)


def create_server(host, port, table=None):
    """Build the HTTP server, with a storage backend attached."""
    server = ThreadingHTTPServer((host, port), ServiceRequestsHandler)
    server.table = table if table is not None else default_table()
    return server


def main():
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    server = create_server(host, port)
    print(f"service requests API listening on {host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
