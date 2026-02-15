"""
Payload Builder
───────────────
Constructs a clean, structured prompt for the local LLM from scraped data
and media processing results.  No raw HTML ever reaches the model.
"""

from __future__ import annotations

import re
from typing import Any, Dict


def _clean_emoji(text: str) -> str:
    """Remove most emoji / non‑ASCII pictographs to reduce noise."""
    emoji_pattern = re.compile(
        "["
        "\U0001F600-\U0001F64F"  # emoticons
        "\U0001F300-\U0001F5FF"  # symbols & pictographs
        "\U0001F680-\U0001F6FF"  # transport & map
        "\U0001F1E0-\U0001F1FF"  # flags
        "\U00002700-\U000027BF"  # dingbats
        "\U0000FE00-\U0000FE0F"  # variation selectors
        "\U0001F900-\U0001F9FF"  # supplemental symbols
        "\U0001FA00-\U0001FA6F"  # chess symbols
        "\U0001FA70-\U0001FAFF"  # symbols extended‑A
        "\U00002702-\U000027B0"
        "]+",
        flags=re.UNICODE,
    )
    return emoji_pattern.sub("", text).strip()


def build_payload(
    scraped: Dict[str, Any],
    media: Dict[str, Any],
    platform_info: Dict[str, str],
) -> str:
    """
    Build the final prompt string sent to the local LLM.

    Parameters
    ----------
    scraped : dict
        Output of ``ScrapedData.to_dict()``.
    media : dict
        Output of ``MediaResult.to_dict()``.
    platform_info : dict
        ``PlatformInfo`` dict (platform, content_type, url).
    """
    content_type_label = {
        "image": "Image",
        "video": "Video",
        "none": "Text",
    }.get(scraped.get("media_type", "none"), "Text")

    sections = [
        f"CONTENT TYPE: {content_type_label}",
        "",
        f"TEXT CONTENT:\n{_clean_emoji(scraped.get('text', '') or scraped.get('caption', ''))}",
    ]

    ocr = media.get("ocr_text", "")
    if ocr:
        sections.append(f"\nOCR TEXT:\n{_clean_emoji(ocr)}")

    transcript = media.get("transcript", "")
    if transcript:
        sections.append(f"\nVIDEO TRANSCRIPT:\n{_clean_emoji(transcript)}")

    visual = media.get("combined_visual_summary") or media.get("visual_description", "")
    if visual:
        sections.append(f"\nVISUAL DESCRIPTION:\n{visual}")

    meta_lines = [
        f"Platform: {platform_info.get('platform', 'unknown')}",
        f"Content Type: {platform_info.get('content_type', 'unknown')}",
        f"Author: {scraped.get('author', 'unknown')}",
    ]
    hashtags = scraped.get("hashtags", [])
    if hashtags:
        meta_lines.append(f"Hashtags: {', '.join('#' + h for h in hashtags)}")

    sections.append("\nMETADATA:\n" + "\n".join(meta_lines))

    return "\n".join(sections)
