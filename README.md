# Social Media Content Analyzer

A fully **local**, modular pipeline that scrapes Instagram / Facebook / LinkedIn content, processes media (OCR + transcription + keyframes), and feeds structured data to a ≤ 4 B‑parameter LLM for high‑value content analysis.

```
URL Input
   ↓
Platform Detector
   ↓
Scraper Module (Playwright / yt‑dlp)
   ↓
Media Processor (OCR / Whisper STT / Keyframes)
   ↓
Structured Payload Builder
   ↓
Local 4B LLM (Ollama)
   ↓
Structured Output (JSON)
```

---

## Folder Structure

```
workflow/
├── config.py                        # Central configuration
├── main.py                          # CLI entry point
├── api.py                           # FastAPI server
├── requirements.txt
├── modules/
│   ├── platform_detector.py         # URL → platform + content type
│   ├── payload_builder.py           # Scraped data → clean LLM prompt
│   ├── llm_client.py                # Ollama integration
│   ├── cache.py                     # File‑based URL cache
│   ├── pipeline.py                  # Orchestrator
│   ├── scraper/
│   │   ├── base.py                  # Abstract scraper + data classes
│   │   ├── instagram.py
│   │   ├── facebook.py
│   │   ├── linkedin.py
│   │   └── media_downloader.py      # HTTP + yt‑dlp download
│   └── media_processor/
│       ├── processor.py             # Façade: image / video routing
│       ├── ocr.py                   # EasyOCR / Tesseract
│       ├── keyframes.py             # OpenCV keyframe extraction
│       └── transcriber.py           # ffmpeg audio → Whisper STT
├── output/                          # Downloaded media & keyframes
├── cache/                           # Cached analysis results
└── tests/
    └── test_pipeline.py
```

---

## Prerequisites

| Dependency | Purpose |
|---|---|
| **Python 3.11+** | Runtime |
| **Ollama** | Local LLM runtime ([install](https://ollama.com)) |
| **ffmpeg** | Audio extraction from video |
| **Chromium** | Playwright browser (installed via `playwright install`) |

---

## Setup

```bash
# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Install Playwright browsers
playwright install chromium

# 4. Install & pull the LLM model via Ollama
#    (phi3:mini is ~3.8B parameters, Q4 quantized)
ollama pull gemma3:4b
```

> **Model Recommendation:**  
> `phi3:mini` (3.8 B) — best balance of quality, speed, and RAM usage for this task.  
> Alternatives: `gemma:2b`, `stablelm2:1.6b` (lighter), `llama3:8b-q4` (heavier but sharper).

---

## Usage

### CLI – analyze a single URL

```bash
python main.py "https://www.instagram.com/reel/ABC123/"
```

### API Server

```bash
python main.py --serve
# Server starts at http://localhost:8000
```

Then POST:

```bash
curl -X POST http://localhost:8000/analyze \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.instagram.com/p/XYZ789/"}'
```

### Interactive docs

Open `http://localhost:8000/docs` for the Swagger UI.

---

## Example Output

### Success

```json
{
  "success": true,
  "analysis": {
    "platform_type": "Instagram Reel",
    "hook": "Bold on-screen text: '5 AI tools you're sleeping on'",
    "summary": "The creator showcases five lesser-known AI tools with quick screen recordings. Each tool is introduced with a one-liner value prop, followed by a 3-second demo. The pacing is fast and optimized for short attention spans.",
    "tone": "Direct / Educational",
    "call_to_action": "Follow for more AI tips + link in bio"
  },
  "raw_metadata": {
    "text": "5 AI tools you need right now 🔥 ...",
    "caption": "5 AI tools you need right now 🔥 ...",
    "hashtags": ["AI", "productivity", "tech"],
    "author": "ai_creator",
    "media_type": "video",
    "media_path": "output/a1b2c3d4e5f6.mp4",
    "media_url": "https://...",
    "metadata": { "source_url": "...", "content_type": "reel" },
    "media_processing": {
      "transcript": "Hey everyone, here are five AI tools...",
      "ocr_text": "5 AI Tools | Productivity",
      "keyframe_descriptions": ["Keyframe with on-screen text: 5 AI Tools"],
      "combined_visual_summary": "Transcript excerpt: Hey everyone... — Visual keyframes: ..."
    }
  }
}
```

### Failure

```json
{
  "success": false,
  "error": "Login required to access this content"
}
```

---

## Configuration

All tunables live in `config.py`:

| Setting | Default | Notes |
|---|---|---|
| `OLLAMA_MODEL` | `phi3:mini` | Any Ollama‑compatible model ≤ 4B |
| `LLM_TEMPERATURE` | `0.3` | Keep 0.2–0.4 for determinism |
| `WHISPER_MODEL` | `base` | `tiny` for speed, `small` for accuracy |
| `OCR_ENGINE` | `easyocr` | Or `tesseract` |
| `CACHE_TTL_SECONDS` | `3600` | 1 hour; set `CACHE_ENABLED=False` to disable |
| `BROWSER_HEADLESS` | `True` | `False` for debugging |

---

## Error Handling

The pipeline returns structured error JSON for every known failure mode:

- **`login_required`** – Platform demands authentication
- **`private_content`** – Post / account is private
- **`unsupported_format`** – Content type not handled
- **`media_download_error`** – Video / image download failed
- **`scrape_error`** – Generic scraping failure

---

## Running Tests

```bash
pytest tests/ -v
```

Tests cover platform detection, payload building, and caching without any network calls.

---

## Notes

- **No cloud API calls.** Everything runs locally.
- **Legal scraping:** The system accesses only publicly visible content via a standard browser. Respect each platform's Terms of Service and robots.txt.
- Social media platforms frequently change their DOM structure. Scraper selectors may need periodic updates.
- For best results with video content, ensure `ffmpeg` is on your PATH.
