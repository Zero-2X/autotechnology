"""Platform capability and delivery routing domain helpers."""

from .routing import (
    DeliveryRoute,
    PlatformProfile,
    PLATFORM_CATALOG,
    XHS_PROFILE,
    X_PROFILE,
    LINKEDIN_PROFILE,
    YOUTUBE_PROFILE,
    TIKTOK_PROFILE,
    DOUYIN_PROFILE,
    platform_catalog,
    profile_for,
    resolve_delivery_route,
)

from .delivery import (
    BridgeConfig,
    DeliveryError,
    bridge_config,
    connection_catalog,
    probe_connection,
    dispatch_publish_package,
    prepare_publish_package,
)

__all__ = [
    "DeliveryRoute", "PlatformProfile", "PLATFORM_CATALOG", "XHS_PROFILE", "X_PROFILE", "LINKEDIN_PROFILE", "YOUTUBE_PROFILE", "TIKTOK_PROFILE", "DOUYIN_PROFILE",
    "platform_catalog", "profile_for", "resolve_delivery_route",
    "BridgeConfig",
    "DeliveryError",
    "bridge_config",
    "connection_catalog",
    "probe_connection",
    "dispatch_publish_package",
    "prepare_publish_package",
]
