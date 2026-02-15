"""
Media Processor – public façade
────────────────────────────────
Orchestrates OCR, keyframe extraction, and transcription depending on
the media type (image / video / none).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List

from modules.media_processor.keyframes import extract_keyframes
from modules.media_processor.ocr import extract_text as ocr_extract
from modules.media_processor.transcriber import transcribe

logger = logging.getLogger(__name__)


@dataclass
class MediaResult:
    """Unified output of media processing."""
    ocr_text: str = ""
    visual_description: str = ""
    aesthetic_style: str = ""
    transcript: str = ""
    keyframe_descriptions: List[str] = field(default_factory=list)
    combined_visual_summary: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ocr_text": self.ocr_text,
            "visual_description": self.visual_description,
            "aesthetic_style": self.aesthetic_style,
            "transcript": self.transcript,
            "keyframe_descriptions": self.keyframe_descriptions,
            "combined_visual_summary": self.combined_visual_summary,
        }


def process_media(media_type: str, media_path: str) -> MediaResult:
    """
    Process the downloaded media file.

    Parameters
    ----------
    media_type : str
        ``"image"``, ``"video"``, or ``"none"``.
    media_path : str
        Local filesystem path to the media file.
    """
    result = MediaResult()

    if media_type == "none" or not media_path:
        return result

    if media_type == "image":
        return _process_image(media_path, result)

    if media_type == "video":
        return _process_video(media_path, result)

    logger.warning("Unknown media_type: %s", media_type)
    return result


# ── Image pipeline ─────────────────────────────────────────────────────

def _process_image(path: str, result: MediaResult) -> MediaResult:
    logger.info("Processing image: %s", path)
    result.ocr_text = ocr_extract(path)
    result.visual_description = (
        "Static image with embedded text" if result.ocr_text
        else "Static image without detectable text"
    )
    result.aesthetic_style = "social-media graphic"
    return result


# ── Video pipeline ─────────────────────────────────────────────────────

def _process_video(path: str, result: MediaResult) -> MediaResult:
    logger.info("Processing video: %s", path)

    # 1. Transcription
    result.transcript = transcribe(path)

    # 2. Keyframes
    kf_paths = extract_keyframes(path)
    kf_descriptions: List[str] = []
    ocr_parts: List[str] = []

    for kf in kf_paths:
        txt = ocr_extract(kf)
        if txt:
            ocr_parts.append(txt)
            kf_descriptions.append(f"Keyframe with on‑screen text: {txt}")
        else:
            kf_descriptions.append("Keyframe (no text detected)")

    result.keyframe_descriptions = kf_descriptions
    result.ocr_text = " | ".join(ocr_parts) if ocr_parts else ""

    # 3. Combined summary
    parts = []
    if result.transcript:
        parts.append(f"Transcript excerpt: {result.transcript[:300]}")
    if kf_descriptions:
        parts.append("Visual keyframes: " + "; ".join(kf_descriptions))
    result.combined_visual_summary = " — ".join(parts) if parts else ""

    return result
