"""
YomiFill - Anki Add-on

Automatically adds frequency and pitch accent data from Yomitan-format
dictionaries to Anki notes, matching Yomitan's output format.

Menu: Tools > YomiFill > Run Now / Settings...
"""

from __future__ import annotations

import os

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu
from aqt.utils import showInfo, showWarning, tooltip

from .freq_loader import FreqDictionary, load_dictionary
from .term_loader import TermDictionary, load_term_dictionary
from .note_updater import update_notes

# Cache loaded dictionaries to avoid re-parsing on each run
_cached_dict: FreqDictionary | None = None
_cached_dict_path: str = ""
_cached_pitch_dict: FreqDictionary | None = None
_cached_pitch_dict_path: str = ""
_cached_term_dict: TermDictionary | None = None
_cached_term_dict_path: str = ""


def _invalidate_caches() -> None:
    """Clear all cached dictionaries so they reload from current config."""
    global _cached_dict, _cached_dict_path
    global _cached_pitch_dict, _cached_pitch_dict_path
    global _cached_term_dict, _cached_term_dict_path
    _cached_dict = None
    _cached_dict_path = ""
    _cached_pitch_dict = None
    _cached_pitch_dict_path = ""
    _cached_term_dict = None
    _cached_term_dict_path = ""


def _get_config() -> dict:
    return mw.addonManager.getConfig(__name__) or {}


def _save_config(cfg: dict) -> None:
    mw.addonManager.writeConfig(__name__, cfg)


def _load_dict_if_needed() -> FreqDictionary | None:
    """Load the frequency dictionary, using cache if path unchanged."""
    global _cached_dict, _cached_dict_path

    cfg = _get_config()
    dict_path = cfg.get("dictionary_path", "")

    if not dict_path:
        return None

    if not os.path.isfile(dict_path):
        return None
        return None

    if _cached_dict is not None and _cached_dict_path == dict_path:
        return _cached_dict

    try:
        _cached_dict = load_dictionary(dict_path)
        _cached_dict_path = dict_path
        return _cached_dict
    except Exception as e:
        showWarning(f"Failed to load dictionary:\n{e}")
        return None


def _load_pitch_dict_if_needed() -> FreqDictionary | None:
    """Load the pitch accent dictionary, using cache if path unchanged."""
    global _cached_pitch_dict, _cached_pitch_dict_path

    cfg = _get_config()
    dict_path = cfg.get("pitch_dictionary_path", "")

    if not dict_path:
        return None

    if not os.path.isfile(dict_path):
        return None

    if _cached_pitch_dict is not None and _cached_pitch_dict_path == dict_path:
        return _cached_pitch_dict

    try:
        _cached_pitch_dict = load_dictionary(dict_path)
        _cached_pitch_dict_path = dict_path
        return _cached_pitch_dict
    except Exception:
        return None


def _load_term_dict_if_needed() -> TermDictionary | None:
    """Load the term dictionary, using cache if path unchanged."""
    global _cached_term_dict, _cached_term_dict_path

    cfg = _get_config()
    dict_path = cfg.get("term_dictionary_path", "")

    if not dict_path:
        return None

    if not os.path.isfile(dict_path):
        return None

    if _cached_term_dict is not None and _cached_term_dict_path == dict_path:
        return _cached_term_dict

    try:
        _cached_term_dict = load_term_dictionary(dict_path)
        _cached_term_dict_path = dict_path
        return _cached_term_dict
    except Exception:
        return None


def _run_frequency_fill(silent: bool = False) -> None:
    """Run the frequency and pitch accent fill process."""
    cfg = _get_config()

    dictionary = _load_dict_if_needed()
    pitch_dictionary = _load_pitch_dict_if_needed()
    term_dictionary = _load_term_dict_if_needed()

    if dictionary is None and pitch_dictionary is None and term_dictionary is None:
        if not silent:
            showWarning(
                "No dictionaries configured.\n\n"
                "Use Tools > YomiFill > Settings... "
                "to select at least one dictionary."
            )
        return

    updated, skipped = update_notes(
        decks=cfg.get("decks", []),
        expression_field=cfg.get("expression_field", "Expression"),
        expression_reading_field=cfg.get("expression_reading_field", "ExpressionReading"),
        frequency_field=cfg.get("frequency_field", "Frequency"),
        frequency_sort_field=cfg.get("frequency_sort_field", "FreqSort"),
        overwrite=cfg.get("overwrite_existing", True),
        dictionary=dictionary,
        pitch_dictionary=pitch_dictionary,
        pitch_positions_field=cfg.get("pitch_positions_field", "PitchPosition"),
        pitch_categories_field=cfg.get("pitch_categories_field", "PitchCategories"),
        term_dictionary=term_dictionary,
        glossary_field=cfg.get("glossary_field", "MainDefinition"),
        furigana_field=cfg.get("furigana_field", "ExpressionFurigana"),
        sentence_field=cfg.get("sentence_field", "Sentence"),
        sentence_furigana_field=cfg.get("sentence_furigana_field", "SentenceFurigana"),
        processed_tag=cfg.get("processed_tag", "yomifill"),
        skip_tagged=cfg.get("skip_tagged", True),
    )

    # Build summary message
    dict_names = []
    if dictionary:
        dict_names.append(f"freq: {dictionary.title}")
    if pitch_dictionary:
        dict_names.append(f"pitch: {pitch_dictionary.title}")
    if term_dictionary:
        dict_names.append(f"term: {term_dictionary.title}")
    msg = (
        f"YomiFill: {updated} notes updated, {skipped} skipped.\n"
        f"Dictionaries: {', '.join(dict_names)}"
    )

    if silent:
        if updated > 0:
            tooltip(msg, period=5000)
    else:
        showInfo(msg)


def _open_settings() -> None:
    """Open the YomiFill settings dialog."""
    from .settings_ui import SettingsDialog
    dlg = SettingsDialog(mw)
    dlg.exec()


def _setup_menu() -> None:
    """Add menu items under Tools > YomiFill."""
    menu = QMenu("YomiFill", mw)

    run_action = QAction("Run Now", mw)
    run_action.triggered.connect(lambda: _run_frequency_fill(silent=False))
    menu.addAction(run_action)

    settings_action = QAction("Settings...", mw)
    settings_action.triggered.connect(_open_settings)
    menu.addAction(settings_action)

    mw.form.menuTools.addMenu(menu)


def _on_sync_did_finish() -> None:
    """Hook: run after sync completes."""
    cfg = _get_config()
    if cfg.get("auto_run_on_sync", False):
        _run_frequency_fill(silent=True)


def _on_profile_did_open() -> None:
    """Hook: run when profile is opened."""
    cfg = _get_config()
    if cfg.get("auto_run_on_profile_open", False):
        # Delay slightly to let Anki finish loading
        mw.progress.timer(3000, lambda: _run_frequency_fill(silent=True), False)


# Initialize
gui_hooks.profile_did_open.append(_on_profile_did_open)
gui_hooks.sync_did_finish.append(_on_sync_did_finish)
gui_hooks.main_window_did_init.append(lambda: _setup_menu())
