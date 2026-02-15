"""
LLM Client
───────────
Sends a structured prompt to a local ≤4B‑parameter model via Ollama
and returns the structured analysis.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

import httpx

from config import OLLAMA_BASE_URL, OLLAMA_MODEL, LLM_TEMPERATURE, LLM_MAX_TOKENS

logger = logging.getLogger(__name__)

# ── System prompt (used verbatim as specified in requirements) ─────────

SYSTEM_PROMPT = """\
GOAL
Analyze raw data scraped from various social media URLs (Reels, Posts, Articles) and provide a concise, high-value summary of the content to be used for recreation.

INPUT HANDLING RULES
- IF INPUT IS TEXT: Summarize the core message, tone, and call to action.
- IF INPUT IS IMAGE (Base64/Vision): Describe the visual composition, text-on-screen (OCR), and the "vibe" or aesthetic.
- IF INPUT IS VIDEO (Transcription + Keyframe): Combine the transcript with the visual description to explain the "hook," the value proposition, and the narrative flow.

OUTPUT STRUCTURE
Format your response as follows:
1. Platform/Type: [e.g., Instagram Reel / LinkedIn Article]
2. The Hook: [What is the first thing that grabs attention?]
3. Core Content Summary: [3-5 sentences explaining the message]
4. Tone: [Direct / Emotional / Educational / Bold / Minimalist / etc.]
5. Call To Action: [Explicit or implied CTA]

CONSTRAINTS
- Be objective.
- Do not add AI filler.
- If the transcription is messy, rely more on visuals.
- Maintain a technical but creative tone.\
"""


# ── Public API ─────────────────────────────────────────────────────────

async def analyze(prompt: str) -> Dict[str, Any]:
    """
    Send *prompt* (built by ``payload_builder``) to the local Ollama LLM
    and parse the structured output.

    Returns
    -------
    dict
        ``{ platform_type, hook, summary, tone, call_to_action }``
    """
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "system": SYSTEM_PROMPT,
        "stream": False,
        "options": {
            "temperature": LLM_TEMPERATURE,
            "num_predict": LLM_MAX_TOKENS,
        },
    }

    url = f"{OLLAMA_BASE_URL}/api/generate"
    logger.info("Sending prompt to %s (model=%s)", url, OLLAMA_MODEL)

    async with httpx.AsyncClient(timeout=600) as client:
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        body = resp.json()

    raw_text: str = body.get("response", "")
    logger.debug("LLM raw response:\n%s", raw_text)

    return _parse_response(raw_text)


# ── Response parser ────────────────────────────────────────────────────

def _parse_response(text: str) -> Dict[str, str]:
    """
    Best‑effort parse of the 5‑field structured output produced by the LLM.
    Falls back to storing the entire response as the summary.
    """
    result: Dict[str, str] = {
        "platform_type": "",
        "hook": "",
        "summary": "",
        "tone": "",
        "call_to_action": "",
    }

    lines = text.strip().splitlines()
    current_key: Optional[str] = None
    buffer: list[str] = []

    key_map = {
        "platform/type": "platform_type",
        "platform type": "platform_type",
        "the hook": "hook",
        "hook": "hook",
        "core content summary": "summary",
        "summary": "summary",
        "tone": "tone",
        "call to action": "call_to_action",
        "cta": "call_to_action",
    }

    def _flush():
        nonlocal current_key, buffer
        if current_key and buffer:
            result[current_key] = "\n".join(buffer).strip()
        buffer = []

    for line in lines:
        matched = False
        stripped = line.lstrip("0123456789.-) ").strip()
        for prefix, key in key_map.items():
            if stripped.lower().startswith(prefix):
                _flush()
                current_key = key
                # value may be on the same line after ":"
                after = stripped.split(":", 1)
                if len(after) > 1 and after[1].strip():
                    buffer.append(after[1].strip())
                matched = True
                break
        if not matched:
            buffer.append(line)

    _flush()

    # Fallback: if nothing was parsed, dump entire text as summary
    if not any(result.values()):
        result["summary"] = text.strip()

    return result
