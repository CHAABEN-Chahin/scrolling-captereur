"""
LinkedIn Scraper
────────────────
Uses Playwright to scrape LinkedIn posts and articles.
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


class LinkedInScraper(BaseScraper):
    """Scrape LinkedIn posts and articles."""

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

                if await self._is_login_wall(page):
                    raise LoginRequiredError(
                        "LinkedIn requires login to view this content"
                    )

                if content_type == "article":
                    return await self._extract_article(page, url)
                return await self._extract_post(page, content_type, url)

            finally:
                await browser.close()

    # ── Login detection ────────────────────────────────────────────────

    async def _is_login_wall(self, page: Page) -> bool:
        login = await page.query_selector('a[data-tracking-control-name*="login"]')
        auth_wall = await page.query_selector('div[class*="auth-wall"]')
        return login is not None or auth_wall is not None

    # ── Article extraction ─────────────────────────────────────────────

    async def _extract_article(self, page: Page, url: str) -> ScrapedData:
        data = ScrapedData()

        # LD+JSON
        ld_scripts = await page.query_selector_all(
            'script[type="application/ld+json"]'
        )
        for el in ld_scripts:
            try:
                ld = json.loads(await el.inner_text())
                data.text = ld.get("articleBody", "")
                data.caption = ld.get("headline", "")
                author = ld.get("author", {})
                if isinstance(author, dict):
                    data.author = author.get("name", "")
                elif isinstance(author, list) and author:
                    data.author = author[0].get("name", "")
                pub = ld.get("datePublished", "")
                if pub:
                    data.metadata["published_date"] = pub
            except (json.JSONDecodeError, AttributeError):
                continue

        # Fallback DOM
        if not data.text:
            article_el = await page.query_selector("article")
            if article_el:
                data.text = (await article_el.inner_text()).strip()

        if not data.caption:
            h1 = await page.query_selector("h1")
            if h1:
                data.caption = (await h1.inner_text()).strip()

        if not data.author:
            author_el = await page.query_selector(
                'span[class*="author"] a, a[class*="author"]'
            )
            if author_el:
                data.author = (await author_el.inner_text()).strip()

        data.hashtags = re.findall(r"#(\w+)", data.text)
        data.metadata.update({"source_url": url, "content_type": "article"})
        data.media_type = "none"
        return data

    # ── Post extraction ────────────────────────────────────────────────

    async def _extract_post(
        self, page: Page, content_type: str, url: str
    ) -> ScrapedData:
        data = ScrapedData()

        # LD+JSON
        ld_scripts = await page.query_selector_all(
            'script[type="application/ld+json"]'
        )
        for el in ld_scripts:
            try:
                ld = json.loads(await el.inner_text())
                data.text = ld.get("articleBody") or ld.get("description", "")
                author = ld.get("author", {})
                if isinstance(author, dict):
                    data.author = author.get("name", "")
            except (json.JSONDecodeError, AttributeError):
                continue

        # DOM fallback
        if not data.text:
            post_el = await page.query_selector(
                'div[class*="feed-shared-update-v2__description"]'
            )
            if not post_el:
                post_el = await page.query_selector('div[class*="attributed-text-segment"]')
            if not post_el:
                post_el = await page.query_selector('span[dir="ltr"]')
            if post_el:
                data.text = (await post_el.inner_text()).strip()

        data.caption = data.caption or data.text
        data.hashtags = re.findall(r"#(\w+)", data.text)

        if not data.author:
            name_el = await page.query_selector(
                'a[class*="actor-name"], span[class*="feed-shared-actor__name"]'
            )
            if name_el:
                data.author = (await name_el.inner_text()).strip()

        data.metadata = {"source_url": url, "content_type": content_type}

        # ── Media ──────────────────────────────────────────────
        if content_type == "video":
            data.media_type = "video"
            video_el = await page.query_selector("video")
            if video_el:
                src = await video_el.get_attribute("src") or ""
                if src:
                    data.media_url = src
                    try:
                        data.media_path = await download_video(src)
                    except Exception as exc:
                        logger.warning("LinkedIn video download failed: %s", exc)
        else:
            img_el = await page.query_selector(
                'div[class*="feed-shared-image"] img'
            )
            if not img_el:
                img_el = await page.query_selector(
                    'img[class*="ivm-view-attr__img"]'
                )
            if img_el:
                src = await img_el.get_attribute("src") or ""
                if src:
                    data.media_type = "image"
                    data.media_url = src
                    try:
                        data.media_path = await download_image(src)
                    except Exception as exc:
                        logger.warning("LinkedIn image download failed: %s", exc)

        return data
