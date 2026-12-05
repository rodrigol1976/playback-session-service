"""Request and response models for the playback session API.

These models are the single source of the wire format that downstream
consumers (TV, mobile and web apps, plus the analytics pipeline) depend on.
See ``contracts/`` for the published contract.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, conint, constr, root_validator, validator
from pydantic.errors import PydanticValueError

ContentId = constr(regex=r"^[a-z0-9][a-z0-9-]{2,63}$")
OsVersion = constr(regex=r"^\d+(\.\d+){0,2}$")

APPLE_PLATFORMS = {"ios", "tvos"}
PLAYREADY_PLATFORMS = {"webos", "tizen", "browser"}


class DrmPlatformError(PydanticValueError):
    code = "drm_platform"
    msg_template = "drm '{drm}' is not supported on platform '{platform}'"


class Drm(str, Enum):
    WIDEVINE = "widevine"
    FAIRPLAY = "fairplay"
    PLAYREADY = "playready"


class DeviceType(str, Enum):
    TV = "tv"
    MOBILE = "mobile"
    WEB = "web"


class Platform(str, Enum):
    ANDROID = "android"
    IOS = "ios"
    TVOS = "tvos"
    WEBOS = "webos"
    TIZEN = "tizen"
    BROWSER = "browser"


class Device(BaseModel):
    type: DeviceType
    platform: Platform
    os_version: OsVersion

    class Config:
        extra = "forbid"
        allow_mutation = False

    @validator("os_version")
    def strip_patch_zero(cls, value):
        # "17.0.0" and "17.0" are the same release for capability lookups.
        while value.endswith(".0") and value.count(".") > 1:
            value = value[:-2]
        return value


class SessionRequest(BaseModel):
    content_id: ContentId
    device: Device
    drm: Drm
    start_position_s: conint(ge=0) = 0
    bitrate_cap_kbps: Optional[conint(gt=0)]

    class Config:
        extra = "forbid"
        allow_mutation = False

    @root_validator
    def drm_supported_on_platform(cls, values):
        drm, device = values.get("drm"), values.get("device")
        if drm is None or device is None:
            return values
        platform = device.platform.value
        if drm is Drm.FAIRPLAY and platform not in APPLE_PLATFORMS:
            raise DrmPlatformError(drm=drm.value, platform=platform)
        if drm is Drm.WIDEVINE and platform in APPLE_PLATFORMS:
            raise DrmPlatformError(drm=drm.value, platform=platform)
        if drm is Drm.PLAYREADY and platform not in PLAYREADY_PLATFORMS:
            raise DrmPlatformError(drm=drm.value, platform=platform)
        return values


class Session(BaseModel):
    schema_version: str = Field("1", const=True)
    session_id: str
    content_id: str
    drm: Drm
    manifest_url: str
    max_bitrate_kbps: int
    start_position_s: int
    created_at: datetime
    expires_at: datetime

    class Config:
        allow_mutation = False
        use_enum_values = True
