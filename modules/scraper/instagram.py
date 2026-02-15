"""
Instagram Scraper
─────────────────
Uses Playwright to scrape Instagram posts and reels.
Falls back to yt‑dlp for reel video downloads.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List

from playwright.async_api import async_playwright, Page, TimeoutError as PwTimeout

from config import BROWSER_HEADLESS, BROWSER_TIMEOUT_MS, USER_AGENT
from modules.scraper.base import (
    BaseScraper,
    LoginRequiredError,
    MediaDownloadError,
    PrivateContentError,
    ScrapedData,
)
from modules.scraper.media_downloader import download_image, download_video

logger = logging.getLogger(__name__)


class InstagramScraper(BaseScraper):
    """Scrape Instagram posts and reels."""

    async def scrape(self, url: str, content_type: str) -> ScrapedData:
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=BROWSER_HEADLESS)
            context = await browser.new_context(
                user_agent=USER_AGENT,
                viewport={"width": 1280, "height": 900},
            )
            page = await context.new_page()

            try:
                await page.goto(url, wait_until="domcontentloaded",
                                timeout=BROWSER_TIMEOUT_MS)
                await page.wait_for_timeout(3000)  # let JS hydrate

                # ── Login wall check ──────────────────────────────
                if await self._is_login_wall(page):
                    raise LoginRequiredError()

                # ── Private account check ─────────────────────────
                body_text = await page.inner_text("body")
                if "This Account is Private" in body_text:
                    raise PrivateContentError()

                data = await self._extract(page, content_type, url)
                return data

            finally:
                await browser.close()

    # ── Private helpers ────────────────────────────────────────────────

    async def _is_login_wall(self, page: Page) -> bool:
        """Return True if Instagram shows a login overlay."""
        login_btn = await page.query_selector('a[href="/accounts/login/"]')
        login_form = await page.query_selector('form[id="loginForm"]')
        return login_btn is not None or login_form is not None

    async def _extract(self, page: Page, content_type: str, url: str) -> ScrapedData:
        data = ScrapedData()

        # ── Try <script type="application/ld+json"> ────────────
        ld_jsons = await page.query_selector_all('script[type="application/ld+json"]')
        for script_el in ld_jsons:
            raw = await script_el.inner_text()
            try:
                ld = json.loads(raw)
                data.text = ld.get("articleBody") or ld.get("description", "")
                data.author = (
                    ld.get("author", {}).get("name", "")
                    if isinstance(ld.get("author"), dict)
                    else str(ld.get("author", ""))
                )
                data.caption = ld.get("caption", data.text)
            except json.JSONDecodeError:
                continue

        # ── Fallback: DOM selectors ────────────────────────────
        if not data.text:
            # caption area
            caption_el = await page.query_selector('div[class*="Caption"] span')
            if caption_el:
                data.text = await caption_el.inner_text()
                data.caption = data.text

        # author from header
        if not data.author:
            author_el = await page.query_selector('header a[href*="/"]')
            if author_el:
                data.author = (await author_el.inner_text()).strip()

        # ── Hashtags ───────────────────────────────────────────
        data.hashtags = re.findall(r"#(\w+)", data.text)

        # ── Engagement metrics (likes, comments count) ─────────
        metrics = {}
        for selector in ['section span[class*="Like"]', 'button[class*="like"]']:
            el = await page.query_selector(selector)
            if el:
                txt = await el.inner_text()
                metrics["likes_text"] = txt.strip()
                break
        data.metadata = {**metrics, "source_url": url, "content_type": content_type}

        # ── Media ──────────────────────────────────────────────
        if content_type in ("reel", "video"):
            data.media_type = "video"
            video_el = await page.query_selector("video source")
            video_src = ""
            if video_el:
                video_src = await video_el.get_attribute("src") or ""
            if not video_src:
                video_el2 = await page.query_selector("video")
                if video_el2:
                    video_src = await video_el2.get_attribute("src") or ""
            if video_src:
                data.media_url = video_src
                try:
                    data.media_path = await download_video(video_src)
                except Exception as exc:
                    logger.warning("Video download via HTTP failed, trying yt-dlp: %s", exc)
                    try:
                        data.media_path = await download_video(url)
                    except Exception as exc2:
                        logger.error("yt-dlp fallback also failed: %s", exc2)
            else:
                # no src found – try yt-dlp on the page URL directly
                try:
                    data.media_path = await download_video(url)
                except Exception:
                    logger.warning("Could not download reel video")
        else:
            # image post
            img_el = await page.query_selector('article img[src*="instagram"]')
            if not img_el:
                img_el = await page.query_selector('img[style*="object-fit"]')
            if img_el:
                img_src = await img_el.get_attribute("src") or ""
                if img_src:
                    data.media_type = "image"
                    data.media_url = img_src
                    try:
                        data.media_path = await download_image(img_src)
                    except Exception as exc:
                        logger.warning("Image download failed: %s", exc)

        return data
