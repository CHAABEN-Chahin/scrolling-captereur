"""
URL Cache
─────────
Simple file‑based cache keyed on URL.  Avoids re‑scraping the same
content within the TTL window.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, Optional

from config import CACHE_DIR, CACHE_ENABLED, CACHE_TTL_SECONDS

logger = logging.getLogger(__name__)


def _key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()


def _path(url: str) -> str:
    return os.path.join(CACHE_DIR, f"{_key(url)}.json")


def get(url: str) -> Optional[Dict[str, Any]]:
    """Return cached result for *url*, or ``None`` if miss / expired."""
    if not CACHE_ENABLED:
        return None

    fpath = _path(url)
    if not os.path.isfile(fpath):
        return None

    try:
        with open(fpath, "r", encoding="utf-8") as f:
            entry = json.load(f)
    except (json.JSONDecodeError, OSError):
        return None

    ts = entry.get("_ts", 0)
    if time.time() - ts > CACHE_TTL_SECONDS:
        logger.debug("Cache expired for %s", url)
        os.remove(fpath)
        return None

    logger.info("Cache HIT for %s", url)
    return entry.get("data")


def put(url: str, data: Dict[str, Any]) -> None:
    """Persist *data* for *url*."""
    if not CACHE_ENABLED:
        return

    entry = {"_ts": time.time(), "url": url, "data": data}
    fpath = _path(url)
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(entry, f, ensure_ascii=False, indent=2)
    logger.debug("Cached result for %s", url)


def invalidate(url: str) -> None:
    """Remove cached entry for *url*, if any."""
    fpath = _path(url)
    if os.path.isfile(fpath):
        os.remove(fpath)
