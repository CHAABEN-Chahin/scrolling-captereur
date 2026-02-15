"""
Base Scraper
────────────
Abstract contract that every platform scraper must implement.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ScrapedData:
    """Unified container returned by every scraper."""
    text: str = ""
    caption: str = ""
    hashtags: List[str] = field(default_factory=list)
    author: str = ""
    media_type: str = "none"          # "image" | "video" | "none"
    media_path: str = ""              # local file path after download
    media_url: str = ""               # remote URL before download
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "caption": self.caption,
            "hashtags": self.hashtags,
            "author": self.author,
            "media_type": self.media_type,
            "media_path": self.media_path,
            "media_url": self.media_url,
            "metadata": self.metadata,
        }


class ScraperError(Exception):
    """Base exception for all scraper errors."""

    def __init__(self, message: str, error_type: str = "scrape_error"):
        super().__init__(message)
        self.error_type = error_type


class LoginRequiredError(ScraperError):
    def __init__(self, msg: str = "Login required to access this content"):
        super().__init__(msg, "login_required")


class PrivateContentError(ScraperError):
    def __init__(self, msg: str = "Content is private or restricted"):
        super().__init__(msg, "private_content")


class UnsupportedFormatError(ScraperError):
    def __init__(self, msg: str = "Content format not supported"):
        super().__init__(msg, "unsupported_format")


class MediaDownloadError(ScraperError):
    def __init__(self, msg: str = "Failed to download media"):
        super().__init__(msg, "media_download_error")


class BaseScraper(abc.ABC):
    """Every platform scraper inherits from this class."""

    @abc.abstractmethod
    async def scrape(self, url: str, content_type: str) -> ScrapedData:
        """
        Scrape the given *url* and return a populated ``ScrapedData``.

        Parameters
        ----------
        url : str
            Full URL to scrape.
        content_type : str
            One of ``post``, ``reel``, ``video``, ``article``.
        """
        ...
