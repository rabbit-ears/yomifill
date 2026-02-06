"""
Parse dictionary zip files (frequency and pitch accent).

Dictionaries contain:
- index.json: {"title": "...", "format": 3, "revision": "...", ...}
- term_meta_bank_N.json: arrays of ["term", type, data] entries

Frequency entries (type "freq"):
- data can be: number, string, {"reading":..., "frequency":...}, etc.

Pitch accent entries (type "pitch"):
- data is: {"reading": "...", "pitches": [{"position": N}, ...]}
"""

from __future__ import annotations

import json
import os
import re
import zipfile
from dataclasses import dataclass, field
from typing import Optional


# Small kana that don't form independent morae
_SMALL_KANA = set("ぁぃぅぇぉゃゅょゎァィゥェォャュョヮ")


def get_mora_count(reading: str) -> int:
    """Count morae in a kana string (matching Yomitan's getKanaMorae)."""
    count = 0
    for ch in reading:
        if ch not in _SMALL_KANA:
            count += 1
    return max(count, 1)


def get_pitch_category(position: int, mora_count: int, is_verb_or_adjective: bool = False) -> str:
    """Determine pitch accent category (matching Yomitan's getPitchCategory)."""
    if position == 0:
        return "heiban"
    if is_verb_or_adjective:
        return "kifuku" if position > 0 else ""
    if position == 1:
        return "atamadaka"
    if position >= mora_count:
        return "odaka"
    return "nakadaka"


@dataclass
class FreqEntry:
    """A single frequency entry for a term+reading pair."""
    value: int
    display_value: str
    reading: str = ""


@dataclass
class PitchEntry:
    """Pitch accent data for a term+reading pair."""
    reading: str
    positions: list[int] = field(default_factory=list)


@dataclass
class FreqDictionary:
    """Parsed frequency dictionary with optional pitch accent data."""
    title: str
    # term -> list of FreqEntry (multiple readings possible)
    entries: dict[str, list[FreqEntry]] = field(default_factory=dict)
    # term -> list of PitchEntry
    pitch_entries: dict[str, list[PitchEntry]] = field(default_factory=dict)

    def lookup(self, term: str, reading: str = "") -> Optional[FreqEntry]:
        """Look up frequency for a term, optionally filtering by reading.

        If reading is provided, tries exact match first.
        Falls back to the entry with the lowest (best) frequency value.
        """
        entries = self.entries.get(term)
        if not entries:
            return None

        if reading:
            for entry in entries:
                if entry.reading == reading:
                    return entry

        # Fall back to best (lowest value) entry
        return min(entries, key=lambda e: e.value)

    def lookup_pitch(self, term: str, reading: str = "") -> Optional[PitchEntry]:
        """Look up pitch accent for a term, optionally filtering by reading."""
        entries = self.pitch_entries.get(term)
        if not entries:
            return None

        if reading:
            for entry in entries:
                if entry.reading == reading:
                    return entry

        # Fall back to first entry
        return entries[0]


def _parse_freq_value(data) -> tuple[int, str, str]:
    """Parse a frequency entry's data field.

    Returns: (numeric_value, display_value, reading)
    """
    reading = ""

    if isinstance(data, (int, float)):
        val = int(data)
        return val, str(val), reading

    if isinstance(data, str):
        return 0, data, reading

    if isinstance(data, dict):
        reading = data.get("reading", "")
        freq = data.get("frequency", 0)

        if isinstance(freq, (int, float)):
            val = int(freq)
            return val, str(val), reading

        if isinstance(freq, dict):
            val = int(freq.get("value", 0))
            display = freq.get("displayValue", str(val))
            return val, str(display), reading

        if isinstance(freq, str):
            return 0, freq, reading

    return 0, "0", reading


def _parse_pitch_value(data) -> Optional[tuple[str, list[int]]]:
    """Parse a pitch accent entry's data field.

    Returns: (reading, [positions]) or None if invalid.
    """
    if not isinstance(data, dict):
        return None

    reading = data.get("reading", "")
    pitches = data.get("pitches", [])
    if not isinstance(pitches, list) or not pitches:
        return None

    positions = []
    for p in pitches:
        if isinstance(p, dict) and "position" in p:
            positions.append(int(p["position"]))

    if not positions:
        return None

    return reading, positions


def load_dictionary(zip_path: str) -> FreqDictionary:
    """Load a frequency/pitch dictionary from a zip file."""
    if not os.path.isfile(zip_path):
        raise FileNotFoundError(f"Dictionary not found: {zip_path}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        # Read index.json for the dictionary title
        with zf.open("index.json") as f:
            index = json.load(f)
        title = index.get("title", "Unknown")

        dictionary = FreqDictionary(title=title)

        # Find and parse all term_meta_bank_*.json files
        bank_files = sorted(
            n for n in zf.namelist()
            if re.match(r"term_meta_bank_\d+\.json$", os.path.basename(n))
        )

        for bank_file in bank_files:
            with zf.open(bank_file) as f:
                entries = json.load(f)

            for entry in entries:
                if len(entry) < 3:
                    continue

                term = entry[0]
                entry_type = entry[1]

                if entry_type == "freq":
                    value, display_value, reading = _parse_freq_value(entry[2])
                    freq_entry = FreqEntry(
                        value=value,
                        display_value=display_value,
                        reading=reading,
                    )
                    if term not in dictionary.entries:
                        dictionary.entries[term] = []
                    dictionary.entries[term].append(freq_entry)

                elif entry_type == "pitch":
                    result = _parse_pitch_value(entry[2])
                    if result is not None:
                        reading, positions = result
                        pitch_entry = PitchEntry(
                            reading=reading,
                            positions=positions,
                        )
                        if term not in dictionary.pitch_entries:
                            dictionary.pitch_entries[term] = []
                        dictionary.pitch_entries[term].append(pitch_entry)

    return dictionary
