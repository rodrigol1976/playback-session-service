from tests.conftest import valid_request


def test_healthz(client):
    assert client.request("GET", "/healthz") == (200, {"status": "ok"})


def test_create_then_get(client):
    status, created = client.request("POST", "/v1/sessions", valid_request())
    assert status == 201
    status, fetched = client.request("GET", f"/v1/sessions/{created['session_id']}")
    assert status == 200
    assert fetched == created


def test_create_returns_contract_fields(client):
    _, body = client.request("POST", "/v1/sessions", valid_request())
    assert set(body) == {
        "schema_version", "session_id", "content_id", "drm", "manifest_url",
        "max_bitrate_kbps", "start_position_s", "created_at", "expires_at",
    }
    assert body["schema_version"] == "1"
    assert body["drm"] == "playready"


def test_missing_field_returns_422_with_codes(client):
    body = valid_request()
    del body["drm"]
    status, payload = client.request("POST", "/v1/sessions", body)
    assert status == 422
    assert payload == {"error": "validation_failed", "fields": [{"field": "drm", "code": "value_error.missing"}]}


def test_invalid_json_returns_400(client):
    assert client.request("POST", "/v1/sessions", raw=b"{not json") == (400, {"error": "invalid_json"})


def test_oversized_body_returns_413(client):
    status, payload = client.request("POST", "/v1/sessions", raw=b" " * (16 * 1024 + 1))
    assert status == 413


def test_unknown_session_returns_404(client):
    assert client.request("GET", "/v1/sessions/sess-nope") == (404, {"error": "not_found"})


def test_unknown_route_returns_404(client):
    assert client.request("GET", "/v2/sessions")[0] == 404
