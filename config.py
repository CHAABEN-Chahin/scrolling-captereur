"""
Configuration for the Social Media Content Analyzer pipeline.
All settings are centralized here for easy tuning.
"""

import os

# ── Paths ──────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
CACHE_DIR = os.path.join(BASE_DIR, "cache")

# ── Playwright / Browser ──────────────────────────────────────────────
BROWSER_HEADLESS = True
BROWSER_TIMEOUT_MS = 30_000          # page‑load timeout
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

# ── GPU ───────────────────────────────────────────────────────────────
USE_GPU = True                       # Set False to force CPU for OCR & Whisper

# ── Media Processing ──────────────────────────────────────────────────
WHISPER_MODEL = "base"               # tiny | base | small  (local Whisper)
OCR_ENGINE = "easyocr"               # easyocr | tesseract
KEYFRAME_COUNT = 3                   # max keyframes to extract from video

# ── Local LLM (Ollama) ───────────────────────────────────────────────
OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_MODEL = "gemma3:4b"           # Gemma 3 4B, fits the ≤4B constraint
LLM_TEMPERATURE = 0.3
LLM_MAX_TOKENS = 2048

# ── Cache ─────────────────────────────────────────────────────────────
CACHE_ENABLED = True
CACHE_TTL_SECONDS = 3600             # 1 hour

# ── API ───────────────────────────────────────────────────────────────
API_HOST = "0.0.0.0"
API_PORT = 8000

# ── Track Watcher (Chrome history auto‑processing) ───────────────────
TRACK_HISTORY_FILE = os.path.join(
    BASE_DIR, "track_history", "Track", "browsing_history.json"
)
RESULTS_DIR = os.path.join(BASE_DIR, "results")   # saved analysis JSONs
WATCHER_POLL_SECONDS = 5             # how often to check for new entries
PROCESSED_LOG = os.path.join(BASE_DIR, "cache", "processed_urls.json")

# ── Ensure directories exist ─────────────────────────────────────────
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(CACHE_DIR, exist_ok=True)
os.makedirs(RESULTS_DIR, exist_ok=True)
