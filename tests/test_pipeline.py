"""
Tests – Platform Detector + Payload Builder (no network required)
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from modules.platform_detector import detect_platform, UnsupportedPlatformError


# ── Platform Detector ──────────────────────────────────────────────────

class TestPlatformDetector:

    def test_instagram_post(self):
        info = detect_platform("https://www.instagram.com/p/CxYz123/")
        assert info["platform"] == "instagram"
        assert info["content_type"] == "post"

    def test_instagram_reel(self):
        info = detect_platform("https://www.instagram.com/reel/CxYz123/")
        assert info["platform"] == "instagram"
        assert info["content_type"] == "reel"

    def test_linkedin_post(self):
        info = detect_platform(
            "https://www.linkedin.com/posts/user_activity-123456"
        )
        assert info["platform"] == "linkedin"
        assert info["content_type"] == "post"

    def test_linkedin_article(self):
        info = detect_platform(
            "https://www.linkedin.com/pulse/my-article-title-author"
        )
        assert info["platform"] == "linkedin"
        assert info["content_type"] == "article"

    def test_unsupported_platform(self):
        with pytest.raises(UnsupportedPlatformError):
            detect_platform("https://www.tiktok.com/@user/video/123")


# ── Payload Builder ───────────────────────────────────────────────────

from modules.payload_builder import build_payload, _clean_emoji


class TestPayloadBuilder:

    def test_text_only(self):
        scraped = {
            "text": "Check this out! 🔥",
            "caption": "",
            "hashtags": ["AI", "Tech"],
            "author": "testuser",
            "media_type": "none",
        }
        media = {}
        info = {"platform": "instagram", "content_type": "post"}
        payload = build_payload(scraped, media, info)

        assert "CONTENT TYPE: Text" in payload
        assert "Check this out!" in payload
        assert "Author: testuser" in payload
        assert "#AI" in payload

    def test_video_payload(self):
        scraped = {
            "text": "My caption",
            "caption": "My caption",
            "hashtags": [],
            "author": "creator",
            "media_type": "video",
        }
        media = {
            "transcript": "Hello everyone welcome",
            "ocr_text": "",
            "combined_visual_summary": "Talking head format",
        }
        info = {"platform": "instagram", "content_type": "reel"}
        payload = build_payload(scraped, media, info)

        assert "CONTENT TYPE: Video" in payload
        assert "VIDEO TRANSCRIPT:" in payload
        assert "Hello everyone welcome" in payload

    def test_emoji_removal(self):
        assert _clean_emoji("Hello 🔥🚀 World") == "Hello  World"


# ── Cache ──────────────────────────────────────────────────────────────

from modules.cache import get, put, invalidate


class TestCache:

    def test_put_get(self, tmp_path, monkeypatch):
        monkeypatch.setattr("modules.cache.CACHE_DIR", str(tmp_path))
        monkeypatch.setattr("modules.cache.CACHE_ENABLED", True)
        monkeypatch.setattr("modules.cache.CACHE_TTL_SECONDS", 3600)

        url = "https://example.com/post/1"
        data = {"success": True, "analysis": {"hook": "test"}}
        put(url, data)
        assert get(url) == data

    def test_miss(self, tmp_path, monkeypatch):
        monkeypatch.setattr("modules.cache.CACHE_DIR", str(tmp_path))
        monkeypatch.setattr("modules.cache.CACHE_ENABLED", True)
        assert get("https://example.com/nope") is None

    def test_invalidate(self, tmp_path, monkeypatch):
        monkeypatch.setattr("modules.cache.CACHE_DIR", str(tmp_path))
        monkeypatch.setattr("modules.cache.CACHE_ENABLED", True)
        monkeypatch.setattr("modules.cache.CACHE_TTL_SECONDS", 3600)

        url = "https://example.com/post/2"
        put(url, {"x": 1})
        invalidate(url)
        assert get(url) is None
