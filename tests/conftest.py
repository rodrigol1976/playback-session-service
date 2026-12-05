import itertools
import json
import threading
from datetime import datetime, timezone
from http.client import HTTPConnection
from pathlib import Path

import pytest

from playback_session.http import build_server
from playback_session.service import SessionService
from playback_session.store import SessionStore

ROOT = Path(__file__).resolve().parent.parent
CONTRACTS = ROOT / "contracts"
FIXED_NOW = datetime(2026, 1, 15, 12, 0, 0, tzinfo=timezone.utc)
SIGNING_KEY = b"test-signing-key"


class FakeClock:
    def __init__(self, now=FIXED_NOW):
        self.now = now

    def __call__(self):
        return self.now


def sequential_ids():
    counter = itertools.count(1)
    return lambda: f"sess-{next(counter):04d}"


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def service(clock):
    return SessionService(
        SessionStore(), signing_key=SIGNING_KEY, clock=clock, id_factory=sequential_ids()
    )


class Client:
    def __init__(self, host, port):
        self.conn = HTTPConnection(host, port, timeout=5)

    def request(self, method, path, body=None, raw=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        headers = {"Content-Type": "application/json"} if data is not None else {}
        self.conn.request(method, path, body=data, headers=headers)
        resp = self.conn.getresponse()
        payload = resp.read()
        return resp.status, (json.loads(payload) if payload else None)

    def close(self):
        self.conn.close()


@pytest.fixture
def server(service):
    srv, _ = build_server("127.0.0.1", 0, service=service)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    yield srv
    srv.shutdown()
    srv.server_close()


@pytest.fixture
def client(server):
    host, port = server.server_address[:2]
    c = Client(host, port)
    yield c
    c.close()


def load_json(path):
    return json.loads(Path(path).read_text())


def valid_request(**overrides):
    body = {
        "content_id": "match-final-2026",
        "device": {"type": "tv", "platform": "tizen", "os_version": "7.0"},
        "drm": "playready",
        "start_position_s": 0,
    }
    body.update(overrides)
    return body
