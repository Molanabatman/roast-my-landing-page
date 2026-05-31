"""Fetch a landing page and extract the parts that matter for conversion.

We don't hand raw HTML to the model — it's noisy and blows the context
window. Instead we pull a structured snapshot: title, meta description,
headings, button/link text (candidate CTAs), forms, image/word counts,
and trust signals. That keeps the prompt small and the analysis focused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup

_TRUST_KEYWORDS = (
    "testimonial", "review", "trusted", "guarantee", "refund",
    "secure", "rating", "customers", "users", "money-back",
    "as seen", "featured in", "award", "certified",
)
_CTA_HINTS = (
    "sign up", "signup", "get started", "start", "try", "buy", "subscribe",
    "book", "demo", "download", "join", "request", "contact", "free",
    "register", "add to cart", "checkout", "learn more",
)


class ScrapeError(RuntimeError):
    """Raised when a page can't be fetched or parsed."""


@dataclass
class PageSnapshot:
    url: str
    title: str = ""
    meta_description: str = ""
    h1: list[str] = field(default_factory=list)
    h2: list[str] = field(default_factory=list)
    ctas: list[str] = field(default_factory=list)
    nav_links: int = 0
    forms: int = 0
    images: int = 0
    word_count: int = 0
    trust_signals: list[str] = field(default_factory=list)
    body_excerpt: str = ""

    def to_prompt_block(self) -> str:
        """Compact, human-readable summary fed to the LLM."""
        def fmt(label: str, items: list[str]) -> str:
            return f"{label}: " + (" | ".join(items) if items else "(none found)")

        return "\n".join(
            [
                f"URL: {self.url}",
                f"Page title: {self.title or '(missing)'}",
                f"Meta description: {self.meta_description or '(missing)'}",
                fmt("H1 headlines", self.h1),
                fmt("H2 subheadings", self.h2[:8]),
                fmt("Buttons / CTAs", self.ctas[:12]),
                f"Forms on page: {self.forms}",
                f"Nav links: {self.nav_links}",
                f"Images: {self.images}",
                f"Approx word count: {self.word_count}",
                fmt("Detected trust signals", self.trust_signals),
                "",
                "Body text excerpt:",
                self.body_excerpt,
            ]
        )


def _normalize_url(raw: str) -> str:
    raw = raw.strip()
    if not raw:
        raise ScrapeError("Please enter a URL.")
    if not raw.startswith(("http://", "https://")):
        raw = "https://" + raw
    parsed = urlparse(raw)
    if not parsed.netloc:
        raise ScrapeError("That doesn't look like a valid URL.")
    return raw


async def fetch_page(raw_url: str) -> PageSnapshot:
    url = _normalize_url(raw_url)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
        )
    }
    async with httpx.AsyncClient(
        timeout=20, follow_redirects=True, headers=headers
    ) as client:
        try:
            resp = await client.get(url)
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise ScrapeError(f"Couldn't fetch the page: {exc}") from exc

    return _parse(url, resp.text)


def _parse(url: str, html: str) -> PageSnapshot:
    soup = BeautifulSoup(html, "html.parser")

    # Drop non-content noise before reading text.
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()

    snap = PageSnapshot(url=url)

    if soup.title and soup.title.string:
        snap.title = soup.title.string.strip()

    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        snap.meta_description = meta["content"].strip()

    snap.h1 = [h.get_text(" ", strip=True) for h in soup.find_all("h1") if h.get_text(strip=True)]
    snap.h2 = [h.get_text(" ", strip=True) for h in soup.find_all("h2") if h.get_text(strip=True)]

    # Candidate CTAs: button text + link text that looks action-oriented.
    seen: set[str] = set()
    for el in soup.find_all(["button", "a"]):
        text = el.get_text(" ", strip=True)
        if not text or len(text) > 40:
            continue
        low = text.lower()
        is_button = el.name == "button"
        looks_like_cta = any(h in low for h in _CTA_HINTS)
        if (is_button or looks_like_cta) and low not in seen:
            seen.add(low)
            snap.ctas.append(text)

    snap.nav_links = len(soup.find_all("a"))
    snap.forms = len(soup.find_all("form"))
    snap.images = len(soup.find_all("img"))

    body_text = soup.get_text(" ", strip=True)
    words = body_text.split()
    snap.word_count = len(words)
    snap.body_excerpt = " ".join(words[:400])

    low_body = body_text.lower()
    snap.trust_signals = [kw for kw in _TRUST_KEYWORDS if kw in low_body]

    return snap
