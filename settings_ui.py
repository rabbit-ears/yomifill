"""
YomiFill Settings Dialog.

Provides a GUI for configuring all add-on settings, including dictionary paths,
field mappings, deck selection, and behavior options.
"""

from __future__ import annotations

import os
from typing import Optional

from aqt import mw
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    Qt,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)


def _get_deck_names() -> list[str]:
    """Get all deck names from Anki."""
    if mw and mw.col:
        return sorted(mw.col.decks.all_names())
    return []


def _get_field_names() -> list[str]:
    """Get all unique field names across all note types."""
    if not mw or not mw.col:
        return []
    fields = set()
    for model in mw.col.models.all():
        for fld in model["flds"]:
            fields.add(fld["name"])
    return [""] + sorted(fields)


class DictPathWidget(QWidget):
    """A line edit with a Browse button for selecting dictionary zip files."""

    def __init__(self, label: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        self.line_edit = QLineEdit()
        self.line_edit.setPlaceholderText("No dictionary selected")
        self.line_edit.setReadOnly(True)
        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.clicked.connect(lambda: self._browse(label))
        layout.addWidget(self.line_edit, 1)
        layout.addWidget(self.browse_btn)
        self.setLayout(layout)

    def _browse(self, title: str) -> None:
        current = self.line_edit.text()
        start_dir = os.path.dirname(current) if current else os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self, title, start_dir, "Zip files (*.zip);;All files (*)"
        )
        if path:
            self.line_edit.setText(path)

    def path(self) -> str:
        return self.line_edit.text()

    def set_path(self, path: str) -> None:
        self.line_edit.setText(path)


class SettingsDialog(QDialog):
    """Main settings dialog for YomiFill."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("YomiFill Settings")
        self.setMinimumWidth(550)
        self._build_ui()
        self._load_config()

    def _build_ui(self) -> None:
        main_layout = QVBoxLayout()
        tabs = QTabWidget()

        tabs.addTab(self._build_dictionaries_tab(), "Dictionaries")
        tabs.addTab(self._build_fields_tab(), "Fields")
        tabs.addTab(self._build_decks_tab(), "Decks")
        tabs.addTab(self._build_behavior_tab(), "Behavior")

        main_layout.addWidget(tabs)

        # OK / Cancel buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        save_btn = QPushButton("Save")
        save_btn.clicked.connect(self._save_and_close)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(save_btn)
        btn_layout.addWidget(cancel_btn)
        main_layout.addLayout(btn_layout)

        self.setLayout(main_layout)

    # --- Tab builders ---

    def _build_dictionaries_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()

        group = QGroupBox("Dictionary Paths")
        grid = QGridLayout()

        grid.addWidget(QLabel("Frequency Dictionary:"), 0, 0)
        self.freq_dict_path = DictPathWidget("Select Yomitan Frequency Dictionary")
        grid.addWidget(self.freq_dict_path, 0, 1)

        grid.addWidget(QLabel("Pitch Accent Dictionary:"), 1, 0)
        self.pitch_dict_path = DictPathWidget("Select Yomitan Pitch Accent Dictionary")
        grid.addWidget(self.pitch_dict_path, 1, 1)

        grid.addWidget(QLabel("Term Dictionary:"), 2, 0)
        self.term_dict_path = DictPathWidget("Select Yomitan Term Dictionary")
        grid.addWidget(self.term_dict_path, 2, 1)

        group.setLayout(grid)
        layout.addWidget(group)

        note = QLabel(
            "<i>Dictionaries are Yomitan-format .zip files. "
            "All dictionaries are optional — missing ones simply mean "
            "the corresponding fields won't be filled.</i>"
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        w.setLayout(layout)
        return w

    def _build_fields_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()

        field_names = _get_field_names()

        group = QGroupBox("Field Mappings")
        grid = QGridLayout()

        self._field_combos: dict[str, QComboBox] = {}

        fields = [
            ("expression_field", "Expression Field:", "Expression"),
            ("expression_reading_field", "Reading Field:", "ExpressionReading"),
            ("furigana_field", "Furigana Field:", "ExpressionFurigana"),
            ("frequency_field", "Frequency Field:", "Frequency"),
            ("frequency_sort_field", "Frequency Sort Field:", "FreqSort"),
            ("pitch_positions_field", "Pitch Positions Field:", "PitchPosition"),
            ("pitch_categories_field", "Pitch Categories Field:", "PitchCategories"),
            ("glossary_field", "Glossary Field:", "MainDefinition"),
            ("sentence_field", "Sentence Field (input):", "Sentence"),
            ("sentence_furigana_field", "Sentence Furigana Field:", "SentenceFurigana"),
        ]

        for row, (key, label, _default) in enumerate(fields):
            grid.addWidget(QLabel(label), row, 0)
            combo = QComboBox()
            combo.setEditable(True)
            combo.addItems(field_names)
            combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            self._field_combos[key] = combo
            grid.addWidget(combo, row, 1)

        group.setLayout(grid)
        layout.addWidget(group)

        note = QLabel(
            "<i>Select note fields from the dropdown or type a field name. "
            "Leave blank to skip that field.</i>"
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch()

        w.setLayout(layout)
        return w

    def _build_decks_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()

        group = QGroupBox("Decks to Process")
        group_layout = QVBoxLayout()

        note = QLabel("Check the decks to process. If none are selected, all decks are processed.")
        note.setWordWrap(True)
        group_layout.addWidget(note)

        self.deck_list = QListWidget()
        for name in _get_deck_names():
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.deck_list.addItem(item)
        group_layout.addWidget(self.deck_list)

        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(lambda: self._set_all_decks(True))
        deselect_btn = QPushButton("Deselect All")
        deselect_btn.clicked.connect(lambda: self._set_all_decks(False))
        btn_layout.addWidget(select_all_btn)
        btn_layout.addWidget(deselect_btn)
        btn_layout.addStretch()
        group_layout.addLayout(btn_layout)

        group.setLayout(group_layout)
        layout.addWidget(group)

        w.setLayout(layout)
        return w

    def _build_behavior_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()

        group = QGroupBox("Processing Options")
        group_layout = QVBoxLayout()

        self.overwrite_cb = QCheckBox("Overwrite existing field data")
        group_layout.addWidget(self.overwrite_cb)

        self.skip_tagged_cb = QCheckBox("Skip notes already tagged as processed")
        group_layout.addWidget(self.skip_tagged_cb)

        tag_layout = QHBoxLayout()
        tag_layout.addWidget(QLabel("Processed tag:"))
        self.tag_edit = QLineEdit()
        self.tag_edit.setPlaceholderText("yomifill")
        tag_layout.addWidget(self.tag_edit)
        group_layout.addLayout(tag_layout)

        group.setLayout(group_layout)
        layout.addWidget(group)

        auto_group = QGroupBox("Automation")
        auto_layout = QVBoxLayout()

        self.auto_sync_cb = QCheckBox("Run automatically after sync")
        auto_layout.addWidget(self.auto_sync_cb)

        self.auto_profile_cb = QCheckBox("Run automatically when profile opens")
        auto_layout.addWidget(self.auto_profile_cb)

        auto_group.setLayout(auto_layout)
        layout.addWidget(auto_group)

        layout.addStretch()

        w.setLayout(layout)
        return w

    # --- Helpers ---

    def _set_all_decks(self, checked: bool) -> None:
        state = Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        for i in range(self.deck_list.count()):
            self.deck_list.item(i).setCheckState(state)

    def _set_combo_value(self, combo: QComboBox, value: str) -> None:
        idx = combo.findText(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)
        else:
            combo.setCurrentText(value)

    # --- Load / Save ---

    def _load_config(self) -> None:
        cfg = mw.addonManager.getConfig(__name__.rsplit(".", 1)[0]) or {}

        # Dictionaries
        self.freq_dict_path.set_path(cfg.get("dictionary_path", ""))
        self.pitch_dict_path.set_path(cfg.get("pitch_dictionary_path", ""))
        self.term_dict_path.set_path(cfg.get("term_dictionary_path", ""))

        # Fields
        field_defaults = {
            "expression_field": "Expression",
            "expression_reading_field": "ExpressionReading",
            "frequency_field": "Frequency",
            "frequency_sort_field": "FreqSort",
            "pitch_positions_field": "PitchPosition",
            "pitch_categories_field": "PitchCategories",
            "glossary_field": "MainDefinition",
            "furigana_field": "ExpressionFurigana",
            "sentence_field": "Sentence",
            "sentence_furigana_field": "SentenceFurigana",
        }
        for key, default in field_defaults.items():
            self._set_combo_value(self._field_combos[key], cfg.get(key, default))

        # Decks
        selected_decks = set(cfg.get("decks", []))
        for i in range(self.deck_list.count()):
            item = self.deck_list.item(i)
            if item.text() in selected_decks:
                item.setCheckState(Qt.CheckState.Checked)

        # Behavior
        self.overwrite_cb.setChecked(cfg.get("overwrite_existing", True))
        self.skip_tagged_cb.setChecked(cfg.get("skip_tagged", True))
        self.tag_edit.setText(cfg.get("processed_tag", "yomifill"))
        self.auto_sync_cb.setChecked(cfg.get("auto_run_on_sync", True))
        self.auto_profile_cb.setChecked(cfg.get("auto_run_on_profile_open", False))

    def _save_and_close(self) -> None:
        # Gather selected decks
        decks = []
        for i in range(self.deck_list.count()):
            item = self.deck_list.item(i)
            if item.checkState() == Qt.CheckState.Checked:
                decks.append(item.text())

        cfg = {
            "dictionary_path": self.freq_dict_path.path(),
            "pitch_dictionary_path": self.pitch_dict_path.path(),
            "term_dictionary_path": self.term_dict_path.path(),
            "decks": decks,
            "overwrite_existing": self.overwrite_cb.isChecked(),
            "processed_tag": self.tag_edit.text().strip(),
            "skip_tagged": self.skip_tagged_cb.isChecked(),
            "auto_run_on_sync": self.auto_sync_cb.isChecked(),
            "auto_run_on_profile_open": self.auto_profile_cb.isChecked(),
        }

        for key, combo in self._field_combos.items():
            cfg[key] = combo.currentText().strip()

        mw.addonManager.writeConfig(__name__.rsplit(".", 1)[0], cfg)

        # Invalidate caches since paths may have changed
        from . import (
            _invalidate_caches,
        )
        _invalidate_caches()

        self.accept()
