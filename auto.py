"""
Auto Processor
──────────────
Continuously watches the Chrome Track history file for new social‑media
URLs, processes them one‑by‑one through the analysis pipeline, saves
each JSON result to ``results/``, and cleans up all local media.

Usage:
    python auto.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import subprocess
import sys
import time
from datetime import datetime

from config import BASE_DIR, RESULTS_DIR, WATCHER_POLL_SECONDS
from modules.watcher import scan_new_urls, mark_processed
from modules.pipeline import run_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger("auto_processor")

# ── Track server (node) management ────────────────────────────────────

_track_server_proc = None

def _start_track_server() -> None:
    """Launch the Node.js Track server if not already running."""
    global _track_server_proc
    server_js = os.path.join(BASE_DIR, "track_history", "Track", "server.js")
    if not os.path.isfile(server_js):
        logger.warning("Track server.js not found at %s — skipping", server_js)
        return

    # Check if port 3847 is already in use
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        if s.connect_ex(("127.0.0.1", 3847)) == 0:
            logger.info("Track server already running on port 3847")
            return

    logger.info("Starting Track Node.js server...")
    _track_server_proc = subprocess.Popen(
        ["node", server_js],
        cwd=os.path.dirname(server_js),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    time.sleep(1)
    if _track_server_proc.poll() is None:
        logger.info("Track server started (PID %d)", _track_server_proc.pid)
    else:
        logger.error("Track server failed to start")
        _track_server_proc = None


def _stop_track_server() -> None:
    global _track_server_proc
    if _track_server_proc and _track_server_proc.poll() is None:
        _track_server_proc.terminate()
        _track_server_proc.wait(timeout=5)
        logger.info("Track server stopped")
        _track_server_proc = None


def _safe_filename(url: str) -> str:
    """Generate a filesystem‑safe filename from the URL."""
    # Extract the meaningful part
    slug = re.sub(r"https?://(www\.)?", "", url)
    slug = re.sub(r"[^\w\-]", "_", slug)
    slug = slug.strip("_")[:80]
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{ts}_{slug}.json"


async def process_one(url: str) -> None:
    """Run the full pipeline on a single URL and save the result."""
    logger.info("━━━ Processing: %s", url)

    result = await run_pipeline(url)

    # Save JSON result
    filename = _safe_filename(url)
    filepath = os.path.join(RESULTS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    if result.get("success"):
        logger.info("✓ Saved analysis → %s", filepath)
    else:
        logger.warning("✗ Failed: %s  →  %s", result.get("error", "unknown"), filepath)

    # Mark as processed so we never re‑process this URL
    mark_processed(url)


async def run_loop() -> None:
    """Main polling loop — runs forever."""
    _start_track_server()

    logger.info("╔══════════════════════════════════════════════════╗")
    logger.info("║  Auto Processor started — watching for new URLs ║")
    logger.info("║  Track server: localhost:3847                    ║")
    logger.info("║  Polling every %ds                              ║",
                WATCHER_POLL_SECONDS)
    logger.info("║  Results saved to: %s", RESULTS_DIR)
    logger.info("╚══════════════════════════════════════════════════╝")

    while True:
        try:
            new_entries = scan_new_urls()

            if new_entries:
                logger.info("Found %d new URL(s) to process", len(new_entries))

                for entry in new_entries:
                    url = entry["url"]
                    try:
                        await process_one(url)
                    except Exception as exc:
                        logger.exception("Unhandled error processing %s: %s", url, exc)
                        mark_processed(url)  # skip broken URLs to avoid infinite loop
            else:
                logger.debug("No new URLs — sleeping %ds", WATCHER_POLL_SECONDS)

        except Exception as exc:
            logger.exception("Watcher loop error: %s", exc)

        await asyncio.sleep(WATCHER_POLL_SECONDS)


def main() -> None:
    try:
        asyncio.run(run_loop())
    except KeyboardInterrupt:
        logger.info("Auto processor stopped by user.")
    finally:
        _stop_track_server()


if __name__ == "__main__":
    main()
