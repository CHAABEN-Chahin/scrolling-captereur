"""
Main Pipeline Orchestrator
──────────────────────────
Wires every module together:

  URL → detect → scrape → media process → build payload → LLM → output
"""

from __future__ import annotations

import glob
import logging
import os
from typing import Any, Dict

from modules.platform_detector import detect_platform, UnsupportedPlatformError
from modules.scraper.base import ScraperError, ScrapedData
from modules.scraper.instagram import InstagramScraper
from modules.scraper.linkedin import LinkedInScraper
from modules.media_processor.processor import process_media
from modules.payload_builder import build_payload
from modules.llm_client import analyze
from modules import cache

logger = logging.getLogger(__name__)

# ── Scraper registry ──────────────────────────────────────────────────

_SCRAPERS = {
    "instagram": InstagramScraper(),
    "linkedin": LinkedInScraper(),
}


# ── Public entry point ────────────────────────────────────────────────

async def run_pipeline(url: str) -> Dict[str, Any]:
    """
    Full analysis pipeline.  Returns the structured JSON response
    described in the spec (success / failure envelope).
    """

    # 0. Cache check
    cached = cache.get(url)
    if cached is not None:
        return cached

    # 1. Platform detection
    try:
        platform_info = detect_platform(url)
    except UnsupportedPlatformError as exc:
        return _error(str(exc))

    platform = platform_info["platform"]
    content_type = platform_info["content_type"]
    logger.info("Detected: %s / %s", platform, content_type)

    # 2. Scraping
    scraper = _SCRAPERS.get(platform)
    if scraper is None:
        return _error(f"No scraper available for platform '{platform}'")

    try:
        scraped: ScrapedData = await scraper.scrape(url, content_type)
    except ScraperError as exc:
        return _error(str(exc))
    except Exception as exc:
        logger.exception("Unexpected scraper error")
        return _error(f"Scraper failed: {exc}")

    scraped_dict = scraped.to_dict()

    # 3. Media processing
    try:
        media_result = process_media(
            scraped.media_type, scraped.media_path
        )
    except Exception as exc:
        logger.exception("Media processing error")
        media_result_dict: Dict[str, Any] = {}
    else:
        media_result_dict = media_result.to_dict()

    # 4. Payload construction
    prompt = build_payload(scraped_dict, media_result_dict, dict(platform_info))

    # 5. LLM analysis
    try:
        analysis = await analyze(prompt)
    except Exception as exc:
        logger.exception("LLM analysis error")
        return _error(f"LLM analysis failed: {exc}")

    # 6. Build final response
    response: Dict[str, Any] = {
        "success": True,
        "analysis": analysis,
        "raw_metadata": {
            **scraped_dict,
            "media_processing": media_result_dict,
            # media_path intentionally omitted — files are deleted after analysis
        },
    }
    # Remove local paths from response (files will be deleted)
    response["raw_metadata"].pop("media_path", None)

    # 7. Cache result
    cache.put(url, response)

    # 8. Cleanup ALL local media files (video, audio, keyframes, images)
    _cleanup_media(scraped.media_path)

    return response


# ── Helpers ────────────────────────────────────────────────────────────

def _error(reason: str) -> Dict[str, Any]:
    return {"success": False, "error": reason}


def _cleanup_media(media_path: str) -> None:
    """Remove ALL downloaded/generated files for this media item."""
    if not media_path:
        return

    basename = os.path.splitext(os.path.basename(media_path))[0]
    parent = os.path.dirname(media_path)

    if not parent or not os.path.isdir(parent):
        return

    # Match everything with this hash prefix: .mp4, .wav, _kf*.jpg, .jpg, .png, .webp
    to_delete = glob.glob(os.path.join(parent, f"{basename}*"))

    for fp in to_delete:
        try:
            os.remove(fp)
            logger.info("Cleaned up: %s", fp)
        except OSError as exc:
            logger.warning("Failed to delete %s: %s", fp, exc)
