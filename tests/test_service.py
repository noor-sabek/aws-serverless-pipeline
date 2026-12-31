"""Unit tests for the business logic in common.service."""

import pytest

from common import service


def test_create_request_stores_item_with_open_status(aws):
    item = service.create_request(
        aws, {"title": "Laptop will not boot", "category": "it"}
    )
    assert item["title"] == "Laptop will not boot"
    assert item["category"] == "it"
    assert item["status"] == "open"
    assert item["request_id"]
    stored = aws.get_item(Key={"request_id": item["request_id"]})["Item"]
    assert stored["title"] == "Laptop will not boot"


def test_create_request_defaults_category_to_other(aws):
    item = service.create_request(aws, {"title": "Anything"})
    assert item["category"] == "other"


def test_create_request_requires_a_title(aws):
    with pytest.raises(service.ValidationError):
        service.create_request(aws, {"category": "it"})


def test_create_request_rejects_unknown_category(aws):
    with pytest.raises(service.ValidationError):
        service.create_request(aws, {"title": "X", "category": "finance"})


def test_list_requests_returns_everything_sorted(aws):
    service.create_request(aws, {"title": "First", "category": "hr"})
    service.create_request(aws, {"title": "Second", "category": "it"})
    titles = [item["title"] for item in service.list_requests(aws)]
    assert titles == ["First", "Second"]


def test_list_requests_filters_by_status(aws):
    service.create_request(aws, {"title": "Open one"})
    done = service.create_request(aws, {"title": "Done one"})
    aws.update_item(
        Key={"request_id": done["request_id"]},
        UpdateExpression="SET #s = :v",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":v": "done"},
    )
    open_items = service.list_requests(aws, status="open")
    assert [item["title"] for item in open_items] == ["Open one"]


def test_list_requests_rejects_unknown_status(aws):
    with pytest.raises(service.ValidationError):
        service.list_requests(aws, status="archived")


def test_get_request_round_trip_and_missing(aws):
    item = service.create_request(aws, {"title": "Find me"})
    assert service.get_request(aws, item["request_id"])["title"] == "Find me"
    assert service.get_request(aws, "does-not-exist") is None
