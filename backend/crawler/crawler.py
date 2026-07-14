import logging
import re
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CrawlerRunConfig
except ImportError:  # pragma: no cover - optional dependency
    AsyncWebCrawler = None
    BrowserConfig = None
    CrawlerRunConfig = None

logger = logging.getLogger(__name__)


def _clean_text(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extract_markdown(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "img", "iframe"]):
        tag.decompose()

    for selector in [
        "header",
        "footer",
        "form",
        "button",
        "[role='navigation']",
        "[class*='cookie']",
    ]:
        for element in soup.select(selector):
            element.decompose()

    primary = soup.find(["main", "article"])
    if primary is None:
        for candidate in [
            soup.find(id="mw-content-text"),
            soup.select_one("#content"),
            soup.select_one(".mw-parser-output"),
            soup.select_one(".content"),
            soup.body,
            soup,
        ]:
            if candidate is not None:
                primary = candidate
                break

    logger.debug("Extractor primary candidate: %s", type(primary).__name__)
    if primary is soup.body or primary is soup:
        text_nodes = []
        for container in [
            soup.find(id="mw-content-text"),
            soup.select_one("#content"),
            soup.select_one(".mw-parser-output"),
            soup.body,
            soup,
        ]:
            if container is None:
                continue
            for element in container.find_all(["p", "li", "h1", "h2", "h3"]):
                text = _clean_text(" ".join(element.stripped_strings))
                if not text:
                    continue
                lowered = text.lower()
                if any(token in lowered for token in ["this page does not exist", "jump to navigation", "contents", "references", "citation needed", "download as pdf"]):
                    continue
                if len(text.split()) >= 8:
                    text_nodes.append(text)
            if text_nodes:
                break
        logger.debug("Extractor fallback nodes collected: %s", len(text_nodes))
        if text_nodes:
            return "\n\n".join(text_nodes[:40])

    paragraphs = []
    for paragraph in primary.find_all("p"):
        text = _clean_text(" ".join(paragraph.stripped_strings))
        if not text:
            continue
        lowered = text.lower()
        if any(token in lowered for token in ["this page does not exist", "jump to navigation", "contents", "references", "citation needed", "download as pdf"]):
            continue
        if len(text.split()) >= 12:
            paragraphs.append(text)

    if paragraphs:
        return "\n\n".join(paragraphs[:20])

    chunks = []
    for element in primary.find_all(["h1", "h2", "h3", "p", "li"]):
        text = _clean_text(" ".join(element.stripped_strings))
        if not text:
            continue
        if element.name in {"h1", "h2", "h3"}:
            chunks.append(f"## {text}")
        elif element.name == "li":
            chunks.append(f"- {text}")
        else:
            chunks.append(text)
    return "\n\n".join(chunks)


def _extract_content_from_result(result: object, url: str | None = None) -> str:
    html_content = getattr(result, "cleaned_html", None) or getattr(result, "html", None)
    raw_markdown = getattr(result, "markdown", None)
    if html_content:
        extracted = _extract_markdown(html_content)
        if extracted.strip():
            return extracted

    if raw_markdown:
        cleaned = _clean_text(raw_markdown)
        if cleaned:
            return cleaned

    return ""


async def _crawl_with_crawl4ai(url: str) -> dict:
    if AsyncWebCrawler is None or BrowserConfig is None or CrawlerRunConfig is None:
        raise RuntimeError("crawl4ai is not available")

    browser_config = BrowserConfig(headless=True)
    run_config = CrawlerRunConfig(cache_mode="bypass")
    async with AsyncWebCrawler(config=browser_config) as crawler:
        result = await crawler.arun(url=url, config=run_config)
        title = getattr(result, "title", None) or urlparse(url).netloc
        extracted = _extract_content_from_result(result)
        return {"title": title, "markdown": extracted}


def crawl_url(url: str) -> dict:
    logger.info("Crawling URL: %s", url)
    try:
        import asyncio

        result = asyncio.run(_crawl_with_crawl4ai(url))
        logger.info("Crawl4AI succeeded for %s", url)
        return result
    except Exception as exc:
        logger.warning("crawl4ai failed, falling back to requests: %s", exc)

    response = requests.get(url, timeout=20, headers={"User-Agent": "NeuroSearch/1.0"})
    response.raise_for_status()
    html = response.text
    soup = BeautifulSoup(html, "html.parser")
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else urlparse(url).netloc
    markdown = _extract_markdown(html)
    if not markdown.strip():
        markdown = _clean_text(response.text)
    logger.info("Requests fallback completed for %s with %s characters", url, len(markdown))
    return {"title": title, "markdown": markdown}
