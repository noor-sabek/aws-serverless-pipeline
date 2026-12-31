"""Integration tests for the API Gateway style Lambda handlers."""

import json

from handlers import create_request, get_request, list_requests


def _event(body=None, path=None, query=None):
    return {
        "body": json.dumps(body) if body is not None else None,
        "pathParameters": path,
        "queryStringParameters": query,
    }


def test_create_handler_returns_201(aws):
    response = create_request.handler(
        _event({"title": "Projector is broken", "category": "facilities"}),
        None,
    )
    assert response["statusCode"] == 201
    body = json.loads(response["body"])
    assert body["title"] == "Projector is broken"
    assert body["status"] == "open"


def test_create_handler_rejects_bad_json(aws):
    response = create_request.handler({"body": "{not json"}, None)
    assert response["statusCode"] == 400


def test_create_handler_rejects_missing_title(aws):
    response = create_request.handler(_event({"category": "it"}), None)
    assert response["statusCode"] == 400
    assert "title" in json.loads(response["body"])["error"]


def test_list_handler_returns_created_requests(aws):
    create_request.handler(_event({"title": "One"}), None)
    create_request.handler(_event({"title": "Two"}), None)
    response = list_requests.handler(_event(), None)
    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["count"] == 2
    assert [r["title"] for r in body["requests"]] == ["One", "Two"]


def test_list_handler_rejects_unknown_status_filter(aws):
    response = list_requests.handler(_event(query={"status": "nope"}), None)
    assert response["statusCode"] == 400


def test_get_handler_found_and_not_found(aws):
    created = create_request.handler(_event({"title": "Fetch me"}), None)
    request_id = json.loads(created["body"])["request_id"]
    found = get_request.handler(_event(path={"id": request_id}), None)
    assert found["statusCode"] == 200
    assert json.loads(found["body"])["title"] == "Fetch me"
    missing = get_request.handler(_event(path={"id": "missing"}), None)
    assert missing["statusCode"] == 404
