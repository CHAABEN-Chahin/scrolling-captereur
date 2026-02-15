"""
Media Downloader
────────────────
Downloads images and videos from URLs.  Falls back to yt‑dlp for
video content that cannot be fetched with a simple HTTP GET.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import uuid
from typing import Optional

import httpx

from config import OUTPUT_DIR


def _safe_filename(url: str, ext: str = "") -> str:
    """Deterministic filename from URL hash."""
    h = hashlib.sha256(url.encode()).hexdigest()[:12]
    return f"{h}{ext}"


async def download_image(url: str, *, dest_dir: str | None = None) -> str:
    """Download an image and return the local file path."""
    dest_dir = dest_dir or OUTPUT_DIR
    ext = ".jpg"
    if ".png" in url:
        ext = ".png"
    elif ".webp" in url:
        ext = ".webp"

    filepath = os.path.join(dest_dir, _safe_filename(url, ext))
    if os.path.exists(filepath):
        return filepath

    async with httpx.AsyncClient(follow_redirects=True, timeout=30) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        with open(filepath, "wb") as f:
            f.write(resp.content)
    return filepath


async def download_video(url: str, *, dest_dir: str | None = None) -> str:
    """
    Download a video.  Tries a plain HTTP GET first; if the response is
    not a video content‑type it falls back to yt‑dlp.
    """
    dest_dir = dest_dir or OUTPUT_DIR
    filepath = os.path.join(dest_dir, _safe_filename(url, ".mp4"))
    if os.path.exists(filepath):
        return filepath

    # Attempt 1: plain HTTP
    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=60) as client:
            resp = await client.get(url)
            ct = resp.headers.get("content-type", "")
            if "video" in ct or "octet-stream" in ct:
                with open(filepath, "wb") as f:
                    f.write(resp.content)
                return filepath
    except Exception:
        pass

    # Attempt 2: yt‑dlp
    return _ytdlp_download(url, filepath)


def _ytdlp_download(url: str, filepath: str) -> str:
    """Use yt‑dlp CLI to download the video."""
    cmd = [
        "yt-dlp",
        "--no-warnings",
        "-f", "best[ext=mp4]/best",
        "-o", filepath,
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"yt-dlp failed: {result.stderr.strip()}")
    # yt-dlp may append format ext – find the actual file
    if os.path.exists(filepath):
        return filepath
    # search for the downloaded file by prefix
    base = os.path.splitext(filepath)[0]
    for f in os.listdir(os.path.dirname(filepath)):
        if f.startswith(os.path.basename(base)):
            return os.path.join(os.path.dirname(filepath), f)
    raise FileNotFoundError(f"Downloaded file not found for {url}")
