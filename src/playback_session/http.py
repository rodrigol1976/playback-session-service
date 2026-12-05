"""HTTP layer (standard library only).

Routes:
    POST /v1/sessions        create a session
    GET  /v1/sessions/<id>   read a session
    GET  /healthz            liveness
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Tuple

from pydantic import ValidationError

from .models import SessionRequest
from .service import SessionService
from .store import SessionStore

MAX_BODY_BYTES = 16 * 1024


def validation_error_body(exc: ValidationError) -> dict:
    """Error payload published in contracts/errors.v1.md.

    Apps map ``code`` to user-facing messages, so codes are part of the contract.
    """
    return {
        "error": "validation_failed",
        "fields": [
            {"field": ".".join(str(p) for p in err["loc"]), "code": err["type"]}
            for err in exc.errors()
        ],
    }


def make_handler(service: SessionService):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "playback-session/1"

        def log_message(self, fmt, *args):  # keep test output quiet
            pass

        def _send(self, status: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/healthz":
                return self._send(200, {"status": "ok"})
            if self.path.startswith("/v1/sessions/"):
                session = service.get(self.path.rsplit("/", 1)[-1])
                if session is None:
                    return self._send(404, {"error": "not_found"})
                return self._send(200, json.loads(session.json()))
            return self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/v1/sessions":
                return self._send(404, {"error": "not_found"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY_BYTES:
                return self._send(413, {"error": "payload_too_large"})
            try:
                payload = json.loads(self.rfile.read(length) or b"null")
            except json.JSONDecodeError:
                return self._send(400, {"error": "invalid_json"})
            try:
                request = SessionRequest.parse_obj(payload)
            except ValidationError as exc:
                return self._send(422, validation_error_body(exc))
            session = service.create(request)
            return self._send(201, json.loads(session.json()))

    return Handler


def build_server(host: str = "127.0.0.1", port: int = 8080, service: SessionService = None) -> Tuple[ThreadingHTTPServer, SessionService]:
    service = service or SessionService(SessionStore())
    server = ThreadingHTTPServer((host, port), make_handler(service))
    server.daemon_threads = True
    return server, service
