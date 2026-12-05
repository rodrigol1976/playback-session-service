"""Business rules for creating and reading playback sessions."""

import hashlib
import hmac
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from .models import Drm, Session, SessionRequest
from .store import SessionStore

DEFAULT_TTL = timedelta(hours=4)
CDN_BASE_URL = "https://cdn.example.com"

# Highest bitrate each device class is allowed to request, in kbps.
DEVICE_BITRATE_CAP = {"tv": 16000, "web": 12000, "mobile": 8000}


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def new_session_id() -> str:
    return "sess-" + uuid.uuid4().hex[:12]


class SessionService:
    def __init__(
        self,
        store: SessionStore,
        signing_key: Optional[bytes] = None,
        clock: Callable[[], datetime] = utc_now,
        id_factory: Callable[[], str] = new_session_id,
        ttl: timedelta = DEFAULT_TTL,
    ):
        self._store = store
        self._key = signing_key or os.environ.get(
            "PLAYBACK_SIGNING_KEY", "dev-only-not-a-secret"
        ).encode()
        self._clock = clock
        self._new_id = id_factory
        self._ttl = ttl

    def create(self, request: SessionRequest) -> Session:
        now = self._clock()
        expires_at = now + self._ttl
        device_cap = DEVICE_BITRATE_CAP[request.device.type.value]
        max_bitrate = min(device_cap, request.bitrate_cap_kbps or device_cap)

        session = Session(
            session_id=self._new_id(),
            content_id=request.content_id,
            drm=request.drm,
            manifest_url=self._manifest_url(request.content_id, request.drm, expires_at),
            max_bitrate_kbps=max_bitrate,
            start_position_s=request.start_position_s,
            created_at=now,
            expires_at=expires_at,
        )
        self._store.put(session)
        return session

    def get(self, session_id: str) -> Optional[Session]:
        session = self._store.get(session_id)
        if session is None or session.expires_at <= self._clock():
            return None
        return session

    def _manifest_url(self, content_id: str, drm: Drm, expires_at: datetime) -> str:
        # FairPlay devices play HLS; everything else gets DASH.
        manifest = "master.m3u8" if drm is Drm.FAIRPLAY else "manifest.mpd"
        exp = int(expires_at.timestamp())
        path = f"/{content_id}/{manifest}"
        sig = hmac.new(self._key, f"{path}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]
        return f"{CDN_BASE_URL}{path}?exp={exp}&sig={sig}"
