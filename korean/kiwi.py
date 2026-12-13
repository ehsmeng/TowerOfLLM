"""Split Korean text into course forms with the Kiwi morphological analyzer.

Kiwi (kiwipiepy, pinned in requirements.txt; its licence is in korean/word-list)
gives every morpheme with a tag and its character span. ``units`` groups them
back into written forms, so a form is always text as the reader meets it:

- Particles, the copula and plural 들 stand alone: 학교|에, 학생|이에요,
  친구|들|한테.
- A verb or adjective keeps its endings: 갔어요, 사랑해요, 있었는데요.
- Auxiliaries and dependent nouns are separate, written with a space or not:
  하고 있어요 -> 하고|있어요, 할수있어요 -> 할|수|있어요.
- Morphemes that share a syllable can't be cut, so contractions stay whole:
  난, 그건, 뭘, 게 (것+이), 겁니다.
- Pronouns that change their shape before a particle stay whole with it
  (WHOLE_PRONOUNS): 내가, 제가, 네가, 누가, 내게.
- Quotatives that dropped 하 stay whole: 간다니까, 뭐라던가요.
- Digits, Latin letters and punctuation are no forms.

Raw analysis is cached (``analyze``), one line per distinct corpus line, so a
change to the grouping rules needs no new Kiwi run.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Iterator, NamedTuple

VERSION = "0.25.1"          # kiwipiepy; the cache file name carries it


class Morph(NamedTuple):
    form: str
    tag: str
    start: int
    len: int


class Unit(NamedTuple):
    form: str               # as written, after spelling fixes
    tags: tuple[str, ...]
    morphs: tuple[str, ...]
    final: bool             # last word of the line or before . , ? ! …
    start: int = 0          # span in the line, as written (before spelling fixes)
    end: int = 0


# surface of the pronoun -> particles it stays together with
WHOLE_PRONOUNS = {"내": {"가", "게"}, "제": {"가", "게"}, "네": {"가", "게"}, "니": {"가"}, "누": {"가"}}
_FINAL_RE = re.compile(r"\s*(?:$|[.,?!…])")


def _onset_h(ch: str) -> bool:
    """Does the syllable start with ㅎ (하, 해, 했, 함 ...)?"""
    return "가" <= ch <= "힣" and (ord(ch) - 0xAC00) // 588 == 18


def _attaches(line: str, span: list, tags: list[str], forms: list[str], m: Morph) -> bool:
    """Does morpheme `m` belong to the unit before it (no space between)?"""
    if m.start < span[1]:                       # shares a syllable
        return True
    last = tags[-1]
    predicate = last[0] in "VE" or last[:3] in ("XSV", "XSA")
    if m.tag[0] == "E" or (m.tag == "JX" and m.form == "요"):
        return predicate                        # 잠깐만|요, but 있는데요
    if m.tag[:3] in ("XSV", "XSA", "XSM"):
        return True
    if m.tag == "XSN":
        return m.form != "들"
    if last == "XPN":
        return True
    if m.form == "하" and m.tag[0] == "V" and not _onset_h(line[m.start:m.start + 1]):
        return True
    particle = line[m.start:m.start + m.len]
    return (tags == ["NP"] and m.tag[0] == "J"
            and particle in WHOLE_PRONOUNS.get(line[span[0]:span[1]], ()))


# Misspellings with only one reading; the ones below need the tags.
SPELLING = {"메세지": "메시지", "임마": "인마"}


def _spelling(form: str, tags: list[str]) -> str:
    """Common misspellings, fixed where the tags say what is meant."""
    if tags[0] == "NNB" and form.startswith("꺼"):
        return "거" + form[1:]                          # 내 꺼 -> 거
    if tags[0] == "VCP":                                # 친구에요 -> 예요, 학생이예요 -> 이에요
        return {"에요": "예요", "이예요": "이에요"}.get(form, form)
    if tags[0] == "VCN":
        return form.replace("아니예요", "아니에요")
    if tags == ["VV"] and form == "되":                 # 안 되 -> 돼, 되 있어 -> 돼
        return "돼"
    if tags[-1][0] == "E":
        form = re.sub(r"께(요?)$", r"게\1", form)       # 할께요 -> 할게요
    if tags[-1][0] in "EJ":
        form = re.sub(r"되요$", "돼요", form)
    return SPELLING.get(form, form)


def units(line: str, morphs: Iterable[Morph]) -> list[Unit]:
    groups: list[tuple[list, list[str], list[str]]] = []   # ([start, end], tags, morphemes)
    open_ = False                               # may the next morpheme join the last group?
    for m in morphs:
        if m.tag[0] in "SWU":                   # symbols, web addresses, unknown
            open_ = False
            continue
        if open_ and m.start <= groups[-1][0][1] and _attaches(line, *groups[-1], m):
            span, tags, forms = groups[-1]
            span[1] = max(span[1], m.start + m.len)
            tags.append(m.tag)
            forms.append(m.form)
        else:
            groups.append(([m.start, m.start + m.len], [m.tag], [m.form]))
        open_ = True
    out = []
    for (start, end), tags, forms in groups:
        text = line[start:end]
        if text and " " not in text:
            out.append(Unit(_spelling(text, tags), tuple(tags), tuple(forms),
                            bool(_FINAL_RE.match(line, end)), start, end))
    return out


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------

POLITE_END_RE = re.compile(r"(?:요|죠|니다|니까|시오|소서)$")
PLAIN_FORMAL_Q = re.compile(r"(?:ᆸ|습)니(?:다|까)$")
# Words that carry a register themselves, with the tag they need.
WORDS = {("NP", "casual"): {"너", "넌", "널", "네", "네가", "니가", "네게"},
         ("NP", "polite"): {"저", "전", "절", "제", "제가", "제게"},
         ("IC", "casual"): {"응", "그래", "안녕", "야", "좋아"},
         ("IC", "polite"): {"네", "예", "아뇨"},
         ("JX", "polite"): {"요"},          # 잠깐만|요
         ("EF", "polite"): {"요"}}


def register(u: Unit) -> str | None:
    """"casual", "polite" or None for one occurrence. Predicates go by their
    final ending; a non-polite form is casual only where it ends the sentence
    (있어. but not 있어 주다), since most connective endings look the same."""
    for (tag, reg), forms in WORDS.items():
        if u.tags[0] == tag and u.form in forms:
            return reg
    last, form = u.tags[-1], u.morphs[-1]
    if len(u.tags) > 1 and (last[0] == "E" or (last == "JX" and form == "요")) and last[:2] != "ET":
        if form.endswith("니까") and not PLAIN_FORMAL_Q.search(form):
            return None                         # -(으)니까 "because"
        if POLITE_END_RE.search(form):
            return "polite"
        if u.final and (last == "EF" or form in ("어", "아")):
            return "casual"
    return None


# ---------------------------------------------------------------------------
# Running Kiwi, with a cache
# ---------------------------------------------------------------------------


def load(num_workers: int = 0):
    """A Kiwi analyzer of the pinned version."""
    import kiwipiepy
    if kiwipiepy.__version__ != VERSION:
        raise RuntimeError(f"kiwipiepy {kiwipiepy.__version__} installed, korean/kiwi.py pins {VERSION}")
    return kiwipiepy.Kiwi(num_workers=num_workers)


def morphs(tokens) -> list[Morph]:
    return [Morph(t.form.replace(" ", "_"), str(t.tag), t.start, t.len) for t in tokens]


def analyze(lines: Iterable[str]) -> Iterator[list[Morph]]:
    kiwi = load(os.cpu_count() or 1)
    for toks in kiwi.tokenize(iter(lines)):
        yield morphs(toks)


def write_cache(counts: Counter, path: Path) -> None:
    """``count \\t line \\t form/tag/start/len ...`` for every distinct line."""
    tmp = path.with_name(path.name + ".part")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tmp.open("w", encoding="utf-8") as fh:
        for line, morphs in zip(counts, analyze(counts)):
            fh.write(f"{counts[line]}\t{line}\t" + " ".join("/".join(map(str, m)) for m in morphs) + "\n")
    tmp.replace(path)


def read_line(raw: str) -> tuple[int, str, list[Morph]]:
    count, line, rest = raw.rstrip("\n").split("\t")
    morphs = []
    for x in rest.split():
        form, tag, start, length = x.rsplit("/", 3)
        morphs.append(Morph(form, tag, int(start), int(length)))
    return int(count), line, morphs


def segment(raw: str) -> tuple[int, str, list[tuple[str, str]]]:
    """One cache line -> (count, forms joined by spaces, [(form, register)])."""
    count, line, morphs = read_line(raw)
    us = units(line, morphs)
    return count, " ".join(u.form for u in us), [(u.form, r) for u in us if (r := register(u))]
