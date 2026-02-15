"""
FastAPI Application
───────────────────
Exposes analysis endpoint + live dashboard for queue visualization.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, HttpUrl

from config import RESULTS_DIR, PROCESSED_LOG, TRACK_HISTORY_FILE
from modules.pipeline import run_pipeline
from modules.watcher import scan_new_urls, _load_processed, _normalize_url

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)

app = FastAPI(
    title="Social Media Content Analyzer",
    version="1.0.0",
    description="Scrape → Process → Analyze social media content with a local LLM.",
)


# ── Request / Response models ─────────────────────────────────────────

class AnalyzeRequest(BaseModel):
    url: str                # HttpUrl validation can be strict; plain str is safer


class AnalyzeResponse(BaseModel):
    success: bool
    analysis: dict | None = None
    error: str | None = None
    raw_metadata: dict | None = None


# ── Endpoint ──────────────────────────────────────────────────────────

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze_url(req: AnalyzeRequest):
    """
    Accepts a social‑media URL and returns a full content analysis.

    **POST** ``/analyze``

    ```json
    { "url": "https://www.instagram.com/p/ABC123/" }
    ```
    """
    result = await run_pipeline(req.url)
    return result


# ── Health check ──────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok"}


# ── Queue API (JSON) ─────────────────────────────────────────────────

@app.get("/queue")
async def get_queue():
    """Return pending + processed URLs as JSON."""
    pending = scan_new_urls()
    processed = sorted(_load_processed())
    results_files = []
    if os.path.isdir(RESULTS_DIR):
        for f in sorted(os.listdir(RESULTS_DIR), reverse=True):
            if f.endswith(".json"):
                fpath = os.path.join(RESULTS_DIR, f)
                try:
                    with open(fpath, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                    results_files.append({"file": f, "success": data.get("success")})
                except Exception:
                    results_files.append({"file": f, "success": None})
    return {
        "pending_count": len(pending),
        "pending": [e.get("url", "") for e in pending],
        "processed_count": len(processed),
        "processed": processed,
        "results_count": len(results_files),
        "results": results_files[:50],
    }


# ── Live Dashboard (HTML) ────────────────────────────────────────────

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    return DASHBOARD_HTML


# ── Dashboard HTML ───────────────────────────────────────────────────

DASHBOARD_HTML = """\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Queue Dashboard</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body { font-family: 'Segoe UI', system-ui, sans-serif; background: #0f0f0f; color: #e0e0e0; padding: 24px; }
  h1 { font-size: 1.6rem; margin-bottom: 20px; color: #fff; }
  .stats { display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
  .stat-card {
    background: #1a1a2e; border-radius: 12px; padding: 20px 28px;
    min-width: 180px; border: 1px solid #2a2a4a;
  }
  .stat-card .label { font-size: 0.8rem; text-transform: uppercase; color: #888; letter-spacing: 1px; }
  .stat-card .value { font-size: 2rem; font-weight: 700; margin-top: 4px; }
  .pending .value { color: #f0a500; }
  .processed .value { color: #00c853; }
  .results .value { color: #448aff; }

  .section { margin-bottom: 28px; }
  .section h2 { font-size: 1.1rem; margin-bottom: 10px; color: #ccc; border-bottom: 1px solid #2a2a4a; padding-bottom: 6px; }
  .url-list { list-style: none; max-height: 320px; overflow-y: auto; }
  .url-list li {
    padding: 8px 12px; border-radius: 6px; margin-bottom: 4px;
    font-size: 0.85rem; font-family: monospace; word-break: break-all;
  }
  .url-list.pending-list li { background: #2a2000; border-left: 3px solid #f0a500; }
  .url-list.processed-list li { background: #002a10; border-left: 3px solid #00c853; }
  .url-list.results-list li { background: #001a3a; border-left: 3px solid #448aff; }
  .url-list.results-list .fail { border-left-color: #ff5252; background: #2a0a0a; }

  .empty { color: #555; font-style: italic; padding: 12px; }
  .refresh-info { color: #555; font-size: 0.75rem; margin-top: 8px; }
  .badge { display: inline-block; font-size: 0.7rem; padding: 2px 8px; border-radius: 8px; margin-left: 8px; }
  .badge-ok { background: #00c853; color: #000; }
  .badge-fail { background: #ff5252; color: #fff; }
</style>
</head>
<body>
  <h1>&#128202; Queue Dashboard</h1>

  <div class="stats">
    <div class="stat-card pending"><div class="label">Pending</div><div class="value" id="pendingCount">-</div></div>
    <div class="stat-card processed"><div class="label">Processed</div><div class="value" id="processedCount">-</div></div>
    <div class="stat-card results"><div class="label">Results Saved</div><div class="value" id="resultsCount">-</div></div>
  </div>

  <div class="section">
    <h2>&#9203; Pending (in queue)</h2>
    <ul class="url-list pending-list" id="pendingList"></ul>
  </div>

  <div class="section">
    <h2>&#9989; Processed</h2>
    <ul class="url-list processed-list" id="processedList"></ul>
  </div>

  <div class="section">
    <h2>&#128196; Saved Results</h2>
    <ul class="url-list results-list" id="resultsList"></ul>
  </div>

  <div class="refresh-info">Auto-refreshes every 5 seconds</div>

<script>
async function refresh() {
  try {
    const res = await fetch('/queue');
    const d = await res.json();

    document.getElementById('pendingCount').textContent = d.pending_count;
    document.getElementById('processedCount').textContent = d.processed_count;
    document.getElementById('resultsCount').textContent = d.results_count;

    const pl = document.getElementById('pendingList');
    pl.innerHTML = d.pending.length
      ? d.pending.map(u => '<li>' + esc(u) + '</li>').join('')
      : '<li class="empty">No URLs in queue</li>';

    const prl = document.getElementById('processedList');
    prl.innerHTML = d.processed.length
      ? d.processed.map(u => '<li>' + esc(u) + '</li>').join('')
      : '<li class="empty">Nothing processed yet</li>';

    const rl = document.getElementById('resultsList');
    rl.innerHTML = d.results.length
      ? d.results.map(r => {
          const cls = r.success === false ? ' fail' : '';
          const badge = r.success === false
            ? '<span class="badge badge-fail">FAIL</span>'
            : '<span class="badge badge-ok">OK</span>';
          return '<li class="' + cls + '">' + esc(r.file) + badge + '</li>';
        }).join('')
      : '<li class="empty">No results yet</li>';
  } catch (e) {
    console.error('Refresh failed:', e);
  }
}

function esc(s) {
  const d = document.createElement('div');
  d.textContent = s;
  return d.innerHTML;
}

refresh();
setInterval(refresh, 5000);
</script>
</body>
</html>
"""
