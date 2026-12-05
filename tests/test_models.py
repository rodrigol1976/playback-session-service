import pytest
from pydantic import ValidationError

from playback_session.models import Device, SessionRequest
from tests.conftest import valid_request


def test_valid_request_parses():
    req = SessionRequest.parse_obj(valid_request())
    assert req.content_id == "match-final-2026"
    assert req.device.platform.value == "tizen"


def test_bitrate_cap_is_optional():
    # Most apps never send a cap; it must not be required.
    req = SessionRequest.parse_obj(valid_request())
    assert req.bitrate_cap_kbps is None


def test_bitrate_cap_must_be_positive():
    with pytest.raises(ValidationError):
        SessionRequest.parse_obj(valid_request(bitrate_cap_kbps=0))


def test_fractional_start_position_is_truncated():
    # Smart TV players report the playhead as a float (e.g. 754.62 s).
    req = SessionRequest.parse_obj(valid_request(start_position_s=754.62))
    assert req.start_position_s == 754


def test_numeric_string_start_position_is_accepted():
    req = SessionRequest.parse_obj(valid_request(start_position_s="30"))
    assert req.start_position_s == 30


def test_negative_start_position_is_rejected():
    with pytest.raises(ValidationError):
        SessionRequest.parse_obj(valid_request(start_position_s=-1))


def test_unknown_field_is_rejected():
    with pytest.raises(ValidationError):
        SessionRequest.parse_obj(valid_request(quality="4k"))


@pytest.mark.parametrize("content_id", ["ab", "Has-Upper", "-leading-dash", "x" * 65])
def test_bad_content_id_is_rejected(content_id):
    with pytest.raises(ValidationError):
        SessionRequest.parse_obj(valid_request(content_id=content_id))


@pytest.mark.parametrize(
    "raw, normalized",
    [("17", "17"), ("17.0", "17.0"), ("17.0.0", "17.0"), ("17.4.0", "17.4"), ("17.4.1", "17.4.1")],
)
def test_os_version_drops_trailing_patch_zero(raw, normalized):
    device = Device.parse_obj({"type": "mobile", "platform": "ios", "os_version": raw})
    assert device.os_version == normalized


def test_request_is_immutable():
    req = SessionRequest.parse_obj(valid_request())
    with pytest.raises(TypeError):
        req.start_position_s = 10


def test_device_is_immutable():
    device = Device.parse_obj({"type": "tv", "platform": "webos", "os_version": "6"})
    with pytest.raises(TypeError):
        device.platform = "tizen"


@pytest.mark.parametrize(
    "drm, platform, ok",
    [
        ("fairplay", "ios", True),
        ("fairplay", "tvos", True),
        ("fairplay", "android", False),
        ("widevine", "android", True),
        ("widevine", "browser", True),
        ("widevine", "ios", False),
        ("playready", "tizen", True),
        ("playready", "webos", True),
        ("playready", "browser", True),
        ("playready", "android", False),
    ],
)
def test_drm_platform_matrix(drm, platform, ok):
    device_type = {"ios": "mobile", "android": "mobile", "tvos": "tv", "tizen": "tv", "webos": "tv"}.get(platform, "web")
    body = valid_request(drm=drm, device={"type": device_type, "platform": platform, "os_version": "1"})
    if ok:
        assert SessionRequest.parse_obj(body).drm.value == drm
    else:
        with pytest.raises(ValidationError) as info:
            SessionRequest.parse_obj(body)
        assert info.value.errors()[0]["type"] == "value_error.drm_platform"
