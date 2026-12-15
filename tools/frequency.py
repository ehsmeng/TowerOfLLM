"""Build a language's ranked word-form list (``json/words.json`` in the language
repo given as ``--repo``) from a sentence corpus. Language-neutral; the language plugs in through a small module
``<lang>/wordlist.py`` (see ``german/wordlist.py``) that defines:

    EXPORT_URL: str                       # corpus download; by default a Tatoeba-style TSV
                                          # export (id \\t lang \\t text), .bz2
    modernize(token: str) -> str          # spelling normalization (e.g. daß -> dass)
    split_clitics(token: str) -> list[str]  # e.g. "geht's" -> ["geht", "es"]
    is_excluded(form: str) -> bool        # proper names and other non-vocabulary

and may define (all optional; the defaults fit a cased Latin-script language):

    SHORT_WORDS: set[str]                 # one-letter forms that are words (French "a", "à", "y")
    SHARED: dict[str, tuple[str, ...]]    # placeholder token -> forms it counts toward,
                                          # e.g. French "l'" -> ("le", "la"); see step 4b
    SCRIPT: str = "LATIN"                 # Unicode script name every letter of a form must carry
    TOKEN_RE: re.Pattern                  # tokenizer (default: letters with internal - ' ’)
    read_corpus(path: Path) -> Iterator[tuple[int, str]]
                                          # (id, NFC text) pairs from the download, for a
                                          # corpus that is not a Tatoeba TSV (Korean: subtitles)
    DEDUPE: bool = True                   # False keeps repeated sentences (step 2)
    preprocess(texts: Iterable[str]) -> Iterable[str]
                                          # rewrite the sentences kept by step 2 before
                                          # tokenizing (Hebrew: add niqqud, mark prefixes;
                                          # Korean: put spaces between forms). A list, or
                                          # an iterator with DEDUPE = False
    registers(counts: dict[str, int]) -> dict[str, str]
                                          # form -> register for the ranked forms that have
                                          # one (values from language.toml `registers`);
                                          # called after counting
    NOTES: str                            # extra sentence(s) for the words.json `notes`
    DIRECTION: str = "ltr"                # writing direction ("rtl" for Hebrew); read by
                                          # the book/audio tools, not here
    INDEX_LETTERS: dict[str, str] = {}    # letters the book's indexes file on their own,
                                          # after the given letter (Spanish {"ñ": "n"});
                                          # read by tools.pdf
    HYPHENATE: bool = True                # False: the book never splits a word in a
                                          # sentence or its translation; read by tools.pdf

Pipeline (each step is documented in the words.json `notes` it writes):

1. Download the export into ``cache/`` (gitignored); record date + sha256.
2. NFC-normalize; drop near-duplicate sentences (same text after lowercasing and
   removing everything except letters), keeping the first by sentence id
   (``DEDUPE = False`` skips this: in dialogue a repeated line is real use).
   Then ``preprocess`` (if defined) rewrites the kept sentences.
3. Tokenize with ``TOKEN_RE``: by default runs of letters with internal
   hyphens/apostrophes. Digits and punctuation are never part of a token.
   Tokens must have all letters in ``SCRIPT`` and at least 2 letters (combining
   marks such as niqqud are not letters), except ``SHORT_WORDS`` and ``SHARED``
   placeholders.
4. Case folding (a no-op for a script without case). A token is *ambiguous* when it opens the sentence or follows
   . ! ? : ; or an opening quote/dash, because a capital there says nothing.
   Unambiguous tokens are counted as written. Each capitalized ambiguous token is
   split between its capitalized and lowercased form in proportion to how often
   each appears unambiguously (``Sie``/``sie``, ``Essen``/``essen``); if neither
   appears unambiguously it goes to the lowercased form. Counts are rounded to
   integers at the end. A one-letter capital (French "À", "A") counts as
   capitalized here.
4b. Shared placeholders: each ``SHARED`` placeholder's count is split between
   its target forms in proportion to their counts after step 4 (equally if all
   are zero), then dropped.
5. Drop excluded forms, rank by count descending, ties alphabetically
   (casefolded, then exact form), and keep the top ``word_count`` forms.
6. Learning order: ``<lang>/order.txt`` (optional) lists forms in learning
   order from position 1; a line ``@N`` puts the next form at position N.
   Unlisted positions are filled by the remaining forms in frequency order.
   Without the file, ``order == frequency_rank``. The max_reorder limit is
   checked by ``tools.schema`` validation, not here.

Inputs (``order.txt``, ``wordlist.py``, ``names.txt``, ``language.toml``) live
in the hub's ``<lang>/``; the output goes to the language repo, and is
committed there (pushed with ``--push``).

CLI:
    python -m tools.frequency german --repo ../TowerOfLLM-German            # uses cached download if present
    python -m tools.frequency german --repo ../TowerOfLLM-German --refresh  # re-download the export
"""

from __future__ import annotations

import argparse
import bz2
import datetime as dt
import hashlib
import importlib.util
import json
import re
import sys
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Iterable, Iterator

from tools.repo import add_repo_args, commit, push, require_repo
from tools.schema import (SCHEMA_VERSION, LanguagePaths, WordList, WordListItem,
                          dump_json, load_config, validate_language)

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "cache"

TOKEN_RE = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
# A capital after any of these (or at sentence start) carries no information.
AMBIGUOUS_GAP_RE = re.compile(r"[.!?:;„“”\"«»‹›‚‘–—(\[]")


# ---------------------------------------------------------------------------
# Download / read
# ---------------------------------------------------------------------------


@dataclass
class Download:
    path: Path
    url: str
    sha256: str
    date: str  # ISO date the file was downloaded


def fetch(url: str, refresh: bool = False) -> Download:
    """Download `url` into cache/ unless already there. A sidecar .meta.json
    records the download date, so a cached file keeps its original date."""
    CACHE.mkdir(exist_ok=True)
    path = CACHE / url.rsplit("/", 1)[-1]
    meta = path.with_name(path.name + ".meta.json")
    if refresh or not path.exists() or not meta.exists():
        tmp = path.with_name(path.name + ".part")
        print(f"downloading {url}", file=sys.stderr)
        with urllib.request.urlopen(url) as r, tmp.open("wb") as fh:
            while chunk := r.read(1 << 20):
                fh.write(chunk)
        tmp.replace(path)
        meta.write_text(json.dumps({"url": url, "date": dt.date.today().isoformat()}) + "\n")
    info = json.loads(meta.read_text())
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    return Download(path, info["url"], sha, info["date"])


def read_tatoeba(path: Path) -> Iterator[tuple[int, str]]:
    """Yield (sentence id, NFC text) from a Tatoeba per-language TSV(.bz2) export."""
    opener = bz2.open if path.suffix == ".bz2" else open
    with opener(path, "rt", encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 3:
                raise ValueError(f"{path}:{n}: expected 3 tab-separated fields, got {len(parts)}")
            yield int(parts[0]), unicodedata.normalize("NFC", parts[2])


def dedupe(sentences: Iterable[tuple[int, str]]) -> tuple[list[str], int]:
    """Drop sentences equal to an earlier one (by id) after lowercasing and
    keeping only letters. Returns (kept texts, number dropped)."""
    seen: set[str] = set()
    kept: list[str] = []
    dropped = 0
    for _, text in sorted(sentences):
        key = "".join(ch for ch in text.casefold() if ch.isalpha())
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        kept.append(text)
    return kept, dropped


# ---------------------------------------------------------------------------
# Counting
# ---------------------------------------------------------------------------


def _is_word(tok: str, lang: ModuleType | None = None) -> bool:
    if lang is not None and tok in getattr(lang, "SHARED", {}):
        return True
    letters = [ch for ch in tok if ch.isalpha()]
    if len(letters) < 2 and (lang is None or _lower_first(tok) not in getattr(lang, "SHORT_WORDS", ())):
        return False
    script = getattr(lang, "SCRIPT", "LATIN")
    return bool(letters) and all(script in unicodedata.name(ch, "") for ch in letters)


def _lower_first(tok: str) -> str:
    return tok[:1].lower() + tok[1:]


def tokens(text: str, lang: ModuleType) -> Iterator[tuple[str, bool]]:
    """Yield (token, ambiguous_case) for one sentence, after clitic splitting
    and spelling modernization."""
    prev_end = None
    for m in getattr(lang, "TOKEN_RE", TOKEN_RE).finditer(text):
        gap = text[prev_end:m.start()] if prev_end is not None else ""
        ambiguous = prev_end is None or bool(AMBIGUOUS_GAP_RE.search(gap))
        prev_end = m.end()
        for k, part in enumerate(lang.split_clitics(m.group())):
            part = lang.modernize(part)
            if _is_word(part, lang):
                yield part, ambiguous and k == 0


@dataclass
class Counts:
    forms: Counter            # final integer counts per form, before exclusion
    sentences: int
    tokens: int
    ambiguous: int            # capitalized tokens in ambiguous position
    excluded: Counter         # excluded forms with their counts
    shared: dict              # SHARED placeholder -> {target form: count it received}


def count_forms(texts: Iterable[str], lang: ModuleType) -> Counts:
    sure: Counter = Counter()        # tokens whose case is informative
    amb: Counter = Counter()         # capitalized tokens in ambiguous position
    n_sent = n_tok = 0
    for text in texts:
        n_sent += 1
        for tok, ambiguous in tokens(text, lang):
            n_tok += 1
            if ambiguous and tok[:1].isupper() and (len(tok) == 1 or not tok.isupper()):
                amb[tok] += 1
            else:
                sure[tok] += 1

    frac: defaultdict[str, float] = defaultdict(float, sure)
    for tok, c in amb.items():
        lo = _lower_first(tok)
        up_n, lo_n = sure.get(tok, 0), sure.get(lo, 0)
        if up_n + lo_n == 0:
            frac[lo] += c
        else:
            frac[tok] += c * up_n / (up_n + lo_n)
            frac[lo] += c * lo_n / (up_n + lo_n)

    shared: dict[str, dict[str, float]] = {}
    for ph, targets in getattr(lang, "SHARED", {}).items():
        c = frac.pop(ph, 0.0)
        base = {t: frac.get(t, 0.0) for t in targets}
        total = sum(base.values())
        shared[ph] = {t: c * (b / total if total else 1 / len(targets)) for t, b in base.items()}
        for t, x in shared[ph].items():
            frac[t] += x

    forms: Counter = Counter()
    excluded: Counter = Counter()
    for f, c in frac.items():
        n = round(c)
        if n < 1:
            continue
        (excluded if lang.is_excluded(f) else forms)[f] = n
    return Counts(forms, n_sent, n_tok, sum(amb.values()), excluded,
                  {ph: {t: round(x) for t, x in d.items()} for ph, d in shared.items()})


def read_order(path: Path) -> list[tuple[int, str]]:
    """Parse an order file into (position, form) pins. `#` starts a comment."""
    pins: list[tuple[int, str]] = []
    pos = 1
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if line.startswith("@"):
            new = int(line[1:])
            if new < pos:
                raise ValueError(f"{path}:{n}: @{new} goes backward (next free position is {pos})")
            pos = new
            continue
        if len(line.split()) != 1:
            raise ValueError(f"{path}:{n}: expected one form per line, got {line!r}")
        pins.append((pos, unicodedata.normalize("NFC", line)))
        pos += 1
    return pins


def apply_order(ranked: list[str], pins: list[tuple[int, str]], where: str) -> list[str]:
    """Place pinned forms at their positions; fill the rest in frequency order."""
    known = set(ranked)
    by_pos: dict[int, str] = {}
    seen: set[str] = set()
    for pos, form in pins:
        if form not in known:
            raise ValueError(f"{where}: '{form}' is not in the word list")
        if form in seen:
            raise ValueError(f"{where}: '{form}' listed twice")
        if pos > len(ranked):
            raise ValueError(f"{where}: '{form}' at position {pos} is past the end ({len(ranked)})")
        seen.add(form)
        by_pos[pos] = form
    rest = iter(f for f in ranked if f not in seen)
    return [by_pos.get(i) or next(rest) for i in range(1, len(ranked) + 1)]


def rank(forms: Counter) -> list[tuple[str, int]]:
    """Descending count; ties alphabetical (casefolded, then exact form)."""
    return sorted(forms.items(), key=lambda fc: (-fc[1], fc[0].casefold(), fc[0]))


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def load_language_module(root: Path) -> ModuleType:
    path = root / "wordlist.py"
    spec = importlib.util.spec_from_file_location(f"{root.name}_wordlist", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for name in ("EXPORT_URL", "modernize", "split_clitics", "is_excluded"):
        if not hasattr(mod, name):
            raise AttributeError(f"{path}: missing required '{name}'")
    return mod


def build(root: Path, refresh: bool = False) -> WordList:
    cfg = load_config(root)
    lang = load_language_module(root)
    dl = fetch(lang.EXPORT_URL, refresh)
    sentences = getattr(lang, "read_corpus", read_tatoeba)(dl.path)
    texts: Iterable[str]
    if getattr(lang, "DEDUPE", True):
        texts, dropped = dedupe(sentences)
    else:
        texts, dropped = (text for _, text in sentences), 0
    if hasattr(lang, "preprocess"):
        texts = lang.preprocess(texts)
    counts = count_forms(texts, lang)
    ranked = rank(counts.forms)[: cfg.word_count]
    freq = {f: (i, c) for i, (f, c) in enumerate(ranked, 1)}
    order_file = LanguagePaths(root).order
    pins = read_order(order_file) if order_file.exists() else []
    learning = apply_order([f for f, _ in ranked], pins, str(order_file))
    registers = lang.registers(dict(ranked)) if hasattr(lang, "registers") else {}
    words = [WordListItem(order=i, form=f, frequency_rank=freq[f][0], count=freq[f][1], base=None,
                          register=registers.get(f))
             for i, f in enumerate(learning, 1)]
    moved = sum(1 for w in words if w.order != w.frequency_rank)
    top_excl = ", ".join(f"{f} {c}" for f, c in counts.excluded.most_common(10))
    notes = (
        f"Built by `python -m tools.frequency {root.name}` in the TowerOfLLM hub "
        f"(paths below are relative to it). "
        f"Export {dl.url} downloaded {dl.date}, sha256 {dl.sha256}. "
        + (f"{counts.sentences + dropped} sentences, {dropped} near-duplicates dropped "
           f"(same letters after lowercasing), {counts.sentences} counted, "
           if getattr(lang, "DEDUPE", True) else f"{counts.sentences} lines counted, repeats included, ")
        + f"{counts.tokens} tokens, "
        f"{len(counts.forms)} candidate forms; top {cfg.word_count} kept. "
        + (getattr(lang, "NOTES", "").strip() + " " if getattr(lang, "NOTES", "").strip() else "")
        + (f"Case: {counts.ambiguous} capitalized tokens at sentence start or after . ! ? : ; quotes "
           f"were split between capitalized and lowercase form by their mid-sentence ratio "
           f"(lowercase if never seen mid-sentence). " if counts.ambiguous else "")
        + f"Spelling modernized ({root.name}/wordlist.py). "
        + "".join(f"Placeholder {ph!r} split by count: "
                  + ", ".join(f"{t} {n}" for t, n in d.items()) + ". "
                  for ph, d in counts.shared.items())
        + f"Excluded {len(counts.excluded)} forms as proper names/non-vocabulary "
        f"({root.name}/names.txt), largest: {top_excl}. "
        f"Ties broken alphabetically. "
        + (f"Learning order from {root.name}/order.txt ({len(pins)} forms placed, "
           f"{moved} forms differ from frequency_rank); other positions in frequency order."
           if pins else "order = frequency_rank (no order.txt).")
    )
    return WordList(schema_version=SCHEMA_VERSION, language=cfg.code, source=cfg.source,
                    words=words, notes=notes)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.frequency")
    ap.add_argument("language", type=Path, help="language input directory in this hub, e.g. german")
    add_repo_args(ap, push=True)
    ap.add_argument("--refresh", action="store_true", help="re-download the export")
    args = ap.parse_args(argv)
    repo = require_repo(args.repo, git_checkout=True)
    wl = build(args.language, args.refresh)
    out = LanguagePaths(args.language, repo).words
    dump_json(wl, out)
    print(f"wrote {out} ({len(wl.words)} forms)", file=sys.stderr)
    errs = validate_language(args.language, repo)
    for e in errs:
        print(e, file=sys.stderr)
    if errs:
        return 1
    if commit(repo, [out], f"Word list: {len(wl.words)} forms\n\nGenerated by tools/frequency.py."):
        print(f"committed {out.relative_to(repo)}", file=sys.stderr)
    if args.push and not push(repo):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
