"""Shared data format for every language in this repo.

A language has two roots (see LanguagePaths). Its inputs live in this hub repo,
in one top-level directory (``german/``, ``french/`` ...):

    <lang>/language.toml              language config (code, names, source, word count, max_reorder, reorder_exempt, registers, books)
    <lang>/order.txt, wordlist.py, names.txt   word-list inputs (tools.frequency)

Its outputs live at the root of a separate language repo (``TowerOfLLM-German``),
passed to every tool as ``--repo``:

    json/words.json                   word forms in learning order (WordList)
    json/grammar.json                 grammar concepts + entry that introduces each (Grammar)
    json/verbs.json                   most common verbs with full conjugation tables (Verbs)
    json/entries/NNNNN <form>.json    one Entry per word form, NNNNN = learning order
    audio/NNNNN <form>.mp3            one audio file per entry (same stem as the JSON)
    json/timings/NNNNN <form>.json    what each line of that mp3 says and when (check_timings; tools/timings.py)
    <book file>.pdf                   rendered course, one per [[books]] entry

A single directory can serve as both roots (``docs/example/german`` does).

See docs/format.md for the prose spec. This module is the source of truth for
field names; it uses only the standard library.

CLI:
    python -m tools.schema validate german --repo ../TowerOfLLM-German  # structural + cross-file checks
    python -m tools.schema validate docs/example/german                 # the illustrative data set
    python -m tools.schema jsonschema [entry|words|grammar|verbs]
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import re
import sys
import tomllib
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, get_args, get_origin, get_type_hints

SCHEMA_VERSION = 1           # entries, words, grammar, verbs
TIMINGS_SCHEMA_VERSION = 2   # json/timings/ (2: each line records its text)
# Generator policies (tools.generate, tools.repair), not data rules: the
# validator doesn't enforce them, so reader contributions (tools.contrib) may
# go past them (owner, 2026-12-09).
MAX_SENTENCES_PER_MEANING = 10
MAX_AHEAD_PER_MEANING = 2   # "ahead" sentences: for meanings the known words can't show yet
MAX_GRAMMAR_EXAMPLES = 3
ORDER_WIDTH = 5

# Coarse, language-neutral part-of-speech tags (Universal Dependencies UPOS).
POS_TAGS = {
    "ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM",
    "PART", "PRON", "PROPN", "SCONJ", "VERB", "X",
}

GRAMMAR_ID_RE = re.compile(r"^[a-z0-9_]+(\.[a-z0-9_]+)*$")


class SchemaError(ValueError):
    pass


# ---------------------------------------------------------------------------
# Data classes. Field order here is the field order written to disk.
# Every class accepts an optional `notes` string: JSON has no comments, so
# human/agent remarks go there. Notes are never rendered in the PDF.
# Sentences and grammar examples also accept an optional `review`: the
# automatic reviewer's comment, which IS printed after the sentence in the PDF.
# A sentence with `ahead: true` may use word forms from later in the course
# (still from words.json); the PDF lists those words under it. The generator
# writes them only for meanings that have no regular sentence; a reader
# contribution with 1-2 later forms is ahead too, next to regular sentences.
# `contributor` names the reader who suggested a sentence (tools.contrib).
# ---------------------------------------------------------------------------


@dataclass
class Sentence:
    text: str                                  # target-language sentence
    en: str                                    # English translation
    # "casual" / "polite", one of language.toml `registers`: required in a language that lists them, else omitted
    register: str | None = field(default=None, kw_only=True)
    grammar_notes: list[str] = field(default_factory=list)  # grammar.json ids introduced here
    review: str | None = None                  # reviewer comment, rendered after the sentence
    ahead: bool = False                        # uses later words (meaning not showable yet); omitted when false
    contributor: str | None = None             # reader who suggested it, credited in THANKS.md (only if they want credit)
    notes: str | None = None

    def from_reader(self) -> bool:
        """A reader's sentence: credited, or stamped by tools/contrib.py's review
        (anonymous ones have no contributor). Repair and regeneration leave
        these alone."""
        return bool(self.contributor) or "(tools/contrib.py" in (self.notes or "")


@dataclass
class Meaning:
    gloss: str                                 # short English gloss, e.g. "the (fem./plural)"
    base: str                                  # lemma / dictionary form, e.g. "sein" for "war"
    pos: str                                   # UPOS tag, see POS_TAGS
    morph: str | None = None                   # free-text morphology, e.g. "past, 1st/3rd sg."
    sentences: list[Sentence] = field(default_factory=list)
    notes: str | None = None


@dataclass
class Entry:
    schema_version: int
    language: str                              # ISO 639-1 code, e.g. "de"
    order: int                                 # 1-based learning position (drives filenames)
    form: str                                  # the word form exactly as taught (NFC)
    # romanization of the form, for scripts a learner can't read yet (Hebrew); headword only
    translit: str | None = field(default=None, kw_only=True)
    base: str                                  # primary lemma (= meanings[0].base usually)
    translation: str                           # headline English translation
    meanings: list[Meaning]
    notes: str | None = None


@dataclass
class WordListItem:
    order: int                                 # learning position, 1..N contiguous in array order
    form: str
    frequency_rank: int                        # position in the source frequency list
    count: int                                 # occurrences in the source corpus
    base: str | None = None                    # filled once known; may be null at list-build time
    # language.toml `registers` value the form itself carries (Korean 있어요: "polite"); omitted when neutral or ambiguous
    register: str | None = field(default=None, kw_only=True)
    notes: str | None = None


@dataclass
class WordList:
    schema_version: int
    language: str
    source: str                                # human-readable source description
    words: list[WordListItem]
    notes: str | None = None


@dataclass
class Example:
    text: str                                  # target-language sentence using the concept
    en: str                                    # English translation
    register: str | None = field(default=None, kw_only=True)  # as on Sentence
    review: str | None = None                  # reviewer comment, rendered after the example
    notes: str | None = None


@dataclass
class GrammarConcept:
    id: str                                    # dotted id, e.g. "article.definite.fem"
    title: str                                 # short heading for the PDF
    explanation: str                           # English explanation shown on first use
    first_entry: int                           # order of the entry whose sentence introduces it
    related: list[str] = field(default_factory=list)  # other concept ids worth cross-referencing
    examples: list[Example] = field(default_factory=list)  # target 3; only forms with order <= first_entry
    notes: str | None = None


@dataclass
class Grammar:
    schema_version: int
    language: str
    concepts: list[GrammarConcept]
    notes: str | None = None


@dataclass
class VerbTense:
    tense: str                                 # language-defined id, e.g. "praesens", "konjunktiv_ii"
    label: str                                 # heading for the PDF table, e.g. "Präsens (present)"
    forms: dict[str, str]                      # person/number label -> form, in display order
    examples: dict[str, Example] = field(default_factory=dict)  # person -> minimal sentence with that form


@dataclass
class CountSplit:
    form: str                                  # a words.json form whose count is shared with other meanings
    count: int                                 # the form's full count in words.json
    verb_share: float                          # estimated share of `count` that is this verb (0 < share < 1)
    notes: str | None = None                   # what the rest is, e.g. "rest: possessive 'my'"


@dataclass
class Verb:
    base: str                                  # infinitive / lemma (a form in words.json or an entry's meaning base)
    translation: str                           # e.g. "to be"
    total_count: int                           # summed count of its forms in words.json (split forms: share only)
    tenses: list[VerbTense]
    participles: dict[str, str] = field(default_factory=dict)  # e.g. {"present": "seiend", "past": "gewesen"}
    count_splits: list[CountSplit] = field(default_factory=list)  # forms counted only in part; printed in the PDF
    notes: str | None = None


@dataclass
class Verbs:
    schema_version: int
    language: str
    verbs: list[Verb]                          # sorted by total_count, descending
    persons: dict[str, str] = field(default_factory=dict)  # person label -> English, e.g. "ich": "I"
    notes: str | None = None


# ---------------------------------------------------------------------------
# Generic strict (de)serialisation: unknown keys and wrong types fail loud.
# ---------------------------------------------------------------------------


def _check_type(value: Any, tp: Any, where: str) -> Any:
    origin = get_origin(tp)
    if origin is list:
        (inner,) = get_args(tp)
        if not isinstance(value, list):
            raise SchemaError(f"{where}: expected list, got {type(value).__name__}")
        return [_check_type(v, inner, f"{where}[{i}]") for i, v in enumerate(value)]
    if origin is dict:
        kt, vt = get_args(tp)
        if not isinstance(value, dict):
            raise SchemaError(f"{where}: expected object, got {type(value).__name__}")
        return {_check_type(k, kt, f"{where} key"): _check_type(v, vt, f"{where}.{k}")
                for k, v in value.items()}
    if origin is not None and type(None) in get_args(tp):  # Optional[X]
        if value is None:
            return None
        (inner,) = [a for a in get_args(tp) if a is not type(None)]
        return _check_type(value, inner, where)
    if dataclasses.is_dataclass(tp):
        return from_dict(tp, value, where)
    if tp is bool:
        if not isinstance(value, bool):
            raise SchemaError(f"{where}: expected true/false, got {value!r}")
        return value
    if tp is int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise SchemaError(f"{where}: expected int, got {value!r}")
        return value
    if tp is float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise SchemaError(f"{where}: expected number, got {value!r}")
        return float(value)
    if tp is str:
        if not isinstance(value, str):
            raise SchemaError(f"{where}: expected string, got {value!r}")
        return value
    raise TypeError(f"unsupported type {tp!r}")


def from_dict(cls: type, data: Any, where: str = "$") -> Any:
    if not isinstance(data, dict):
        raise SchemaError(f"{where}: expected object, got {type(data).__name__}")
    hints = get_type_hints(cls)
    fields = {f.name: f for f in dataclasses.fields(cls)}
    unknown = set(data) - set(fields)
    if unknown:
        raise SchemaError(f"{where}: unknown field(s) {sorted(unknown)}")
    kwargs = {}
    for name, f in fields.items():
        if name not in data:
            required = f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING
            if required:
                raise SchemaError(f"{where}: missing required field '{name}'")
            continue
        kwargs[name] = _check_type(data[name], hints[name], f"{where}.{name}")
    return cls(**kwargs)


def to_dict(obj: Any) -> Any:
    """Dataclass -> plain dict, dropping None-valued optional fields and empty `related`."""
    if dataclasses.is_dataclass(obj):
        out = {}
        for f in dataclasses.fields(obj):
            v = getattr(obj, f.name)
            if v is None or (v is False and f.default is False):
                continue
            out[f.name] = to_dict(v)
        return out
    if isinstance(obj, list):
        return [to_dict(v) for v in obj]
    if isinstance(obj, dict):
        return {k: to_dict(v) for k, v in obj.items()}
    return obj


def dump_json(obj: Any, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(to_dict(obj), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_json(cls: type, path: Path) -> Any:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SchemaError(f"{path}: invalid JSON: {e}") from e
    return from_dict(cls, data, str(path))


# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------


def stem(order: int, form: str) -> str:
    """Shared filename stem for entry JSON and audio: '00001 ich' (learning order, not frequency rank)."""
    return f"{order:0{ORDER_WIDTH}d} {unicodedata.normalize('NFC', form)}"


@dataclass
class LanguagePaths:
    """Every path of one language. ``root`` is the hub's input directory
    (``german/``); ``out`` is the language repo's root, where all outputs live.
    ``out`` defaults to ``root`` (a self-contained data set such as docs/example/german)."""
    root: Path
    out: Path | None = None

    def __post_init__(self):
        if self.out is None:
            self.out = self.root

    @property
    def config(self) -> Path: return self.root / "language.toml"
    @property
    def order(self) -> Path: return self.root / "order.txt"
    @property
    def names(self) -> Path: return self.root / "names.txt"
    @property
    def homophones(self) -> Path: return self.root / "homophones.txt"   # optional, tools/audio.py
    @property
    def spelling(self) -> Path: return self.root / "spelling.txt"       # optional
    @property
    def script(self) -> Path: return self.root / "script.toml"          # optional, tools/pdf.py
    @property
    def sounds(self) -> Path: return self.root / "sounds.toml"          # optional, tools/pdf.py
    @property
    def wordlist(self) -> Path: return self.root / "wordlist.py"
    @property
    def json_dir(self) -> Path: return self.out / "json"
    @property
    def words(self) -> Path: return self.json_dir / "words.json"
    @property
    def grammar(self) -> Path: return self.json_dir / "grammar.json"
    @property
    def verbs(self) -> Path: return self.json_dir / "verbs.json"
    @property
    def entries_dir(self) -> Path: return self.json_dir / "entries"
    @property
    def audio_dir(self) -> Path: return self.out / "audio"
    @property
    def timings_dir(self) -> Path: return self.json_dir / "timings"

    def book_pdf(self, book: "Book") -> Path:
        return self.out / f"{book.file}.pdf"

    def entry(self, order: int, form: str) -> Path:
        return self.entries_dir / f"{stem(order, form)}.json"

    def audio(self, order: int, form: str) -> Path:
        return self.audio_dir / f"{stem(order, form)}.mp3"


BOOK_WORDS = 250        # every book (PDF) covers exactly this many words (owner, 2026-12-22)


@dataclass
class Book:
    id: str              # CLI handle, e.g. "1-250"
    title: str           # display title on the title page, e.g. "The First 250 German Words"
    file: str            # PDF filename stem: <repo>/<file>.pdf
    first: int           # first learning-order number in this book (1-based, inclusive)
    last: int            # last learning-order number (inclusive)
    subtitle: str | None = None
    notes: str | None = None


@dataclass
class LanguageConfig:
    code: str            # "de"
    name: str            # "German"
    native_name: str     # "Deutsch"
    word_count: int      # ranked forms kept in words.json (sizes the word list, not a book)
    max_reorder: int     # max |order - frequency_rank| allowed in words.json
    source: str          # human-readable source description
    source_url: str | None = None
    # Forms that may move earlier than max_reorder allows (the words for "yes"
    # and "no" in every language). Moving them later is still limited.
    reorder_exempt: list[str] = field(default_factory=list)
    # Speech registers, e.g. ["casual", "polite"] (Korean). When set, every
    # sentence and example must carry one of them as `register`.
    registers: list[str] = field(default_factory=list)
    books: list[Book] = field(default_factory=list)   # [[books]] tables: one PDF each
    notes: str | None = None


@dataclass
class ScriptRow:
    sign: str            # target-script letter(s) or pointed sign, e.g. "כ ך", "מַ"
    name: str            # its name in English letters, e.g. "khaf", "patakh"
    sound: str           # English description of the sound
    example: str | None = None    # a target word showing it (a course word where possible)
    translit: str | None = None   # the example's transliteration
    notes: str | None = None


@dataclass
class ScriptSection:
    title: str
    rows: list[ScriptRow]
    intro: str | None = None      # English paragraph above the table
    notes: str | None = None
    # font family (vendored in fonts/) for a handwritten column: each sign
    # again in that font, its points (dagesh, shin dot, niqqud) left out
    handwriting: str | None = None


@dataclass
class Script:
    """``<lang>/script.toml`` (optional): how to read the writing system,
    printed by tools/pdf.py before the word pages (Hebrew)."""
    title: str
    sections: list[ScriptSection]
    intro: str | None = None
    notes: str | None = None


def load_script(root: Path) -> Script | None:
    p = LanguagePaths(root).script
    if not p.exists():
        return None
    with p.open("rb") as fh:
        script = from_dict(Script, tomllib.load(fh), str(p))
    for i, sec in enumerate(script.sections):
        for j, r in enumerate(sec.rows):
            for k in ("sign", "example"):
                v = getattr(r, k)
                if v is not None and not _nfc(v):
                    raise SchemaError(f"{p}: sections[{i}].rows[{j}].{k} {v!r} is not NFC")
    return script


@dataclass
class SoundRule:
    id: str              # what the language's `sound_rules` hook returns, e.g. "linking"
    title: str           # English heading of the box
    explanation: str     # English paragraph; may quote target-language words
    example: str | None = None    # a fixed target word showing the change
    translit: str | None = None   # how the example is pronounced, e.g. "ji-be"
    entry: int | None = None      # placed by hand on this entry: spelling can't show the rule
    notes: str | None = None


@dataclass
class Sounds:
    """``<lang>/sounds.toml`` (optional): sound-change rules, each printed by
    tools/pdf.py as a box on the first entry up to ``detect_until`` whose headword or
    sentences show it (found by the language's ``sound_rules`` hook) (Korean)."""
    detect_until: int    # last entry searched: a rule not seen by then gets no box
    rules: list[SoundRule]
    label: str = "Sound"  # the boxes' small-caps label
    notes: str | None = None


def load_sounds(root: Path) -> Sounds | None:
    p = LanguagePaths(root).sounds
    if not p.exists():
        return None
    with p.open("rb") as fh:
        sounds = from_dict(Sounds, tomllib.load(fh), str(p))
    if sounds.detect_until < 1:
        raise SchemaError(f"{p}: detect_until must be at least 1")
    seen: set[str] = set()
    for i, r in enumerate(sounds.rules):
        if not r.id or r.id in seen:
            raise SchemaError(f"{p}: rules[{i}].id {r.id!r} is empty or used twice")
        seen.add(r.id)
        if r.entry is not None and r.entry < 1:
            raise SchemaError(f"{p}: rules[{i}].entry must be at least 1")
        if r.example is not None and not _nfc(r.example):
            raise SchemaError(f"{p}: rules[{i}].example {r.example!r} is not NFC")
        if (r.example is None) != (r.translit is None):
            raise SchemaError(f"{p}: rules[{i}]: example and translit go together")
    return sounds


def load_config(root: Path) -> LanguageConfig:
    p = LanguagePaths(root).config
    with p.open("rb") as fh:
        return from_dict(LanguageConfig, tomllib.load(fh), str(p))


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


def _nfc(s: str) -> bool:
    return unicodedata.normalize("NFC", s) == s


def _check_register(register: str | None, allowed: list[str], where: str) -> list[str]:
    """A sentence's or example's register: required when the language has
    registers (language.toml), forbidden when it has none."""
    if allowed and register is None:
        return [f"{where}: missing register (one of {allowed})"]
    if register is not None and register not in allowed:
        return [f"{where}: register {register!r} not in language.toml registers {allowed}"]
    return []


def validate_entry(e: Entry, where: str, registers: list[str] | None = None) -> list[str]:
    errs = []
    if e.schema_version != SCHEMA_VERSION:
        errs.append(f"{where}: schema_version {e.schema_version} != {SCHEMA_VERSION}")
    if e.order < 1:
        errs.append(f"{where}: order must be >= 1")
    if not e.form or e.form != e.form.strip() or not _nfc(e.form):
        errs.append(f"{where}: form must be non-empty, trimmed, NFC")
    if e.translit is not None and (not e.translit.strip() or e.translit != e.translit.strip()):
        errs.append(f"{where}: translit must be non-empty and trimmed (omit it if none)")
    if not e.meanings:
        errs.append(f"{where}: at least one meaning required")
    for i, m in enumerate(e.meanings):
        mw = f"{where}.meanings[{i}]"
        if m.pos not in POS_TAGS:
            errs.append(f"{mw}.pos: '{m.pos}' not a UPOS tag")
        for j, s in enumerate(m.sentences):
            sw = f"{mw}.sentences[{j}]"
            errs += _check_text_en(s.text, s.en, sw)
            errs += _check_register(s.register, registers or [], sw)
            for g in s.grammar_notes:
                if not GRAMMAR_ID_RE.match(g):
                    errs.append(f"{sw}.grammar_notes: bad id '{g}'")
            if s.ahead and s.grammar_notes:
                errs.append(f"{sw}: an ahead sentence cannot introduce grammar")
            if s.contributor is not None and (not s.contributor.strip()
                                              or s.contributor != s.contributor.strip()):
                errs.append(f"{sw}.contributor: must be a non-empty, trimmed name (omit it for no credit)")
    return errs


def _check_text_en(text: str, en: str, where: str) -> list[str]:
    errs = []
    if not text.strip() or not en.strip():
        errs.append(f"{where}: text and en must be non-empty")
    if not _nfc(text):
        errs.append(f"{where}.text: not NFC")
    return errs


def _check_header(obj: Any, path: Path, lang: str | None) -> list[str]:
    errs = []
    if obj.schema_version != SCHEMA_VERSION:
        errs.append(f"{path}: schema_version {obj.schema_version} != {SCHEMA_VERSION}")
    if lang and obj.language != lang:
        errs.append(f"{path}: language '{obj.language}' != config '{lang}'")
    return errs


def validate_language(root: Path, repo: Path | None = None, timings: bool = True) -> list[str]:
    """Structural + cross-file consistency of the inputs in ``root`` and the
    outputs in ``repo`` (default: ``root``). Does NOT do the known-words check
    (that is tools/checker). ``timings=False`` skips json/timings/: only for the
    ``contributions`` branch, whose changed entries are re-recorded at release."""
    paths = LanguagePaths(root, repo)
    errs: list[str] = []

    def load(cls, p):
        try:
            return load_json(cls, p)
        except (SchemaError, OSError) as ex:
            errs.append(str(ex))
            return None

    cfg = None
    if paths.config.exists():
        try:
            cfg = load_config(root)
        except (SchemaError, tomllib.TOMLDecodeError) as ex:
            errs.append(f"{paths.config}: {ex}")
    else:
        errs.append(f"{paths.config}: missing")
    lang = cfg.code if cfg else None
    registers = cfg.registers if cfg else []
    if cfg:
        seen_ids = set()
        for b in cfg.books:
            if b.id in seen_ids:
                errs.append(f"{paths.config}: duplicate book id '{b.id}'")
            seen_ids.add(b.id)
            if not 1 <= b.first <= b.last:
                errs.append(f"{paths.config}: book '{b.id}' needs 1 <= first <= last")
            elif b.last - b.first + 1 != BOOK_WORDS:
                errs.append(f"{paths.config}: book '{b.id}' has {b.last - b.first + 1} words; "
                            f"every book has exactly {BOOK_WORDS}")
            if b.last > cfg.word_count:
                errs.append(f"{paths.config}: book '{b.id}' last {b.last} > word_count {cfg.word_count}")

    # Word list
    words = load(WordList, paths.words) if paths.words.exists() else None
    by_order: dict[int, WordListItem] = {}
    if words:
        errs += _check_header(words, paths.words, lang)
        for i, w in enumerate(words.words, 1):
            if w.order != i:
                errs.append(f"{paths.words}: words[{i-1}] has order {w.order}, expected {i}")
            if not _nfc(w.form):
                errs.append(f"{paths.words}: order {w.order} form not NFC")
            if w.register is not None:
                errs += _check_register(w.register, registers, f"{paths.words}: '{w.form}'")
            if w.frequency_rank < 1:
                errs.append(f"{paths.words}: order {w.order} frequency_rank must be >= 1")
            early_ok = cfg and w.form in cfg.reorder_exempt and w.order < w.frequency_rank
            if cfg and not early_ok and abs(w.order - w.frequency_rank) > cfg.max_reorder:
                errs.append(f"{paths.words}: '{w.form}' order {w.order} is "
                            f"{abs(w.order - w.frequency_rank)} from frequency_rank "
                            f"{w.frequency_rank} (max_reorder {cfg.max_reorder})")
            by_order[w.order] = w
        forms = [w.form for w in words.words]
        dups = {f for f in forms if forms.count(f) > 1}
        if dups:
            errs.append(f"{paths.words}: duplicate forms {sorted(dups)[:10]}")
        franks = [w.frequency_rank for w in words.words]
        fdups = {r for r in franks if franks.count(r) > 1}
        if fdups:
            errs.append(f"{paths.words}: duplicate frequency_rank {sorted(fdups)[:10]}")

    # Entries
    introduced: dict[str, list[int]] = {}
    entries: dict[int, Entry] = {}
    if paths.entries_dir.exists():
        for p in sorted(paths.entries_dir.glob("*.json")):
            e = load(Entry, p)
            if e is None:
                continue
            where = str(p)
            errs += validate_entry(e, where, registers)
            if lang and e.language != lang:
                errs.append(f"{where}: language '{e.language}' != config '{lang}'")
            if p.name != f"{stem(e.order, e.form)}.json" or not _nfc(p.name):
                errs.append(f"{where}: filename should be '{stem(e.order, e.form)}.json'")
            if e.order in entries:
                errs.append(f"{where}: duplicate order {e.order}")
            entries[e.order] = e
            w = by_order.get(e.order)
            if words and w is None:
                errs.append(f"{where}: order {e.order} not in words.json")
            elif w is not None:
                if w.form != e.form:
                    errs.append(f"{where}: form '{e.form}' != words.json '{w.form}'")
                if w.base is not None and w.base != e.base:
                    errs.append(f"{where}: base '{e.base}' != words.json '{w.base}'")
            for m in e.meanings:
                for s in m.sentences:
                    for g in s.grammar_notes:
                        introduced.setdefault(g, []).append(e.order)

    # Grammar
    if paths.grammar.exists():
        g = load(Grammar, paths.grammar)
        if g:
            errs += _check_header(g, paths.grammar, lang)
            ids = [c.id for c in g.concepts]
            for dup in {i for i in ids if ids.count(i) > 1}:
                errs.append(f"{paths.grammar}: duplicate id '{dup}'")
            known = set(ids)
            for c in g.concepts:
                cw = f"{paths.grammar}: '{c.id}'"
                if not GRAMMAR_ID_RE.match(c.id):
                    errs.append(f"{paths.grammar}: bad id '{c.id}'")
                for r in c.related:
                    if r not in known:
                        errs.append(f"{cw}.related -> unknown '{r}'")
                if len(c.examples) > MAX_GRAMMAR_EXAMPLES:
                    errs.append(f"{cw}: {len(c.examples)} examples > {MAX_GRAMMAR_EXAMPLES}")
                for j, ex in enumerate(c.examples):
                    errs += _check_text_en(ex.text, ex.en, f"{cw}.examples[{j}]")
                    errs += _check_register(ex.register, registers, f"{cw}.examples[{j}]")
                orders = introduced.get(c.id, [])
                if c.first_entry in entries and orders != [c.first_entry]:
                    errs.append(
                        f"{cw} first_entry={c.first_entry}, but introduced in entries "
                        f"{orders or 'none'} (must be exactly once, there)")
            for gid, orders in introduced.items():
                if gid not in known:
                    errs.append(f"grammar note '{gid}' (entries {orders}) missing from grammar.json")
    elif introduced:
        errs.append(f"{paths.grammar}: missing but entries reference grammar notes")

    # Verbs (appendix). Structure only; tables are exempt from the known-words rule.
    if paths.verbs.exists():
        v = load(Verbs, paths.verbs)
        if v:
            errs += _check_header(v, paths.verbs, lang)
            bases = [x.base for x in v.verbs]
            for dup in {b for b in bases if bases.count(b) > 1}:
                errs.append(f"{paths.verbs}: duplicate verb '{dup}'")
            counts = [x.total_count for x in v.verbs]
            if counts != sorted(counts, reverse=True):
                errs.append(f"{paths.verbs}: verbs not sorted by total_count descending")
            # words.json `base` may be null; the infinitive must then occur as a form,
            # or as the base of some entry meaning.
            list_bases = ({w.base for w in words.words if w.base} | {w.form for w in words.words}
                          | {mn.base for e in entries.values() for mn in e.meanings if mn.base}
                          if words else None)
            counts_of = {w.form: w.count for w in words.words} if words else {}
            for x in v.verbs:
                vw = f"{paths.verbs}: '{x.base}'"
                if not x.base.strip() or not _nfc(x.base):
                    errs.append(f"{vw}: base must be non-empty, NFC")
                if list_bases is not None and x.base not in list_bases:
                    errs.append(f"{vw}: base is neither a form nor a meaning base in words.json/entries")
                split_forms = [c.form for c in x.count_splits]
                for dup in {f for f in split_forms if split_forms.count(f) > 1}:
                    errs.append(f"{vw}.count_splits: duplicate form '{dup}'")
                for c in x.count_splits:
                    if not 0 < c.verb_share < 1:
                        errs.append(f"{vw}.count_splits.{c.form}: verb_share must be strictly between 0 and 1")
                    if counts_of and counts_of.get(c.form) != c.count:
                        errs.append(f"{vw}.count_splits.{c.form}: count {c.count} != words.json "
                                    f"count {counts_of.get(c.form)}")
                if not x.tenses:
                    errs.append(f"{vw}: no tenses")
                tids = [t.tense for t in x.tenses]
                for dup in {t for t in tids if tids.count(t) > 1}:
                    errs.append(f"{vw}: duplicate tense '{dup}'")
                for t in x.tenses:
                    if not GRAMMAR_ID_RE.match(t.tense):
                        errs.append(f"{vw}: bad tense id '{t.tense}'")
                    if not t.forms:
                        errs.append(f"{vw}.{t.tense}: no forms")
                    for person, form in t.forms.items():
                        if not person.strip() or not form.strip() or not _nfc(form):
                            errs.append(f"{vw}.{t.tense}.{person!r}: person and form must be non-empty, NFC")
                        if v.persons and person not in v.persons:
                            errs.append(f"{vw}.{t.tense}: person {person!r} missing from top-level persons")
                    for person, ex in t.examples.items():
                        if person not in t.forms:
                            errs.append(f"{vw}.{t.tense}.examples: {person!r} is not a person in forms")
                        errs += _check_text_en(ex.text, ex.en, f"{vw}.{t.tense}.examples.{person}")
                        errs += _check_register(ex.register, registers, f"{vw}.{t.tense}.examples.{person}")
                for kind, form in x.participles.items():
                    if not form.strip() or not _nfc(form):
                        errs.append(f"{vw}.participles.{kind}: must be non-empty, NFC")

    if timings:
        errs += _validate_timings(paths, entries, lang)
    return errs


# ---------------------------------------------------------------------------
# Line timings (json/timings/, written by tools/timings.py and tools/audio.py)
# ---------------------------------------------------------------------------

TIMINGS_METHODS = ("silence", "generator")   # derived from an existing mp3 / recorded with it


TimingsRow = tuple[str, int | None, str]     # kind, sentence, text


def timings_rows(form: str, sentences: list[tuple[str, str]]) -> list[TimingsRow]:
    """(kind, sentence, text) of an mp3's 1 + 2n lines in playback order: the headword, then
    each (text, en) sentence (0-based over all meanings) in the target language and in
    English. The text is the entry's own string (NFC), not the spoken one, which may leave
    out parenthesised remarks (audio.spoken_text)."""
    rows = [("head", None, form)]
    for i, (text, en) in enumerate(sentences):
        rows += [("target", i, text), ("en", i, en)]
    return [(k, i, unicodedata.normalize("NFC", t)) for k, i, t in rows]


def check_timings(doc: dict, want: list[TimingsRow], digest: str | None = None,
                  duration: float | None = None) -> list[str]:
    """Problems with one timings document, against its entry's lines (`timings_rows`) and, if
    given, its mp3's sha256 and duration. Times are on the mp3's timeline, in order,
    without overlap, inside the duration. A text that differs from the entry means the mp3
    was recorded from another text: the remedy is to re-record the entry."""
    errs = []
    if doc.get("schema_version") != TIMINGS_SCHEMA_VERSION:
        errs.append(f"schema_version {doc.get('schema_version')!r}")
    if doc.get("method") not in TIMINGS_METHODS:
        errs.append(f"method {doc.get('method')!r}")
    if digest is not None and doc.get("audio_sha256") != digest:
        errs.append("audio_sha256 does not match the mp3 (re-recorded? run tools/timings.py again)")
    rows = doc.get("lines") or []
    if len(rows) != len(want):
        errs.append(f"{len(rows)} lines, the entry has {len(want)} (1 + 2n)")
        return errs
    dur = doc.get("duration")
    if not isinstance(dur, (int, float)) or dur <= 0:
        errs.append(f"duration {dur!r}")
        return errs
    if duration is not None and abs(dur - duration) > 0.01:
        errs.append(f"duration {dur} but the mp3 is {duration:.3f} s")
    prev = 0.0
    for i, (r, (kind, sentence, text)) in enumerate(zip(rows, want)):
        if r.get("kind") != kind or r.get("sentence") != sentence:
            errs.append(f"line {i}: {r.get('kind')}/{r.get('sentence')}, expected {kind}/{sentence}")
        if r.get("text") != text:
            errs.append(f"line {i} ({kind}): recorded as {r.get('text')!r}, the entry has {text!r} "
                        "(re-record the entry)")
        a, b = r.get("start"), r.get("end")
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            errs.append(f"line {i}: start/end missing")
            continue
        if a < prev or b <= a or b > dur + 1e-6:
            errs.append(f"line {i}: {a}-{b} not after {prev} and inside 0-{dur}")
        prev = b
    return errs


def _validate_timings(paths: LanguagePaths, entries: dict[int, "Entry"], lang: str | None) -> list[str]:
    """A course without json/timings/ is fine. Once it has one, every mp3 needs its
    timings with a matching hash and the entry's current text, and every timings file its
    mp3."""
    tdir = paths.timings_dir
    if not tdir.exists():
        return []
    errs = []
    by_stem = {stem(e.order, e.form): e for e in entries.values()}
    mp3s = {unicodedata.normalize("NFC", p.stem): p for p in paths.audio_dir.glob("*.mp3")} \
        if paths.audio_dir.exists() else {}
    for st, mp3 in sorted(mp3s.items()):
        t = tdir / f"{st}.json"
        if not t.exists():
            errs.append(f"{t}: missing (json/timings/ exists, so every mp3 needs one)")
            continue
        e = by_stem.get(st)
        if e is None:
            errs.append(f"{t}: no entry {st}.json")
            continue
        try:
            doc = json.loads(t.read_text(encoding="utf-8"))
        except (OSError, ValueError) as ex:
            errs.append(f"{t}: {ex}")
            continue
        digest = hashlib.sha256(mp3.read_bytes()).hexdigest()
        want = timings_rows(e.form, [(s.text, s.en) for m in e.meanings for s in m.sentences])
        problems = check_timings(doc, want, digest)
        if doc.get("order") != e.order:
            problems.append(f"order {doc.get('order')!r} != {e.order}")
        if lang and doc.get("language") != lang:
            problems.append(f"language {doc.get('language')!r} != '{lang}'")
        if doc.get("audio") != f"{st}.mp3":
            problems.append(f"audio {doc.get('audio')!r} != '{st}.mp3'")
        errs += [f"{t}: {x}" for x in problems]
    for t in sorted(tdir.glob("*.json")):
        if unicodedata.normalize("NFC", t.stem) not in mp3s:
            errs.append(f"{t}: no mp3 {t.stem}.mp3")
    return errs


# ---------------------------------------------------------------------------
# JSON Schema export (for editors / external tools; validation above is canonical)
# ---------------------------------------------------------------------------


def json_schema(cls: type) -> dict:
    defs: dict[str, dict] = {}

    def conv(tp: Any) -> dict:
        origin = get_origin(tp)
        if origin is list:
            return {"type": "array", "items": conv(get_args(tp)[0])}
        if origin is dict:
            return {"type": "object", "additionalProperties": conv(get_args(tp)[1])}
        if origin is not None and type(None) in get_args(tp):
            (inner,) = [a for a in get_args(tp) if a is not type(None)]
            return {"anyOf": [conv(inner), {"type": "null"}]}
        if dataclasses.is_dataclass(tp):
            name = tp.__name__
            if name not in defs:
                defs[name] = {}
                hints = get_type_hints(tp)
                req = [f.name for f in dataclasses.fields(tp)
                       if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING]
                defs[name] = {
                    "type": "object",
                    "additionalProperties": False,
                    "required": req,
                    "properties": {f.name: conv(hints[f.name]) for f in dataclasses.fields(tp)},
                }
            return {"$ref": f"#/$defs/{name}"}
        return {int: {"type": "integer"}, float: {"type": "number"}, str: {"type": "string"},
            bool: {"type": "boolean"}}[tp]

    root = conv(cls)
    if "Meaning" in defs:
        defs["Meaning"]["properties"]["pos"] = {"enum": sorted(POS_TAGS)}
    if "GrammarConcept" in defs:
        defs["GrammarConcept"]["properties"]["examples"]["maxItems"] = MAX_GRAMMAR_EXAMPLES
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", **root, "$defs": defs}


def main(argv: list[str]) -> int:
    if argv[:1] == ["validate"] and len(argv) in (2, 4) and (len(argv) == 2 or argv[2] == "--repo"):
        errs = validate_language(Path(argv[1]), Path(argv[3]) if len(argv) == 4 else None)
        for e in errs:
            print(e, file=sys.stderr)
        print(f"{len(errs)} error(s)", file=sys.stderr)
        return 1 if errs else 0
    if len(argv) >= 1 and argv[0] == "jsonschema":
        cls = {"entry": Entry, "words": WordList, "grammar": Grammar, "verbs": Verbs}[argv[1] if len(argv) > 1 else "entry"]
        print(json.dumps(json_schema(cls), indent=2))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
