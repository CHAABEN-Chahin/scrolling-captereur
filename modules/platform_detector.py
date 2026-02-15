"""
Platform Detector
─────────────────
Identifies the social‑media platform and content type from a URL.

Returns:
    {
        "platform": "instagram" | "linkedin",
        "content_type": "post" | "reel" | "video" | "article",
        "url": "<original_url>"
    }
"""

from __future__ import annotations

import re
from typing import TypedDict
from urllib.parse import urlparse


class PlatformInfo(TypedDict):
    platform: str
    content_type: str
    url: str


class UnsupportedPlatformError(Exception):
    """Raised when the URL does not match any supported platform."""


# ── Helpers ────────────────────────────────────────────────────────────

_INSTAGRAM_HOSTS = {"instagram.com", "www.instagram.com"}
_LINKEDIN_HOSTS = {"linkedin.com", "www.linkedin.com"}


def _detect_instagram_type(path: str) -> str:
    """Distinguish between Instagram post, reel, story, etc."""
    if re.search(r"/reel(s)?/", path):
        return "reel"
    if re.search(r"/stories/", path):
        return "story"
    # /p/ is a regular post
    return "post"


def _detect_linkedin_type(path: str) -> str:
    if re.search(r"/pulse/", path):
        return "article"
    if re.search(r"/posts/", path) or re.search(r"/feed/update/", path):
        return "post"
    if re.search(r"/video/", path):
        return "video"
    return "post"


# ── Public API ─────────────────────────────────────────────────────────

def detect_platform(url: str) -> PlatformInfo:
    """
    Parse *url* and return a ``PlatformInfo`` dict.

    Raises ``UnsupportedPlatformError`` if the host is not recognised.
    """
    parsed = urlparse(url)
    host = parsed.hostname or ""
    path = parsed.path or ""

    # Strip leading "www." for simpler matching
    bare_host = host.lstrip("www.")

    if host in _INSTAGRAM_HOSTS or bare_host == "instagram.com":
        return PlatformInfo(
            platform="instagram",
            content_type=_detect_instagram_type(path),
            url=url,
        )

    if host in _LINKEDIN_HOSTS or bare_host == "linkedin.com":
        return PlatformInfo(
            platform="linkedin",
            content_type=_detect_linkedin_type(path),
            url=url,
        )

    raise UnsupportedPlatformError(
        f"URL host '{host}' is not a supported platform. "
        "Supported: instagram.com, linkedin.com"
    )
