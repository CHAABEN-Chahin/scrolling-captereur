"""
Keyframe Extractor
──────────────────
Extracts representative keyframes from a video file using OpenCV.
"""

from __future__ import annotations

import logging
import os
from typing import List

from config import KEYFRAME_COUNT, OUTPUT_DIR

logger = logging.getLogger(__name__)


def extract_keyframes(
    video_path: str,
    count: int = KEYFRAME_COUNT,
    dest_dir: str | None = None,
) -> List[str]:
    """
    Extract *count* evenly‑spaced keyframes from *video_path*.

    Returns a list of saved image file paths.
    """
    try:
        import cv2  # type: ignore
    except ImportError:
        logger.error("opencv-python is not installed. pip install opencv-python")
        return []

    dest_dir = dest_dir or OUTPUT_DIR
    if not os.path.isfile(video_path):
        logger.warning("Keyframe: video not found – %s", video_path)
        return []

    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if total_frames <= 0:
        logger.warning("Keyframe: could not read frame count")
        cap.release()
        return []

    # Pick evenly‑spaced frame indices
    indices = [
        int(total_frames * i / (count + 1)) for i in range(1, count + 1)
    ]

    basename = os.path.splitext(os.path.basename(video_path))[0]
    saved: List[str] = []

    for idx, frame_no in enumerate(indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_no)
        ret, frame = cap.read()
        if not ret:
            continue
        out_path = os.path.join(dest_dir, f"{basename}_kf{idx}.jpg")
        cv2.imwrite(out_path, frame)
        saved.append(out_path)

    cap.release()
    return saved
