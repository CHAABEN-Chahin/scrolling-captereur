"""
History Watcher
───────────────
Monitors the Chrome Track extension's ``browsing_history.json`` in real‑time.

- Detects new entries whose domain is Instagram / LinkedIn.
- Filters only actual post / reel / article URLs (skips home feeds, search, etc.).
- Queues matching URLs for the analysis pipeline.
- Deduplicates using a persistent processed‑URL log.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse, urlunparse

from config import TRACK_HISTORY_FILE, PROCESSED_LOG

logger = logging.getLogger(__name__)

# ── Domains we care about ─────────────────────────────────────────────

_TARGET_DOMAINS = {
    "instagram.com",
    "www.instagram.com",
    "linkedin.com",
    "www.linkedin.com",
}

# ── Path patterns that indicate actual content (not feeds / settings) ─

_CONTENT_PATTERNS = [
    # Instagram
    re.compile(r"/p/[\w-]+"),            # post
    re.compile(r"/reel/[\w-]+"),         # reel
    re.compile(r"/reels/[\w-]+"),        # reels variant
    # LinkedIn
    re.compile(r"/posts/"),
    re.compile(r"/pulse/"),
    re.compile(r"/feed/update/"),
]


# ── URL normalizer (dedup different variants of the same post) ────────

def _normalize_url(url: str) -> str:
    """Strip query params, fragments, and trailing slashes so that
    ``/reel/ABC123/``, ``/reel/ABC123``, ``/reel/ABC123/?igsh=...``
    all map to the same key."""
    parsed = urlparse(url)
    clean_path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme, parsed.netloc, clean_path, "", "", ""))


# ── Processed URL tracker (persistent) ────────────────────────────────

def _load_processed() -> Set[str]:
    if not os.path.isfile(PROCESSED_LOG):
        return set()
    try:
        with open(PROCESSED_LOG, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except (json.JSONDecodeError, OSError):
        return set()


def _save_processed(urls: Set[str]) -> None:
    with open(PROCESSED_LOG, "w", encoding="utf-8") as f:
        json.dump(sorted(urls), f, indent=2)


def mark_processed(url: str) -> None:
    """Add *url* (normalized) to the persistent processed set."""
    processed = _load_processed()
    processed.add(_normalize_url(url))
    _save_processed(processed)


# ── Core logic ─────────────────────────────────────────────────────────

def _is_content_url(entry: Dict[str, Any]) -> bool:
    """Return True if the history entry is a social‑media content URL."""
    domain = entry.get("domain", "")
    if domain not in _TARGET_DOMAINS:
        return False

    pathname = entry.get("pathname", "")
    url = entry.get("url", "")

    # Must match at least one content‑path pattern
    return any(pat.search(pathname) or pat.search(url) for pat in _CONTENT_PATTERNS)


def scan_new_urls() -> List[Dict[str, Any]]:
    """
    Read the Track history file and return a list of new, unprocessed
    social‑media content entries.

    Each item is the raw entry dict from ``browsing_history.json`` with
    at minimum a ``url`` key.
    """
    if not os.path.isfile(TRACK_HISTORY_FILE):
        logger.warning("Track history file not found: %s", TRACK_HISTORY_FILE)
        return []

    try:
        with open(TRACK_HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as exc:
        logger.error("Failed to read history file: %s", exc)
        return []

    entries: List[Dict[str, Any]] = data.get("entries", [])
    processed = _load_processed()
    new_entries: List[Dict[str, Any]] = []

    for entry in entries:
        url = entry.get("url", "")
        if not url:
            continue
        normalized = _normalize_url(url)
        if normalized in processed:
            continue
        if _is_content_url(entry):
            new_entries.append(entry)

    return new_entries
