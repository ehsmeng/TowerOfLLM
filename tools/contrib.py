"""Reader-contributed example sentences: add, review, release, thanks.

Readers mail suggested sentences as a small TOML snippet (the course repo's
CONTRIBUTING.md; never described in the PDF, so contributions can be switched
off by editing GitHub alone):

    name = "Anna Schmidt"            # optional: only for credit

    [[suggestion]]
    word = "sein"                    # the word, or its number in the book (66)
    sentence = "Sein Hund schläft im Garten."
    english = "His dog is sleeping in the garden."   # optional: what they mean

They collect on a long-lived ``contributions`` branch of the course repo and
are released into ``main`` about once a month. Owner decisions (2026-12-09)
are in the ticket and the ``german/content-generation`` context; in short: the
sentence stays the contributor's (nothing here rewrites it), the printed
``en`` is always ours, a new sentence goes last in its meaning, a restatement
is not added, and a sentence with 1-2 forms from after its entry is ``ahead``
(3 or more: reported, see ``tools.checker --contributions``).

``add MAIL.toml``  One mail, one commit on ``contributions`` (created from
    ``main``, or from ``origin/contributions``, when missing; the checkout is
    switched to it if clean). Each suggestion is appended to its entry's first
    meaning, with ``contributor`` (if a name was given), ``en`` set to a
    placeholder and the contributor's English kept in ``notes`` for review.
    ``word`` is matched exactly first, then ignoring case if that is unique
    (``Sie``/``sie``: give the number). The language's ``normalize_text``
    typography hook is applied, and in a language with registers (Korean) the
    ``text_register`` hook sets ``register`` (a sentence that mixes them is
    refused). An exact duplicate of a sentence already in
    the entry is refused.

``review``  Every contributed sentence (vs ``main``) not yet reviewed:
    - code: the entry's form must appear as a token (another inflected form
      belongs to another entry) -> otherwise reported, proposed drop, no model
      call; known-words count -> ``ahead`` set or cleared, or (3+ later forms,
      or a word outside the word list) reported with a proposed drop;
    - model (one call per ``--batch`` entries): our ``en`` in the course's
      translation style; grammar/idiom problems -> the printed ``review``
      comment; which meaning it uses -> moved to the end of that meaning; a
      sense the entry lacks -> a drafted new meaning (proposed, never added
      here); a copy of an existing sentence with only a name or number
      swapped -> proposed drop; the contributor's English, when given,
      picks the meaning, and a mismatch with what the sentence says is
      reported as a question.
    Applied changes are one commit on ``contributions``; each reviewed
    sentence gets a ``reviewed by`` stamp in ``notes`` so a re-run skips it
    (``--again`` reviews them all again). The report (markdown) and the
    proposals (JSON) go to ``cache/contrib/``. Contributed sentences never
    introduce grammar concepts (``grammar_notes`` stays empty).

``review --apply FILE``  Apply the proposals the owner kept in FILE (delete
    the items you reject first): ``drop`` removes the sentence, ``new_meaning``
    appends the drafted meaning after the existing ones and moves the sentence
    into it. One commit.

``release``  On a clean checkout: checks ``contributions`` (every contributed
    sentence reviewed; ``tools.checker --contributions`` clean), merges it into
    ``main`` (``--no-ff``; the message lists the entries changed, from
    ``git diff main...contributions -- json/entries``), deletes those entries'
    mp3s and records them again with ``tools/audio.py run --entries``
    (``--audio-python``, default the hub's ``.venv``; ``--device``/``--asr``
    passed on; unchanged lines come out the same), writes THANKS.md, rebuilds
    every book PDF, runs validate + checker (line timings included, which
    ``add`` and ``review`` skip: until now the changed entries still had their
    old audio), commits, and with ``--push``
    pushes ``main``. Finally ``contributions`` is moved to ``main`` (a fast
    forward, pushed too with ``--push``) for the next round. An interrupted
    release resumes where it stopped: its state is in
    ``cache/contrib/<lang>-release.json`` and the audio run skips finished
    mp3s. Audio takes ~5 min per entry on the GPU.

``thanks``  Write THANKS.md at the course repo root from the ``contributor``
    fields (name, number of sentences; by count, descending). Never edited by
    hand; not printed in the PDF.

Usage (the hub's language input dir, then the course repo):
    python -m tools.contrib add german --repo ../TowerOfLLM-German mail.toml [--push]
    python -m tools.contrib review german --repo ../TowerOfLLM-German [--push]
    python -m tools.contrib review german --repo ../TowerOfLLM-German --apply cache/contrib/<file>.json
    python -m tools.contrib release german --repo ../TowerOfLLM-German --device cuda --asr torch --push
    python -m tools.contrib thanks german --repo ../TowerOfLLM-German

The API key for ``review`` is ``TOWER_ANTHROPIC_KEY`` (via
``tools.generate.Generator``); raw calls are logged under ``cache/contrib/``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import tomllib
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from pydantic import BaseModel

from tools.checker import Contributed, Vocabulary, check_language, contributed
from tools.frequency import load_language_module
from tools.generate import (DEFAULT_MODEL, POS, PRICES, PROMPT_DEFAULTS, Generator, set_registers,
                            uses_form)
from tools.repo import add_repo_args, commit, git, require_repo
from tools.schema import (Entry, LanguagePaths, Meaning, Sentence, WordList, dump_json,
                          load_config, load_json, stem, validate_language)

REPO = Path(__file__).resolve().parent.parent
CACHE = REPO / "cache" / "contrib"
BRANCH = "contributions"
MAIN = "main"
PENDING_EN = "(translation pending review)"
INTENT = "contributor's English: "
REVIEWED = "reviewed by "
NOTE_SEP = " | "
THANKS = "THANKS.md"


class ContribError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Notes helpers
# ---------------------------------------------------------------------------


def note_parts(notes: str | None) -> list[str]:
    return [p for p in (notes or "").split(NOTE_SEP) if p]


def intent_of(s: Sentence) -> str | None:
    """The contributor's English, as kept in notes by `add`."""
    for p in note_parts(s.notes):
        if p.startswith(INTENT):
            return p[len(INTENT):]
    return None


def is_reviewed(s: Sentence) -> bool:
    return any(p.startswith(REVIEWED) for p in note_parts(s.notes))


def stamp_reviewed(s: Sentence, model: str) -> None:
    parts = [p for p in note_parts(s.notes) if not p.startswith(REVIEWED)]
    parts.append(f"{REVIEWED}{model} (tools/contrib.py, {dt.date.today().isoformat()})")
    s.notes = NOTE_SEP.join(parts)


# ---------------------------------------------------------------------------
# The mail
# ---------------------------------------------------------------------------


@dataclass
class Suggestion:
    word: str | int
    sentence: str
    english: str | None = None


def parse_mail(text: str) -> tuple[str | None, list[Suggestion]]:
    """The contributor's TOML -> (name or None, suggestions). Errors are worded
    for the owner fixing a pasted mail."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise ContribError(f"not valid TOML: {e}. A sentence containing a straight double "
                           "quote can be put in single quotes: sentence = 'Er sagt \"ja\".'") from e
    extra = set(data) - {"name", "suggestion"}
    if extra:
        raise ContribError(f"unknown key(s) {sorted(extra)}; expected name and [[suggestion]] blocks")
    name = data.get("name")
    if name is not None:
        if not isinstance(name, str):
            raise ContribError("name must be text in quotes")
        name = unicodedata.normalize("NFC", " ".join(name.split())) or None
    raw = data.get("suggestion")
    if not isinstance(raw, list) or not raw:
        raise ContribError("no [[suggestion]] blocks found")
    out = []
    for i, s in enumerate(raw, 1):
        where = f"suggestion {i}"
        if not isinstance(s, dict):
            raise ContribError(f"{where}: write it as a [[suggestion]] block")
        extra = set(s) - {"word", "sentence", "english"}
        if extra:
            raise ContribError(f"{where}: unknown key(s) {sorted(extra)}; expected word, sentence, english")
        word, sentence, english = s.get("word"), s.get("sentence"), s.get("english")
        if isinstance(word, str) and word.strip().isdigit():
            word = int(word.strip())
        if isinstance(word, bool) or not isinstance(word, (str, int)) or (isinstance(word, str) and not word.strip()):
            raise ContribError(f"{where}: word is required (the word, or its number in the book)")
        if not isinstance(sentence, str) or not sentence.strip():
            raise ContribError(f"{where}: sentence is required")
        if english is not None and not isinstance(english, str):
            raise ContribError(f"{where}: english must be text in quotes")
        clean = lambda t: unicodedata.normalize("NFC", " ".join(t.split()))
        out.append(Suggestion(clean(word) if isinstance(word, str) else word, clean(sentence),
                              clean(english) if english and english.strip() else None))
    return name, out


def find_entry(word: str | int, entries: dict[int, Entry]) -> int:
    """The entry order a suggestion names: a number, an exact form, or a form
    that matches one entry ignoring case."""
    if isinstance(word, int):
        if word not in entries:
            raise ContribError(f"there is no entry {word}")
        return word
    exact = [n for n, e in entries.items() if e.form == word]
    if exact:
        return exact[0]
    loose = sorted(n for n, e in entries.items() if e.form.casefold() == word.casefold())
    if len(loose) == 1:
        return loose[0]
    if loose:
        raise ContribError(f"'{word}' matches entries "
                           + ", ".join(stem(n, entries[n].form) for n in loose) + "; give the number")
    raise ContribError(f"'{word}' is not an entry in the course")


def add_suggestions(entries: dict[int, Entry], name: str | None, sugg: list[Suggestion],
                    lang=None) -> list[tuple[int, str]]:
    """Append each suggestion to its entry's first meaning. Returns (order, text)
    added. Nothing is changed if any suggestion fails."""
    fix = getattr(lang, "normalize_text", None)
    plan = []
    for i, s in enumerate(sugg, 1):
        try:
            n = find_entry(s.word, entries)
        except ContribError as e:
            raise ContribError(f"suggestion {i}: {e}") from None
        text = fix(s.sentence) if fix else s.sentence
        if getattr(lang, "text_register", None) and lang.text_register(text) is None:
            raise ContribError(f"suggestion {i}: {text!r} mixes casual and polite; "
                               "write it in one register")
        have = {x.text for m in entries[n].meanings for x in m.sentences} | {t for k, t, _ in plan if k == n}
        if text in have:
            raise ContribError(f"suggestion {i}: entry {stem(n, entries[n].form)} already has {text!r}")
        plan.append((n, text, s.english))
    for n, text, english in plan:
        s = Sentence(text, PENDING_EN, contributor=name,
                     notes=f"{INTENT}{english}" if english else None)
        set_registers([s], lang)
        entries[n].meanings[0].sentences.append(s)
    return [(n, t) for n, t, _ in plan]


# ---------------------------------------------------------------------------
# THANKS.md
# ---------------------------------------------------------------------------


def thanks_counts(entries: dict[int, Entry]) -> list[tuple[str, int]]:
    c = Counter(s.contributor for e in entries.values() for m in e.meanings
                for s in m.sentences if s.contributor)
    return sorted(c.items(), key=lambda kv: (-kv[1], kv[0].casefold()))


def thanks_md(entries: dict[int, Entry], language: str) -> str:
    rows = thanks_counts(entries)
    out = ["# Thanks", "",
           f"These readers suggested example sentences for the {language} course. Thank you!", "",
           "<!-- Generated by tools/contrib.py from the `contributor` fields in json/entries; "
           "do not edit by hand. -->", ""]
    if not rows:
        return "\n".join(out + ["No contributions yet."]) + "\n"
    out += ["| Contributor | Sentences |", "|---|---:|"]
    out += [f"| {name.replace('|', '/')} | {n} |" for name, n in rows]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Review: model I/O
# ---------------------------------------------------------------------------


class NewMeaning(BaseModel):
    gloss: str
    base: str
    pos: POS
    morph: Optional[str] = None


class Verdict(BaseModel):
    ref: str                          # "c1", "c2", ... as given
    meaning: Optional[int] = None     # existing 0-based meaning the sentence uses; null if new_meaning
    new_meaning: Optional[NewMeaning] = None
    en: str                           # our translation
    review: Optional[str] = None      # grammar/idiom/naturalness problem, printed; null if fine
    restates: Optional[str] = None    # ref of an existing sentence it only restates ("m0s2")
    mismatch: Optional[str] = None    # "This says X; did you mean Y?" when the contributor's English disagrees
    reason: str


class ReviewAnswer(BaseModel):
    verdicts: list[Verdict]


REVIEW_SYSTEM = """\
You are a careful native-speaker editor of a {name} vocabulary course for \
English speakers. Readers suggest example sentences for entries; you review \
each suggestion. You never rewrite a suggested sentence: it stays the \
reader's, credited to them. You report and classify.

Each entry shows its meanings (0-based index, gloss, lemma, part of speech) \
with their existing sentences (refs like m0s2), then the SUGGESTED sentences \
(refs c1, c2, ...), each with the meaning it is filed under and, if the \
reader gave one, their English ("intent"). Words the course has not taught \
yet at this entry are listed as "borrowed"; that is allowed and checked by \
code, so never flag a sentence for using them or for vocabulary level.

For every suggested sentence return one verdict with its ref:
- meaning: the index of the existing meaning in which the sentence uses the \
entry's form (e.g. "sein" as "his" vs "to be"). Use the reader's intent to \
decide when the sentence allows more than one reading. If the form is used \
in a sense none of the meanings covers, set meaning to null and draft \
new_meaning (gloss, base = lemma, pos as a UPOS tag, morph or null), in the \
style of the existing meanings. Only for a real, distinct sense.
- en: our English translation, in the style of the existing translations \
(natural English that keeps the meaning; short parenthesised hints such as \
"(formal)" or "you (plural)" where the existing ones use them). Translate \
what the sentence says, never copy the reader's English as such.
- review: null if the sentence is correct, natural modern standard {name} \
({spelling}) that a native speaker would say. Otherwise one or two plain \
sentences for the learner explaining the problem (grammar, spelling, \
idiom, odd context) and the usual wording; this is printed in the book \
after the sentence.
- restates: the ref (m<i>s<j>) of an existing sentence of this entry that \
is the same sentence word for word except for a swapped name or number \
(e.g. "Ist Anna schon da?" vs "Ist Johanna schon da?"); otherwise null. \
Be strict: the course wants to show a word in many situations, so another \
subject, pronoun, verb, word order, tense or context is a new sentence, \
even if it says something similar.
- mismatch: only when the reader gave an intent and the sentence does not \
say that. One question for the owner: "This says ...; did you mean ...?" \
with the {name} wording that would say what they meant. Otherwise null.
- reason: one short sentence on your choice of meaning.
{review_rules}"""


@dataclass
class Target:
    """A contributed sentence for the model, located by (order, text)."""
    ref: str
    c: Contributed
    intent: str | None


def review_prompt(entries: dict[int, Entry], targets: list[Target]) -> str:
    by_order: dict[int, list[Target]] = {}
    for t in targets:
        by_order.setdefault(t.c.order, []).append(t)
    out = []
    for n, ts in sorted(by_order.items()):
        e = entries[n]
        mine = {t.c.text for t in ts}
        lines = [f"ENTRY {n} '{e.form}' (headline: {e.translation})"]
        for i, m in enumerate(e.meanings):
            lines.append(f"  meaning {i}: {m.gloss} | base {m.base} | {m.pos}"
                         + (f" | {m.morph}" if m.morph else ""))
            for j, s in enumerate(m.sentences):
                if s.text not in mine:
                    lines.append(f"    m{i}s{j}: {s.text} = {s.en}")
        lines.append("  SUGGESTED:")
        for t in ts:
            borrowed = ", ".join(f for f, _ in t.c.later) or "none"
            lines.append(f"    {t.ref}: {t.c.text} | filed under meaning {t.c.meaning} | intent: "
                         f"{t.intent or '(none given)'} | borrowed: {borrowed}")
        out.append("\n".join(lines))
    return "\n\n".join(out) + "\n\nReturn one verdict per suggested ref."


def check_verdicts(ans: ReviewAnswer, targets: list[Target], entries: dict[int, Entry]
                   ) -> tuple[dict[str, Verdict], dict[str, list[str]]]:
    want = {t.ref: t for t in targets}
    good: dict[str, Verdict] = {}
    bad: dict[str, list[str]] = {}
    for v in ans.verdicts:
        t = want.get(v.ref)
        if t is None or v.ref in good:
            continue
        e = entries[t.c.order]
        p = []
        if (v.meaning is None) == (v.new_meaning is None):
            p.append("give exactly one of meaning / new_meaning")
        if v.meaning is not None and not 0 <= v.meaning < len(e.meanings):
            p.append(f"meaning {v.meaning} does not exist (0..{len(e.meanings) - 1})")
        if not v.en.strip() or v.en.strip() == PENDING_EN:
            p.append("en is empty")
        if v.restates is not None:
            m = re.fullmatch(r"m(\d+)s(\d+)", v.restates)
            if not m or int(m[1]) >= len(e.meanings) or int(m[2]) >= len(e.meanings[int(m[1])].sentences):
                p.append(f"restates {v.restates!r} is not an existing sentence ref")
        if p:
            bad[v.ref] = p
        else:
            good[v.ref] = v
    for r in want:
        if r not in good and r not in bad:
            bad[r] = ["no verdict returned"]
    return good, bad


# ---------------------------------------------------------------------------
# Review: applying
# ---------------------------------------------------------------------------


@dataclass
class Report:
    changed: list[str] = field(default_factory=list)
    mismatch: list[str] = field(default_factory=list)
    proposals: list[dict] = field(default_factory=list)   # new_meaning / drop items
    failed: list[str] = field(default_factory=list)

    def markdown(self, proposals_file: Path | None) -> str:
        out = ["# Review of contributed sentences", ""]
        out += ["## Applied", ""] + ([f"- {x}" for x in self.changed] or ["- nothing"]) + [""]
        out += ["## Questions (the contributor's English disagrees)", ""]
        out += [f"- {x}" for x in self.mismatch] or ["- none"]
        out += ["", "## Proposed (apply with --apply)", ""]
        if self.proposals:
            for p in self.proposals:
                head = f"{stem(p['order'], p['form'])}: {p['text']!r}"
                if p["action"] == "drop":
                    out.append(f"- DROP {head} -- {p['reason']}")
                else:
                    m = p["meaning"]
                    out.append(f"- NEW MEANING for {head}: {m['gloss']} | base {m['base']} | "
                               f"{m['pos']}" + (f" | {m['morph']}" if m.get("morph") else "")
                               + f" -- {p['reason']}")
            if proposals_file:
                out += ["", f"Delete the items you reject from `{proposals_file}`, then run "
                        "`python -m tools.contrib review <lang> --repo <repo> --apply <that file>`."]
        else:
            out.append("- none")
        if self.failed:
            out += ["", "## Not reviewed (model answer failed the checks; re-run review)", ""]
            out += [f"- {x}" for x in self.failed]
        return "\n".join(out) + "\n"


def find_sentence(e: Entry, text: str) -> tuple[int, int]:
    for i, m in enumerate(e.meanings):
        for j, s in enumerate(m.sentences):
            if s.text == text:
                return i, j
    raise ContribError(f"{stem(e.order, e.form)}: sentence {text!r} not found")


def _label(e: Entry, s: Sentence) -> str:
    return f"{stem(e.order, e.form)}: {s.text!r}" + (f" ({s.contributor})" if s.contributor else "")


def _proposal(action: str, c: Contributed, reason: str, **kw) -> dict:
    return {"action": action, "order": c.order, "form": c.form, "text": c.text, "reason": reason, **kw}


def precheck(cs: list[Contributed], entries: dict[int, Entry], lang, report: Report
             ) -> list[Contributed]:
    """The code checks. Sets/clears ahead; reports what the owner must decide.
    Returns the sentences that go on to the model."""
    out = []
    for c in cs:
        e = entries[c.order]
        i, j = find_sentence(e, c.text)
        s = e.meanings[i].sentences[j]
        s.grammar_notes = []
        if not uses_form(c.text, e.form, lang):
            report.proposals.append(_proposal(
                "drop", c, f"the form '{e.form}' does not occur in it (another form belongs "
                           "to another entry; re-add it there)"))
            continue
        v = c.verdict
        if v == "report":
            report.proposals.append(_proposal("drop", c, c.why()))
        else:
            if s.ahead != (v == "ahead"):
                report.changed.append(f"{_label(e, s)}: {'ahead' if v == 'ahead' else 'regular'} "
                                      f"({', '.join(f'{f} {o}' for f, o in c.later) or 'no later forms'})")
            s.ahead = v == "ahead"
        out.append(c)
    return out


def apply_verdicts(good: dict[str, Verdict], targets: list[Target], entries: dict[int, Entry],
                   model: str, report: Report) -> None:
    # Locate every sentence first: moves change indexes.
    located = []
    for t in targets:
        v = good.get(t.ref)
        if v is None:
            continue
        e = entries[t.c.order]
        i, j = find_sentence(e, t.c.text)
        old = None
        if v.restates is not None:
            mi, sj = map(int, re.fullmatch(r"m(\d+)s(\d+)", v.restates).groups())
            old = e.meanings[mi].sentences[sj].text
        located.append((t, v, e, i, e.meanings[i].sentences[j], old))
    for t, v, e, i, s, old in located:
        s.en = v.en.strip()
        if (v.review or None) != s.review:
            s.review = v.review.strip() if v.review else None
            if s.review:
                report.changed.append(f"{_label(e, s)}: review comment (printed): {s.review}")
        report.changed.append(f"{_label(e, s)}: en = {s.en!r}")
        if v.meaning is not None and v.meaning != i:
            e.meanings[i].sentences.remove(s)
            e.meanings[v.meaning].sentences.append(s)
            report.changed.append(f"{_label(e, s)}: moved from meaning {i} ({e.meanings[i].gloss}) "
                                  f"to {v.meaning} ({e.meanings[v.meaning].gloss}): {v.reason}")
        if v.new_meaning is not None:
            report.proposals.append(_proposal("new_meaning", t.c, v.reason,
                                              meaning=v.new_meaning.model_dump()))
        if old is not None:
            report.proposals.append(_proposal("drop", t.c, f"restates {old!r}"))
        if v.mismatch:
            report.mismatch.append(f"{_label(e, s)} -- contributor meant {t.intent!r}: {v.mismatch}")
        stamp_reviewed(s, model)


def apply_proposals(items: list[dict], entries: dict[int, Entry]) -> tuple[set[int], list[str]]:
    """Apply owner-kept proposals. Returns (changed orders, log lines)."""
    changed, log = set(), []
    for p in items:
        e = entries.get(p["order"])
        if e is None:
            raise ContribError(f"proposal for missing entry {p['order']}")
        i, j = find_sentence(e, p["text"])
        s = e.meanings[i].sentences.pop(j)
        if p["action"] == "drop":
            log.append(f"dropped {_label(e, s)}")
        elif p["action"] == "new_meaning":
            m = p["meaning"]
            e.meanings.append(Meaning(m["gloss"], m["base"], m["pos"], m.get("morph"), [s]))
            log.append(f"{_label(e, s)}: new meaning {len(e.meanings) - 1} ({m['gloss']})")
        else:
            raise ContribError(f"unknown action {p['action']!r}")
        changed.add(e.order)
    return changed, log


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------


def current_branch(repo: Path) -> str:
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def dirty(repo: Path) -> list[str]:
    """Tracked files with uncommitted changes."""
    return [l for l in git(repo, "status", "--porcelain", "--untracked-files=no").stdout.splitlines() if l]


def has_ref(repo: Path, ref: str) -> bool:
    return git(repo, "rev-parse", "--verify", "-q", ref, check=False).returncode == 0


def ensure_branch(repo: Path, log=print) -> None:
    """Be on `contributions`: switch to it (creating it from origin/contributions
    or main) when the checkout is clean."""
    if current_branch(repo) == BRANCH:
        return
    if dirty(repo):
        raise ContribError(f"{repo} is on {current_branch(repo)} with uncommitted changes; "
                           f"commit or stash them, or switch to {BRANCH} yourself")
    if has_ref(repo, f"refs/heads/{BRANCH}"):
        git(repo, "switch", "-q", BRANCH)
    elif has_ref(repo, f"refs/remotes/origin/{BRANCH}"):
        git(repo, "switch", "-q", "-c", BRANCH, "--track", f"origin/{BRANCH}")
    else:
        git(repo, "switch", "-q", "-c", BRANCH, MAIN)
        log(f"created branch {BRANCH} from {MAIN}")
    log(f"switched {repo} to {BRANCH}")


def push_branch(repo: Path, branch: str, log=print) -> bool:
    r = git(repo, "push", "-q", "origin", f"{branch}:refs/heads/{branch}", check=False)
    log(f"push {branch}: " + ("ok" if r.returncode == 0 else f"FAILED {r.stderr.strip()}"))
    return r.returncode == 0


def changed_orders(repo: Path, entries_dir: Path, a: str, b: str) -> list[int]:
    """Entry orders whose JSON differs between the merge base of a and b, and b."""
    rel = entries_dir.resolve().relative_to(repo.resolve()).as_posix()
    names = git(repo, "diff", "--name-only", "-z", f"{a}...{b}", "--", rel).stdout.split("\0")
    out = set()
    for p in filter(None, names):
        m = re.match(r"(\d{5}) ", Path(p).name)
        if m:
            out.add(int(m[1]))
    return sorted(out)


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    root: Path
    repo: Path
    paths: LanguagePaths
    cfg: object
    lang: object

    @classmethod
    def make(cls, root: Path, repo: Path) -> "Ctx":
        paths = LanguagePaths(root, repo)
        lang = load_language_module(root) if paths.wordlist.exists() else None
        return cls(root, repo, paths, load_config(root), lang)

    def entries(self) -> tuple[dict[int, Entry], dict[int, Path]]:
        es, fs = {}, {}
        for p in sorted(self.paths.entries_dir.glob("*.json")):
            e = load_json(Entry, p)
            es[e.order], fs[e.order] = e, p
        return es, fs

    def vocab(self) -> Vocabulary:
        return Vocabulary.for_language(load_json(WordList, self.paths.words), self.lang)

    def save(self, entries: dict[int, Entry], files: dict[int, Path], orders) -> list[Path]:
        out = []
        for n in sorted(orders):
            dump_json(entries[n], files[n])
            out.append(files[n])
        return out


def cmd_add(x: Ctx, mail: Path, push: bool) -> int:
    name, sugg = parse_mail(mail.read_text(encoding="utf-8"))
    ensure_branch(x.repo)
    entries, files = x.entries()
    added = add_suggestions(entries, name, sugg, x.lang)
    written = x.save(entries, files, {n for n, _ in added})
    errs = validate_language(x.root, x.repo, timings=False)
    if errs:
        git(x.repo, "checkout", "--", *[str(p.relative_to(x.repo)) for p in written])
        raise ContribError("the result does not validate (nothing committed):\n  " + "\n  ".join(errs))
    who = name or "anonymous"
    heads = ", ".join(dict.fromkeys(stem(n, entries[n].form) for n, _ in added))
    body = "\n".join(f"- {stem(n, entries[n].form)}: {t}" for n, t in added)
    commit(x.repo, written, f"Contribution: {who} — {heads}\n\nFrom {mail.name}, added by "
                            f"tools/contrib.py (pending review):\n{body}")
    for n, t in added:
        print(f"added to {stem(n, entries[n].form)}: {t}")
    print(f"committed on {BRANCH} ({len(added)} sentence(s), credit: {who})")
    if push:
        push_branch(x.repo, BRANCH)
    return 0


def cmd_review(x: Ctx, model: str, effort: str, batch: int, retries: int, again: bool,
               push: bool) -> int:
    if current_branch(x.repo) != BRANCH:
        raise ContribError(f"review runs on {BRANCH} (checkout is on {current_branch(x.repo)})")
    errs = validate_language(x.root, x.repo, timings=False)
    if errs:
        raise ContribError("schema errors first:\n  " + "\n  ".join(errs))
    entries, files = x.entries()
    vocab = x.vocab()
    cs = contributed(x.paths, vocab, x.lang, MAIN)
    cs = [c for c in cs if again or not is_reviewed(entries[c.order].meanings[c.meaning].sentences[c.index])]
    print(f"review: {len(cs)} contributed sentence(s) to review", file=sys.stderr)
    if not cs:
        return 0
    report = Report()
    todo = precheck(cs, entries, x.lang, report)
    t = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    CACHE.mkdir(parents=True, exist_ok=True)
    gen = Generator(model, effort, CACHE / f"{x.root.name}-review-{t}-{model}.jsonl")
    slots = {**PROMPT_DEFAULTS, **getattr(x.lang, "PROMPT", {})}
    system = REVIEW_SYSTEM.format(name=x.cfg.name, spelling=slots["spelling"],
                                  review_rules=slots["review_rules"])
    orders = sorted({c.order for c in todo})
    for k in range(0, len(orders), batch):
        group = set(orders[k:k + batch])
        targets = []
        for c in todo:
            if c.order in group:
                i, j = find_sentence(entries[c.order], c.text)
                targets.append(Target(f"c{len(targets) + 1}", c,
                                      intent_of(entries[c.order].meanings[i].sentences[j])))
        label = f"review {min(group)}-{max(group)}"
        ans = gen.call(system, review_prompt(entries, targets), ReviewAnswer, f"{label} attempt 1")
        good, bad = check_verdicts(ans, targets, entries)
        for attempt in range(2, retries + 2):
            if not bad:
                break
            redo = [tg for tg in targets if tg.ref in bad]
            ans = gen.call(system, review_prompt(entries, redo)
                           + "\n\nYour previous verdicts for these refs failed the checks:\n"
                           + "\n".join(f"- {r}: {'; '.join(p)}" for r, p in bad.items()),
                           ReviewAnswer, f"{label} attempt {attempt}")
            g2, bad = check_verdicts(ans, redo, entries)
            good.update(g2)
        report.failed += [f"{stem(tg.c.order, tg.c.form)}: {tg.c.text!r}: {'; '.join(bad[tg.ref])}"
                          for tg in targets if tg.ref in bad]
        apply_verdicts(good, targets, entries, model, report)
    # Code-only outcomes (form missing, too many later words) are reviewed too.
    for c in cs:
        if c not in todo:
            i, j = find_sentence(entries[c.order], c.text)
            stamp_reviewed(entries[c.order].meanings[i].sentences[j], model)
    written = x.save(entries, files, {c.order for c in cs})
    prop = CACHE / f"{x.root.name}-review-{t}.json" if report.proposals else None
    if prop:
        prop.write_text(json.dumps({"items": report.proposals}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    md = CACHE / f"{x.root.name}-review-{t}.md"
    md.write_text(report.markdown(prop), encoding="utf-8")
    errs = validate_language(x.root, x.repo, timings=False)
    if errs:
        raise ContribError("review result does not validate (not committed):\n  " + "\n  ".join(errs))
    if commit(x.repo, written, f"Review: {len(cs)} contributed sentence(s)\n\nReviewed by "
                              f"tools/contrib.py ({model}); report {md.name}."):
        print(f"committed on {BRANCH}", file=sys.stderr)
        if push:
            push_branch(x.repo, BRANCH)
    print(md.read_text(encoding="utf-8"))
    print(f"report: {md}\nusage: {gen.usage}; est. cost ${gen.usage.cost(model):.2f}", file=sys.stderr)
    return 1 if report.failed else 0


def cmd_apply(x: Ctx, path: Path, push: bool) -> int:
    if current_branch(x.repo) != BRANCH:
        raise ContribError(f"--apply runs on {BRANCH} (checkout is on {current_branch(x.repo)})")
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    entries, files = x.entries()
    changed, log = apply_proposals(items, entries)
    written = x.save(entries, files, changed)
    errs = validate_language(x.root, x.repo, timings=False)
    if errs:
        git(x.repo, "checkout", "--", *[str(p.relative_to(x.repo)) for p in written])
        raise ContribError("the result does not validate (reverted):\n  " + "\n  ".join(errs))
    print("\n".join(log))
    if commit(x.repo, written, f"Contributions: apply {path.name}\n\n" + "\n".join(f"- {l}" for l in log)):
        print(f"committed on {BRANCH}")
        if push:
            push_branch(x.repo, BRANCH)
    return 0


def write_thanks(x: Ctx) -> Path:
    entries, _ = x.entries()
    p = x.repo / THANKS
    p.write_text(thanks_md(entries, x.cfg.name), encoding="utf-8")
    return p


def cmd_thanks(x: Ctx) -> int:
    p = write_thanks(x)
    print(f"wrote {p}")
    return 0


def state_path(x: Ctx) -> Path:
    return CACHE / f"{x.root.name}-release.json"


def unreviewed(x: Ctx) -> list[str]:
    entries, _ = x.entries()
    out = []
    for c in contributed(x.paths, x.vocab(), x.lang, MAIN):
        s = entries[c.order].meanings[c.meaning].sentences[c.index]
        if not is_reviewed(s) or s.en == PENDING_EN:
            out.append(f"{c.where}: {c.text!r}")
    return out


def cmd_release(x: Ctx, push: bool, audio_python: Path, device: str, asr: str) -> int:
    from tools.checker import check_contributions
    from tools import pdf
    repo, sp = x.repo, state_path(x)
    say = lambda m: print(f"release: {m}", file=sys.stderr, flush=True)
    state = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else None
    if state is None:
        if dirty(repo):
            raise ContribError(f"{repo} has uncommitted changes")
        if not has_ref(repo, f"refs/heads/{BRANCH}"):
            raise ContribError(f"no {BRANCH} branch in {repo}")
        if push:
            git(repo, "fetch", "-q", "origin")
            for b in (MAIN, BRANCH):
                if has_ref(repo, f"refs/remotes/origin/{b}"):
                    r = git(repo, "merge-base", "--is-ancestor", f"origin/{b}", b, check=False)
                    if r.returncode:
                        raise ContribError(f"origin/{b} has commits that local {b} lacks; pull first")
        git(repo, "switch", "-q", BRANCH)
        left = unreviewed(x)
        if left:
            raise ContribError("not reviewed yet (run review):\n  " + "\n  ".join(left))
        probs = check_contributions(x.root, repo, MAIN)
        if probs:
            raise ContribError("contributions do not pass the checks:\n  " + "\n  ".join(probs))
        orders = changed_orders(repo, x.paths.entries_dir, MAIN, BRANCH)
        git(repo, "switch", "-q", MAIN)
        if not orders:
            say("no changed entries; nothing to release")
            return 0
        git(repo, "merge", "-q", "--no-ff", BRANCH, "-m",
            f"Release: contributions ({len(orders)} entries)\n\nEntries changed:\n"
            + "\n".join(f"- {n:05d}" for n in orders))
        say(f"merged {BRANCH} into {MAIN}: entries {orders}")
        logs = repo.parent / f"{repo.name}-logs" / f"release-{dt.date.today():%Y%m%d}"
        state = {"entries": orders, "log_dir": str(logs)}
        CACHE.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(state) + "\n", encoding="utf-8")   # before the deletes: resumable
        for e in x.paths.entries_dir.glob("*.json"):
            if int(e.name[:5]) in orders:
                (x.paths.audio_dir / f"{e.stem}.mp3").unlink(missing_ok=True)
    else:
        say(f"resuming: entries {state['entries']}")
        if current_branch(repo) != MAIN:
            raise ContribError(f"resume expects {repo} on {MAIN}")
    orders = state["entries"]
    cmd = [str(audio_python), str(REPO / "tools" / "audio.py"), "run", str(x.root.resolve()),
           "--repo", str(repo), "--entries", ",".join(map(str, orders)),
           "--log-dir", state["log_dir"], "--device", device, "--asr", asr]
    say("audio: " + " ".join(cmd))
    if subprocess.run(cmd).returncode:
        raise ContribError("audio run failed; fix it and run release again (it resumes)")
    missing = [n for n in orders if not any(x.paths.audio_dir.glob(f"{n:05d} *.mp3"))]
    if missing:
        raise ContribError(f"no mp3 for entries {missing}; run release again (it resumes)")
    thanks = write_thanks(x)
    pdfs = []
    for book in x.cfg.books:
        model = pdf.build_model(x.root, book, None, repo)
        out = x.paths.book_pdf(book)
        pdf.compile_pdf(model, out)
        pdfs.append(out)
        say(f"built {out.name}")
    probs = check_language(x.root, repo=repo)
    if probs:
        raise ContribError("validate/checker on main failed (not committed; release resumes):\n  "
                           + "\n  ".join(probs))
    # audio.py writes each mp3's timings with it (and commits nothing without --push)
    commit(repo, [x.paths.audio_dir, x.paths.timings_dir, thanks, *pdfs],
           f"Release: audio, timings, THANKS.md and books for {len(orders)} entries\n\n"
           f"Re-recorded by tools/audio.py; books by tools/pdf.py (tools/contrib.py release).")
    git(repo, "branch", "-f", BRANCH, MAIN)
    if push:
        if not push_branch(repo, MAIN) or not push_branch(repo, BRANCH):
            raise ContribError("push failed; fix it, then push main and contributions by hand")
    sp.unlink()
    review_md = Path(state["log_dir"]) / "REVIEW.md"
    say(f"done. {BRANCH} now equals {MAIN}. Listen to the fallback lines in {review_md}, if any.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.contrib", description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=["add", "review", "release", "thanks"])
    ap.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
    ap.add_argument("mail", type=Path, nargs="?", help="add: the contributor's TOML file")
    add_repo_args(ap, push=True)
    ap.add_argument("--apply", type=Path, help="review: apply this proposals file")
    ap.add_argument("--again", action="store_true", help="review: also sentences reviewed before")
    ap.add_argument("--batch", type=int, default=10, help="review: entries per model call")
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(PRICES))
    ap.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--audio-python", type=Path, default=REPO / ".venv" / "bin" / "python")
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--asr", default="torch", choices=["faster", "torch"])
    a = ap.parse_args(argv)
    if (a.mode == "add") != (a.mail is not None):
        ap.error("add takes the mail file; the other modes take none")
    repo = require_repo(a.repo, git_checkout=a.mode != "thanks")
    x = Ctx.make(a.lang, repo)
    try:
        if a.mode == "add":
            return cmd_add(x, a.mail, a.push)
        if a.mode == "review":
            if a.apply:
                return cmd_apply(x, a.apply, a.push)
            return cmd_review(x, a.model, a.effort, a.batch, a.retries, a.again, a.push)
        if a.mode == "release":
            return cmd_release(x, a.push, a.audio_python, a.device, a.asr)
        return cmd_thanks(x)
    except ContribError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
