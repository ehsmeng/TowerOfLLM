"""Sentence checker: the known-words rule, enforced by code.

Every sentence in entry N may use only word forms 1..N (learning order, from
``json/words.json`` in the course repo). Every example of a grammar concept may use only
forms with order <= that concept's ``first_entry``. ``verbs.json`` conjugation
tables are exempt.

A sentence marked ``ahead: true`` (a meaning the known words can't show yet)
may use forms from later in the course, but every token must still be in
``words.json`` (or a name), and it must really use at least one later form;
otherwise it is a regular sentence and should drop the flag. The PDF lists
those later words under the sentence (``Vocabulary.later``).

Structure and cross-file consistency are checked by ``tools.schema``; this
checker runs that first and stops if it fails, so it never reasons about
malformed data.

Tokenization (same as the frequency build in tools/frequency.py, so a token
here is the same thing that was counted there):

- Tokens are runs of letters with internal hyphens/apostrophes (``E-Mail``).
  Punctuation is stripped. Digits are forbidden (``3``, ``2026`` are
  violations): numbers are written as words, and those (``drei``) must be
  known forms like any other.
- Clitics are split by the language hook ``split_clitics`` (``geht's`` ->
  ``geht`` + ``es``). An apostrophe part the hook would drop (``wie'n``) is a
  violation: write it out. (A trailing ``hab'`` is caught anyway, as ``hab``
  is not a form.)
- Spelling is modernized by the language hook ``modernize`` before matching
  (``daß`` -> ``dass``), the same normalization the frequency count used.
  A language with ``STRICT_SPELLING = True`` (French: 1990 rectified
  spelling) instead flags a token whose spelling ``modernize`` would change
  (``dîner`` -> write ``diner``); a change of case alone is never flagged.
- Shared placeholders: a token in the language's ``SHARED`` map (French
  ``l'`` -> ``le``/``la``) is known from the earliest order of its targets, and
  ``later`` reports that target form.
- Word-list-aware splitting: a language hook ``bind_words(forms)`` is called
  by ``Vocabulary.for_language`` with every word-list form before any check.
  Hebrew uses it to split prefix clitics off pointed text (וּבַבַּיִת ->
  וְ + בְּ + בַּיִת) and to match tokens under its niqqud normalization
  (``hebrew/wordlist.py``).
- Whole-sentence splitting: a language hook ``split_text(text)`` replaces
  the token rules above (``TOKEN_RE``, ``split_clitics``, ``modernize``)
  and returns the sentence's forms itself. Korean runs its morphological
  analyzer (Kiwi) on the sentence, as the frequency build did on each corpus
  line, so 학교에 counts as 학교 + 에 (``korean/wordlist.py``).
- Registers: with a language hook ``text_register(text)`` (Korean), a
  sentence or example whose stored ``register`` differs from what the hook
  reads from its text is reported.
- Extra rules: an optional language hook ``check_text(text)`` returns
  ``(token, reason)`` pairs for problems the token rules can't see (French:
  a missing elision such as ``je ai``).
- Case: a token must match a form exactly. In an *ambiguous* position (sentence
  start, or after ``. ! ? : ;``, a quote or a dash) a capitalized token also
  matches its lowercased form, since the capital there only marks position.
  So mid-sentence ``Essen`` needs the noun entry, ``Ich bin hier.`` needs ``ich``.
- Contractions (``im``, ``zum``) and separable-verb particles (``auf``) are
  plain tokens: known only once that exact form has been introduced.
- Entries: with an explicit ``--to``, every order in the range must have an
  entry file; a missing one is a violation, not silently skipped.
- Proper names: forms that the language module lists in ``NAMES`` with category
  ``person`` or ``place`` (``<lang>/names.txt`` for German) always pass.

Contributed sentences (``--contributions``): sentences a reader suggested
(``tools.contrib``) are the entry sentences whose text is not in the same
entry on ``--base`` (default ``main``; compared with the merge base, so main
moving on doesn't count). For each, the checker counts the distinct forms it
uses from after its entry (owner rule, 2026-12-09):
- 0: a regular sentence (``ahead`` must be off);
- 1-2: ``ahead: true``;
- 3 or more, or a token not in ``words.json`` at all: reported to the owner,
  never rewritten (the sentence is dropped or kept for a later book).
``tools.contrib review`` sets the ``ahead`` flag from this; the checker only
reports. Everything else (schema, the normal rule) is checked as usual, except
the line timings: changed entries are re-recorded only at release.

CLI:
    python -m tools.checker german --repo ../TowerOfLLM-German                  # all entries
    python -m tools.checker german --repo ../TowerOfLLM-German --from 1 --to 100
    python -m tools.checker german --repo ../TowerOfLLM-German --contributions  # on branch contributions
Exit 0 = clean, 1 = schema errors or violations (one line each on stderr).
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Iterator

from tools.frequency import AMBIGUOUS_GAP_RE, TOKEN_RE, load_language_module
from tools.repo import add_repo_args, require_repo
from tools.schema import (Entry, Grammar, LanguagePaths, WordList, load_json,
                          stem, validate_language)

ALLOWED_NAME_CATEGORIES = {"person", "place"}
APOSTROPHE_RE = re.compile(r"['’]")
DIGITS_RE = re.compile(r"\d+")


@dataclass
class Token:
    text: str
    ambiguous: bool       # capital carries no information here
    elided: bool = False  # whole raw token; split_clitics dropped part of it
    spelled: str = ""     # the part as written, before modernize ("" = same as text)


@dataclass
class Violation:
    where: str        # e.g. "00015 war meanings[0].sentences[2]"
    sentence: str
    token: str
    reason: str

    def __str__(self) -> str:
        return f"{self.where}: {self.token!r} {self.reason} -- {self.sentence!r}"


def tokenize(text: str, lang: ModuleType | None = None) -> Iterator[Token]:
    split_text = getattr(lang, "split_text", None)
    if split_text:
        for k, form in enumerate(split_text(text)):
            yield Token(form, k == 0)
        return
    prev_end = None
    for m in getattr(lang, "TOKEN_RE", TOKEN_RE).finditer(text):
        gap = text[prev_end:m.start()] if prev_end is not None else ""
        ambiguous = prev_end is None or bool(AMBIGUOUS_GAP_RE.search(gap))
        prev_end = m.end()
        raw = m.group()
        split = getattr(lang, "split_clitics", None)
        modernize = getattr(lang, "modernize", None)
        parts = split(raw) if split else [raw]
        # Elided: split_clitics dropped an apostrophe part (French "l'on").
        # Count the segments the parts still hold, so a whole word kept with
        # its apostrophe (aujourd'hui, quelqu'un) is not counted as a drop.
        if sum(len(APOSTROPHE_RE.split(p)) for p in parts) < len(APOSTROPHE_RE.split(raw)):
            yield Token(raw, ambiguous, elided=True)
        for k, part in enumerate(parts):
            new = modernize(part) if modernize else part
            yield Token(new, ambiguous and k == 0, spelled=part if new != part else "")


class Vocabulary:
    """Word forms with their learning order, plus always-allowed names."""

    def __init__(self, words: WordList, names: set[str],
                 shared: dict[str, tuple[str, ...]] | None = None):
        self.order = {w.form: w.order for w in words.words}
        self.names = names
        # Shared placeholder (French "l'") -> its earliest target form in the list.
        self.alias: dict[str, str] = {}
        for ph, targets in (shared or {}).items():
            known = [t for t in targets if t in self.order]
            if known:
                self.alias[ph] = min(known, key=self.order.__getitem__)

    @classmethod
    def for_language(cls, words: WordList, lang: ModuleType | None) -> "Vocabulary":
        """The vocabulary with the language module's names and SHARED placeholders.
        A module with a ``bind_words(forms)`` hook gets the word-list forms first
        (Hebrew: prefixes are split against them)."""
        bind = getattr(lang, "bind_words", None) if lang else None
        if bind:
            bind([w.form for w in words.words])
        return cls(words, _names(lang), getattr(lang, "SHARED", None) if lang else None)

    def _order(self, text: str) -> int | None:
        if text in self.order:
            return self.order[text]
        return self.order.get(self.alias[text]) if text in self.alias else None

    def form_of(self, text: str) -> str:
        """The word-list form a known token stands for (a placeholder's target)."""
        return self.alias.get(text, text)

    def first_order(self, tok: Token) -> int | None:
        """Earliest order at which `tok` becomes usable; 0 for names; None if never."""
        if tok.text in self.names:
            return 0
        cands = [self._order(tok.text)]
        if tok.ambiguous and tok.text[:1].isupper():
            cands.append(self._order(tok.text[:1].lower() + tok.text[1:]))
        cands = [c for c in cands if c is not None]
        return min(cands) if cands else None

    def check(self, text: str, upto: int, where: str, lang: ModuleType | None,
              ahead: bool = False) -> list[Violation]:
        out = [Violation(where, text, d, "digits not allowed (write the number as a known word)")
               for d in DIGITS_RE.findall(text)]
        strict = bool(getattr(lang, "STRICT_SPELLING", False))
        extra = getattr(lang, "check_text", None)
        if extra:
            out += [Violation(where, text, t, r) for t, r in extra(text)]
        n_later = 0
        for tok in tokenize(text, lang):
            if tok.elided:
                out.append(Violation(where, text, tok.text, "drops an apostrophe part (write it out)"))
                continue
            if strict and tok.spelled and tok.spelled.lower() != tok.text.lower():
                out.append(Violation(where, text, tok.spelled,
                                     f"old spelling (write {tok.text!r})"))
            first = self.first_order(tok)
            if first is None:
                out.append(Violation(where, text, tok.text, "not in word list"))
            elif first > upto:
                n_later += 1
                if not ahead:
                    out.append(Violation(where, text, tok.text, f"not known until order {first} (limit {upto})"))
        if ahead and n_later == 0:
            out.append(Violation(where, text, "ahead", "marked ahead but uses only known words "
                                                       "(drop the flag)"))
        return out

    def later(self, text: str, upto: int, lang: ModuleType | None) -> list[tuple[str, int]]:
        """Forms in `text` taught after `upto`, as (word-list form, order), each once, in text order."""
        out: list[tuple[str, int]] = []
        seen: set[str] = set()
        for tok in tokenize(text, lang):
            first = self.first_order(tok)
            if first is None or first <= upto:
                continue
            form = tok.text if self._order(tok.text) == first else tok.text[:1].lower() + tok.text[1:]
            form = self.form_of(form)
            if form not in seen:
                seen.add(form)
                out.append((form, first))
        return out


MAX_CONTRIB_LATER = 2   # a contributed sentence with 1..this many later forms becomes ahead


@dataclass
class Contributed:
    """One contributed sentence and what the known-words rule makes of it."""
    order: int
    form: str
    meaning: int
    index: int
    text: str
    later: list[tuple[str, int]]      # forms after the entry, (form, order)
    unknown: list[str]                # tokens not in words.json (nor names)
    ahead: bool                       # the flag as stored

    @property
    def where(self) -> str:
        return f"{stem(self.order, self.form)} meanings[{self.meaning}].sentences[{self.index}]"

    @property
    def verdict(self) -> str:
        """'regular', 'ahead' or 'report' (owner decides)."""
        if self.unknown or len(self.later) > MAX_CONTRIB_LATER:
            return "report"
        return "ahead" if self.later else "regular"

    def why(self) -> str:
        """Why the verdict is 'report'."""
        if self.unknown:
            return f"uses {', '.join(map(repr, self.unknown))} (not in the word list)"
        return (f"uses {len(self.later)} later forms ({', '.join(f'{f} {o}' for f, o in self.later)}); "
                f"at most {MAX_CONTRIB_LATER} may be borrowed")

    def problem(self) -> str | None:
        v = self.verdict
        if v == "report":
            return f"{self.where}: {self.why()}; for the owner -- {self.text!r}"
        if self.ahead != (v == "ahead"):
            return (f"{self.where}: should be {'ahead' if v == 'ahead' else 'regular'} "
                    f"({len(self.later)} later form(s)) -- {self.text!r}")
        return None


def base_entry_texts(repo: Path, entries_dir: Path, base: str) -> dict[str, set[str]]:
    """Entry filename -> sentence texts in that entry at the merge base of
    ``base`` and HEAD (files missing there map to an empty set)."""
    from tools.repo import git
    import json as _json
    mb = git(repo, "merge-base", base, "HEAD").stdout.strip()
    rel = entries_dir.resolve().relative_to(repo.resolve()).as_posix()
    changed = git(repo, "diff", "--name-only", "-z", mb, "--", rel).stdout.split("\0")
    out: dict[str, set[str]] = {}
    for p in filter(None, changed):
        name = Path(p).name
        r = git(repo, "show", f"{mb}:{p}", check=False)
        texts: set[str] = set()
        if r.returncode == 0:
            for m in _json.loads(r.stdout)["meanings"]:
                texts |= {s["text"] for s in m["sentences"]}
        out[name] = texts
    return out


def contributed(paths: LanguagePaths, vocab: Vocabulary, lang: ModuleType | None,
                base: str = "main") -> list[Contributed]:
    """Sentences in the working tree's entries that the merge base with ``base`` lacks."""
    old = base_entry_texts(paths.out, paths.entries_dir, base)
    out: list[Contributed] = []
    for name, texts in sorted(old.items()):
        p = paths.entries_dir / name
        if not p.exists():
            continue
        e = load_json(Entry, p)
        for i, m in enumerate(e.meanings):
            for j, s in enumerate(m.sentences):
                if s.text in texts:
                    continue
                unknown = [t.text for t in tokenize(s.text, lang) if vocab.first_order(t) is None]
                out.append(Contributed(e.order, e.form, i, j, s.text,
                                       vocab.later(s.text, e.order, lang), unknown, s.ahead))
    return out


def check_contributions(root: Path, repo: Path, base: str = "main") -> list[str]:
    """The full check, plus the contributed-sentence rule against ``base``. Line timings are
    not checked: the changed entries are re-recorded only at release (tools.contrib)."""
    out = check_language(root, repo=repo, timings=False)
    if any(x.startswith("schema: ") for x in out):
        return out
    paths = LanguagePaths(root, repo)
    lang = load_language_module(root) if paths.wordlist.exists() else None
    vocab = Vocabulary.for_language(load_json(WordList, paths.words), lang)
    return out + [p for c in contributed(paths, vocab, lang, base) if (p := c.problem())]


def _names(lang: ModuleType | None) -> set[str]:
    names = getattr(lang, "NAMES", {}) if lang else {}
    return {f for f, cat in names.items() if cat in ALLOWED_NAME_CATEGORIES}


def _register_mismatch(t, where: str, lang: ModuleType | None) -> list[str]:
    """A stored ``register`` that the language's optional ``text_register``
    hook reads differently from the text (an edited sentence keeps its old
    label). A missing register is the validator's; a mixed text, check_text's."""
    hook = getattr(lang, "text_register", None)
    if hook is None or t.register is None:
        return []
    found = hook(t.text)
    if found is None or found == t.register:
        return []
    return [str(Violation(where, t.text, "register",
                          f"marked {t.register!r} but reads as {found!r}"))]


def check_language(root: Path, lo: int = 1, hi: int | None = None,
                   repo: Path | None = None, timings: bool = True) -> list[str]:
    """Return schema errors (if any, nothing else is checked) or violations
    for entries and grammar concepts whose order / first_entry is in [lo, hi].
    ``root`` is the hub input directory, ``repo`` the output repo (default ``root``);
    ``timings`` as in ``validate_language``."""
    errs = validate_language(root, repo, timings)
    if errs:
        return [f"schema: {e}" for e in errs]

    paths = LanguagePaths(root, repo)
    lang = load_language_module(root) if paths.wordlist.exists() else None
    vocab = Vocabulary.for_language(load_json(WordList, paths.words), lang)
    in_range = lambda n: n >= lo and (hi is None or n <= hi)

    out: list[str] = []
    seen: set[int] = set()
    if paths.entries_dir.exists():
        for p in sorted(paths.entries_dir.glob("*.json")):
            e = load_json(Entry, p)
            if not in_range(e.order):
                continue
            seen.add(e.order)
            for i, m in enumerate(e.meanings):
                for j, s in enumerate(m.sentences):
                    where = f"{stem(e.order, e.form)} meanings[{i}].sentences[{j}]"
                    out += map(str, vocab.check(s.text, e.order, where, lang, ahead=s.ahead))
                    out += _register_mismatch(s, where, lang)

    if hi is not None:
        forms = {o: f for f, o in vocab.order.items()}
        for n in range(lo, hi + 1):
            if n not in seen:
                label = stem(n, forms[n]) if n in forms else f"{n:05d}"
                out.append(f"{label}: entry missing (range {lo}..{hi})")

    if paths.grammar.exists():
        for c in load_json(Grammar, paths.grammar).concepts:
            if not in_range(c.first_entry):
                continue
            for j, ex in enumerate(c.examples):
                where = f"grammar '{c.id}' (first_entry {c.first_entry}) examples[{j}]"
                out += map(str, vocab.check(ex.text, c.first_entry, where, lang))
                out += _register_mismatch(ex, where, lang)

    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.checker", description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
    add_repo_args(ap)
    ap.add_argument("--from", dest="lo", type=int, default=1, help="first entry order (default 1)")
    ap.add_argument("--to", dest="hi", type=int, default=None, help="last entry order (default: all)")
    ap.add_argument("--contributions", action="store_true",
                    help="also check sentences added since --base (reader contributions)")
    ap.add_argument("--base", default="main", help="branch the contributions are compared with")
    a = ap.parse_args(argv)
    if a.contributions:
        problems = check_contributions(a.lang, require_repo(a.repo, git_checkout=True), a.base)
        rng = f"all, contributions vs {a.base}"
    else:
        problems = check_language(a.lang, a.lo, a.hi, require_repo(a.repo))
        rng = f"{a.lo}..{a.hi if a.hi is not None else 'end'}"
    for line in problems:
        print(line, file=sys.stderr)
    print(f"{a.lang}: {len(problems)} problem(s) in entries {rng}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
