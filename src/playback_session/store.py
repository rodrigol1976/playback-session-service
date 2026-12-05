"""Session storage.

Sessions are stored serialized, the same way the production cache keeps
them, so a round trip through the store exercises the wire format.
"""

import json
import threading
from typing import Dict, Optional

from .models import Session


class SessionStore:
    def __init__(self):
        self._data: Dict[str, str] = {}
        self._lock = threading.Lock()

    def put(self, session: Session) -> None:
        payload = json.dumps(session.dict(), default=str)
        with self._lock:
            self._data[session.session_id] = payload

    def get(self, session_id: str) -> Optional[Session]:
        with self._lock:
            payload = self._data.get(session_id)
        if payload is None:
            return None
        return Session.parse_obj(json.loads(payload))

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)
