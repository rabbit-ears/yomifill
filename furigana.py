"""
Japanese furigana utilities.

Distributes furigana readings across kanji/kana segments, matching
Yomitan's distributeFurigana and furiganaPlain behavior.
"""

from __future__ import annotations

import re
import unicodedata


def _is_kanji(ch: str) -> bool:
    """Check if a character is a CJK kanji."""
    cp = ord(ch)
    return (
        (0x4E00 <= cp <= 0x9FFF) or      # CJK Unified
        (0x3400 <= cp <= 0x4DBF) or      # CJK Extension A
        (0x20000 <= cp <= 0x2A6DF) or    # CJK Extension B
        (0xF900 <= cp <= 0xFAFF) or      # CJK Compatibility
        (0x2F800 <= cp <= 0x2FA1F) or    # CJK Compatibility Supplement
        cp == 0x3005 or                   # 々 repetition mark
        cp == 0x3007                      # 〇
    )


def _is_kana(ch: str) -> bool:
    """Check if a character is hiragana or katakana."""
    cp = ord(ch)
    return (0x3040 <= cp <= 0x309F) or (0x30A0 <= cp <= 0x30FF)


def _kata_to_hira(text: str) -> str:
    """Convert katakana to hiragana."""
    result = []
    for ch in text:
        cp = ord(ch)
        if 0x30A1 <= cp <= 0x30F6:
            result.append(chr(cp - 0x60))
        else:
            result.append(ch)
    return "".join(result)


def distribute_furigana(expression: str, reading: str) -> list[tuple[str, str]]:
    """Distribute a reading across an expression, pairing kanji with their readings.

    Returns a list of (text, reading) tuples. Kana segments have empty reading.
    Matches Yomitan's distributeFurigana algorithm.

    Example:
        distribute_furigana("日本語", "にほんご") -> [("日本語", "にほんご")]
        distribute_furigana("食べる", "たべる") -> [("食", "た"), ("べる", "")]
    """
    if not expression or not reading:
        return [(expression, "")]

    # If expression is all kana, no furigana needed
    if all(_is_kana(ch) for ch in expression):
        return [(expression, "")]

    # If expression equals reading (after kata->hira), no furigana needed
    if _kata_to_hira(expression) == _kata_to_hira(reading):
        return [(expression, "")]

    # Split expression into segments of kanji and non-kanji
    segments = []
    current = ""
    current_is_kanji = None
    for ch in expression:
        is_k = _is_kanji(ch)
        if current_is_kanji is None:
            current_is_kanji = is_k
        if is_k != current_is_kanji:
            segments.append((current, current_is_kanji))
            current = ch
            current_is_kanji = is_k
        else:
            current += ch
    if current:
        segments.append((current, current_is_kanji))

    # If only one segment and it's all kanji, pair whole thing
    if len(segments) == 1:
        if segments[0][1]:  # all kanji
            return [(expression, reading)]
        else:
            return [(expression, "")]

    # Try to match kana segments in the expression with the reading
    # to distribute the reading across kanji segments
    result = []
    reading_pos = 0
    reading_hira = _kata_to_hira(reading)

    for i, (seg_text, is_kanji_seg) in enumerate(segments):
        if not is_kanji_seg:
            # This is a kana segment - find it in the reading and advance
            seg_hira = _kata_to_hira(seg_text)
            idx = reading_hira.find(seg_hira, reading_pos)
            if idx >= reading_pos:
                # Everything between reading_pos and idx is the reading for
                # any preceding kanji
                if idx > reading_pos and result and result[-1][1] == "":
                    # Update the last kanji segment's reading
                    kanji_reading = reading[reading_pos:idx]
                    text, _ = result[-1]
                    result[-1] = (text, kanji_reading)
                elif idx > reading_pos:
                    # Shouldn't normally happen but handle gracefully
                    pass
                result.append((seg_text, ""))
                reading_pos = idx + len(seg_hira)
            else:
                # Can't find kana in reading, treat as opaque
                result.append((seg_text, ""))
        else:
            # Kanji segment - reading will be filled when we find the next kana anchor
            result.append((seg_text, ""))

    # Handle trailing kanji (no kana anchor after it)
    if reading_pos < len(reading) and result and result[-1][1] == "":
        text, _ = result[-1]
        if _is_kanji(text[0]):
            result[-1] = (text, reading[reading_pos:])

    # If distribution failed (no readings assigned to any kanji), fall back
    has_any_reading = any(r for _, r in result)
    if not has_any_reading and any(is_k for _, is_k in segments):
        return [(expression, reading)]

    return result


def format_furigana_plain(expression: str, reading: str) -> str:
    """Format expression with furigana in plain bracket notation.

    Matches Yomitan's {furigana-plain} output: 日本語[にほんご]
    Kana-only segments are output as-is. Kanji segments get [reading].
    """
    if not reading:
        return expression

    segments = distribute_furigana(expression, reading)
    parts = []
    for text, seg_reading in segments:
        if seg_reading:
            if parts:
                parts.append(" ")
            parts.append(f"{text}[{seg_reading}]")
        else:
            parts.append(text)

    return "".join(parts)


def format_furigana_html(expression: str, reading: str) -> str:
    """Format expression with ruby HTML furigana.

    Matches Yomitan's {furigana} output: <ruby>漢字<rt>かんじ</rt></ruby>
    """
    if not reading:
        return expression

    segments = distribute_furigana(expression, reading)
    parts = []
    for text, seg_reading in segments:
        if seg_reading:
            parts.append(f"<ruby>{text}<rt>{seg_reading}</rt></ruby>")
        else:
            parts.append(text)

    return "".join(parts)


def add_sentence_furigana(sentence: str, term_dict) -> str:
    """Add furigana to a sentence by looking up words in the term dictionary.

    Matches Yomitan's {sentence-furigana} behavior. Scans the sentence for
    known terms and wraps them with ruby annotations.

    Uses a greedy longest-match approach.
    """
    if not sentence or term_dict is None:
        return sentence

    result = []
    i = 0
    length = len(sentence)

    while i < length:
        # Skip non-kanji characters
        if not _is_kanji(sentence[i]):
            result.append(sentence[i])
            i += 1
            continue

        # Try longest match first (up to 10 chars)
        matched = False
        for end in range(min(i + 10, length), i, -1):
            candidate = sentence[i:end]
            entry = term_dict.lookup(candidate)
            if entry is not None and entry.reading:
                furigana = format_furigana_html(candidate, entry.reading)
                result.append(furigana)
                i = end
                matched = True
                break

        if not matched:
            result.append(sentence[i])
            i += 1

    return "".join(result)
