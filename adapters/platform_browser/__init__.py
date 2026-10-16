"""Operator-owned browser sessions for platforms without a usable API token.

The adapter intentionally keeps session data in a per-platform/per-account
profile directory and exposes only redacted job status to the API.  It is a
browser fallback, not a claim of official API authorization.
"""

from .profiles import PlatformBrowserProfile, profile_for
from .operator import (
    BrowserLaunchError,
    launch_platform_session,
    read_browser_launch_status,
    read_platform_session_status,
)

__all__ = [
    "BrowserLaunchError",
    "PlatformBrowserProfile",
    "launch_platform_session",
    "read_browser_launch_status",
    "read_platform_session_status",
    "profile_for",
]
