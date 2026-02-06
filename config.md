### YomiFill Configuration

**`dictionary_path`** (string): Full path to the Yomitan-format frequency dictionary zip file (e.g. `"/home/user/jpdb-v2-frequency.zip"`). This is the same zip you'd import into Yomitan.

**`pitch_dictionary_path`** (string): Full path to a Yomitan-format pitch accent dictionary zip file (e.g. `"/home/user/kanjium-pitch-accents.zip"`). If empty, pitch data is looked up from the main frequency dictionary (some dictionaries contain both). Set via the menu or enter the path here.

**`term_dictionary_path`** (string): Full path to a Yomitan-format term dictionary zip file (e.g. `"/home/user/jmdict-english.zip"`). Used for deinflection (converting inflected words like 鞭打って → 鞭打つ to dictionary form) and filling the glossary field. The Expression field is automatically replaced with the dictionary form. Set via the menu or enter the path here.

**`decks`** (list of strings): Deck names to process. If empty `[]`, all decks are checked. Supports subdecks (e.g. `["Japanese::Mining"]`).

**`expression_field`** (string, default `"Expression"`): The note field containing the Japanese word/expression to look up.

**`frequency_field`** (string, default `"Frequency"`): The note field to write the frequency display value. Matches Yomitan's `{frequencies}` output format: `<ul style="text-align: left;"><li>DictName: displayValue</li></ul>`.

**`frequency_sort_field`** (string, default `"FrequencySort"`): The note field to write the numeric sort value. Matches Yomitan's `{frequency-harmonic-rank}` output (plain integer).

**`pitch_positions_field`** (string, default `""`): The note field to write pitch accent positions. Matches Yomitan's `{pitch-accent-positions}` output. Each position is rendered as `<span style="display:inline;"><span>[</span><span>N</span><span>]</span></span>`. Multiple positions wrapped in `<ol><li>...</li></ol>`. Leave empty to skip.

**`pitch_categories_field`** (string, default `""`): The note field to write pitch accent categories. Matches Yomitan's `{pitch-accent-categories}` output (comma-separated: heiban, kifuku, atamadaka, nakadaka, odaka). Verbs and adjectives use "kifuku" for all non-heiban patterns. Leave empty to skip.

**`glossary_field`** (string, default `""`): The note field to write the definition/glossary. Matches Yomitan's `{single-glossary}` output format. Requires `term_dictionary_path` to be set. Leave empty to skip.

**`furigana_field`** (string, default `""`): The note field to write the expression with furigana in plain bracket notation. Matches Yomitan's `{furigana-plain}` output (e.g. `食[た]べる`). Requires `term_dictionary_path`. Leave empty to skip.

**`expression_reading_field`** (string, default `""`): The note field for the kana reading of the expression. Matches Yomitan's `{reading}` output (e.g. `たべる`). Also used for more accurate dictionary matching when looking up frequency/pitch data. Requires `term_dictionary_path` to write new readings. Leave empty to skip.

**`sentence_field`** (string, default `""`): The note field containing the source sentence. Used as input for generating sentence furigana. Not modified by the plugin.

**`sentence_furigana_field`** (string, default `""`): The note field to write the sentence with ruby furigana added. Matches Yomitan's `{sentence-furigana}` output. Requires both `sentence_field` and `term_dictionary_path`. Leave empty to skip.

**`overwrite_existing`** (boolean, default `false`): If `true`, overwrites fields that already have data. If `false`, only fills empty fields.

**`processed_tag`** (string, default `"yomifill"`): Tag added to notes after they are successfully processed. Set to `""` to disable tagging.

**`skip_tagged`** (boolean, default `true`): If `true`, notes that already have the `processed_tag` are skipped. This avoids re-processing notes that were already filled. Set to `false` to process all notes regardless of tag. To re-process previously tagged notes, either set this to `false` or remove the tag from notes in Anki's browser.

**`auto_run_on_sync`** (boolean, default `false`): Automatically add data after each Anki sync.

**`auto_run_on_profile_open`** (boolean, default `false`): Automatically add data when a profile is loaded.
