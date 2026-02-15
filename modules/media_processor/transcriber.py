"""
Audio Transcriber
─────────────────
Extracts audio from video → transcribes with local Whisper model.
"""

from __future__ import annotations

import logging
import os
import subprocess
from typing import Optional

import torch

from config import OUTPUT_DIR, USE_GPU, WHISPER_MODEL

logger = logging.getLogger(__name__)


def extract_audio(video_path: str, dest_dir: str | None = None) -> str:
    """
    Extract audio track from *video_path* as WAV using ffmpeg.

    Returns the path to the extracted .wav file.
    """
    dest_dir = dest_dir or OUTPUT_DIR
    basename = os.path.splitext(os.path.basename(video_path))[0]
    audio_path = os.path.join(dest_dir, f"{basename}.wav")

    if os.path.exists(audio_path):
        return audio_path

    cmd = [
        "ffmpeg", "-y",
        "-i", video_path,
        "-vn",                     # no video
        "-acodec", "pcm_s16le",    # wav
        "-ar", "16000",            # 16 kHz for Whisper
        "-ac", "1",                # mono
        audio_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg audio extraction failed: {result.stderr.strip()}")
    return audio_path


def transcribe(video_path: str) -> str:
    """
    End‑to‑end: extract audio from *video_path* → run Whisper → return text.
    """
    try:
        audio_path = extract_audio(video_path)
    except Exception as exc:
        logger.error("Audio extraction failed: %s", exc)
        return ""

    try:
        import whisper  # openai-whisper, lazy import

        device = "cuda" if (USE_GPU and torch.cuda.is_available()) else "cpu"
        logger.info("Whisper using device: %s", device)
        model = whisper.load_model(WHISPER_MODEL, device=device)
        result = model.transcribe(audio_path, language="en", fp16=(device == "cuda"))
        text: str = result.get("text", "")
        return text.strip()
    except ImportError:
        logger.error("openai-whisper is not installed. pip install openai-whisper")
        return ""
    except Exception as exc:
        logger.error("Whisper transcription error: %s", exc)
        return ""
