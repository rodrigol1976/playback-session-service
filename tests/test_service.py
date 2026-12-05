import hashlib
import hmac
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import pytest

from playback_session.models import SessionRequest
from tests.conftest import FIXED_NOW, SIGNING_KEY, valid_request


def create(service, **overrides):
    return service.create(SessionRequest.parse_obj(valid_request(**overrides)))


@pytest.mark.parametrize(
    "device_type, platform, drm, cap, expected",
    [
        ("tv", "tizen", "playready", None, 16000),
        ("tv", "tizen", "playready", 6000, 6000),
        ("tv", "tizen", "playready", 50000, 16000),
        ("mobile", "android", "widevine", None, 8000),
        ("web", "browser", "widevine", 9000, 9000),
    ],
)
def test_max_bitrate_is_min_of_device_cap_and_request(service, device_type, platform, drm, cap, expected):
    session = create(
        service,
        drm=drm,
        device={"type": device_type, "platform": platform, "os_version": "1"},
        bitrate_cap_kbps=cap,
    )
    assert session.max_bitrate_kbps == expected


def test_fairplay_gets_hls_and_others_get_dash(service):
    hls = create(service, drm="fairplay", device={"type": "mobile", "platform": "ios", "os_version": "17"})
    dash = create(service)
    assert urlparse(hls.manifest_url).path.endswith("/master.m3u8")
    assert urlparse(dash.manifest_url).path.endswith("/manifest.mpd")


def test_manifest_url_signature_is_verifiable(service):
    session = create(service)
    url = urlparse(session.manifest_url)
    qs = parse_qs(url.query)
    exp = int(qs["exp"][0])
    expected = hmac.new(SIGNING_KEY, f"{url.path}:{exp}".encode(), hashlib.sha256).hexdigest()[:32]
    assert qs["sig"][0] == expected
    assert exp == int((FIXED_NOW + timedelta(hours=4)).timestamp())


def test_session_expires_after_ttl(service, clock):
    session = create(service)
    assert service.get(session.session_id) == session
    clock.now = FIXED_NOW + timedelta(hours=4)
    assert service.get(session.session_id) is None


def test_store_round_trip_preserves_session(service):
    session = create(service, start_position_s=42)
    restored = service.get(session.session_id)
    assert restored == session
    assert restored.created_at.tzinfo is not None


def test_unknown_session_is_none(service):
    assert service.get("sess-missing") is None


def test_session_is_immutable(service):
    session = create(service)
    with pytest.raises(TypeError):
        session.max_bitrate_kbps = 1
