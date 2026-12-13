"""Generate json/verbs.json (in the course repo, --repo): the most common verbs with full conjugation tables.

Language-neutral pipeline. Everything language-specific (persons, tenses, the
kaikki tag mapping, prompts, form and example checks) comes from the ``VERBS``
hook dict in ``<lang>/wordlist.py``, loaded as a ``VerbLang`` (see its fields).

1. **Index** the kaikki.org Wiktionary extract (English Wiktionary, entries of
   the language; ``cache/kaikki/<lang>/``, gitignored, downloaded once) into
   ``cache/kaikki/<lang>/verb-index.json``: per verb, its single-word forms and
   its conjugation table by (tense, person).
2. **Readings.** For every form in ``words.json``: if it has an entry, its
   VERB/AUX ``meanings[].base`` give the verbs; otherwise ``simplemma`` (or the
   language's ``lemmatizer`` hook: Hebrew, which simplemma lacks, takes the one
   kaikki paradigm with the form) gives the lemma and the kaikki index gives
   every verb whose paradigm contains the form. With ``index_key`` (Hebrew),
   forms are looked up and compared under that key (niqqud spelling variants). A form is *unambiguous* when exactly one verb claims it and nothing
   else does (entry: only verb meanings of that base; no entry: simplemma's
   lemma is that verb and no other paradigm has the form). simplemma is
   checked against the entries' bases; disagreements are reported.
3. **Rank.** ``lower[v]`` sums unambiguous counts, ``upper[v]`` adds every
   ambiguous form that could be ``v``. Every verb whose upper bound reaches the
   N-th largest lower bound is a candidate, so no verb outside the candidates
   can make the top N. The model estimates, for each ambiguous form of a
   candidate, the share of its count per reading (each verb, plus "other",
   i.e. non-verb uses). ``total_count = lower + sum(round(count * share))``,
   and partly counted forms are stored as ``count_splits``.
4. **Generate** each of the top N verbs (one structured-output call): every
   tense, participles, and one minimal example sentence per form. Checked
   in-process (all tenses and persons present, each example uses its form,
   the language's own form and example checks) and cross-checked against
   kaikki. Problems get ``--retries`` retries: problems in existing cells or
   fields are sent with the repair prompt and come back as patches (since
   2026-12); a wrong structure (missing persons or tenses, wrong base) gets a
   new full table. Any kaikki mismatch still left is reported, never silently
   dropped.
5. **Review and repair** (default on): a second call flags problems in forms
   or examples. A repair call then acts on every flag: it fixes the example or
   translation (or a form, which must still pass the checks and the kaikki
   cross-check), or dismisses the flag when it is not a real error. It returns
   only patches for the cells and fields it changes (it cannot add or drop a
   cell or tense), which are applied to a copy of the verb. A
   ``review_texts`` hook (Hebrew: the nakdan's niqqud check) adds its comments
   on new or rewritten example sentences to the reviewer's flags. The
   repaired verb is reviewed again, up to ``--repair-rounds`` times. Flags are
   never written to verbs.json (human review 2026-11-28: no reviewer comments
   in the appendix); any flag still open after the last round is listed in
   the report and printed to stderr for a human.

Model output is cached per step under ``cache/verbs/<lang>/`` (shares,
generated, reviewed and repaired verbs), so a re-run resumes; ``--force``
regenerates the verbs (shares stay cached unless ``--reshare``). The API key
is read from ``TOWER_ANTHROPIC_KEY`` only. A report of the ranking, the
simplemma check and all kaikki mismatches is written to
``cache/verbs/<lang>/report.md``.

CLI:
    python -m tools.verbs german --repo ../TowerOfLLM-German               # rank + generate + review -> <repo>/json/verbs.json
    python -m tools.verbs german --repo ../TowerOfLLM-German --rank-only   # print the ranking (needs the share call)
    python -m tools.verbs french --repo ../TowerOfLLM-French --only être,avoir --force
    python -m tools.verbs hebrew --repo ../TowerOfLLM-Hebrew --rank-only

words.json and the entries are read from ``--repo``; verbs.json is written and
committed there (pushed with ``--push``).
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from pydantic import BaseModel

from tools.repo import add_repo_args, check_push, commit, push, require_repo
from tools.schema import (SCHEMA_VERSION, CountSplit, Entry, Example, LanguagePaths, Verb,
                          Verbs, VerbTense, WordList, dump_json, load_config, load_json,
                          validate_language)

REPO = Path(__file__).resolve().parent.parent
KAIKKI_ROOT = REPO / "cache" / "kaikki"
CACHE_ROOT = REPO / "cache" / "verbs"
DEFAULT_TOP = 20
VERB_POS = {"VERB", "AUX"}
OTHER = "other"

TOKEN_RE = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
WORD_RE = re.compile(r"^[^\W\d_]+$")


def tokens(text: str) -> list[str]:
    return [t.lower() for t in TOKEN_RE.findall(text)]


def form_words(form: str) -> list[set[str]]:
    """Default: each word of the form must occur as itself."""
    return [{w} for w in tokens(form)]


# ---------------------------------------------------------------------------
# Language hooks
# ---------------------------------------------------------------------------


@dataclass
class VerbLang:
    """Language tables and hooks for the verb appendix: the ``VERBS`` dict in
    ``<lang>/wordlist.py`` supplies every field without a default (``key``,
    ``name`` and ``code`` come from the directory and ``language.toml``)."""
    key: str                                   # hub directory name, e.g. "german" (cache subdirectory)
    name: str                                  # "German" (used in retry prompts)
    code: str                                  # kaikki lang_code and simplemma language, e.g. "de"
    kaikki_url: str
    persons: dict[str, str]                    # label -> English, display order
    finite_persons: list[str]
    imperative: str                            # tense id of the imperative
    imperative_persons: list[str]
    tenses: list[tuple[str, str]]              # (id, label) in display order
    optional_tenses: set[str]                  # tenses a verb may lack (imperative of modals)
    prompts: dict[str, str]                    # "shares", "gen", "review", "repair" system prompts
    kaikki_cell: Optional[Callable[[set[str]], Optional[tuple[str, str]]]] = None
    # (word, kaikki forms) -> paradigm dict; default `paradigm` with `kaikki_cell`. A paradigm may
    # carry "absent": {tense: [persons kaikki marks as nonexistent]} (impersonal verbs).
    paradigm: Optional[Callable[[str, list[dict]], dict]] = None
    # (paradigm, all indexed verbs) -> {tense: {person: [accepted forms]}} for the cross-check
    expected_cells: Optional[Callable[[dict, dict], dict]] = None
    # a table cell's form as kaikki spells it (e.g. strip "j'" / "que je"); default unchanged
    cell_key: Callable[[str, str, str], str] = lambda tense, person, form: form
    form_words: Callable[[str], list[set[str]]] = form_words   # words an example must contain
    text_tokens: Callable[[str], list[str]] = tokens
    ersatz_infinitive: bool = False            # German: "habe kommen können" uses "habe gekonnt"
    # A form with an entry is also ambiguous when another kaikki paradigm or a kaikki non-verb
    # word has it (French "suis" = être, though the entry omits suivre; "avoir" the noun).
    entry_kaikki_readings: bool = False
    headword: Callable[[str], str] = lambda w: w   # index key for a kaikki headword (French: 1990 spelling)
    keep_verb: Callable[[dict, dict], bool] = lambda rec, p: True   # (kaikki record, paradigm) -> index it?
    entry_base: Callable[[str], str] = lambda b: b  # an entry meaning's base as a ranked verb (se passer -> passer)
    check_forms: Callable[..., list[str]] = lambda g: []        # GenVerb -> problems
    check_example: Callable[[str, str, str], list[str]] = lambda text, form, tense: []
    normalize_text: Callable[[str], str] = lambda t: t           # applied to every example sentence
    nonverb_example: str = "a non-verb homograph"                # for the notes
    notes: str = ""                                              # language notes appended to verbs.json notes
    # Structured-output model of a generated verb (default GenVerb: present and past participle).
    # Another model needs `participles` to say which of its fields go into Verb.participles.
    gen_model: type = None                                       # None: GenVerb
    participles: Callable[..., dict[str, str]] = None            # gen verb -> {kind: form}; None: GenVerb's two
    verb_note: Callable[..., str] = lambda g: ""                 # gen verb -> text put before a verb's notes
    # Per-verb exceptions (Hebrew: the biblical imperative of רָצָה). `tense_label(base, tense)`
    # replaces a tense's printed label for that verb; `verb_hint(base)` is appended to the
    # generate, retry, review and repair prompts of that verb. Defaults: none, prompts unchanged.
    tense_label: Callable[[str, str], Optional[str]] = lambda base, tense: None
    verb_hint: Callable[[str], str] = lambda base: ""
    # Lemmatizer for word-list forms without an entry: (kaikki index verbs) -> (form -> lemma);
    # None: simplemma for `code`. `lemmatizer_name` replaces "simplemma <version>" in report and notes.
    lemmatizer: Optional[Callable[[dict], Callable[[str], str]]] = None
    lemmatizer_name: Optional[str] = None
    # Key under which word-list forms and verb bases are looked up in the kaikki index, and
    # table forms are compared (Hebrew: niqqud spelling variants). The `paradigm` hook then
    # stores its "forms" as keys and names the verb by a key ("headword" in the paradigm);
    # after the readings, each verb is named by the entry base or word-list form with its key.
    index_key: Optional[Callable[[str], str]] = None
    # kaikki non-verb word -> its index form, or None if not a single word (default: WORD_RE)
    index_form: Optional[Callable[[str], Optional[str]]] = None
    bind_words: Optional[Callable] = None                        # word-list forms, before the checks run
    # Rank only verbs that have a kaikki verb paradigm; an entry's VERB base without one
    # (Hebrew יֵשׁ, צָרִיךְ) is dropped and listed in the report.
    kaikki_only: bool = False
    # Extra review of the example sentences: texts -> one list of comments per text, added to
    # the reviewer's issues as warnings (Hebrew: the nakdan's niqqud check). `check_ready`
    # says why it cannot run (checked before any API call), or None.
    review_texts: Optional[Callable[[list[str]], list[list[str]]]] = None
    check_ready: Optional[Callable[[], Optional[str]]] = None
    # Text -> its speech register, for a language with `registers` in language.toml (Korean:
    # the module's `text_register`); every example sentence gets one. None: no registers.
    text_register: Optional[Callable[[str], Optional[str]]] = None

    @property
    def tense_ids(self) -> list[str]:
        return [t for t, _ in self.tenses]

    @property
    def labels(self) -> dict[str, str]:
        return dict(self.tenses)

    def persons_of(self, tense: str) -> list[str]:
        return self.imperative_persons if tense == self.imperative else self.finite_persons

    @property
    def kaikki_dir(self) -> Path:
        return KAIKKI_ROOT / self.key

    @property
    def kaikki_path(self) -> Path:
        return self.kaikki_dir / self.kaikki_url.rsplit("/", 1)[-1]

    @property
    def index_path(self) -> Path:
        return self.kaikki_dir / "verb-index.json"

    @property
    def cache(self) -> Path:
        return CACHE_ROOT / self.key

    @property
    def model(self) -> type:
        return self.gen_model or GenVerb

    def parts(self, g) -> dict[str, str]:
        """The generated verb's Verb.participles."""
        if self.participles is not None:
            return self.participles(g)
        return {"present": g.present_participle, "past": g.past_participle}

    def lookup_key(self, form: str) -> str:
        return self.index_key(form) if self.index_key is not None else form

    def make_paradigm(self, word: str, forms: list[dict]) -> dict:
        if self.paradigm is not None:
            return self.paradigm(word, forms)
        return paradigm(forms, self.kaikki_cell)

    def expected(self, p: dict, verbs: dict | None = None) -> dict:
        if self.expected_cells is not None:
            return self.expected_cells(p, verbs or {})
        return {t: dict(c) for t, c in p.get("table", {}).items()}


def load_verb_lang(root: Path) -> VerbLang:
    from tools.frequency import load_language_module
    mod = load_language_module(root)
    if not hasattr(mod, "VERBS"):
        raise AttributeError(f"{root / 'wordlist.py'}: no VERBS hook (needed by tools.verbs)")
    cfg = load_config(root)
    return VerbLang(key=Path(root).resolve().name, name=cfg.name, code=cfg.code, **mod.VERBS)


# ---------------------------------------------------------------------------
# kaikki index
# ---------------------------------------------------------------------------


def paradigm(forms: list[dict], cell: Callable[[set[str]], Optional[tuple[str, str]]]) -> dict:
    """{"forms": [single-word forms], "table": {tense: {person: [variants]}}, "participles": {...}}"""
    single: set[str] = set()
    table: dict[str, dict[str, list[str]]] = {}
    parts: dict[str, list[str]] = {}
    for f in forms:
        form, tags = (f.get("form") or "").strip(), set(f.get("tags") or [])
        if not form or tags & {"table-tags", "inflection-template", "auxiliary", "romanization"}:
            continue
        form = unicodedata.normalize("NFC", form)
        if "participle" in tags and "multiword-construction" not in tags:
            kind = "present" if "present" in tags else "past" if "past" in tags else None
            if kind and form not in parts.setdefault(kind, []):
                parts[kind].append(form)
        if WORD_RE.match(form) and "multiword-construction" not in tags:
            single.add(form)
        c = cell(tags)
        if c:
            variants = table.setdefault(c[0], {}).setdefault(c[1], [])
            if form not in variants:
                variants.append(form)
    return {"forms": sorted(single), "table": table, "participles": parts}


def merge_paradigm(a: dict, b: dict) -> dict:
    out = {"forms": sorted(set(a["forms"]) | set(b["forms"])), "table": {}, "participles": {}}
    for src in (a["table"], b["table"]):
        for t, cells in src.items():
            for p, vs in cells.items():
                dst = out["table"].setdefault(t, {}).setdefault(p, [])
                dst += [v for v in vs if v not in dst]
    for src in (a["participles"], b["participles"]):
        for k, vs in src.items():
            dst = out["participles"].setdefault(k, [])
            dst += [v for v in vs if v not in dst]
    if "aux" in a or "aux" in b:
        out["aux"] = {}
        for src in (a.get("aux", {}), b.get("aux", {})):
            for t, xs in src.items():
                dst = out["aux"].setdefault(t, [])
                dst += [x for x in xs if x not in dst]
    if "absent" in a or "absent" in b:
        absent = {}
        for src in (a.get("absent", {}), b.get("absent", {})):
            for t, ps in src.items():
                for p in ps:
                    if p not in out["table"].get(t, {}) and p not in absent.setdefault(t, []):
                        absent[t].append(p)
        out["absent"] = {t: ps for t, ps in absent.items() if ps}
    if "headword" in a or "headword" in b:
        out["headword"] = a.get("headword") or b["headword"]
    return out


def build_index(lang: VerbLang) -> dict:
    src, dst = lang.kaikki_path, lang.index_path
    if not src.exists():
        sys.exit(f"error: {src} missing. Download it once (gitignored):\n"
                 f"  mkdir -p '{src.parent}' && curl -L -o '{src}' {lang.kaikki_url}")
    print(f"indexing {src.name} (verbs only) ...", file=sys.stderr)
    sha = hashlib.sha256()
    verbs: dict[str, dict] = {}
    nonverb: set[str] = set()
    with src.open("rb") as fh:
        for raw in fh:
            sha.update(raw)
            rec = json.loads(raw)
            if rec.get("lang_code") != lang.code:
                continue
            if rec.get("pos") != "verb":
                if rec.get("pos") not in ("name", "character", "symbol", "suffix", "prefix"):
                    for f in [rec.get("word", "")] + [x.get("form", "") for x in rec.get("forms") or []]:
                        f = unicodedata.normalize("NFC", f.strip())
                        if lang.index_form is not None:
                            if (k := lang.index_form(f)) is not None:
                                nonverb.add(k)
                        elif WORD_RE.match(f):
                            nonverb.add(f)
                continue
            senses = rec.get("senses") or []
            if senses and all(x.get("form_of") or "form-of" in (x.get("tags") or []) for x in senses):
                continue                     # an inflected form's own page ("wurde"), not a verb
            word = unicodedata.normalize("NFC", rec["word"])
            p = lang.make_paradigm(word, rec.get("forms") or [])
            if not lang.keep_verb(rec, p):
                continue
            # with index_key, a page without a canonical form is still named by a key
            word = lang.headword(p.get("headword") or lang.lookup_key(word))
            if WORD_RE.match(word):
                p["forms"] = sorted(set(p["forms"]) | {word})
            verbs[word] = merge_paradigm(verbs[word], p) if word in verbs else p
    index = {"source": lang.kaikki_url, "file": src.name, "sha256": sha.hexdigest(),
             "built": dt.date.today().isoformat(), "verbs": verbs, "nonverb": sorted(nonverb)}
    dst.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    print(f"  {len(verbs)} verbs -> {dst}", file=sys.stderr)
    return index


def load_index(lang: VerbLang, rebuild: bool = False) -> dict:
    if lang.index_path.exists() and not rebuild:
        return json.loads(lang.index_path.read_text(encoding="utf-8"))
    return build_index(lang)


# ---------------------------------------------------------------------------
# Readings and ranking
# ---------------------------------------------------------------------------


@dataclass
class Reading:
    form: str
    count: int
    verbs: set[str]                  # verbs this form can be a form of
    ambiguous: bool                  # needs a model share estimate
    glosses: list[str] = field(default_factory=list)   # entry meanings, for the share prompt


@dataclass
class Ranked:
    base: str
    total: int
    forms: list[tuple[str, int]]     # unambiguous forms with full count
    splits: list[CountSplit]         # partly counted forms


def readings(words: WordList, entries: dict[int, Entry], verbs: dict[str, dict],
             lemmatize: Callable[[str], str],
             nonverb: set[str] = frozenset(),
             entry_kaikki: bool = False,
             entry_base: Callable[[str], str] = lambda b: b,
             key: Callable[[str], str] | None = None) -> tuple[dict[str, Reading], list[str]]:
    """Verb readings per words.json form, plus simplemma-vs-entry disagreements.
    `nonverb`: forms that kaikki also lists for a non-verb word (possessive "sein").
    `entry_kaikki`: widen an entry's verb readings by kaikki (VerbLang.entry_kaikki_readings).
    `key`: the index key of a words.json form (VerbLang.index_key); default the form itself."""
    by_form: dict[str, set[str]] = {}
    for v, p in verbs.items():
        for f in p["forms"]:
            by_form.setdefault(f, set()).add(v)
    out: dict[str, Reading] = {}
    disagree: list[str] = []
    for w in words.words:
        k = key(w.form) if key is not None else w.form
        claims = by_form.get(k, set())
        e = entries.get(w.order)
        if e is not None and e.form == w.form:
            vb = {entry_base(mn.base) for mn in e.meanings if mn.pos in VERB_POS}
            lem = lemmatize(w.form)
            if vb and lem not in vb:
                disagree.append(f"{w.form}: entry bases {sorted(vb)}, simplemma '{lem}'")
            if not vb:
                continue
            other = any(mn.pos not in VERB_POS for mn in e.meanings)
            if entry_kaikki:
                vb = vb | claims
                other = other or k in nonverb
            glosses = [f"{mn.pos} {mn.base}: {mn.gloss}" for mn in e.meanings]
            out[w.form] = Reading(w.form, w.count, vb, other or len(vb) > 1, glosses)
            continue
        lem = lemmatize(w.form)
        # simplemma maps possessive "seinen" to "sein": trust it only inside the paradigm
        vb = set(claims) | ({lem} if lem in verbs and k in verbs[lem]["forms"] else set())
        if not vb:
            continue
        unambiguous = vb == {lem} and k not in nonverb
        out[w.form] = Reading(w.form, w.count, vb, not unambiguous)
    return out, disagree


def bounds(rs: dict[str, Reading]) -> tuple[dict[str, int], dict[str, int]]:
    lower: dict[str, int] = {}
    upper: dict[str, int] = {}
    for r in rs.values():
        for v in r.verbs:
            upper[v] = upper.get(v, 0) + r.count
            if not r.ambiguous:
                lower[v] = lower.get(v, 0) + r.count
    return lower, upper


def candidates(rs: dict[str, Reading], top: int) -> list[str]:
    """Every verb that could still make the top `top`: upper bound >= top-th lower bound."""
    lower, upper = bounds(rs)
    ranked = sorted(lower.values(), reverse=True)
    threshold = ranked[top - 1] if len(ranked) >= top else 0
    return sorted((v for v, u in upper.items() if u >= threshold), key=lambda v: -upper[v])


def rank(rs: dict[str, Reading], shares: dict[str, dict[str, float]], top: int) -> list[Ranked]:
    """Final ranking. `shares[form][reading]` for ambiguous forms (missing -> not counted)."""
    acc: dict[str, Ranked] = {}
    for r in sorted(rs.values(), key=lambda r: -r.count):
        for v in r.verbs:
            rk = acc.setdefault(v, Ranked(v, 0, [], []))
            if not r.ambiguous:
                rk.total += r.count
                rk.forms.append((r.form, r.count))
                continue
            share = shares.get(r.form, {}).get(v, 0.0)
            if share >= 1.0 or round(r.count * share) >= r.count or round(share * 100) >= 100:
                rk.total += r.count
                rk.forms.append((r.form, r.count))
            elif share > 0 and round(r.count * share) > 0:
                rk.total += round(r.count * share)
                rest = {k: s for k, s in shares[r.form].items() if k != v and s > 0}
                note = "rest: " + ", ".join(
                    (f"non-verb {round(s * 100)}%" if k == OTHER else f"'{k}' {round(s * 100)}%")
                    for k, s in sorted(rest.items(), key=lambda kv: -kv[1])) if rest else None
                rk.splits.append(CountSplit(r.form, r.count, round(share, 3), note))
    return sorted(acc.values(), key=lambda x: (-x.total, x.base))[:top]


# ---------------------------------------------------------------------------
# Model I/O
# ---------------------------------------------------------------------------


class GenShare(BaseModel):
    reading: str                     # a verb infinitive from the offered list, or "other"
    share: float


class GenFormShares(BaseModel):
    form: str
    shares: list[GenShare]
    reason: str


class GenShares(BaseModel):
    forms: list[GenFormShares]


class GenForm(BaseModel):
    person: str
    form: str


class GenExample(BaseModel):
    person: str
    text: str
    en: str


class GenTense(BaseModel):
    tense: str
    forms: list[GenForm]
    examples: list[GenExample]


class GenVerb(BaseModel):
    base: str
    translation: str
    present_participle: str
    past_participle: str
    tenses: list[GenTense]


class ReviewIssue(BaseModel):
    tense: str
    person: str
    severity: str                    # "error" | "warning"
    comment: str


class VerbReview(BaseModel):
    issues: list[ReviewIssue]


class RepairAction(BaseModel):
    tense: str
    person: str
    action: str                      # "fixed" | "dismissed"
    reason: str


class CellPatch(BaseModel):
    """New values for one existing table cell; a field left out stays as it is."""
    tense: str
    person: str
    form: Optional[str] = None
    text: Optional[str] = None       # the example sentence
    en: Optional[str] = None         # its English translation


def patch_fields(model: type) -> list[str]:
    """The top-level fields of a verb model a repair may patch: every str field but `base`."""
    return [k for k, f in model.model_fields.items() if f.annotation is str and k != "base"]


def _repair_model(model: type) -> type:
    """The repair request for verb model `model`: cell patches, field patches, actions."""
    from typing import Literal
    from pydantic import create_model
    names = tuple(patch_fields(model))
    field_patch = create_model("FieldPatch", field=(Literal[names], ...), value=(str, ...))
    return create_model("GenRepair", patches=(list[CellPatch], ...),
                        fields=(list[field_patch], ...), actions=(list[RepairAction], ...))


GenRepair = _repair_model(GenVerb)   # repair request of 2026-12: patches, not the whole verb
_REPAIR_MODELS: dict[type, type] = {GenVerb: GenRepair}


def repair_model(lang: "VerbLang") -> type:
    """GenRepair, or for another `gen_model` the same shape for that model's fields."""
    if lang.model not in _REPAIR_MODELS:
        _REPAIR_MODELS[lang.model] = _repair_model(lang.model)
    return _REPAIR_MODELS[lang.model]


def apply_patches(g: GenVerb, out) -> tuple[GenVerb, list[str]]:
    """(a deep copy of `g` with the repair's patches applied, problems). A patch for a tense
    or person the verb has no cell for, or a field it has not, is a problem, not an error, and
    so is a second patch for the same cell or field (only the first is applied)."""
    v = g.model_copy(deep=True)
    problems: list[str] = []
    seen_fields: set[str] = set()
    for fp in out.fields:
        if fp.field in seen_fields:
            problems.append(f"field patch: '{fp.field}' is patched more than once "
                            "(merge them into one patch)")
        elif fp.field in patch_fields(type(v)):
            seen_fields.add(fp.field)
            setattr(v, fp.field, fp.value)
        else:
            problems.append(f"field patch: '{fp.field}' cannot be patched")
    tenses = {t.tense: t for t in v.tenses}
    seen_cells: set[tuple[str, str]] = set()
    for c in out.patches:
        if (c.tense, c.person) in seen_cells:
            problems.append(f"patch {c.tense}.{c.person}: the cell is patched more than once "
                            "(merge them into one patch)")
            continue
        seen_cells.add((c.tense, c.person))
        t = tenses.get(c.tense)
        if t is None:
            problems.append(f"patch {c.tense}.{c.person}: the verb has no tense '{c.tense}'")
            continue
        f = next((f for f in t.forms if f.person == c.person), None)
        e = next((e for e in t.examples if e.person == c.person), None)
        if f is None or e is None:
            problems.append(f"patch {c.tense}.{c.person}: the tense has no cell for person "
                            f"'{c.person}' (patches cannot add cells)")
            continue
        if c.form is not None:
            f.form = c.form
        if c.text is not None:
            e.text = c.text
        if c.en is not None:
            e.en = c.en
    return v, problems


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------


def uses_form(text: str, form: str, base: str, past_participle: str, lang: VerbLang) -> bool:
    """Every word of `form` occurs in `text` (any alternative of a word, e.g. an agreed
    participle "allé(e)s"); with `lang.ersatz_infinitive` a past participle may be replaced
    by the infinitive (German Ersatzinfinitiv: "habe kommen können")."""
    have = lang.text_tokens(text)
    for alts in lang.form_words(form):
        if alts & set(have):
            continue
        if (lang.ersatz_infinitive and past_participle.lower() in alts
                and base.lower() in have):
            continue
        return False
    return True


def normalize_verb(g: GenVerb, lang: VerbLang) -> GenVerb:
    """Apply the language's text normalization (typography) to every example sentence."""
    for t in g.tenses:
        for e in t.examples:
            e.text = lang.normalize_text(e.text)
    return g


def check_verb(g: GenVerb, base: str, lang: VerbLang, p: dict | None = None) -> list[str]:
    """In-process checks. A finite tense may lack a person only where kaikki (`p`) marks
    that person as nonexistent (impersonal verbs: falloir has only the 3rd singular)."""
    errs: list[str] = []
    absent = (p or {}).get("absent", {})
    if g.base != base:
        errs.append(f"base is '{g.base}', expected '{base}'")
    got = [t.tense for t in g.tenses]
    want = [t for t in lang.tense_ids if t in got or t not in lang.optional_tenses]
    if got != want:
        errs.append(f"tenses must be {want} in that order, got {got}")
    for t in g.tenses:
        if t.tense not in lang.tense_ids:
            continue
        allowed = lang.persons_of(t.tense)
        ps = [f.person for f in t.forms]
        if [p_ for p_ in allowed if p_ in ps] != ps or not ps:
            errs.append(f"{t.tense}: persons must be a non-empty, in-order subset of {allowed}, got {ps}")
        if t.tense != lang.imperative:
            if missing := [p_ for p_ in allowed if p_ not in ps and p_ not in absent.get(t.tense, [])]:
                errs.append(f"{t.tense}: missing persons {missing}")
        forms = {f.person: f.form for f in t.forms}
        exs = [e.person for e in t.examples]
        if sorted(exs) != sorted(ps):
            errs.append(f"{t.tense}: need exactly one example per person {ps}, got {exs}")
        for e in t.examples:
            f = forms.get(e.person)
            if f and not uses_form(e.text, f, base, lang.parts(g).get("past", ""), lang):
                errs.append(f"{t.tense}.{e.person}: example '{e.text}' does not use the form '{f}'")
            if not e.text.strip() or not e.en.strip():
                errs.append(f"{t.tense}.{e.person}: empty example or translation")
            if f:
                errs += [f"{t.tense}.{e.person}: {m}" for m in lang.check_example(e.text, f, t.tense)]
    errs += lang.check_forms(g)
    return errs


NO_SUCH_FORM = " but kaikki has no such form"   # a cell to drop: not patchable


def _nfc_norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def crosscheck(g: GenVerb, p: dict | None, lang: VerbLang,
               verbs: dict | None = None) -> tuple[list[str], int, int]:
    """(mismatches, cells checked, cells without kaikki data). Forms are compared under
    `lang.index_key` (if any) on both sides."""
    if lang.index_key is not None:
        def _norm(s: str) -> str:
            return _nfc_norm(lang.index_key(_nfc_norm(s)))
    else:
        _norm = _nfc_norm
    if p is None:
        return [f"'{g.base}' not in the kaikki index: nothing cross-checked"], 0, 0
    exp = lang.expected(p, verbs)
    absent = p.get("absent", {})
    bad, checked, missing = [], 0, 0
    for t in g.tenses:
        for f in t.forms:
            variants = exp.get(t.tense, {}).get(f.person)
            if not variants:
                if f.person in absent.get(t.tense, []):
                    bad.append(f"{t.tense}.{f.person}: '{f.form}'{NO_SUCH_FORM}")
                else:
                    missing += 1
                continue
            checked += 1
            if _norm(lang.cell_key(t.tense, f.person, f.form)) not in {_norm(v) for v in variants}:
                bad.append(f"{t.tense}.{f.person}: '{f.form}' vs kaikki {variants}")
    if t_missing := [t for t in exp if t in lang.tense_ids and exp[t]
                     and t not in {x.tense for x in g.tenses}]:
        bad.append(f"tenses omitted but in kaikki: {t_missing}")
    for kind, mine in lang.parts(g).items():
        theirs = p.get("participles", {}).get(kind)
        if theirs:
            checked += 1
            if _norm(mine) not in {_norm(v) for v in theirs}:
                bad.append(f"participle.{kind}: '{mine}' vs kaikki {theirs}")
    return bad, checked, missing


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------


def to_verb(g: GenVerb, rk: Ranked, notes: str, lang: VerbLang) -> Verb:
    """Reviewer flags are acted on by repair_verb, never stored (no `review`)."""
    tenses = []
    for t in g.tenses:
        ex = {e.person: e for e in t.examples}
        examples = {f.person: Example(unicodedata.normalize("NFC", lang.normalize_text(ex[f.person].text)),
                                      ex[f.person].en)
                    for f in t.forms if f.person in ex}
        if lang.text_register is not None:
            for x in examples.values():
                x.register = lang.text_register(x.text)
        tenses.append(VerbTense(
            tense=t.tense, label=lang.tense_label(rk.base, t.tense) or lang.labels[t.tense],
            forms={f.person: unicodedata.normalize("NFC", f.form) for f in t.forms},
            examples=examples))
    extra = lang.verb_note(g)
    return Verb(base=rk.base, translation=g.translation, total_count=rk.total, tenses=tenses,
                participles=lang.parts(g), count_splits=rk.splits,
                notes=f"{extra} | {notes}" if extra else notes)


def count_note(rk: Ranked) -> str:
    full = ", ".join(f"{f} {c}" for f, c in rk.forms)
    split = ", ".join(f"{s.form} {round(s.count * s.verb_share)} of {s.count}" for s in rk.splits)
    return f"total_count {rk.total} = {full}" + (f"; split: {split}" if split else "")


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def _read_json(p: Path, default):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _write_json(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def share_prompt(batch: list[Reading]) -> str:
    lines = []
    for r in batch:
        g = f"; course entry meanings: {' | '.join(r.glosses)}" if r.glosses else ""
        lines.append(f"- {r.form} (count {r.count}): readings {sorted(r.verbs) + [OTHER]}{g}")
    return "Estimate the shares for these forms:\n" + "\n".join(lines)


def estimate_shares(gen, rs: dict[str, Reading], cands: list[str], cache: Path,
                    reshare: bool, system: str, batch_size: int = 60) -> dict[str, dict[str, float]]:
    cached = {} if reshare else _read_json(cache, {})
    cset = set(cands)
    todo = [r for r in sorted(rs.values(), key=lambda r: -r.count)
            if r.ambiguous and r.verbs & cset
            and sorted(cached.get(r.form, {}).get("readings", [])) != sorted(r.verbs | {OTHER})]
    for i in range(0, len(todo), batch_size):
        batch = todo[i:i + batch_size]
        out: GenShares = gen.call(system, share_prompt(batch), GenShares,
                                  f"shares {i + 1}-{i + len(batch)}/{len(todo)}")
        want = {r.form: r for r in batch}
        for fs in out.forms:
            r = want.get(fs.form)
            if r is None:
                continue
            raw = {s.reading: max(0.0, s.share) for s in fs.shares if s.reading in r.verbs | {OTHER}}
            tot = sum(raw.values())
            if tot <= 0:
                continue
            cached[fs.form] = {"readings": sorted(r.verbs | {OTHER}), "count": r.count,
                               "shares": {k: round(v / tot, 3) for k, v in raw.items()},
                               "reason": fs.reason, "model": gen.model}
        missing = [f for f in want if f not in cached]
        if missing:
            raise RuntimeError(f"share estimate missing for {missing}")
        _write_json(cache, cached)
    return {f: d["shares"] for f, d in cached.items()}


def gen_prompt(rk: Ranked) -> str:
    seen = ", ".join(f for f, _ in rk.forms[:12])
    return (f"Verb: {rk.base}\nIts most frequent forms in the corpus: {seen}.\n"
            f"Write the full table with examples.")


def retry_prompt(prev: GenVerb, problems: list[str], lang: VerbLang) -> str:
    return ("Your previous answer:\n" + prev.model_dump_json() + "\n\nFix these problems and "
            "return the complete corrected verb. A note 'vs kaikki' quotes the Wiktionary table: "
            f"use its form unless you are sure it is wrong for standard modern {lang.name}.\n- "
            + "\n- ".join(problems))


def patchable(g: GenVerb, problems: list[str]) -> bool:
    """Whether patches to `g` can fix every problem: each names an existing cell
    ("tense.person: ..."), a patchable field or a participle, and none asks to drop a cell.
    Otherwise (missing persons, tense order, base, omitted tenses) a full table is needed."""
    cells = {f"{t.tense}.{f.person}" for t in g.tenses for f in t.forms}
    heads = cells | set(patch_fields(type(g)))
    for m in problems:
        head = m.split(": ", 1)[0]
        if NO_SUCH_FORM in m or not (head in heads or head.startswith("participle.")):
            return False
    return True


def fix_prompt(g: GenVerb, issues: list[str], problems: list[str], lang: VerbLang,
               last=None) -> str:
    """A generate retry as a repair: the failed checks of `g` are the issues; on a further
    try `last` is the previous (rejected) repair and `problems` what it failed."""
    out = ("Verb:\n" + g.model_dump_json(indent=1) + "\n\nIssues (errors from the automatic "
           "checks; a note 'vs kaikki' quotes the Wiktionary table: use its form unless you are "
           f"sure it is wrong for standard modern {lang.name}, and only then dismiss it. Every "
           "other issue is a hard check failure: fix it with a patch, never dismiss it):\n- "
           + "\n- ".join(issues))
    return out + _retry_tail(problems, last)


def hinted(prompt: str, base: str, lang: VerbLang) -> str:
    """`prompt` plus the language's note for this verb, if any."""
    hint = lang.verb_hint(base)
    return f"{prompt}\n\nNote for this verb: {hint}" if hint else prompt


def generate_verb(gen, rk: Ranked, p: dict | None, retries: int, lang: VerbLang,
                  verbs: dict | None = None) -> tuple[GenVerb, list[str], tuple[int, int]]:
    """Generate the table and retry failed checks. Problems that patches can fix
    (`patchable`) are retried as a repair (patches to that table, since 2026-12); others
    get a new full table. A patched table that still fails is dropped and the next try
    patches the same table again. If the last try fails a check, the table it patched is
    kept if that passes the checks, else the last patched table that did (its mismatches
    are reported)."""
    g: GenVerb = normalize_verb(gen.call(lang.prompts["gen"], hinted(gen_prompt(rk), rk.base, lang), lang.model,
                                         f"verb {rk.base}"), lang)
    full, issues, out = g, None, None    # the last full table, its problems, the last repair
    good = None                          # the last patched table that passed check_verb
    for attempt in range(retries + 1):
        problems = check_verb(g, rk.base, lang, p)
        mismatch, checked, missing = crosscheck(g, p, lang, verbs)
        if g is not full:                # a patched table: apply_patches problems count too
            if not problems:
                good = g
            problems = patch_problems + problems
        if not problems and not mismatch:
            break
        if attempt == retries:
            if g is not full and problems:   # the patches broke a check: fall back
                g = good if good is not None and check_verb(full, rk.base, lang, p) else full
                problems = check_verb(g, rk.base, lang, p)
                mismatch, checked, missing = crosscheck(g, p, lang, verbs)
            if problems:
                raise RuntimeError(f"{rk.base}: still failing after {retries} retries: {problems}")
            break
        if g is full and not patchable(g, problems + mismatch):
            g = full = normalize_verb(gen.call(lang.prompts["gen"], hinted(retry_prompt(g, problems + mismatch, lang), rk.base, lang),
                                               lang.model, f"verb {rk.base} retry {attempt + 1}"), lang)
            issues, out, good = None, None, None
            continue
        if g is full:
            issues = problems + mismatch
        out = gen.call(lang.prompts["repair"],
                       hinted(fix_prompt(full, issues, [] if out is None else problems + mismatch, lang, out),
                              rk.base, lang),
                       repair_model(lang), f"verb {rk.base} retry {attempt + 1} patches")
        g, patch_problems = apply_patches(full, out)
        normalize_verb(g, lang)
    return g, mismatch, (checked, missing)


def review_verb(gen, g: GenVerb, lang: VerbLang, label: str = "",
                prev: GenVerb | None = None) -> VerbReview:
    """The reviewer's issues, plus `lang.review_texts` comments on example sentences that
    are new or changed since `prev` (a comment the repair dismissed is not raised again)."""
    rv = gen.call(lang.prompts["review"], hinted("Review this verb:\n" + g.model_dump_json(indent=1), g.base, lang),
                  VerbReview, f"review {g.base}{label}")
    if lang.review_texts is not None:
        rv.issues += text_issues(g, lang, prev)
    return rv


def text_issues(g: GenVerb, lang: VerbLang, prev: GenVerb | None = None) -> list[ReviewIssue]:
    """`lang.review_texts` comments on the example sentences, as reviewer warnings; with
    `prev`, only on sentences whose text differs from that verb's (same tense and person)."""
    old = {(t.tense, e.person): e.text for t in prev.tenses for e in t.examples} if prev else {}
    rows = [(t.tense, e.person, e.text) for t in g.tenses for e in t.examples
            if old.get((t.tense, e.person)) != e.text]
    out = []
    for (tense, person, _), comments in zip(rows, lang.review_texts([r[2] for r in rows])):
        out += [ReviewIssue(tense=tense, person=person, severity="warning", comment=c) for c in comments]
    return out


def repair_prompt(g: GenVerb, issues: list[ReviewIssue], problems: list[str],
                  last=None) -> str:
    """The repair request; on a retry `last` is the previous (rejected) repair, whose
    patches are quoted so the model can correct them."""
    out = ("Verb:\n" + g.model_dump_json(indent=1) + "\n\nReviewer issues:\n- "
           + "\n- ".join(f"{i.tense}.{i.person} ({i.severity}): {i.comment}" for i in issues))
    return out + _retry_tail(problems, last)


def _retry_tail(problems: list[str], last) -> str:
    """The end of a repair retry request: the previous repair's patches and what they failed."""
    out = ""
    if problems:
        if last is not None:
            out += ("\n\nYour previous repair (patches to the verb above):\n"
                    + json.dumps({"patches": [c.model_dump(exclude_none=True) for c in last.patches],
                                  "fields": [f.model_dump() for f in last.fields]},
                                 ensure_ascii=False, indent=1))
        out += ("\n\nIt failed these checks; return a complete new set of patches to the verb "
                "above that also fixes them (a note 'vs kaikki' quotes the Wiktionary table):\n- "
                + "\n- ".join(problems))
    return out


@dataclass
class Repair:
    """Outcome of review + repair for one verb (cached as cache/verbs/<lang>/repair/<base>.json)."""
    verb: GenVerb
    rounds: list[dict]               # per round: issues found, actions taken (and patches,
                                     # since 2026-12; older cache files have none)
    open: list[ReviewIssue]          # issues the last review still raised

    def to_json(self) -> str:
        return json.dumps({"verb": self.verb.model_dump(), "rounds": self.rounds,
                           "open": [i.model_dump() for i in self.open]},
                          ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text: str, model: type = None) -> "Repair":
        d = json.loads(text)
        return cls((model or GenVerb).model_validate(d["verb"]), d["rounds"],
                   [ReviewIssue.model_validate(i) for i in d["open"]])


def repair_verb(gen, g: GenVerb, first: VerbReview, p: dict | None, rounds: int,
                retries: int, lang: VerbLang, verbs: dict | None = None) -> Repair:
    """Act on review issues: repair, re-review, up to `rounds` times. A repair that
    breaks the checks or adds a kaikki mismatch gets `retries` more tries, else it
    is discarded and the issues stay open."""
    log: list[dict] = []
    issues = list(first.issues)
    for n in range(1, rounds + 1):
        if not issues:
            break
        base_mismatch = set(crosscheck(g, p, lang, verbs)[0])
        problems: list[str] = []
        out = None
        for attempt in range(retries + 1):
            out = gen.call(lang.prompts["repair"], hinted(repair_prompt(g, issues, problems, out), g.base, lang),
                           repair_model(lang),
                           f"repair {g.base} r{n}" + (f" retry {attempt}" if attempt else ""))
            new, problems = apply_patches(g, out)
            normalize_verb(new, lang)
            problems += check_verb(new, g.base, lang, p) + [
                m for m in crosscheck(new, p, lang, verbs)[0] if m not in base_mismatch]
            if not problems:
                break
        log.append({"issues": [i.model_dump() for i in issues],
                    "actions": [a.model_dump() for a in out.actions],
                    "patches": [c.model_dump(exclude_none=True) for c in out.patches]
                               + [f.model_dump() for f in out.fields],
                    "rejected": problems})
        if problems:            # keep the last good verb; its issues stay open
            break
        prev, g = g, new
        issues = review_verb(gen, g, lang, f" r{n}", prev).issues
    return Repair(g, log, issues)


def load_entries(paths: LanguagePaths) -> dict[int, Entry]:
    out = {}
    if paths.entries_dir.exists():
        for f in sorted(paths.entries_dir.glob("*.json")):
            e = load_json(Entry, f)
            out[e.order] = e
    return out


def simplemma_lemmatizer(code: str) -> Callable[[str], str]:
    import simplemma
    return lambda w: simplemma.lemmatize(w, lang=code)


def course_names(rs: dict[str, Reading], words: WordList, entries: dict[int, Entry],
                 key: Callable[[str], str]) -> dict[str, Reading]:
    """Rename index-key verb ids to the course spelling with that key: an entry meaning's
    base first, else the first words.json form; an id with neither stays as it is."""
    name: dict[str, str] = {}
    for e in sorted(entries.values(), key=lambda e: e.order):
        for mn in e.meanings:
            if mn.pos in VERB_POS and mn.base:
                name.setdefault(key(mn.base), mn.base)
    for w in words.words:
        name.setdefault(key(w.form), w.form)
    for r in rs.values():
        r.verbs = {name.get(v, v) for v in r.verbs}
    return rs


def drop_unindexed(rs: dict[str, Reading], verbs: dict, key: Callable[[str], str]) -> dict[str, int]:
    """Remove verbs without a kaikki paradigm from the readings (VerbLang.kaikki_only);
    returns each dropped verb's upper-bound count. A form left without a verb is removed."""
    dropped: dict[str, int] = {}
    for form, r in list(rs.items()):
        for v in [v for v in r.verbs if key(v) not in verbs]:
            dropped[v] = dropped.get(v, 0) + r.count
            r.verbs.discard(v)
        if not r.verbs:
            del rs[form]
    return dropped


def ranking(root: Path, repo: Path | None, lang: VerbLang, gen, top: int, reshare: bool,
            dropped: dict[str, int] | None = None):
    """(readings, shares, simplemma disagreements, kaikki index, entries) for `root`.
    With `lang.kaikki_only`, verbs left out for lack of a kaikki paradigm go into `dropped`."""
    paths = LanguagePaths(root, repo)
    words = load_json(WordList, paths.words)
    entries = load_entries(paths)
    if lang.bind_words is not None:
        lang.bind_words([w.form for w in words.words])
    index = load_index(lang)
    lemmatize = (lang.lemmatizer(index["verbs"]) if lang.lemmatizer is not None
                 else simplemma_lemmatizer(lang.code))
    rs, disagree = readings(words, entries, index["verbs"], lemmatize,
                            set(index.get("nonverb", ())), lang.entry_kaikki_readings, lang.entry_base,
                            lang.index_key)
    if lang.index_key is not None:
        rs = course_names(rs, words, entries, lang.index_key)
    if lang.kaikki_only:
        out = drop_unindexed(rs, index["verbs"], lang.lookup_key)
        if dropped is not None:
            dropped.update(out)
    cands = candidates(rs, top)
    print(f"{len(rs)} forms with a verb reading, {sum(r.ambiguous for r in rs.values())} ambiguous; "
          f"{len(cands)} candidates", file=sys.stderr)
    shares = estimate_shares(gen, rs, cands, lang.cache / "shares.json", reshare, lang.prompts["shares"])
    return rs, shares, disagree, index, entries


def run(root: Path, top: int, model: str, effort: str, retries: int, review: bool,
        force: bool, reshare: bool, only: set[str] | None, rank_only: bool,
        repair_rounds: int = 2, repo: Path | None = None) -> int:
    from tools.generate import Generator
    lang = load_verb_lang(root)
    if lang.lemmatizer_name is None:
        import simplemma
        lemma_name = f"simplemma {simplemma.__version__ if hasattr(simplemma, '__version__') else '?'}"
        lemma_note = (f"simplemma ({getattr(simplemma, '__version__', '2.x')}, lang '{lang.code}') "
                      "plus every verb whose kaikki paradigm contains the form")
    else:
        lemma_name = lemma_note = lang.lemmatizer_name
    if lang.check_ready is not None and not rank_only and (why := lang.check_ready()):
        sys.exit(f"error: {why}")
    cfg = load_config(root)
    paths = LanguagePaths(root, repo)
    cache = lang.cache
    gen = Generator(model, effort, cache / "api.jsonl")
    dropped: dict[str, int] = {}
    rs, shares, disagree, index, entries = ranking(root, repo, lang, gen, top, reshare, dropped)
    verbs_idx = index["verbs"]
    lower, upper = bounds(rs)
    ranked = rank(rs, shares, top)
    report = [f"# verbs.py report ({dt.date.today().isoformat()}, {model})", "",
              f"kaikki: {index['file']} sha256 {index['sha256'][:16]}..., {lemma_name}", "",
              "## Ranking", "", "| # | verb | total | lower | upper | splits |", "|--|--|--|--|--|--|"]
    for i, rk in enumerate(ranked, 1):
        report.append(f"| {i} | {rk.base} | {rk.total} | {lower.get(rk.base, 0)} | {upper.get(rk.base, 0)} | "
                      + ", ".join(f"{s.form} {s.verb_share:.0%}" for s in rk.splits) + " |")
    nxt = rank(rs, shares, top + 5)[top:]
    report += ["", "Next: " + ", ".join(f"{r.base} {r.total}" for r in nxt), "",
               f"## {lemma_name.split()[0]} vs entries ({len(disagree)} disagreements)", ""] + [f"- {d}" for d in disagree]
    if dropped:
        report += ["", f"## Not ranked: no kaikki verb paradigm ({len(dropped)})", ""] + [
            f"- {v}: up to {c}" for v, c in sorted(dropped.items(), key=lambda kv: -kv[1])]
    print("\n".join(report), file=sys.stderr)
    if rank_only:
        _write_json(cache / "ranking.json", [{"base": r.base, "total": r.total} for r in ranked])
        print(f"{gen.usage} ~${gen.usage.cost(model):.2f}", file=sys.stderr)
        return 0

    report += ["", "## kaikki cross-check", ""]
    out: list[Verb] = []
    today = dt.date.today().isoformat()
    for rk in ranked:
        gpath, rpath = cache / "gen" / f"{rk.base}.json", cache / "review" / f"{rk.base}.json"
        fpath = cache / "repair" / f"{rk.base}.json"
        p = verbs_idx.get(lang.lookup_key(rk.base))
        redo = force and (only is None or rk.base in only)
        if gpath.exists() and not redo:
            g = lang.model.model_validate_json(gpath.read_text(encoding="utf-8"))
            mismatch, checked, missing = crosscheck(g, p, lang, verbs_idx)
            if problems := check_verb(g, rk.base, lang, p):
                raise RuntimeError(f"cached {gpath} fails checks: {problems} (use --force)")
        else:
            g, mismatch, (checked, missing) = generate_verb(gen, rk, p, retries, lang, verbs_idx)
            gpath.parent.mkdir(parents=True, exist_ok=True)
            gpath.write_text(g.model_dump_json(indent=1), encoding="utf-8")
            for old in (rpath, fpath):
                if old.exists():
                    old.unlink()
        rv = None
        if review:
            if rpath.exists():
                rv = VerbReview.model_validate_json(rpath.read_text(encoding="utf-8"))
            else:
                rv = review_verb(gen, g, lang)
                rpath.parent.mkdir(parents=True, exist_ok=True)
                rpath.write_text(rv.model_dump_json(indent=1), encoding="utf-8")
            if fpath.exists():
                fx = Repair.from_json(fpath.read_text(encoding="utf-8"), lang.model)
            else:
                fx = repair_verb(gen, g, rv, p, repair_rounds, retries, lang, verbs_idx)
                fpath.parent.mkdir(parents=True, exist_ok=True)
                fpath.write_text(fx.to_json() + "\n", encoding="utf-8")
            g = fx.verb
            mismatch, checked, missing = crosscheck(g, p, lang, verbs_idx)
            if problems := check_verb(g, rk.base, lang, p):
                raise RuntimeError(f"{fpath} fails checks: {problems} (use --force)")
        report.append(f"- **{rk.base}**: {checked} cells checked, {missing} without kaikki data, "
                      f"{len(mismatch)} mismatches" + "".join(f"\n  - {m}" for m in mismatch))
        if rv and rv.issues:
            acts = [a for r in fx.rounds for a in r["actions"]]
            report.append(f"  - reviewer: {len(rv.issues)} flags; repair: "
                          f"{sum(a['action'] == 'fixed' for a in acts)} fixed, "
                          f"{sum(a['action'] == 'dismissed' for a in acts)} dismissed, "
                          f"{len(fx.rounds)} round(s), {len(fx.open)} still open"
                          + "".join(f"\n    - OPEN {i.tense}.{i.person}: {i.comment}" for i in fx.open)
                          + "".join(f"\n    - REJECTED repair: {x}" for r in fx.rounds for x in r["rejected"]))
            for i in fx.open:
                print(f"open review flag: {rk.base} {i.tense}.{i.person}: {i.comment}", file=sys.stderr)
        out.append(to_verb(g, rk, f"{count_note(rk)} | generated by {model} "
                                  f"(tools/verbs.py, {today})", lang))

    span = f"orders {min(entries)}-{max(entries)}" if entries else "none yet"
    data = Verbs(schema_version=SCHEMA_VERSION, language=cfg.code, verbs=out, persons=lang.persons, notes=(
        f"Top {top} verbs by total_count, built by `python -m tools.verbs {root.name}` on {today}. "
        "Ranking: words.json has no `base`, so each form's verb(s) come from its entry "
        f"(VERB/AUX meanings[].base, {span}) or, without an entry, from {lemma_note}. Forms claimed by more than one reading (another verb, or a "
        f"non-verb use like {lang.nonverb_example}) get model-estimated shares ({model}); only "
        "the verb's share is counted and listed in `count_splits`. Auxiliary and modal uses count. "
        f"Forms and examples generated by {model}; forms cross-checked against the kaikki.org "
        f"English-Wiktionary {lang.name} extract ({index['file']}, sha256 {index['sha256'][:16]}..., "
        f"indexed {index['built']}); mismatches are reviewed by a human. "
        + ("Reviewer pass by the same model; every flag was acted on by a repair pass (example "
           "fixed, or flag dismissed as not an error) and re-reviewed; flags are not stored. "
           if review else "")
        + "Tables and examples are exempt from the known-words rule."
        + (" " + lang.notes if lang.notes else "")))
    dump_json(data, paths.verbs)
    (cache / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    errs = [e for e in validate_language(root, repo) if "verbs.json" in e]
    print(f"wrote {paths.verbs} ({len(out)} verbs); report {cache / 'report.md'}; "
          f"{gen.usage} ~${gen.usage.cost(model):.2f}", file=sys.stderr)
    for e in errs:
        print(f"error: {e}", file=sys.stderr)
    return 1 if errs else 0


def main(argv: list[str] | None = None) -> int:
    from tools.generate import DEFAULT_MODEL, PRICES
    ap = argparse.ArgumentParser(prog="python -m tools.verbs", description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
    add_repo_args(ap, push=True)
    ap.add_argument("--top", type=int, default=DEFAULT_TOP)
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(PRICES))
    ap.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--no-review", dest="review", action="store_false")
    ap.add_argument("--repair-rounds", type=int, default=2,
                    help="review -> repair -> re-review rounds per verb")
    ap.add_argument("--force", action="store_true", help="regenerate cached verbs (see --only)")
    ap.add_argument("--only", type=lambda s: set(s.split(",")), help="with --force: only these bases")
    ap.add_argument("--reshare", action="store_true", help="re-estimate the cached count shares")
    ap.add_argument("--rank-only", action="store_true")
    ap.add_argument("--reindex", action="store_true", help="rebuild cache/kaikki/<lang>/verb-index.json")
    a = ap.parse_args(argv)
    repo = require_repo(a.repo, git_checkout=not a.rank_only)
    if a.push:
        check_push(repo)
    if a.reindex:
        build_index(load_verb_lang(a.lang))
    rc = run(a.lang, a.top, a.model, a.effort, a.retries, a.review, a.force, a.reshare,
             a.only, a.rank_only, a.repair_rounds, repo)
    if rc or a.rank_only:
        return rc
    out = LanguagePaths(a.lang, repo).verbs
    if commit(repo, [out], "Verbs: conjugation tables\n\nGenerated by tools/verbs.py."):
        print(f"committed {out.relative_to(repo)}", file=sys.stderr)
    return 0 if not a.push or push(repo) else 1


if __name__ == "__main__":
    sys.exit(main())
