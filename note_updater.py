"""
Update Anki notes with frequency, pitch accent, and glossary data.
Generates output matching Yomitan's Handlebars templates.
"""

from __future__ import annotations

import html
import re
from typing import Callable, Optional

from aqt import mw
from anki.notes import Note

from .deinflect import deinflect
from .freq_loader import (
    FreqDictionary,
    FreqEntry,
    PitchEntry,
    get_mora_count,
    get_pitch_category,
)
from .furigana import format_furigana_plain, add_sentence_furigana
from .term_loader import TermDictionary, format_glossary


DEFAULT_MISSING_RANK = 9999999


def format_frequencies_field(dict_title: str, entry: FreqEntry) -> str:
    """Format frequency display matching Yomitan's {frequencies} Handlebars template.

    Produces: <ul style="text-align: left;"><li>DictTitle: displayValue</li></ul>
    """
    escaped_title = html.escape(dict_title)
    escaped_value = html.escape(entry.display_value)
    return (
        f'<ul style="text-align: left;">'
        f"<li>{escaped_title}: {escaped_value}</li>"
        f"</ul>"
    )


def format_frequency_sort_field(entry: Optional[FreqEntry]) -> str:
    """Format frequency sort value matching Yomitan's {frequency-harmonic-rank} template.

    Returns the numeric value as a string, or '9999999' if no entry.
    """
    if entry is None:
        return str(DEFAULT_MISSING_RANK)
    return str(entry.value)


def _format_pitch_position(pos: int) -> str:
    """Format a single pitch position matching Yomitan's pronunciation-downstep-notation."""
    return (
        f'<span style="display:inline;">'
        f'<span>[</span>'
        f'<span>{pos}</span>'
        f'<span>]</span>'
        f'</span>'
    )


def format_pitch_positions_field(entry: PitchEntry) -> str:
    """Format pitch positions matching Yomitan's {pitch-accent-positions} template.

    Single position: <span style="display:inline;"><span>[</span><span>N</span><span>]</span></span>
    Multiple positions: <ol><li>...</li>...</ol>
    """
    if len(entry.positions) == 1:
        return _format_pitch_position(entry.positions[0])
    items = "".join(f"<li>{_format_pitch_position(p)}</li>" for p in entry.positions)
    return f"<ol>{items}</ol>"


def is_non_noun_verb_or_adjective(word_classes: list[str]) -> bool:
    """Check if word classes indicate a verb or adjective (not a suru-noun).

    Matches Yomitan's isNonNounVerbOrAdjective logic.
    """
    is_verb_or_adj = False
    is_suru_verb = False
    is_noun = False
    for wc in word_classes:
        if wc in ("v1", "v5", "vk", "vz", "adj-i"):
            is_verb_or_adj = True
        elif wc == "vs":
            is_verb_or_adj = True
            is_suru_verb = True
        elif wc == "n":
            is_noun = True
    return is_verb_or_adj and not (is_suru_verb and is_noun)


def format_pitch_categories_field(entry: PitchEntry, is_verb_or_adjective: bool = False) -> str:
    """Format pitch categories matching Yomitan's {pitch-accent-categories} template.

    Comma-separated unique categories derived from positions and reading mora count.
    For verbs/adjectives, non-heiban positions return 'kifuku' instead of
    atamadaka/nakadaka/odaka.
    """
    mora_count = get_mora_count(entry.reading)
    seen = []
    for pos in entry.positions:
        cat = get_pitch_category(pos, mora_count, is_verb_or_adjective)
        if cat and cat not in seen:
            seen.append(cat)
    return ",".join(seen)


def _get_note_field(note: Note, field_name: str) -> Optional[str]:
    """Get a field value from a note, or None if the field doesn't exist."""
    if field_name and field_name in note:
        return note[field_name]
    return None


def _field_is_empty(value: Optional[str]) -> bool:
    """Check if a field value is empty (None, empty string, or whitespace)."""
    return value is None or value.strip() == ""


def update_notes(
    decks: list[str],
    expression_field: str,
    expression_reading_field: str,
    frequency_field: str,
    frequency_sort_field: str,
    overwrite: bool,
    dictionary: Optional[FreqDictionary] = None,
    dictionary_loader: Optional[Callable[[], Optional[FreqDictionary]]] = None,
    pitch_dictionary: Optional[FreqDictionary] = None,
    pitch_dictionary_loader: Optional[Callable[[], Optional[FreqDictionary]]] = None,
    pitch_positions_field: str = "",
    pitch_categories_field: str = "",
    term_dictionary: Optional[TermDictionary] = None,
    term_dictionary_loader: Optional[Callable[[], Optional[TermDictionary]]] = None,
    glossary_field: str = "",
    furigana_field: str = "",
    sentence_field: str = "",
    sentence_furigana_field: str = "",
    processed_tag: str = "yomifill",
    skip_tagged: bool = True,
) -> tuple[int, int]:
    """Update notes in the specified decks with frequency, pitch, glossary,
    furigana, reading, and sentence furigana data.

    Dictionaries can be passed directly or as lazy loaders (callables that
    return the dictionary). Loaders are only called when a note actually
    needs data from that dictionary. All dictionaries are optional.

    When a term_dictionary is provided, inflected expressions are deinflected
    to their dictionary form. The Expression field is updated with the dictionary
    form, and all subsequent lookups (frequency, pitch) use that form.

    Returns: (notes_updated, notes_skipped)
    """
    col = mw.col
    if col is None:
        return 0, 0

    # Check that at least one dictionary source is available
    has_any = (
        dictionary is not None or dictionary_loader is not None
        or pitch_dictionary is not None or pitch_dictionary_loader is not None
        or term_dictionary is not None or term_dictionary_loader is not None
    )
    if not has_any:
        return 0, 0

    # Lazy dictionary resolution helpers
    _resolved: dict[str, bool] = {}

    def _get_dict() -> Optional[FreqDictionary]:
        nonlocal dictionary
        if dictionary is None and dictionary_loader and "freq" not in _resolved:
            _resolved["freq"] = True
            dictionary = dictionary_loader()
        return dictionary

    def _get_pitch_dict() -> Optional[FreqDictionary]:
        nonlocal pitch_dictionary
        if pitch_dictionary is None and pitch_dictionary_loader and "pitch" not in _resolved:
            _resolved["pitch"] = True
            pitch_dictionary = pitch_dictionary_loader()
        return pitch_dictionary

    def _get_term_dict() -> Optional[TermDictionary]:
        nonlocal term_dictionary
        if term_dictionary is None and term_dictionary_loader and "term" not in _resolved:
            _resolved["term"] = True
            term_dictionary = term_dictionary_loader()
        return term_dictionary

    # Build the search query for notes in the specified decks
    if decks:
        deck_queries = [f'"deck:{d}"' for d in decks]
        search = " OR ".join(deck_queries)
    else:
        search = ""

    note_ids = col.find_notes(search)

    updated = 0
    skipped = 0

    for nid in note_ids:
        note = col.get_note(nid)

        # Skip notes that already have the processed tag
        if skip_tagged and processed_tag:
            if note.has_tag(processed_tag):
                skipped += 1
                continue

        # Check that the note has the required fields
        expression = _get_note_field(note, expression_field)
        if expression is None or _field_is_empty(expression):
            skipped += 1
            continue

        # Strip HTML from expression for lookup
        clean_expression = re.sub(r"<[^>]+>", "", expression).strip()
        if not clean_expression:
            skipped += 1
            continue

        # Get existing reading from the expression reading field for lookup matching
        reading = ""
        if expression_reading_field:
            raw_reading = _get_note_field(note, expression_reading_field)
            if raw_reading:
                reading = re.sub(r"<[^>]+>", "", raw_reading).strip()

        # Deinflect expression to dictionary form if term dictionary is available
        lookup_expression = clean_expression
        dict_form = None
        term_entry = None

        td = _get_term_dict()
        if td is not None:
            dict_form = deinflect(
                clean_expression,
                exists_fn=td.has_term,
            )
            if dict_form is not None:
                lookup_expression = dict_form
                term_entry = td.lookup(dict_form, reading)

        # Determine which fields need updating
        freq_current = _get_note_field(note, frequency_field)
        sort_current = _get_note_field(note, frequency_sort_field)
        pitch_pos_current = _get_note_field(note, pitch_positions_field)
        pitch_cat_current = _get_note_field(note, pitch_categories_field)
        glossary_current = _get_note_field(note, glossary_field)
        furigana_current = _get_note_field(note, furigana_field)
        expr_reading_current = _get_note_field(note, expression_reading_field)
        sentence_furigana_current = _get_note_field(note, sentence_furigana_field)

        # Expression gets updated if we found a different dictionary form
        expr_needs_update = (
            dict_form is not None
            and dict_form != clean_expression
            and expression_field in note
            and (overwrite or clean_expression != dict_form)
        )
        # When expression is deinflected, dependent fields should always update
        expr_changed = dict_form is not None and dict_form != clean_expression

        freq_needs_update = frequency_field and (
            overwrite or _field_is_empty(freq_current) or expr_changed
        )
        sort_needs_update = frequency_sort_field and (
            overwrite or _field_is_empty(sort_current) or expr_changed
        )
        pitch_pos_needs_update = pitch_positions_field and (
            overwrite or _field_is_empty(pitch_pos_current) or expr_changed
        )
        pitch_cat_needs_update = pitch_categories_field and (
            overwrite or _field_is_empty(pitch_cat_current) or expr_changed
        )
        glossary_needs_update = glossary_field and (
            overwrite or _field_is_empty(glossary_current) or expr_changed
        )
        furigana_needs_update = furigana_field and (
            overwrite or _field_is_empty(furigana_current) or expr_changed
        )
        expr_reading_needs_update = expression_reading_field and (
            overwrite or _field_is_empty(expr_reading_current) or expr_changed
        )
        sentence_furigana_needs_update = sentence_furigana_field and sentence_field and (
            overwrite or _field_is_empty(sentence_furigana_current)
        )

        if not any([expr_needs_update, freq_needs_update, sort_needs_update,
                     pitch_pos_needs_update, pitch_cat_needs_update,
                     glossary_needs_update, furigana_needs_update,
                     expr_reading_needs_update, sentence_furigana_needs_update]):
            skipped += 1
            continue

        changed = False

        # Update Expression with dictionary form
        if expr_needs_update:
            note[expression_field] = dict_form
            changed = True

        # Reading and furigana (from term dictionary)
        if (furigana_needs_update or expr_reading_needs_update) and term_entry is not None:
            entry_reading = term_entry.reading
            entry_term = term_entry.term

            if expr_reading_needs_update and expression_reading_field in note:
                # {reading}: kana reading (empty if expression is already the reading)
                if entry_reading and entry_reading != entry_term:
                    if note[expression_reading_field] != entry_reading:
                        note[expression_reading_field] = entry_reading
                        changed = True

            if furigana_needs_update and furigana_field in note:
                # {furigana-plain}: 漢字[かんじ] notation
                furigana_val = format_furigana_plain(entry_term, entry_reading)
                if note[furigana_field] != furigana_val:
                    note[furigana_field] = furigana_val
                    changed = True

        # Sentence furigana (lazy-load term dict)
        if sentence_furigana_needs_update and sentence_furigana_field in note:
            raw_sentence = _get_note_field(note, sentence_field)
            if raw_sentence and not _field_is_empty(raw_sentence):
                clean_sentence = re.sub(r"<[^>]+>", "", raw_sentence).strip()
                td_sent = _get_term_dict()
                if clean_sentence and td_sent is not None:
                    furigana_sentence = add_sentence_furigana(clean_sentence, td_sent)
                    if note[sentence_furigana_field] != furigana_sentence:
                        note[sentence_furigana_field] = furigana_sentence
                        changed = True

        # Glossary update (lazy-load term dict, uses all entries)
        if glossary_needs_update and glossary_field in note:
            td_gloss = _get_term_dict()
            if td_gloss is not None:
                all_entries = td_gloss.lookup_all(lookup_expression, reading)
                if all_entries:
                    new_val = format_glossary(all_entries, td_gloss.title)
                    if new_val and note[glossary_field] != new_val:
                        note[glossary_field] = new_val
                        changed = True

        # Frequency updates (lazy-load freq dict)
        if freq_needs_update or sort_needs_update:
            fd = _get_dict()
            if fd is not None:
                entry = fd.lookup(lookup_expression, reading)
                if entry is not None:
                    if freq_needs_update and frequency_field in note:
                        new_val = format_frequencies_field(fd.title, entry)
                        if note[frequency_field] != new_val:
                            note[frequency_field] = new_val
                            changed = True

                    if sort_needs_update and frequency_sort_field in note:
                        new_val = format_frequency_sort_field(entry)
                        if note[frequency_sort_field] != new_val:
                            note[frequency_sort_field] = new_val
                            changed = True

        # Pitch accent updates (lazy-load pitch or freq dict)
        if pitch_pos_needs_update or pitch_cat_needs_update:
            pitch_src = _get_pitch_dict()
            if pitch_src is None:
                pitch_src = _get_dict()
            if pitch_src is not None:
                pitch_entry = pitch_src.lookup_pitch(lookup_expression, reading)
            else:
                pitch_entry = None
            if pitch_entry is not None:
                if pitch_pos_needs_update and pitch_positions_field in note:
                    new_val = format_pitch_positions_field(pitch_entry)
                    if note[pitch_positions_field] != new_val:
                        note[pitch_positions_field] = new_val
                        changed = True

                if pitch_cat_needs_update and pitch_categories_field in note:
                    # Determine if this is a verb/adjective from term dictionary
                    verb_or_adj = False
                    td_cat = _get_term_dict()
                    if td_cat is not None:
                        all_entries = td_cat.lookup_all(lookup_expression, reading)
                        word_classes = []
                        for te in all_entries:
                            if te.rules:
                                word_classes.extend(te.rules.split())
                        verb_or_adj = is_non_noun_verb_or_adjective(word_classes)
                    new_val = format_pitch_categories_field(pitch_entry, verb_or_adj)
                    if note[pitch_categories_field] != new_val:
                        note[pitch_categories_field] = new_val
                        changed = True

        if changed:
            if processed_tag:
                note.add_tag(processed_tag)
            col.update_note(note)
            updated += 1
        else:
            # Tag the note even if no fields changed, so it's not re-evaluated
            if processed_tag and not note.has_tag(processed_tag):
                note.add_tag(processed_tag)
                col.update_note(note)
            skipped += 1

    return updated, skipped
