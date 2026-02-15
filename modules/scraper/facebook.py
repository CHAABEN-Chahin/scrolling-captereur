"""
Facebook Scraper
────────────────
Uses Playwright to scrape Facebook posts, reels, and videos.
"""

from __future__ import annotations

import json
import logging
import re

from playwright.async_api import async_playwright, Page

from config import BROWSER_HEADLESS, BROWSER_TIMEOUT_MS, USER_AGENT
from modules.scraper.base import (
    BaseScraper,
    LoginRequiredError,
    PrivateContentError,
    ScrapedData,
)
from modules.scraper.media_downloader import download_image, download_video

logger = logging.getLogger(__name__)


class FacebookScraper(BaseScraper):
    """Scrape Facebook posts, reels, and videos."""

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
                await page.wait_for_timeout(4000)

                # ── Login wall ────────────────────────────────────
                if await self._is_login_wall(page):
                    raise LoginRequiredError(
                        "Facebook requires login to view this content"
                    )

                body_text = await page.inner_text("body")

                # ── Privacy check ─────────────────────────────────
                if "This content isn't available" in body_text:
                    raise PrivateContentError()

                return await self._extract(page, content_type, url, body_text)
            finally:
                await browser.close()

    # ── Helpers ────────────────────────────────────────────────────────

    async def _is_login_wall(self, page: Page) -> bool:
        login_form = await page.query_selector('form[action*="login"]')
        login_div = await page.query_selector('div[id="login_form"]')
        return login_form is not None or login_div is not None

    async def _extract(
        self, page: Page, content_type: str, url: str, body_text: str
    ) -> ScrapedData:
        data = ScrapedData()

        # ── Structured data ────────────────────────────────────
        ld_scripts = await page.query_selector_all(
            'script[type="application/ld+json"]'
        )
        for el in ld_scripts:
            raw = await el.inner_text()
            try:
                ld = json.loads(raw)
                data.text = ld.get("articleBody") or ld.get("description", "")
                author_obj = ld.get("author", {})
                if isinstance(author_obj, dict):
                    data.author = author_obj.get("name", "")
                elif isinstance(author_obj, str):
                    data.author = author_obj
            except json.JSONDecodeError:
                continue

        # ── DOM fallback for post text ─────────────────────────
        if not data.text:
            selectors = [
                'div[data-ad-preview="message"]',
                'div[data-testid="post_message"]',
                'div[class*="userContent"]',
                'div[dir="auto"]',
            ]
            for sel in selectors:
                el = await page.query_selector(sel)
                if el:
                    txt = (await el.inner_text()).strip()
                    if len(txt) > 20:
                        data.text = txt
                        break

        data.caption = data.caption or data.text
        data.hashtags = re.findall(r"#(\w+)", data.text)

        # ── Author fallback ─────────────────────────────────────
        if not data.author:
            h2 = await page.query_selector("h2 a")
            if h2:
                data.author = (await h2.inner_text()).strip()

        # ── Meta ────────────────────────────────────────────────
        data.metadata = {"source_url": url, "content_type": content_type}

        # ── Media ───────────────────────────────────────────────
        if content_type in ("reel", "video"):
            data.media_type = "video"
            video_el = await page.query_selector("video")
            video_src = ""
            if video_el:
                video_src = await video_el.get_attribute("src") or ""
            if video_src:
                data.media_url = video_src
                try:
                    data.media_path = await download_video(video_src)
                except Exception:
                    pass
            if not data.media_path:
                try:
                    data.media_path = await download_video(url)
                except Exception as exc:
                    logger.warning("Facebook video download failed: %s", exc)
        else:
            img_el = await page.query_selector('img[class*="scaledImageFit"]')
            if not img_el:
                img_el = await page.query_selector(
                    'img[data-visualcompletion="media-vc-image"]'
                )
            if img_el:
                img_src = await img_el.get_attribute("src") or ""
                if img_src:
                    data.media_type = "image"
                    data.media_url = img_src
                    try:
                        data.media_path = await download_image(img_src)
                    except Exception as exc:
                        logger.warning("Facebook image download failed: %s", exc)

        return data
