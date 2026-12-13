"""Korean hooks for tools/frequency.py (see its docstring for the contract).

Owner decisions (2026-12-12/13) behind these hooks are in the context
korean/word-list. In short: particles, the copula and plural 들 are forms of
their own, verb and adjective forms stay whole, contractions stay whole, both
casual and polite forms are in the list. How a line is split is in
``korean/kiwi.py``; which subtitles are read in ``korean/corpus.py``.

``preprocess`` hands tools.frequency each line as its forms with spaces
between, so the default tokenizer sees one form per token. The Kiwi analysis is
cached in ``cache/korean/`` under the version and a hash of the corpus lines.
"""

from __future__ import annotations

import hashlib
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from typing import Iterable, Iterator

from korean import kiwi
from korean.corpus import read_corpus  # noqa: F401  (hook)

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "cache" / "korean"

EXPORT_URL = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/raw/ko.zip"
SCRIPT = "HANGUL SYLLABLE"                             # no lone jamo (ㅋㅋ)
SHORT_WORDS = frozenset(map(chr, range(0xAC00, 0xD7A4)))   # one-syllable forms are words (나, 가, 네)
DEDUPE = False                                         # else everyday formulas (감사합니다) drop out
NOTES = (
    "Corpus: OpenSubtitles v2024 from OPUS (https://opus.nlpl.eu, subtitles from "
    "http://www.opensubtitles.org/), titles from 2010 on, one subtitle per title, credits and sound "
    "descriptions removed; word counts only. Split into forms with Kiwi (kiwipiepy "
    f"{kiwi.VERSION}): particles, the copula and plural 들 are forms of their own; verb forms and "
    "contractions stay whole. `register` marks forms that are casual or polite by themselves."
)

# A form gets a register when this share of its occurrences has it and
# almost none has the other.
MIN_SHARE, MAX_OTHER = 0.5, 0.05


def _load_names() -> dict[str, str]:
    """names.txt lines: `<form> <category>`. `#` starts a comment."""
    out: dict[str, str] = {}
    path = HERE / "names.txt"
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"{path}:{n}: expected '<form> <category>'")
        if parts[0] in out:
            raise ValueError(f"{path}:{n}: {parts[0]!r} listed twice")
        out[parts[0]] = parts[1]
    return out


NAMES = _load_names()
_registers: dict[str, Counter] = {"casual": Counter(), "polite": Counter()}   # filled by preprocess


def preprocess(texts: Iterable[str]) -> Iterator[str]:
    counts: Counter = Counter()
    digest = hashlib.sha256()
    for t in texts:
        counts[t] += 1
        digest.update(t.encode() + b"\n")
    path = CACHE / f"kiwi-{kiwi.VERSION}-{digest.hexdigest()[:12]}.tsv"
    if not path.exists():
        print(f"analyzing {len(counts)} distinct lines with Kiwi -> {path}", file=sys.stderr)
        kiwi.write_cache(counts, path)
    del counts
    for c in _registers.values():
        c.clear()
    with path.open(encoding="utf-8") as fh, Pool() as pool:
        for count, text, marked in pool.imap(kiwi.segment, fh, 5000):
            for form, reg in marked:
                _registers[reg][form] += count
            for _ in range(count):
                yield text


def registers(counts: dict[str, int]) -> dict[str, str]:
    out = {}
    for form, n in counts.items():
        share = {reg: c[form] / n for reg, c in _registers.items()}
        for reg, other in (("casual", "polite"), ("polite", "casual")):
            if share[reg] >= MIN_SHARE and share[other] <= MAX_OTHER:
                out[form] = reg
    return out


def modernize(token: str) -> str:
    return token                                       # spelling is fixed in kiwi._spelling, by tag


def split_clitics(token: str) -> list[str]:
    return [token]                                     # already split by preprocess


def is_excluded(form: str) -> bool:
    return form in NAMES
