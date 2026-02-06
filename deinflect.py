"""
Japanese deinflection engine.

Converts inflected Japanese words back to dictionary form by trying suffix
replacement rules and validating candidates against a term dictionary.
Rules are derived from Yomitan's japanese-transforms.js.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Callable


@dataclass
class DeinflectionRule:
    """A suffix replacement rule: if a word ends with `inflected`, replace with `dict_form`."""
    inflected: str
    dict_form: str


# Core deinflection rules covering the most common Japanese conjugations.
# Each tuple: (inflected_suffix, dictionary_suffix)
# Ordered roughly by specificity (longer suffixes first within groups).

_RULES: list[tuple[str, str]] = [
    # ---- て-form (te-form) ----
    ("くて", "い"),       # adj-i: 美しくて → 美しい
    ("いて", "く"),       # v5k: 書いて → 書く
    ("いで", "ぐ"),       # v5g: 泳いで → 泳ぐ
    ("して", "す"),       # v5s: 話して → 話す
    ("って", "う"),       # v5u: 買って → 買う
    ("って", "つ"),       # v5t: 打って → 打つ
    ("って", "る"),       # v5r: 取って → 取る
    ("んで", "ぬ"),       # v5n: 死んで → 死ぬ
    ("んで", "ぶ"),       # v5b: 飛んで → 飛ぶ
    ("んで", "む"),       # v5m: 読んで → 読む
    ("て", "る"),         # v1: 食べて → 食べる
    ("して", "する"),     # vs: して → する
    ("きて", "くる"),     # vk: きて → くる
    ("来て", "来る"),     # vk kanji: 来て → 来る

    # ---- た-form (past) ----
    ("かった", "い"),     # adj-i: 美しかった → 美しい
    ("いた", "く"),       # v5k: 書いた → 書く
    ("いだ", "ぐ"),       # v5g: 泳いだ → 泳ぐ
    ("した", "す"),       # v5s: 話した → 話す
    ("った", "う"),       # v5u: 買った → 買う
    ("った", "つ"),       # v5t: 打った → 打つ
    ("った", "る"),       # v5r: 取った → 取る
    ("んだ", "ぬ"),       # v5n: 死んだ → 死ぬ
    ("んだ", "ぶ"),       # v5b: 飛んだ → 飛ぶ
    ("んだ", "む"),       # v5m: 読んだ → 読む
    ("た", "る"),         # v1: 食べた → 食べる
    ("した", "する"),     # vs: した → する
    ("きた", "くる"),     # vk: きた → くる
    ("来た", "来る"),     # vk kanji

    # ---- たら-form (conditional) ----
    ("かったら", "い"),
    ("いたら", "く"),
    ("いだら", "ぐ"),
    ("したら", "す"),
    ("ったら", "う"),
    ("ったら", "つ"),
    ("ったら", "る"),
    ("んだら", "ぬ"),
    ("んだら", "ぶ"),
    ("んだら", "む"),
    ("たら", "る"),
    ("したら", "する"),
    ("きたら", "くる"),
    ("来たら", "来る"),

    # ---- たり-form ----
    ("かったり", "い"),
    ("いたり", "く"),
    ("いだり", "ぐ"),
    ("したり", "す"),
    ("ったり", "う"),
    ("ったり", "つ"),
    ("ったり", "る"),
    ("んだり", "ぬ"),
    ("んだり", "ぶ"),
    ("んだり", "む"),
    ("たり", "る"),
    ("したり", "する"),
    ("きたり", "くる"),
    ("来たり", "来る"),

    # ---- ない-form (negative) ----
    ("くない", "い"),     # adj-i: 美しくない → 美しい
    ("かない", "く"),     # v5k: 書かない → 書く
    ("がない", "ぐ"),     # v5g: 泳がない → 泳ぐ
    ("さない", "す"),     # v5s: 話さない → 話す
    ("たない", "つ"),     # v5t: 打たない → 打つ
    ("なない", "ぬ"),     # v5n: 死なない → 死ぬ
    ("ばない", "ぶ"),     # v5b: 飛ばない → 飛ぶ
    ("まない", "む"),     # v5m: 読まない → 読む
    ("らない", "る"),     # v5r: 取らない → 取る
    ("わない", "う"),     # v5u: 買わない → 買う
    ("ない", "る"),       # v1: 食べない → 食べる
    ("しない", "する"),   # vs
    ("こない", "くる"),   # vk
    ("来ない", "来る"),   # vk kanji

    # ---- ます-form (polite) ----
    ("います", "う"),
    ("きます", "く"),
    ("ぎます", "ぐ"),
    ("します", "す"),
    ("ちます", "つ"),
    ("にます", "ぬ"),
    ("びます", "ぶ"),
    ("みます", "む"),
    ("ります", "る"),
    ("ます", "る"),       # v1
    ("します", "する"),
    ("きます", "くる"),
    ("来ます", "来る"),

    # ---- ば-form (conditional) ----
    ("ければ", "い"),     # adj-i
    ("えば", "う"),
    ("けば", "く"),
    ("げば", "ぐ"),
    ("せば", "す"),
    ("てば", "つ"),
    ("ねば", "ぬ"),
    ("べば", "ぶ"),
    ("めば", "む"),
    ("れば", "る"),       # v1/v5r

    # ---- potential form ----
    ("える", "う"),       # v5u: 買える → 買う
    ("ける", "く"),       # v5k: 書ける → 書く
    ("げる", "ぐ"),       # v5g: 泳げる → 泳ぐ
    ("せる", "す"),       # v5s: 話せる → 話す
    ("てる", "つ"),       # v5t: 打てる → 打つ
    ("ねる", "ぬ"),       # v5n
    ("べる", "ぶ"),       # v5b: 飛べる → 飛ぶ
    ("める", "む"),       # v5m: 読める → 読む
    ("れる", "る"),       # v5r: 取れる → 取る
    ("られる", "る"),     # v1 potential: 食べられる → 食べる
    ("できる", "する"),   # vs potential
    ("来られる", "来る"), # vk potential
    ("こられる", "くる"),

    # ---- passive form ----
    ("かれる", "く"),
    ("がれる", "ぐ"),
    ("される", "す"),
    ("たれる", "つ"),
    ("なれる", "ぬ"),
    ("ばれる", "ぶ"),
    ("まれる", "む"),
    ("られる", "る"),     # v1/v5r passive
    ("われる", "う"),
    ("される", "する"),
    ("来られる", "来る"),
    ("こられる", "くる"),

    # ---- causative form ----
    ("させる", "る"),     # v1: 食べさせる → 食べる
    ("かせる", "く"),
    ("がせる", "ぐ"),
    ("させる", "す"),
    ("たせる", "つ"),
    ("なせる", "ぬ"),
    ("ばせる", "ぶ"),
    ("ませる", "む"),
    ("らせる", "る"),     # v5r
    ("わせる", "う"),
    ("させる", "する"),
    ("来させる", "来る"),
    ("こさせる", "くる"),

    # ---- imperative form ----
    ("け", "く"),         # v5k: 書け → 書く
    ("げ", "ぐ"),         # v5g
    ("せ", "す"),         # v5s
    ("て", "つ"),         # v5t
    ("ね", "ぬ"),         # v5n
    ("べ", "ぶ"),         # v5b
    ("め", "む"),         # v5m
    ("れ", "る"),         # v5r/v1
    ("え", "う"),         # v5u
    ("ろ", "る"),         # v1 imperative: 食べろ → 食べる
    ("しろ", "する"),
    ("せよ", "する"),
    ("来い", "来る"),
    ("こい", "くる"),

    # ---- volitional form ----
    ("かろう", "い"),     # adj-i
    ("こう", "く"),       # v5k: 書こう → 書く
    ("ごう", "ぐ"),       # v5g
    ("そう", "す"),       # v5s
    ("とう", "つ"),       # v5t
    ("のう", "ぬ"),       # v5n
    ("ぼう", "ぶ"),       # v5b
    ("もう", "む"),       # v5m
    ("ろう", "る"),       # v5r
    ("おう", "う"),       # v5u
    ("よう", "る"),       # v1: 食べよう → 食べる
    ("しよう", "する"),
    ("こよう", "くる"),
    ("来よう", "来る"),

    # ---- -たい (want to) ----
    ("たい", "る"),       # v1: 食べたい → 食べる
    ("いたい", "う"),
    ("きたい", "く"),
    ("ぎたい", "ぐ"),
    ("したい", "す"),
    ("ちたい", "つ"),
    ("にたい", "ぬ"),
    ("びたい", "ぶ"),
    ("みたい", "む"),
    ("りたい", "る"),     # v5r
    ("したい", "する"),
    ("きたい", "くる"),
    ("来たい", "来る"),

    # ---- -ず (negative, literary) ----
    ("かず", "く"),
    ("がず", "ぐ"),
    ("さず", "す"),
    ("たず", "つ"),
    ("なず", "ぬ"),
    ("ばず", "ぶ"),
    ("まず", "む"),
    ("らず", "る"),
    ("わず", "う"),
    ("ず", "る"),         # v1
    ("せず", "する"),
    ("こず", "くる"),
    ("来ず", "来る"),

    # ---- -ちゃう contraction of てしまう ----
    ("いじゃう", "ぐ"),
    ("いちゃう", "く"),
    ("しちゃう", "す"),
    ("っちゃう", "う"),
    ("っちゃう", "つ"),
    ("っちゃう", "る"),
    ("んじゃう", "ぬ"),
    ("んじゃう", "ぶ"),
    ("んじゃう", "む"),
    ("ちゃう", "る"),     # v1
    ("しちゃう", "する"),
    ("きちゃう", "くる"),
    ("来ちゃう", "来る"),

    # ---- -すぎる (too much) ----
    ("すぎる", "い"),     # adj-i
    ("すぎる", "る"),     # v1
    ("いすぎる", "う"),
    ("きすぎる", "く"),
    ("ぎすぎる", "ぐ"),
    ("しすぎる", "す"),
    ("ちすぎる", "つ"),
    ("にすぎる", "ぬ"),
    ("びすぎる", "ぶ"),
    ("みすぎる", "む"),
    ("りすぎる", "る"),
    ("しすぎる", "する"),
    ("きすぎる", "くる"),
    ("来すぎる", "来る"),

    # ---- -なさい (polite imperative) ----
    ("なさい", "る"),     # v1
    ("いなさい", "う"),
    ("きなさい", "く"),
    ("ぎなさい", "ぐ"),
    ("しなさい", "す"),
    ("ちなさい", "つ"),
    ("になさい", "ぬ"),
    ("びなさい", "ぶ"),
    ("みなさい", "む"),
    ("りなさい", "る"),
    ("しなさい", "する"),
    ("きなさい", "くる"),
    ("来なさい", "来る"),

    # ---- いく irregular te/ta forms ----
    ("いって", "いく"),
    ("行って", "行く"),
    ("いった", "いく"),
    ("行った", "行く"),
]


def _build_rules() -> list[DeinflectionRule]:
    """Build sorted deinflection rules (longest inflected suffix first)."""
    rules = [DeinflectionRule(inf, df) for inf, df in _RULES]
    rules.sort(key=lambda r: len(r.inflected), reverse=True)
    return rules


_COMPILED_RULES = _build_rules()


def deinflect(
    word: str,
    exists_fn: Callable[[str], bool],
    max_depth: int = 3,
) -> Optional[str]:
    """Try to deinflect a word to its dictionary form.

    Args:
        word: The inflected word.
        exists_fn: Function that returns True if a candidate exists in the dictionary.
        max_depth: Maximum deinflection chain depth.

    Returns:
        The dictionary form if found, or None.
    """
    if exists_fn(word):
        return word

    # BFS over deinflection candidates
    seen: set[str] = {word}
    candidates = [word]

    for _depth in range(max_depth):
        next_candidates = []
        for candidate in candidates:
            for rule in _COMPILED_RULES:
                if not candidate.endswith(rule.inflected):
                    continue
                # Ensure the result is not empty and differs from input
                stem_len = len(candidate) - len(rule.inflected)
                if stem_len < 0:
                    continue
                new_word = candidate[:stem_len] + rule.dict_form if stem_len > 0 else rule.dict_form
                if new_word == candidate or not new_word:
                    continue
                if new_word in seen:
                    continue
                seen.add(new_word)
                if exists_fn(new_word):
                    return new_word
                next_candidates.append(new_word)
        candidates = next_candidates
        if not candidates:
            break

    return None
