"""Sanitize untrusted HTML job descriptions into clean, safe plain text.

Job descriptions are UNTRUSTED DATA:
  * Never store raw <script>, <style>, <iframe>, or event-handler attributes.
  * Never render raw HTML in the frontend.
  * Unescape HTML entities (e.g. Greenhouse's entity-encoded HTML) and strip all tags
    while preserving paragraph and bullet structure for readable display and skill matching.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser

_DROP_CONTENT_TAGS = {"script", "style", "iframe", "object", "embed", "noscript", "svg", "math"}
_BLOCK_TAGS = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "tr", "hr"}
_MAX_DESC_CHARS = 50_000


class _SafeTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in _DROP_CONTENT_TAGS:
            self._skip_depth += 1
            return
        if self._skip_depth > 0:
            return
        if t == "li":
            self._parts.append("\n- ")
        elif t in _BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in _DROP_CONTENT_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
            return
        if self._skip_depth > 0:
            return
        if t in _BLOCK_TAGS or t in {"ul", "ol", "li"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            self._parts.append(data)

    def text(self) -> str:
        return "".join(self._parts)


def sanitize_job_html(raw: str | None) -> str:
    """Convert untrusted HTML (including entity-encoded HTML) into clean plain text."""
    if not raw:
        return ""
    # Greenhouse returns HTML-entity-encoded markup (&lt;p&gt;...&lt;/p&gt;); unescape up to twice.
    text = raw
    for _ in range(2):
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped

    parser = _SafeTextExtractor()
    parser.feed(text)
    parser.close()
    cleaned = parser.text().replace("\x00", "").replace("\u00a0", " ")
    # Remove any leftover angle-bracketed tags if malformed HTML slipped through
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    # Normalize blank lines & trailing spaces
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in cleaned.splitlines()]
    out_lines: list[str] = []
    prev_blank = False
    for line in lines:
        if not line:
            if not prev_blank and out_lines:
                out_lines.append("")
            prev_blank = True
        else:
            out_lines.append(line)
            prev_blank = False
    return "\n".join(out_lines).strip()[:_MAX_DESC_CHARS]


def sanitize_short_text(raw: str | None, max_len: int = 255) -> str:
    """Sanitize a short single-line field (title, company, location)."""
    if not raw:
        return ""
    cleaned = sanitize_job_html(raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]
