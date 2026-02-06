"""
Parse term dictionaries (term_bank_*.json).

Term bank entries (format 3):
  [term, reading, def_tags, rules, score, [glossary...], sequence, term_tags]

The glossary array can contain plain strings or structured content objects.
"""

from __future__ import annotations

import html
import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TermEntry:
    """A single term definition."""
    term: str
    reading: str
    glossary: list  # list of str or structured content dicts
    score: int = 0
    rules: str = ""
    definition_tags: str = ""


@dataclass
class TermDictionary:
    """Parsed term dictionary."""
    title: str
    # term -> list of TermEntry (multiple definitions/readings)
    entries: dict[str, list[TermEntry]] = field(default_factory=dict)

    def has_term(self, term: str) -> bool:
        """Check if a term exists in the dictionary."""
        return term in self.entries

    def lookup(self, term: str, reading: str = "") -> Optional[TermEntry]:
        """Look up a term, optionally filtering by reading.

        Returns the highest-scored entry. If reading is given, prefers matching reading.
        """
        entries = self.entries.get(term)
        if not entries:
            return None

        if reading:
            reading_matches = [e for e in entries if e.reading == reading]
            if reading_matches:
                return max(reading_matches, key=lambda e: e.score)

        return max(entries, key=lambda e: e.score)

    def lookup_all(self, term: str, reading: str = "") -> list[TermEntry]:
        """Look up all entries for a term, optionally filtering by reading.

        Returns entries sorted by score (highest first).
        """
        entries = self.entries.get(term)
        if not entries:
            return []

        if reading:
            matches = [e for e in entries if e.reading == reading]
            if matches:
                return sorted(matches, key=lambda e: e.score, reverse=True)

        return sorted(entries, key=lambda e: e.score, reverse=True)


def _camel_to_kebab(name: str) -> str:
    """Convert camelCase CSS property name to kebab-case."""
    return re.sub(r"([a-z])([A-Z])", r"\1-\2", name).lower()


def _render_structured_content(content) -> str:
    """Render Yomitan structured content to HTML, matching formatGlossary behavior."""
    if isinstance(content, str):
        return html.escape(content)

    if not isinstance(content, dict):
        if isinstance(content, list):
            return "".join(_render_structured_content(c) for c in content)
        return html.escape(str(content))

    # Handle special content type
    content_type = content.get("type")
    if content_type == "text":
        return html.escape(content.get("text", ""))
    if content_type == "image":
        return ""

    tag = content.get("tag", "span")
    inner = content.get("content", "")
    data = content.get("data", {})
    style_obj = content.get("style", {})
    lang = content.get("lang", "")

    # Void elements
    if tag in ("br", "hr", "img"):
        if tag == "br":
            return "<br>"
        if tag == "hr":
            return "<hr>"
        return ""

    # Build attributes
    attrs = ""
    # data-sc-* attributes (Yomitan prefixes structured content data attrs with "sc-")
    for k, v in (data or {}).items():
        attrs += f' data-sc-{html.escape(k)}="{html.escape(str(v))}"'
    if lang:
        attrs += f' lang="{html.escape(lang)}"'
    # Style: convert camelCase to kebab-case
    if isinstance(style_obj, dict) and style_obj:
        css = "; ".join(
            f"{_camel_to_kebab(k)}: {v}" for k, v in style_obj.items()
        )
        attrs += f' style="{html.escape(css)};"'
    elif isinstance(style_obj, str) and style_obj:
        attrs += f' style="{html.escape(style_obj)}"'

    inner_html = ""
    if isinstance(inner, str):
        inner_html = html.escape(inner)
    elif isinstance(inner, list):
        inner_html = "".join(_render_structured_content(c) for c in inner)
    elif isinstance(inner, dict):
        inner_html = _render_structured_content(inner)

    return f"<{tag}{attrs}>{inner_html}</{tag}>"


def _render_glossary_single(entry: "TermEntry", dict_title: str) -> str:
    """Render a single definition's glossary, matching Yomitan's glossary-single template.

    Produces: <i>(def_tags, dict_title)</i> glossary_content
    """
    # Build tags prefix: <i>(tag1, tag2, ..., dictTitle)</i>
    tag_parts = []
    if entry.definition_tags:
        tag_parts.extend(entry.definition_tags.split())
    tag_parts.append(dict_title)
    prefix = f"<i>({', '.join(html.escape(t) for t in tag_parts)})</i> "

    # Render glossary content
    rendered = []
    for item in entry.glossary:
        if isinstance(item, str):
            rendered.append(html.escape(item))
        elif isinstance(item, dict):
            rendered.append(_render_structured_content(item))
        else:
            rendered.append(html.escape(str(item)))

    if not rendered:
        return prefix

    if len(rendered) == 1:
        body = rendered[0]
    else:
        items = "".join(f"<li>{r}</li>" for r in rendered)
        body = f"<ul>{items}</ul>"

    return prefix + body


def format_glossary(entries: list["TermEntry"], dict_title: str) -> str:
    """Format glossary for all entries matching Yomitan's {glossary} template.

    Multiple entries (senses): wrapped in <ol><li data-dictionary="...">...</li></ol>
    Single entry: just the glossary-single content.
    """
    if not entries:
        return ""

    escaped_title = html.escape(dict_title)

    if len(entries) == 1:
        body = _render_glossary_single(entries[0], dict_title)
    else:
        items = []
        for entry in entries:
            inner = _render_glossary_single(entry, dict_title)
            items.append(
                f'<li data-dictionary="{escaped_title}">{inner}</li>'
            )
        body = f'<ol>{"".join(items)}</ol>'

    return f'<div style="text-align: left;" class="yomitan-glossary">{body}</div>'


def load_term_dictionary(zip_path: str) -> TermDictionary:
    """Load a Yomitan term dictionary from a zip file."""
    if not os.path.isfile(zip_path):
        raise FileNotFoundError(f"Dictionary not found: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        with zf.open("index.json") as f:
            index = json.load(f)
        title = index.get("title", "Unknown")

        dictionary = TermDictionary(title=title)

        bank_files = sorted(
            n for n in zf.namelist()
            if re.match(r"term_bank_\d+\.json$", os.path.basename(n))
        )

        for bank_file in bank_files:
            with zf.open(bank_file) as f:
                entries = json.load(f)

            for entry in entries:
                if len(entry) < 6:
                    continue

                term = entry[0]
                reading = entry[1]
                def_tags = entry[2] if len(entry) > 2 else ""
                rules = entry[3] if len(entry) > 3 else ""
                score = entry[4] if len(entry) > 4 else 0
                glossary = entry[5] if len(entry) > 5 else []

                if not isinstance(glossary, list):
                    glossary = [glossary]

                term_entry = TermEntry(
                    term=term,
                    reading=reading,
                    glossary=glossary,
                    score=score,
                    rules=rules,
                    definition_tags=def_tags,
                )

                if term not in dictionary.entries:
                    dictionary.entries[term] = []
                dictionary.entries[term].append(term_entry)

    return dictionary
