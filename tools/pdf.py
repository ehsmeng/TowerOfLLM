"""Render a language's course book to PDF with Typst.

Python loads and checks the JSON data, flattens it into one book model
(``cache/pdf/<lang>-<book>.json``), and ``tools/book.typ`` lays it out. The
template is language-neutral: every name, title and path comes from
``<lang>/language.toml`` (see ``[[books]]``) or from the data itself.

The data (words.json, entries, grammar.json, verbs.json) is read from the
language repo given as ``--repo``, and the PDF is written to its root. A full
book at its default path is committed there (pushed with ``--push``); pilots
(``--to``) and ``--out`` files are not.

    python -m tools.pdf german --repo ../TowerOfLLM-German                    # every book in language.toml
    python -m tools.pdf german --repo ../TowerOfLLM-German --book 251-500     # one book
    python -m tools.pdf german --repo ../TowerOfLLM-German --to 100           # pilot: the book with word 100, cut there
    python -m tools.pdf german --repo ../TowerOfLLM-German --to 100 --out x.pdf
    python -m tools.pdf french --repo ../TowerOfLLM-French --book 1-250 --out /tmp/fr.pdf  # full book, not committed

Every book covers exactly 250 words (``tools.schema validate`` checks it).
Grammar concepts are numbered through the whole course, not per book, so a
later book's § marks and "see also" lines can point into an earlier one. The
verb appendix is printed in every book.

What is printed:
- every sentence and grammar example with its translation, plus its `review`
  comment right after it (not in the verb appendix: verb reviews are acted on
  by ``tools.verbs`` and never printed);
- reviewer flags that only exist in `notes` (entry, meaning and concept level,
  marked ``REVIEW <severity>: ...``), printed the same way;
- each grammar concept once, on the page of its `first_entry`;
- under an `ahead` sentence, the forms it borrows from later in the course,
  with their learning numbers (computed by ``tools.checker.Vocabulary.later``);
- `notes` text is otherwise never printed.

Typography is done in the book model, not in the data:
- straight quotes and apostrophes become typographic ones in every display
  string, word forms included (``j'ai`` -> ``j’ai``);
- a language may define ``typeset_text(text)`` in its ``wordlist.py`` for its own
  spacing rules. French makes the space before ``? ! ;`` a narrow no-break
  space and the one before ``:`` and inside ``« »`` a no-break space, so a
  line never starts with ``?``. It runs on sentences, examples, grammar titles
  and explanations (which quote target-language text), never on translations;
- both indexes sort with diacritics and ligatures folded (é -> e,
  œ -> oe, ß -> ss; Hebrew niqqud is dropped the same way). A letter that the
  language counts as its own goes in ``INDEX_LETTERS`` in ``wordlist.py``, with the
  letter it follows: Spanish ``{"ñ": "n"}`` gives antes, año. The model then has
  ``language.index_letters``, for the headings of the word index;
- ``HYPHENATE = False`` in ``wordlist.py`` (default ``True``; Spanish) puts
  ``language.hyphenate: false`` in the model: sentences, examples and their
  translations then break only between words. Explanations still hyphenate.

Right-to-left languages: ``DIRECTION = "rtl"`` in ``wordlist.py`` (default
``"ltr"``) puts ``language.dir`` in the model. The book stays an English
left-to-right book; the template sets target-language text right to left,
swaps the target | English columns (target text flush right) and isolates
target words quoted inside English lines. An entry's ``translit`` is printed
under its headword. Both keys are left out of the model when unset, so LTR
book models are unchanged.

How to read the script: a language with ``<lang>/script.toml`` (Hebrew, Korean) gets
it in the model as ``script``, printed before the word pages as tables of
signs, names, sounds and example words (a course word in the book's range
gets its number). Other books get no key. A section with ``handwriting``
(a font family in ``fonts/``; Hebrew consonants) adds ``hand`` to each row:
the sign without its points, printed in that font beside the printed sign.

Sound-change boxes: a language with ``<lang>/sounds.toml`` (Korean) and a
``sound_rules(text)`` hook in ``wordlist.py`` gets each rule as a box on the
first entry, up to the file's ``detect_until``, whose headword or sentences
show it; the hook finds the rules by spelling and names the word that shows
each, which the box prints (with that form's headword romanization when it is
a course word). A rule with ``entry`` in the file is placed there by hand.
Placement is computed at every render, so adding sentences moves the boxes;
the render prints where each rule landed and which never showed. The boxes go
in the model as an entry's ``sounds``, only on entries that have one.

Speech registers: a language with ``registers`` in ``language.toml`` (Korean:
casual, polite) gets them in the model as ``language.registers`` and as
``register`` on every sentence and grammar example; the template names any
register but the first, in grey, after the English. Languages without
registers get neither key.

The verb appendix needs ``json/verbs.json``. Without it the book falls back to
the illustrative ``docs/example/<lang>/json/verbs.json`` (German) and, without
that either, has no appendix (``appendix: null``; Korean), with a warning.

Problems that make the book wrong (missing entries, a concept introduced
outside the range it is referenced from) fail loud; softer inconsistencies are
printed as warnings and also listed in the book model's ``warnings``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from tools.checker import Vocabulary
from tools.frequency import load_language_module
from tools.repo import add_repo_args, check_push, commit, push, require_repo
from tools.schema import (Book, Entry, Grammar, GrammarConcept, LanguageConfig, LanguagePaths,
                          SchemaError, Sounds, Verbs, WordList, load_config, load_json, load_script,
                          load_sounds)

REPO = Path(__file__).resolve().parent.parent
TEMPLATE = Path(__file__).resolve().parent / "book.typ"
FONTS = REPO / "fonts"
CACHE = REPO / "cache" / "pdf"
APPENDIX_VERBS = 20

REVIEW_RE = re.compile(r"^REVIEW\s+(\w+)\s*:\s*(.+)$", re.S)
MODEL_RE = re.compile(r"generated by ([\w.\-]+)")


class BookError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def review_flags(notes: str | None) -> list[str]:
    """Reviewer flags hidden in a `notes` string ('... | REVIEW warning: text | ...')."""
    if not notes:
        return []
    out = []
    for part in notes.split(" | "):
        m = REVIEW_RE.match(part.strip())
        if m:
            sev, text = m.group(1).lower(), m.group(2).strip()
            out.append(text if sev == "warning" else f"({sev}) {text}")
    return out


SMART_KEYS = {"text", "en", "review", "explanation", "title", "subtitle", "gloss",
              "translation", "morph", "label", "form", "base", "intro", "sound"}
# Strings that hold (or quote) target-language text: the language's own
# `typeset_text` hook runs on these. Translations (`en`, `gloss`, ...) are not.
TARGET_KEYS = {"text", "explanation", "title"}
OPEN_CTX = r"(^|[\s(\[{\u2014\u2013/-])"
# Hebrew writes geresh and gershayim as ASCII ' and " (ג'ינס, צה"ל); between two
# Hebrew-script characters they become \u05f3 and \u05f4, not English quotes.
HEBREW_MARK_RE = re.compile(r"(?<=[\u0590-\u05ff])(['\"])(?=[\u0590-\u05ff])")


def smart_quotes(s: str) -> str:
    """Straight quotes -> typographic: 'x' -> \u2018x\u2019, isn't -> isn\u2019t, "x" -> \u201cx\u201d.
    Between Hebrew letters they are geresh and gershayim instead."""
    s = HEBREW_MARK_RE.sub(lambda m: "\u05f3" if m.group(1) == "'" else "\u05f4", s)
    s = re.sub(OPEN_CTX + "'", "\\1\u2018", s).replace("'", "\u2019")
    s = re.sub(OPEN_CTX + '"', "\\1\u201c", s).replace('"', "\u201d")
    return s


def typeset_strings(obj, key: str | None = None, hook=None):
    """Typeset the display strings of the book model (not ids or paths): smart_quotes on
    all of them, and the language's `typeset_text` hook on target-language ones."""
    if isinstance(obj, dict):
        if key == "participles":                      # {"past": "été"}: every value is a form
            return {k: typeset_strings(v, "form", hook) for k, v in obj.items()}
        return {k: typeset_strings(v, k, hook) for k, v in obj.items()}
    if isinstance(obj, list):
        return [typeset_strings(v, key, hook) for v in obj]
    if isinstance(obj, str) and key == "translit":    # ayin/aleph mark, never an opening quote
        return obj.replace("'", "\u2019")
    if isinstance(obj, str) and key in SMART_KEYS:
        if hook and key in TARGET_KEYS:
            obj = hook(obj)
        return smart_quotes(obj)
    return obj


AFTER_LETTER = "\U0010ffff"     # sorts after every letter: "n" + this is a letter after n
LIGATURES = {"ß": "ss", "œ": "oe", "Œ": "Oe", "æ": "ae", "Æ": "Ae"}


def sort_key(form: str, own_letters: dict[str, str] | None = None) -> tuple[str, str]:
    """Alphabetical index key: punctuation dropped, diacritics and ligatures folded
    (ä→a, ß→ss, œ→oe, æ→ae), then exact form. ``own_letters`` (``INDEX_LETTERS``)
    are not folded: each sorts right after the letter it maps to (Spanish ñ after n)."""
    key = unicodedata.normalize("NFC", form)
    for letter, after in (own_letters or {}).items():
        key = key.replace(letter, after + AFTER_LETTER).replace(letter.upper(), after + AFTER_LETTER)
    for lig, plain in LIGATURES.items():
        key = key.replace(lig, plain)
    folded = unicodedata.normalize("NFD", key)
    folded = "".join(c for c in folded if not unicodedata.combining(c))
    letters = "".join(c for c in folded if c.isalnum() or c in (" ", AFTER_LETTER)).strip()
    return (letters.casefold(), form)


def handwritten(sign: str) -> str:
    """A script sign as written by hand: combining marks (Hebrew dagesh, shin
    dot, niqqud) left out, since handwriting omits them: בּ and ב are written alike."""
    return "".join(c for c in unicodedata.normalize("NFD", sign)
                   if unicodedata.category(c) != "Mn")


def pick_books(cfg: LanguageConfig, book_id: str | None, to: int | None) -> list[Book]:
    """The books a run renders: the named one, the one a pilot is cut from, or all."""
    first = pick_book(cfg, book_id)      # fails loud on an unknown id or no books
    if book_id is not None:
        return [first]
    if to is None:
        return cfg.books
    for b in cfg.books:
        if b.first <= to <= b.last:
            return [b]
    raise BookError(f"no book in language.toml has word {to}")


def pick_book(cfg: LanguageConfig, book_id: str | None) -> Book:
    if not cfg.books:
        raise BookError("language.toml has no [[books]] table")
    if book_id is None:
        return cfg.books[0]
    for b in cfg.books:
        if b.id == book_id:
            return b
    raise BookError(f"no book '{book_id}' in language.toml (have: {', '.join(b.id for b in cfg.books)})")


# ---------------------------------------------------------------------------
# Book model
# ---------------------------------------------------------------------------


@dataclass
class Model:
    warnings: list[str] = field(default_factory=list)

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)


def _example(text: str, en: str, review: str | None, register: str | None = None) -> dict:
    return {"text": text, "en": en, "review": [review] if review else [],
            **({"register": register} if register else {})}


def verb_row(person: str, form: str, tense, persons: dict[str, str]) -> dict:
    ex = tense.examples.get(person)
    return {"person": person, "person_en": persons.get(person), "form": form,
            "example": {"text": ex.text, "en": ex.en} if ex else None}  # verb reviews are acted on, never printed


def place_sounds(sounds: Sounds, paths: LanguagePaths, words: WordList, lang,
                 entries: list[Entry], first: int, last: int) -> dict[int, list[dict]]:
    """Sound boxes by entry number, in sounds.toml order: each rule on the first
    entry up to ``detect_until`` (counted from entry 1, whatever the book's
    range) where the ``sound_rules`` hook finds it, or on its hand-set ``entry``.
    Prints where each rule landed and which never showed."""
    hook = getattr(lang, "sound_rules", None)
    if hook is None:
        raise BookError(f"{paths.sounds} needs a sound_rules(text) hook in {paths.wordlist}")
    known = getattr(lang, "SOUND_RULES", None)
    if known is not None:
        unknown = [r.id for r in sounds.rules if r.entry is None and r.id not in known]
        if unknown:
            raise BookError(f"{paths.sounds}: rules the sound_rules hook can't find and no "
                            f"`entry` places: {', '.join(unknown)}")
    rules = {r.id: r for r in sounds.rules}
    by_order = {w.order: w for w in words.words}
    loaded = {e.order: e for e in entries}       # the book's own, already read

    def load(n: int) -> Entry | None:
        if n in loaded:
            return loaded[n]
        w = by_order.get(n)
        return load_json(Entry, paths.entry(n, w.form)) if w and paths.entry(n, w.form).exists() else None

    searched = {n: load(n) for n in range(1, sounds.detect_until + 1)}
    if gaps := [n for n, e in searched.items() if e is None]:
        print(f"sound: entries not written yet, not searched: {gaps[0]}-{gaps[-1]}"
              if gaps == list(range(gaps[0], gaps[-1] + 1)) else
              f"sound: entries not written yet, not searched: {gaps}", file=sys.stderr)
    # a course word showing a rule is romanized from its own headword, wherever it is
    translit: dict[str, str] = {}
    for e in [e for e in searched.values() if e] + entries:
        if e.translit:
            translit.setdefault(e.form, e.translit)
    found: dict[str, tuple[int, str]] = {}
    for n, e in searched.items():
        if e is None:
            continue
        hits: dict[str, list[str]] = {}
        for text in [e.form] + [s.text for mn in e.meanings for s in mn.sentences]:
            for rid, word in hook(text):
                hits.setdefault(rid, []).append(word)
        for rid, ws in hits.items():
            if rid in rules and rules[rid].entry is None and rid not in found:
                found[rid] = (n, next((x for x in ws if x in translit), ws[0]))
    out: dict[int, list[dict]] = {}
    for r in sounds.rules:
        if r.entry is not None:
            at, word = r.entry, None
            print(f"sound: {r.id} -> {at} (placed by hand)", file=sys.stderr)
        elif r.id in found:
            at, word = found[r.id]
            print(f"sound: {r.id} -> {at} ({word})", file=sys.stderr)
        else:
            continue
        if first <= at <= last:
            out.setdefault(at, []).append({
                "id": r.id, "label": sounds.label, "title": r.title,
                "explanation": r.explanation, "example": r.example, "translit": r.translit,
                "word": word, "word_translit": translit.get(word) if word else None})
    never = [r.id for r in sounds.rules if r.entry is None and r.id not in found]
    if never:
        print(f"sound: not shown in entries 1-{sounds.detect_until}, no box: "
              f"{', '.join(never)}", file=sys.stderr)
    return out


def build_model(root: Path, book: Book, to: int | None = None, repo: Path | None = None) -> dict:
    """Load, check and flatten everything the template needs into plain JSON.
    ``root`` is the hub input directory, ``repo`` the output repo (default ``root``)."""
    paths = LanguagePaths(root, repo)
    cfg = load_config(root)
    words = load_json(WordList, paths.words)
    grammar = load_json(Grammar, paths.grammar)
    lang = load_language_module(root) if paths.wordlist.exists() else None
    vocab = Vocabulary.for_language(words, lang)
    direction = getattr(lang, "DIRECTION", "ltr")
    if direction not in ("ltr", "rtl"):
        raise BookError(f"DIRECTION must be 'ltr' or 'rtl', not {direction!r}")
    own_letters = getattr(lang, "INDEX_LETTERS", {})
    hyphenate = getattr(lang, "HYPHENATE", True)
    m = Model()
    # a sentence's speech register goes in the model only for a language that has
    # them (language.toml `registers`), so other book models stay as they were
    registered = bool(cfg.registers)

    first = book.first
    last = min(book.last, to) if to else book.last
    if last < first:
        raise BookError(f"range {first}-{last} is empty")
    pilot = last < book.last

    by_order = {w.order: w for w in words.words}
    entries: list[Entry] = []
    missing = []
    for n in range(first, last + 1):
        w = by_order.get(n)
        if w is None:
            raise BookError(f"words.json has no order {n}")
        p = paths.entry(n, w.form)
        if not p.exists():
            missing.append(p.name)
            continue
        entries.append(load_json(Entry, p))
    if missing:
        more = f" (+{len(missing) - 5} more)" if len(missing) > 5 else ""
        raise BookError(f"{len(missing)} entries missing in {first}-{last}: "
                        f"{', '.join(missing[:5])}{more}. Use --to to render a shorter range.")

    # --- grammar: number concepts, pick those introduced in range, check references ---
    concepts: dict[str, GrammarConcept] = {c.id: c for c in grammar.concepts}
    in_range = [c for c in grammar.concepts if first <= c.first_entry <= last]
    in_range.sort(key=lambda c: (c.first_entry, grammar.concepts.index(c)))
    # numbered through the course, so a number means the same concept in every book
    number = {c.id: i for i, c in enumerate(sorted(grammar.concepts, key=lambda c: c.first_entry), 1)}
    tagged_at: dict[str, list[int]] = {}
    for e in entries:
        for mn in e.meanings:
            for s in mn.sentences:
                for g in s.grammar_notes:
                    if g not in concepts:
                        raise BookError(f"entry {e.order} '{e.form}': unknown grammar id '{g}'")
                    tagged_at.setdefault(g, []).append(e.order)
    for c in in_range:
        at = tagged_at.get(c.id, [])
        if not at:
            m.warn(f"§{number[c.id]} {c.id}: introduced on {c.first_entry} but no sentence carries it")
        elif c.first_entry not in at:
            m.warn(f"§{number[c.id]} {c.id}: first_entry {c.first_entry}, but tagged on {sorted(set(at))}")
    for g, at in tagged_at.items():
        c = concepts[g]
        if c.first_entry < first and min(at) >= first:
            pass  # introduced in an earlier book: fine, its number is course-wide
        elif c.first_entry > last:
            m.warn(f"{g}: tagged on {sorted(set(at))} but first_entry {c.first_entry} is after this range")

    def concept_ref(cid: str) -> dict:
        c = concepts.get(cid)
        if c is None:
            m.warn(f"related id '{cid}' not in grammar.json")
            return {"id": cid, "title": cid, "number": None, "entry": None}
        return {"id": cid, "title": c.title, "number": number[cid], "entry": c.first_entry}

    def concept_model(c: GrammarConcept) -> dict:
        return {
            "id": c.id, "number": number[c.id], "title": c.title,
            "explanation": c.explanation, "entry": c.first_entry,
            "examples": [_example(x.text, x.en, x.review, x.register if registered else None)
                         for x in c.examples],
            "related": [concept_ref(r) for r in c.related],
            "review": review_flags(c.notes),
        }

    # --- entries ---
    by_entry: dict[int, list[dict]] = {}
    for c in in_range:
        by_entry.setdefault(c.first_entry, []).append(concept_model(c))

    models: set[str] = set()
    out_entries = []
    n_sent = n_rev = n_ahead = 0
    contributors: Counter[str] = Counter()
    for e in entries:
        sent_notes = [s.notes for mn in e.meanings for s in mn.sentences]
        for notes in [e.notes] + [mn.notes for mn in e.meanings] + sent_notes:
            models.update(MODEL_RE.findall(notes or ""))
        w = by_order[e.order]
        meanings = []
        for mn in e.meanings:
            sents = []
            for s in mn.sentences:
                later = [{"form": f, "order": o} for f, o in vocab.later(s.text, e.order, lang)]
                if s.ahead and not later:
                    m.warn(f"entry {e.order} '{e.form}': ahead sentence {s.text!r} uses no later word")
                n_ahead += s.ahead
                if s.contributor:
                    contributors[s.contributor] += 1
                sents.append({
                    "text": s.text, "en": s.en,
                    **({"register": s.register} if registered and s.register else {}),
                    "grammar": [number[g] for g in s.grammar_notes],
                    "review": [s.review] if s.review else [],
                    "ahead": later if s.ahead else [],
                })
                n_sent += 1
                n_rev += bool(s.review)
            if not sents:
                m.warn(f"entry {e.order} '{e.form}' meaning '{mn.gloss}': no sentences "
                       f"(run tools.generate --fill-ahead)")
            meanings.append({"gloss": mn.gloss, "base": mn.base, "pos": mn.pos,
                             "morph": mn.morph, "sentences": sents,
                             "review": review_flags(mn.notes)})
        out_entries.append({
            "order": e.order, "form": e.form, "base": e.base, "translation": e.translation,
            **({"translit": e.translit} if e.translit else {}),
            "frequency_rank": w.frequency_rank, "count": f"{w.count:,}",
            "review": review_flags(e.notes), "meanings": meanings,
            "grammar": by_entry.get(e.order, []),
        })

    # --- appendix: verbs (none for a language without verbs.json, e.g. Korean) ---
    verbs_path, illustrative = paths.verbs, False
    if not verbs_path.exists():
        example = REPO / "docs" / "example" / root.name / "json" / "verbs.json"
        if example.exists():
            m.warn(f"{verbs_path} missing: appendix uses illustrative "
                   f"{example.relative_to(REPO)}")
            verbs_path, illustrative = example, True
        else:
            m.warn(f"{verbs_path} missing: the book has no verb appendix")
            verbs_path = None
    appendix = None
    if verbs_path is not None:
        verbs = load_json(Verbs, verbs_path)
        top = sorted(verbs.verbs, key=lambda v: -v.total_count)[:APPENDIX_VERBS]
        appendix = {
            "illustrative": illustrative, "wanted": APPENDIX_VERBS,
            "verbs": [{"base": v.base, "translation": v.translation, "participles": v.participles,
                       "tenses": [{"label": t.label, "forms": [verb_row(k, f, t, verbs.persons)
                                                                 for k, f in t.forms.items()]}
                                  for t in v.tenses]} for v in top],
        }

    # --- sound-change boxes (optional <lang>/sounds.toml, Korean): only on entries with one ---
    sounds = load_sounds(root)
    if sounds is not None:
        boxes = place_sounds(sounds, paths, words, lang, entries, first, last)
        for oe in out_entries:
            if oe["order"] in boxes:
                oe["sounds"] = boxes[oe["order"]]

    index = sorted(({"form": e.form, "order": e.order, "translation": e.translation}
                    for e in entries), key=lambda x: sort_key(x["form"], own_letters))
    gindex = sorted(({"title": c.title, "number": number[c.id], "entry": c.first_entry}
                     for c in in_range), key=lambda x: sort_key(x["title"], own_letters))

    # --- how to read the script (optional <lang>/script.toml): before the word pages ---
    script = load_script(root)
    script_model = None
    if script is not None:
        order_of = {w.form: w.order for w in words.words}
        script_model = {"title": script.title, "intro": script.intro, "sections": [
            {"title": sec.title, "intro": sec.intro,
             # only with a handwriting font: other sections stay as they were
             **({"handwriting": sec.handwriting} if sec.handwriting else {}),
             "rows": [
                {"sign": r.sign, "name": r.name, "sound": r.sound, "example": r.example,
                 "translit": r.translit,
                 **({"hand": handwritten(r.sign)} if sec.handwriting else {}),
                 # a course word in this book gets its number, as in the index
                 "order": o if (o := order_of.get(r.example)) and first <= o <= last else None}
                for r in sec.rows]}
            for sec in script.sections]}

    for w_ in m.warnings:
        print(f"warning: {w_}", file=sys.stderr)

    return typeset_strings(hook=getattr(lang, "typeset_text", None), obj={
        "language": {"code": cfg.code, "name": cfg.name, "native_name": cfg.native_name,
                     "source": cfg.source, "source_url": cfg.source_url,
                     # only when rtl: LTR book models stay as they were
                     **({"dir": direction} if direction != "ltr" else {}),
                     # likewise only for a language that sets them (Spanish)
                     **({"index_letters": [c.upper() for c in own_letters]} if own_letters else {}),
                     **({"hyphenate": False} if not hyphenate else {}),
                     **({"registers": cfg.registers} if registered else {})},
        "book": {"id": book.id, "title": book.title, "subtitle": book.subtitle,
                 "first": first, "last": last, "planned_last": book.last, "pilot": pilot},
        "built": date.today().isoformat(),
        # only with a script.toml (Hebrew): other book models stay as they were
        **({"script": script_model} if script_model else {}),
        "models": sorted(models),
        # names only, most sentences first: the book thanks readers but never
        # says how to contribute (that lives on GitHub and can be switched off)
        "contributors": [n for n, _ in sorted(contributors.items(),
                                              key=lambda kv: (-kv[1], kv[0].casefold()))],
        "stats": {"entries": len(entries), "sentences": n_sent, "concepts": len(in_range),
                  "reviews": n_rev, "ahead": n_ahead},
        "entries": out_entries,
        "appendix": appendix,
        "index": index,
        "grammar_index": gindex,
        "warnings": m.warnings,
    })


# ---------------------------------------------------------------------------
# Compile
# ---------------------------------------------------------------------------


def default_out(repo: Path, book: Book, model: dict) -> Path:
    b = model["book"]
    suffix = f" (pilot {b['first']}-{b['last']})" if b["pilot"] else ""
    return repo / f"{book.file}{suffix}.pdf"


def compile_pdf(model: dict, out: Path) -> None:
    try:
        import typst
    except ImportError as e:
        raise BookError("the 'typst' package is missing: uv pip install -r requirements.txt") from e
    CACHE.mkdir(parents=True, exist_ok=True)
    data = CACHE / f"{model['language']['code']}-{model['book']['id']}.json"
    data.write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
    try:
        pdf, warnings = typst.compile_with_warnings(
            str(TEMPLATE), root=str(REPO), font_paths=[str(FONTS)], ignore_system_fonts=True,
            sys_inputs={"data": "/" + data.relative_to(REPO).as_posix()})
    except typst.TypstError as e:
        hints = "".join(f"\n  hint: {h}" for h in (getattr(e, "hints", None) or []))
        raise BookError(f"typst: {e}{hints}") from e
    for w in warnings:
        print(f"typst warning: {w}", file=sys.stderr)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(pdf)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("language", help="language input directory in this hub, e.g. german")
    add_repo_args(ap, push=True)
    ap.add_argument("--book", help="book id from language.toml [[books]] (default: all, or with --to the one with that word)")
    ap.add_argument("--to", type=int, help="cut the book's range at this order (pilot)")
    ap.add_argument("--out", type=Path, help="output PDF (default: <repo>/<file>.pdf)")
    args = ap.parse_args(argv)
    root = (REPO / args.language) if not Path(args.language).is_absolute() else Path(args.language)
    publish = not args.out and not args.to   # only a full book at its default path is committed
    repo = require_repo(args.repo, git_checkout=publish)
    if publish and args.push:
        check_push(repo)
    built: list[tuple[Path, Book, int]] = []
    try:
        books = pick_books(load_config(root), args.book, args.to)
        if args.out and len(books) > 1:
            raise BookError(f"--out takes one book: add --book ({', '.join(b.id for b in books)})")
        for book in books:
            model = build_model(root, book, args.to, repo)
            out = args.out or default_out(repo, book, model)
            compile_pdf(model, out)
            s = model["stats"]
            print(f"{out}: {s['entries']} entries, {s['sentences']} sentences, "
                  f"{s['concepts']} concepts, {len(model['warnings'])} warning(s)")
            built.append((out, book, s["entries"]))
    except (BookError, SchemaError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if publish:
        subject = (f"Book: {built[0][1].title} ({built[0][2]} entries)" if len(built) == 1 else
                   f"Books: {', '.join(b.id for _, b, _ in built)}")
        if commit(repo, [out for out, _, _ in built], f"{subject}\n\nRendered by tools/pdf.py."):
            print("committed " + ", ".join(str(out.relative_to(repo)) for out, _, _ in built))
        if args.push and not push(repo):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
