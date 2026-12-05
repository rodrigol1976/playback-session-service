"""Contract tests: the wire format downstream consumers depend on.

The files under contracts/ are the published contract. They change only
through a versioned contract release coordinated with every consumer, never
as part of a dependency upgrade.
"""

import re

import pytest

from playback_session.models import Session, SessionRequest
from tests.conftest import CONTRACTS, load_json

pytestmark = pytest.mark.contract

REQUEST_EXAMPLES = sorted((CONTRACTS / "examples" / "requests").glob("*.json"))
ERROR_EXAMPLES = sorted((CONTRACTS / "examples" / "errors").glob("*.json"))
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\+00:00$")


def test_request_schema_matches_published_contract():
    assert SessionRequest.schema() == load_json(CONTRACTS / "session-request.v1.schema.json")


def test_session_schema_matches_published_contract():
    assert Session.schema() == load_json(CONTRACTS / "session.v1.schema.json")


@pytest.mark.parametrize("path", REQUEST_EXAMPLES, ids=lambda p: p.stem)
def test_recorded_consumer_requests_still_produce_same_response(path, client):
    example = load_json(path)
    status, body = client.request("POST", "/v1/sessions", example["request"])
    assert status == example["status"]
    assert body == example["response"]


@pytest.mark.parametrize("path", ERROR_EXAMPLES, ids=lambda p: p.stem)
def test_error_responses_keep_published_codes(path, client):
    example = load_json(path)
    status, body = client.request("POST", "/v1/sessions", example["request"])
    assert status == example["status"]
    assert body == example["response"]


def test_timestamps_use_offset_notation(client):
    # The analytics pipeline and two TV apps parse this exact shape.
    _, body = client.request("POST", "/v1/sessions", load_json(REQUEST_EXAMPLES[0])["request"])
    assert TIMESTAMP.match(body["created_at"])
    assert TIMESTAMP.match(body["expires_at"])
