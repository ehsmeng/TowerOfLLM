"""Generate course entries with the Anthropic Messages API, batch by batch.

For each batch of entries (default 10, in learning order):

1. Ask the model for every entry in the batch plus any grammar concepts they
   introduce. The prompt holds the rules, the allowed forms precomputed per
   entry (known forms once, plus each entry's additions), the grammar concepts
   introduced so far, and the previous batch for style. Output is constrained
   to a JSON schema (structured outputs); empty optional fields are omitted.
2. Check the batch in-process: schema limits, the known-words rule
   (``tools.checker.Vocabulary``), "every sentence uses the taught form", and
   the grammar rules (each new concept introduced exactly once, in the entry at
   its ``first_entry``; no re-introduction of existing concepts).
3. If something fails, ask again with the violations listed (``--retries``
   rounds, default 3), but only for the failing entries (and the concepts they
   introduce); passing entries are shown as context and kept. Whatever still fails after that is dropped (sentences,
   examples, or concepts that lost their introducing sentence) and reported.
4. Optional reviewer pass (on by default, ``--no-review`` turns it off): a
   second call reads the batch and flags grammar, naturalness or translation
   problems. Flags on a sentence or grammar example go into its ``review``
   field (plain text, printed after the sentence in the PDF); flags on an
   entry, meaning or concept go into ``notes`` as ``REVIEW <severity>: ...``
   (never rendered). Content is never changed by the reviewer.
5. Ahead pass (on by default, ``--no-ahead`` turns it off; runs before the
   review so the reviewer sees its output): every meaning still without a
   sentence gets 1-2 sentences that may borrow forms from later in
   ``words.json``. They are marked ``ahead: true``, and the PDF lists the
   borrowed words under them. A fill sentence that turns out to need no later
   word is kept as a regular sentence.
6. Language checks with an outside tool (optional ``review_texts`` hook;
   Hebrew: the nakdan points every sentence again and each word it points
   differently is flagged): the hook's comments go into ``review``, like the
   reviewer's, for ``tools.repair flags`` to resolve. An optional
   ``check_ready`` hook (also called by ``tools.repair``) stops the run
   before any API call when that check can't run (Hebrew: no nakdan venv).
7. Transliteration (only for a language with a ``TRANSLIT`` hook, the system
   prompt for it): one small call per batch writes each new entry's
   ``translit``, checked by the optional ``check_translit`` hook. It is a
   separate call so the generation schema stays the same for every language.
   Entries kept from an earlier run that lack ``translit`` get it the same
   way, without being regenerated.
8. Write ``json/entries/NNNNN <form>.json``, merge ``json/grammar.json``, and
   run the full sentence checker over everything written so far.

Registers: in a language with ``registers`` in language.toml (Korean), every
sentence and example gets its ``register`` from the optional ``text_register``
hook (text -> register), wherever a tool writes one (``set_registers``); the
model never writes it. A text the hook can't place is left without one and
fails ``validate_entry`` (the language's ``check_text`` says why).

Prompt caching: the system prompt is cached, and so is the first block of
the user message (KNOWN FORMS up to the batch start, names, concepts and the
entries before the batch). Retries send that block unchanged and add only
what is new (kept concepts and entries, the entries to redo, the problems),
so they read it from the cache.

``--batch-api`` sends every call as a one-request Message Batch (half price on
all tokens, slower; calls still run one after another, since each batch needs
what the previous one wrote). Batches can't carry the server-side fallback, so
a refused call is resent directly at full price. The system prompt is cached
for 1 h there. Each batch is recorded in ``cache/generate/batches/<hash>.json``
(the hash of the whole request): its id while it runs, then its answer. A
run that stops, at any attempt, finds the same requests again on resume
(prompts are deterministic given the files on disk): a batch still running
is collected, and a finished one's answer is reused, so retries rebuild the
same requests and nothing is paid for twice. Only validated answers are kept,
a batch that fails for good (not Ctrl-C) drops the ones it used, and records
are deleted after 29 days. ``--reroll`` (implied by ``--force``) ignores stored answers and asks
again.

``--fill-ahead`` runs only step 5 (plus a review of the new sentences) on
entries that already exist, e.g. to backfill a range generated before the
ahead pass existed.

The API key is read from ``TOWER_ANTHROPIC_KEY`` and passed explicitly, never
from ``ANTHROPIC_API_KEY``. Raw responses, usage and drops are logged as JSONL
under ``cache/generate/`` (gitignored).

CLI (``german`` is the hub's input directory; entries and grammar.json are
read from and written to the language repo given as ``--repo``):
    python -m tools.generate german --repo ../TowerOfLLM-German --from 1 --to 100   # default model: Sonnet 5.5
    python -m tools.generate german --repo ../TowerOfLLM-German --from 1 --to 100 --model claude-opus-5-5 --force
    python -m tools.generate german --repo ../TowerOfLLM-German --from 1 --to 100 --fill-ahead   # backfill empty meanings

Each written batch is committed in the language repo (entries + grammar.json);
with ``--push`` it is also rebased onto origin/main and pushed, so a long run
publishes as it goes. ``--no-commit`` leaves the files uncommitted (trial runs).

Resume after a crash: within each batch, entries that exist and pass the
schema and known-words checks are kept; only missing or failing ones are
regenerated (a batch with none is skipped).
``--force`` first deletes the entries and grammar concepts in the range, and
refuses if entries exist after the range (they depend on its grammar). Every
entry and concept gets a ``notes`` line "generated by <model> (...)" so runs
with different models can be told apart and diffed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import hashlib
import json
import os
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

import anthropic
from anthropic.lib._parse._transform import to_json_output_format
from pydantic import BaseModel

from tools.checker import Vocabulary, check_language, tokenize
from tools.frequency import load_language_module
from tools.repo import add_repo_args, check_push, commit, require_repo
from tools.repo import push as push_repo
from tools.schema import (GRAMMAR_ID_RE, MAX_AHEAD_PER_MEANING, MAX_GRAMMAR_EXAMPLES,
                          MAX_SENTENCES_PER_MEANING,
                          SCHEMA_VERSION, Entry, Grammar, GrammarConcept,
                          LanguagePaths, Sentence, WordList, dump_json, from_dict,
                          load_config, load_json, validate_entry)

REPO = Path(__file__).resolve().parent.parent
KEY_ENV = "TOWER_ANTHROPIC_KEY"
# Pilot decision 2026-11-27: Sonnet 5.5 for cost; re-run with
# `--model claude-opus-5-5 --force` if the pilot is a success.
DEFAULT_MODEL = "claude-opus-5-5"
PROVENANCE_PREFIX = "generated by "
FALLBACK_BETA = "server-side-fallback-2026-07-01"
# $ per 1M tokens: input, output, cache read. Cache writes billed at 1.25x input (5 min)
# or 2x (1 h).
PRICES = {
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
}
# --batch-api: every token of a Message Batches request is billed at half price.
BATCH_DISCOUNT = 0.5
SYSTEM_TTL_BATCH = "1h"     # one-request batches can start > 5 min apart; 1 h writes cost 2x
BATCH_DIR = "batches"       # under cache/generate/: <request hash>.json -> batch id, then its answer
BATCH_KEEP_DAYS = 29        # batch results stay available this long; records are pruned after it
BATCH_SUBMITS = 3           # submissions per call before giving up (errored/expired batches)
BATCH_POLL = (5.0, 60.0)    # first and longest poll interval, seconds

# People are not a fixed cast: each batch gets NAMES_PER_BATCH person names
# drawn at random from every `person` in <lang>/wordlist.py NAMES (seeded by
# language + batch start, so a re-run of the same batch sees the same names),
# minus the language module's NOT_CAST (surnames, famous people: still accepted
# by the checker, just never suggested). Places suggested for sentences come
# from the module's PLACES string. The checker accepts every person/place,
# unless the module's check_text narrows it (Hebrew: only its fixed cast).
NAMES_PER_BATCH = 6

# Language-specific prompt text. A language module may define PROMPT, a dict
# overriding any of these keys (opt-in hook); missing keys use these neutral
# defaults. german/wordlist.py and french/wordlist.py define their own.
PROMPT_DEFAULTS = {
    # SYSTEM: after "exactly as spelled."
    "forms_rule": 'Every inflected form counts as its own form: one form of a word '
                  'being known does not make its other forms known.',
    # SYSTEM: after "must match a capitalized form exactly" (include the final period)
    "case_example": ".",
    # SYSTEM: one bullet line (with "- ") on apostrophes / clitics
    "clitic_rule": "- No apostrophe shortenings: write words out.",
    "homograph_example": "one spelling that is both an article and a pronoun",
    "empty_meaning_example": "an article before any noun is known",
    "spelling": "current standard spelling",
    "concept_id_examples": '"verb.be.present", "article.definite", "word_order.questions", '
                           '"negation.basic"',
    # SYSTEM and AHEAD_SYSTEM: language-only rules, as "\n<HEADING>:\n- ...\n" or ""
    "extra_rules": "",
    # REVIEW_SYSTEM: house style the reviewer must not flag, as "\n...\n" or ""
    "review_rules": "",
    # AHEAD_SYSTEM
    "ahead_case": "capitalized words",
    "ahead_clitic_rule": "- No digits; no apostrophe shortenings.",
}


@dataclass
class Prompts:
    system: str
    review: str
    ahead: str
    places: str
    people: list[str]       # person names suggested for sentences (before the per-batch draw)


def prompts_for(cfg, lang, words: WordList) -> Prompts:
    """Render the three system prompts for a language from its module hooks
    (PROMPT, PLACES, NOT_CAST, NAMES)."""
    slots = {**PROMPT_DEFAULTS, **getattr(lang, "PROMPT", {})}
    unknown = set(slots) - set(PROMPT_DEFAULTS)
    if unknown:
        raise ValueError(f"{cfg.name} PROMPT: unknown keys {sorted(unknown)}")
    places = getattr(lang, "PLACES", "")
    not_cast = getattr(lang, "NOT_CAST", set())
    people = [f for f, cat in getattr(lang, "NAMES", {}).items()
              if cat == "person" and f not in not_cast]
    system = SYSTEM.format(name=cfg.name, places=places, per_meaning=MAX_SENTENCES_PER_MEANING,
                           max_ex=MAX_GRAMMAR_EXAMPLES, **slots)
    review = REVIEW_SYSTEM.format(name=cfg.name, review_rules=slots["review_rules"])
    ahead = AHEAD_SYSTEM.format(name=cfg.name, max_ahead=MAX_AHEAD_PER_MEANING, places=places,
                                vocab=vocab_block(words, len(words.words)),
                                **{k: slots[k] for k in ("ahead_case", "ahead_clitic_rule",
                                                         "spelling", "extra_rules")})
    return Prompts(system, review, ahead, places, people)

POS = Literal["ADJ", "ADP", "ADV", "AUX", "CCONJ", "DET", "INTJ", "NOUN", "NUM",
              "PART", "PRON", "PROPN", "SCONJ", "VERB", "X"]


# ---------------------------------------------------------------------------
# Output schema for the model (mirrors tools/schema.py; converted after).
# ---------------------------------------------------------------------------


# Optional fields have defaults so the model may omit them (compact output:
# most sentences have no grammar note and no editor note).
class GenSentence(BaseModel):
    text: str
    en: str
    grammar_notes: list[str] = []
    notes: Optional[str] = None


class GenMeaning(BaseModel):
    gloss: str
    base: str
    pos: POS
    morph: Optional[str] = None
    sentences: list[GenSentence]


class GenEntry(BaseModel):
    order: int
    form: str
    base: str
    translation: str
    meanings: list[GenMeaning]
    notes: Optional[str] = None


class GenExample(BaseModel):
    text: str
    en: str


class GenConcept(BaseModel):
    id: str
    title: str
    explanation: str
    first_entry: int
    related: list[str] = []
    examples: list[GenExample]


class GenBatch(BaseModel):
    entries: list[GenEntry]
    new_concepts: list[GenConcept]


class ReviewIssue(BaseModel):
    order: Optional[int]          # entry order, or null for a grammar concept
    meaning: Optional[int]        # 0-based meaning index, or null for entry-level
    sentence: Optional[int]       # 0-based sentence index, or null
    concept_id: Optional[str]     # grammar concept id, or null
    example: Optional[int]        # 0-based example index within the concept, or null
    severity: Literal["error", "warning"]
    issue: str


class Review(BaseModel):
    issues: list[ReviewIssue]


class GenAheadSentence(BaseModel):
    text: str
    en: str


class GenAheadItem(BaseModel):
    order: int                    # entry order
    meaning: int                  # 0-based meaning index
    sentences: list[GenAheadSentence]


class GenAhead(BaseModel):
    items: list[GenAheadItem]


class GenTranslitItem(BaseModel):
    order: int
    translit: str


class GenTranslit(BaseModel):
    items: list[GenTranslitItem]


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

SYSTEM = """\
You write content for a {name} vocabulary course for English speakers. Words \
are taught one form at a time in a fixed learning order (roughly frequency \
order). Each word form gets one entry with meanings and example sentences.

THE KNOWN-WORDS RULE (enforced by code, no exceptions):
- A sentence in entry N may use ONLY the forms allowed for entry N: the \
KNOWN FORMS in the request plus the forms listed on entry N's line, exactly \
as spelled. {forms_rule}
- Case matters. At the very start of a sentence (or after . ! ? : ; a quote or \
a dash) a capital letter is fine for a lowercase form. Mid-sentence, a \
capitalized token must match a capitalized form exactly{case_example}
- No digits (8, 2026): write numbers as words, and only number words \
that are known forms. If the number word isn't known yet, don't use a number.
- Proper names of people and places always pass. When a sentence needs a \
person, use one of the names listed for the batch (vary them); places: \
{places}.
{clitic_rule}
- A grammar concept's examples may use only the forms allowed in the entry \
at its first_entry.

CONTENT RULES:
- Entry fields: order, form (exactly as given), base (lemma), translation \
(short English headline), meanings[] in teaching order, notes (omit unless \
useful to the editor; never shown to learners).
- Meaning fields: gloss (short English, e.g. "the (fem. sg. / plural)"), base \
(lemma for this meaning), pos (Universal Dependencies UPOS tag), morph \
(free-text morphology, e.g. "present, 1st person singular"; omit if none), \
sentences[]. Homographs go in one entry as separate meanings (e.g. \
{homograph_example}). Always list \
the form's main meanings (the ones a learner must know), even when the \
known vocabulary can't illustrate them yet: give such a meaning an empty \
sentences list (e.g. {empty_meaning_example}). Skip \
rare or advanced meanings. Don't write notes saying a meaning has no \
sentences: a later pass fills empty meanings, and such notes go stale.
- Sentences: up to {per_meaning} per meaning, for every meaning; there is no \
limit per entry, so an entry with many meanings gets many sentences. Write FEWER when the known vocabulary \
doesn't allow more natural, distinct sentences: quality over count. Early \
entries will have very few, and entry 1 may have zero. Never pad with \
near-duplicates or unnatural word salad.
- Every sentence must use the entry's form (in the meaning it is listed \
under) and must be natural, correct modern standard {name} ({spelling}) \
that a native speaker could actually say. Short is fine. Punctuate \
fully. The English translation ("en") should be natural English that keeps \
the meaning; add notes on a sentence only for a real ambiguity.
- Compact output: omit optional fields that would be empty or null \
(grammar_notes, notes, morph, related).
- Vary the sentences: different subjects, statements, questions, negation, \
short dialogue lines. Reuse earlier words so learners keep seeing them.
{extra_rules}
GRAMMAR NOTES:
- When a sentence is the FIRST in the whole course (in learning order) to \
show a grammar concept a learner needs explained (a verb form pattern, word \
order, article gender/case, negation, question formation, formal address, \
contractions, ...), list the concept's id in that sentence's grammar_notes \
and define the concept in new_concepts. Each concept is introduced exactly \
once in the course, in exactly one sentence; its first_entry is that \
sentence's entry order.
- Never re-introduce a concept that already exists (list given below). \
Sentences that merely use an existing concept list nothing.
- Concept fields: id (dotted lowercase, e.g. {concept_id_examples}), title (short \
heading), explanation (2-4 plain English sentences for a beginner, with a \
tiny inline example), first_entry, related (ids of existing or new concepts \
worth cross-referencing, else omit), examples (target {max_ex}; fewer if the \
vocabulary up to first_entry can't support natural ones; these may repeat \
or differ from entry sentences).
- Keep concepts at a useful grain: one per distinct thing to learn, not one \
per sentence.

Return JSON matching the schema: entries (exactly the requested entries, in \
order) and new_concepts (concepts introduced in this batch, possibly empty).
"""

REVIEW_SYSTEM = """\
You are a careful native-speaker editor of a {name} course for English \
speakers. You review generated content and report problems; you do not \
rewrite it. The vocabulary restriction (only forms already taught) is \
deliberate and checked by code; do not flag sentences for being simple or \
for not using other words.
{review_rules}
Flag, with a one-sentence explanation and a suggested fix where obvious:
- grammar or spelling errors (modern standard {name});
- sentences no native speaker would say, or that only work in an odd context;
- English translations that are wrong, misleading, or miss a nuance a \
learner needs;
- wrong gloss, base, pos or morph on a meaning;
- grammar explanations that are wrong or confusing; examples that don't show \
the concept;
- a grammar note attached to a sentence that doesn't show that concept, or a \
concept clearly shown for the first time with no note.

Sentences marked "ahead": true deliberately use words from later in the \
course, because the meaning can't be shown with the words taught so far; \
that is fine, but they must still show the meaning they are listed under. \
They never carry grammar notes (grammar is introduced only in sentences \
made of known words), so do not flag a missing grammar note on them.

Use severity "error" for things that are wrong and "warning" for doubtful or \
unidiomatic things. Locate each issue with order/meaning/sentence (0-based \
indexes) for entry content, or concept_id/example for grammar. Return an \
empty list if everything is fine.
"""


AHEAD_SYSTEM = """\
You write example sentences for a {name} vocabulary course for English \
speakers. Words are taught one form at a time in a fixed learning order. \
Normally a sentence in entry N may use only forms with order 1..N, but some \
meanings can't be shown that way yet (e.g. an article before any noun is \
taught). Those meanings get "ahead" sentences that borrow a few forms from \
later in the course; the book lists the borrowed words under the sentence.

For each meaning you are given (entry order, form, meaning index, gloss, \
part of speech, morphology), write 1 sentence, or {max_ahead} if a second \
one shows a clearly different use. Rules (checked by code):
- Use the entry's form exactly, in the given meaning.
- Every token must be a form in the VOCABULARY below, exactly as spelled. \
Case matters as usual: a capital at the start of a sentence is fine for a \
lowercase form; mid-sentence, {ahead_case} must match the listed form.
- Prefer forms with order <= the entry's order. Borrow as FEW later forms as \
possible (ideally one or two), and prefer low orders (frequent, simple \
words) when you do.
- Person and place names always pass: use the person names given in the \
request; places: {places}.
{ahead_clitic_rule}
- Short, natural, correct modern standard {name} ({spelling}) that a \
native speaker would say; punctuate fully. "en" is a natural English \
translation that keeps the meaning.
{extra_rules}
Return one item per requested meaning: order, meaning (the given index), \
sentences[{{text, en}}].

VOCABULARY (order<TAB>form):
{vocab}
"""


def vocab_block(words: WordList, upto: int) -> str:
    return "\n".join(f"{w.order}\t{w.form}" for w in words.words if w.order <= upto)


def known_block(words: WordList, upto: int) -> str:
    """Forms 1..upto as one space-separated list (no orders: Python already
    worked out what is allowed, the model doesn't have to)."""
    forms = [w.form for w in words.words if w.order <= upto]
    return " ".join(forms) if forms else "(none)"


def concepts_block(concepts) -> str:
    if not concepts:
        return "(none yet)"
    return "\n".join(f"{c.id}\t(entry {c.first_entry})\t{c.title}" for c in concepts)


def batch_people(lang_code: str, lo: int, people: list[str], k: int = NAMES_PER_BATCH) -> list[str]:
    """Random person names for the batch starting at `lo`; reproducible per batch."""
    return random.Random(f"{lang_code}:{lo}").sample(sorted(people), min(k, len(people)))


def batch_prefix(words: WordList, t0: int, concepts, context: list[Entry],
                 people: list[str] = ()) -> str:
    """The part of a batch prompt that every attempt of the batch shares:
    KNOWN FORMS up to the batch start `t0`, the names, the concepts and the
    entries from before the batch. Sent as its own content block with
    `cache_control`, so retries read it from the prompt cache."""
    parts = [
        f"KNOWN FORMS (allowed in every entry below):\n{known_block(words, t0 - 1)}",
        f"PERSON NAMES FOR THIS BATCH: {', '.join(people) if people else '(none)'}",
        f"GRAMMAR CONCEPTS ALREADY INTRODUCED (id, entry, title):\n{concepts_block(concepts)}",
    ]
    if context:
        parts.append("OTHER ENTRIES (for style and consistency; do not repeat or return them):\n"
                     + json.dumps([_entry_dict(e) for e in context], ensure_ascii=False))
    return "\n\n".join(parts)


def targets_block(words: WordList, targets: list[int], t0: int) -> str:
    """The entries to write; each line lists the forms from `t0` (the first
    order not in KNOWN FORMS) up to and including that entry."""
    form = {w.order: w.form for w in words.words}
    return ("WRITE THESE ENTRIES (order<TAB>form<TAB>forms also allowed in this entry, "
            "on top of the KNOWN FORMS):\n"
            + "\n".join(f"{n}\t{form[n]}\t{' '.join(form[k] for k in range(t0, n + 1))}"
                        for n in targets))


def batch_blocks(words: WordList, targets: list[int], concepts, context: list[Entry],
                 people: list[str] = ()) -> list[str]:
    """Attempt 1's user message as [cached prefix, targets]; joined with a
    blank line it is `batch_prompt`."""
    return [batch_prefix(words, targets[0], concepts, context, people),
            targets_block(words, targets, targets[0])]


def batch_prompt(words: WordList, targets: list[int], concepts, context: list[Entry],
                 people: list[str] = ()) -> str:
    """Prompt for the entries at `targets` (ascending orders, not necessarily
    contiguous). The allowed forms are precomputed per entry: KNOWN FORMS
    (orders before the first target) plus, on each target's line, the forms
    from the first target up to and including that entry."""
    return "\n\n".join(batch_blocks(words, targets, concepts, context, people))


def partial_retry_block(words: WordList, t0: int, redo: list[int], kept_c: list[GenConcept],
                        kept_e: list[GenEntry], code: str, lang=None) -> str:
    """The retry-specific part of a per-entry retry, sent after attempt 1's
    cached prefix (`batch_prefix` at the batch start `t0`): the concepts and
    entries kept from attempt 1, then the entries to redo. Each redo line lists
    the forms from `t0`, so it allows exactly what attempt 1 allowed."""
    parts = []
    if kept_c:
        parts.append("GRAMMAR CONCEPTS INTRODUCED BY THE KEPT ENTRIES OF THIS BATCH (id, entry, "
                     "title; already introduced, like those above):\n" + concepts_block(kept_c))
    if kept_e:
        parts.append("KEPT ENTRIES OF THIS BATCH (for style and consistency; do not repeat or "
                     "return them):\n" + json.dumps([_entry_dict(to_entry(e, code, lang)) for e in kept_e],
                                                     ensure_ascii=False))
    parts.append(targets_block(words, redo, t0))
    return "\n\n".join(parts)


def retry_prompt(entries: list[GenEntry], concepts: list[GenConcept], problems: list[str]) -> str:
    prev = GenBatch(entries=entries, new_concepts=concepts)
    return ("Your previous answer for these entries is below. The checker found these "
            "problems:\n- " + "\n- ".join(problems) +
            "\n\nReturn these entries again (and the new concepts they introduce) with every "
            "problem fixed: rewrite or remove each offending sentence/example (do not just "
            "delete words so it becomes unnatural), keep everything that was fine.\n\n"
            "PREVIOUS ANSWER:\n" + prev.model_dump_json(exclude_none=True))


# ---------------------------------------------------------------------------
# Checking
# ---------------------------------------------------------------------------


@dataclass
class Problems:
    """Violations found in a batch. `bad_sentences` / `bad_examples` are
    removable; `fatal` ones (wrong entries returned) can't be dropped."""
    messages: list[str] = field(default_factory=list)
    bad_sentences: set[tuple[int, int, int]] = field(default_factory=set)  # (order, meaning, sentence)
    bad_examples: set[tuple[str, int]] = field(default_factory=set)        # (concept id, example)
    bad_concepts: set[str] = field(default_factory=set)
    bad_orders: set[int] = field(default_factory=set)   # entries to regenerate on retry
    wrong_entries: bool = False                         # the model returned other entries
    fatal: list[str] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.messages or self.fatal)


def normalize(out, lang):
    """Apply the language's optional ``normalize_text`` hook (French: spacing
    before ? ! : ; and inside guillemets, straight apostrophes) to every
    sentence and example text in a model answer, in place. Returns `out`."""
    fix = getattr(lang, "normalize_text", None)
    if fix is None:
        return out
    if isinstance(out, GenBatch):
        texts = [s for e in out.entries for m in e.meanings for s in m.sentences]
        texts += [ex for c in out.new_concepts for ex in c.examples]
    else:
        texts = [s for it in out.items for s in it.sentences]
    for t in texts:
        t.text = fix(t.text)
    return out


def uses_form(text: str, form: str, lang) -> bool:
    for tok in tokenize(text, lang):
        t = tok.text
        if t == form or (tok.ambiguous and t[:1].isupper() and t[:1].lower() + t[1:] == form):
            return True
    return False


def check_batch(batch: GenBatch, orders: list[int], words: WordList, vocab: Vocabulary,
                existing: list, lang, code: str, registers: list[str] | None = None) -> Problems:
    """Check `batch` against the requested entry `orders`. `existing` are the
    concepts introduced outside the batch (anything with .id); `registers`
    are the language's (language.toml)."""
    p = Problems()
    want_set = set(orders)
    want = [(w.order, w.form) for w in words.words if w.order in want_set]
    got = [(e.order, e.form) for e in batch.entries]
    if got != want:
        p.wrong_entries = True
        p.fatal.append(f"entries must be exactly {want}, got {got}")
        p.messages.append(p.fatal[-1])
        p.bad_orders = set(orders)
        return p

    existing_ids = {c.id for c in existing}
    new = {c.id: c for c in batch.new_concepts}
    intro: dict[str, list[tuple[int, int, int]]] = {}

    for e in batch.entries:
        ent = to_entry(e, code, lang)
        for err in validate_entry(ent, f"entry {e.order}", registers):
            p.messages.append(err)
            p.bad_orders.add(e.order)
        for i, m in enumerate(e.meanings):
            if len(m.sentences) > MAX_SENTENCES_PER_MEANING:
                p.bad_orders.add(e.order)
                p.fatal.append(f"entry {e.order} meaning {i}: more than {MAX_SENTENCES_PER_MEANING} sentences")
            for j, s in enumerate(m.sentences):
                key = (e.order, i, j)
                loc = f"entry {e.order} ({e.form}) meaning {i} sentence {j} {s.text!r}"
                for v in vocab.check(s.text, e.order, loc, lang):
                    p.messages.append(f"{loc}: {v.token!r} {v.reason}")
                    p.bad_sentences.add(key)
                if not uses_form(s.text, e.form, lang):
                    p.messages.append(f"{loc}: does not use the taught form {e.form!r}")
                    p.bad_sentences.add(key)
                for g in s.grammar_notes:
                    intro.setdefault(g, []).append(key)
                    if g in existing_ids:
                        p.messages.append(f"{loc}: grammar note '{g}' was already introduced "
                                          f"earlier; remove it from grammar_notes")
                        p.bad_sentences.add(key)
                    elif g not in new:
                        p.messages.append(f"{loc}: grammar note '{g}' is not defined in new_concepts")
                        p.bad_sentences.add(key)
    # Over-limit counts are trimmed by drop_failing if retries don't fix them.
    p.messages += [f for f in p.fatal if f not in p.messages]

    all_ids = existing_ids | set(new)
    for c in batch.new_concepts:
        cw = f"grammar '{c.id}'"
        n_msgs = len(p.messages)
        if not GRAMMAR_ID_RE.match(c.id):
            p.messages.append(f"{cw}: bad id (dotted lowercase a-z0-9_)")
            p.bad_concepts.add(c.id)
        if c.id in existing_ids:
            p.messages.append(f"{cw}: already exists; do not redefine it")
            p.bad_concepts.add(c.id)
        sites = intro.get(c.id, [])
        if len(sites) != 1:
            p.messages.append(f"{cw}: introduced in {len(sites)} sentences {sites}; must be exactly one")
            p.bad_concepts.add(c.id)
        elif sites[0][0] != c.first_entry:
            p.messages.append(f"{cw}: first_entry {c.first_entry} but introduced in entry {sites[0][0]}")
            p.bad_concepts.add(c.id)
        for r in c.related:
            if r not in all_ids:
                p.messages.append(f"{cw}: related id '{r}' does not exist")
        if len(c.examples) > MAX_GRAMMAR_EXAMPLES:
            p.messages.append(f"{cw}: {len(c.examples)} examples > {MAX_GRAMMAR_EXAMPLES}")
        for j, ex in enumerate(c.examples):
            loc = f"{cw} (first_entry {c.first_entry}) example {j} {ex.text!r}"
            for v in vocab.check(ex.text, c.first_entry, loc, lang):
                p.messages.append(f"{loc}: {v.token!r} {v.reason}")
                p.bad_examples.add((c.id, j))
        if len(p.messages) > n_msgs:
            # Regenerate the entries that introduce (or should introduce) it.
            p.bad_orders |= {site[0] for site in sites}
            if c.first_entry in want_set:
                p.bad_orders.add(c.first_entry)
    p.bad_orders |= {k[0] for k in p.bad_sentences}
    return p


def intro_sites(batch: GenBatch) -> dict[str, set[int]]:
    """Concept id -> entry orders whose sentences carry it as a grammar note."""
    out: dict[str, set[int]] = {}
    for e in batch.entries:
        for m in e.meanings:
            for s in m.sentences:
                for g in s.grammar_notes:
                    out.setdefault(g, set()).add(e.order)
    return out


def split_batch(batch: GenBatch, p: Problems) -> tuple[list[GenEntry], list[GenConcept],
                                                       list[GenEntry], list[GenConcept]]:
    """(kept entries, kept concepts, failing entries, their concepts) for a
    per-entry retry. A concept is kept only if it is fine and every sentence
    introducing it is in a kept entry."""
    sites = intro_sites(batch)
    kept_e = [e for e in batch.entries if e.order not in p.bad_orders]
    bad_e = [e for e in batch.entries if e.order in p.bad_orders]
    kept_c, bad_c = [], []
    for c in batch.new_concepts:
        ok = (c.id not in p.bad_concepts and sites.get(c.id)
              and not (sites[c.id] & p.bad_orders) and c.first_entry not in p.bad_orders)
        (kept_c if ok else bad_c).append(c)
    return kept_e, kept_c, bad_e, bad_c


def merge_retry(batch: GenBatch, kept_c: list[GenConcept], sub: GenBatch,
                redo: set[int]) -> GenBatch:
    """Replace the entries in `redo` with the retry's versions. An entry the
    retry left out keeps its old (failing) version, so the next check flags it
    again; entries the retry wasn't asked for are ignored."""
    new = {e.order: e for e in sub.entries if e.order in redo}
    entries = [new.get(e.order, e) for e in batch.entries]
    ids = {c.id for c in kept_c}
    return GenBatch(entries=entries,
                    new_concepts=kept_c + [c for c in sub.new_concepts if c.id not in ids])


def drop_failing(batch: GenBatch, p: Problems, existing: list[GrammarConcept]) -> tuple[GenBatch, list[str]]:
    """Remove what still fails after the last retry. Returns the cleaned batch
    and a human-readable list of what was dropped."""
    dropped: list[str] = []
    b = batch.model_copy(deep=True)
    existing_ids = {c.id for c in existing}

    for e in b.entries:
        for i, m in enumerate(e.meanings):
            keep = []
            for j, s in enumerate(m.sentences):
                if (e.order, i, j) in p.bad_sentences:
                    dropped.append(f"entry {e.order} ({e.form}) sentence {s.text!r}")
                else:
                    keep.append(s)
            m.sentences = keep[:MAX_SENTENCES_PER_MEANING]

    # Concepts: drop the bad ones, then any whose introducing sentence is gone.
    intro: dict[str, list[GenSentence]] = {}
    for e in b.entries:
        for m in e.meanings:
            for s in m.sentences:
                for g in s.grammar_notes:
                    intro.setdefault(g, []).append(s)
    concepts = []
    for c in b.new_concepts:
        if c.id in p.bad_concepts or c.id in existing_ids or not intro.get(c.id):
            dropped.append(f"grammar concept '{c.id}'")
            continue
        exs = [ex for j, ex in enumerate(c.examples) if (c.id, j) not in p.bad_examples]
        for j, ex in enumerate(c.examples):
            if (c.id, j) in p.bad_examples:
                dropped.append(f"grammar '{c.id}' example {ex.text!r}")
        c.examples = exs[:MAX_GRAMMAR_EXAMPLES]
        concepts.append(c)
    b.new_concepts = concepts
    keep_ids = existing_ids | {c.id for c in concepts}
    # Strip dangling notes; keep only the first introduction of each concept.
    seen: set[str] = set()
    for e in b.entries:
        for m in e.meanings:
            for s in m.sentences:
                notes = []
                for g in s.grammar_notes:
                    if g in keep_ids and g not in existing_ids and g not in seen:
                        notes.append(g)
                        seen.add(g)
                s.grammar_notes = notes
    for c in b.new_concepts:
        c.related = [r for r in c.related if r in keep_ids]
    return b, dropped


# ---------------------------------------------------------------------------
# Ahead pass
# ---------------------------------------------------------------------------


def empty_meanings(entries: list[Entry]) -> list[tuple[Entry, int]]:
    return [(e, i) for e in entries for i, m in enumerate(e.meanings) if not m.sentences]


def ahead_prompt(targets: list[tuple[Entry, int]]) -> str:
    lines = []
    for e, i in targets:
        m = e.meanings[i]
        lines.append(f"order {e.order}\tform {e.form!r}\tmeaning {i}\tgloss {m.gloss!r}\t"
                     f"pos {m.pos}\tmorph {m.morph or '-'}")
    return "WRITE SENTENCES FOR THESE MEANINGS:\n" + "\n".join(lines)


def check_ahead(out: GenAhead, targets: list[tuple[Entry, int]], vocab: Vocabulary, lang,
                max_order: int) -> tuple[list[str], set[tuple[int, int, int]]]:
    """Problems in an ahead answer, and the (order, meaning, sentence) keys that fail."""
    msgs: list[str] = []
    bad: set[tuple[int, int, int]] = set()
    want = {(e.order, i): e for e, i in targets}
    got = [(it.order, it.meaning) for it in out.items]
    for k in want:
        if k not in got:
            msgs.append(f"entry {k[0]} meaning {k[1]}: missing")
    for k in got:
        if k not in want:
            msgs.append(f"entry {k[0]} meaning {k[1]}: was not requested")
    for it in out.items:
        e = want.get((it.order, it.meaning))
        if e is None:
            continue
        if not 1 <= len(it.sentences) <= MAX_AHEAD_PER_MEANING:
            msgs.append(f"entry {it.order} meaning {it.meaning}: needs 1-{MAX_AHEAD_PER_MEANING} sentences")
        for j, s in enumerate(it.sentences):
            loc = f"entry {it.order} ({e.form}) meaning {it.meaning} sentence {j} {s.text!r}"
            # Any word-list form is allowed here: check against the whole list.
            for v in vocab.check(s.text, max_order, loc, lang):
                msgs.append(f"{loc}: {v.token!r} {v.reason}")
                bad.add((it.order, it.meaning, j))
            if not uses_form(s.text, e.form, lang):
                msgs.append(f"{loc}: does not use the form {e.form!r}")
                bad.add((it.order, it.meaning, j))
            if not s.text.strip() or not s.en.strip():
                msgs.append(f"{loc}: text and en must be non-empty")
                bad.add((it.order, it.meaning, j))
    return msgs, bad


def apply_ahead(out: GenAhead, targets: list[tuple[Entry, int]], bad: set[tuple[int, int, int]],
                vocab: Vocabulary, lang, stamp: str) -> tuple[list[tuple[int, int]], list[str]]:
    """Write the passing sentences into the entries (in place). Returns the
    (order, meaning) pairs filled and a list of what was dropped."""
    want = {(e.order, i): e for e, i in targets}
    filled, dropped = [], []
    for it in out.items:
        e = want.get((it.order, it.meaning))
        if e is None:
            continue
        sents = []
        for j, g in enumerate(it.sentences[:MAX_AHEAD_PER_MEANING]):
            if (it.order, it.meaning, j) in bad:
                dropped.append(f"entry {it.order} ({e.form}) ahead sentence {g.text!r}")
                continue
            later = vocab.later(g.text, e.order, lang)
            sents.append(Sentence(text=g.text, en=g.en, ahead=bool(later), notes=stamp))
        set_registers(sents, lang)
        if any(not s.ahead for s in sents):          # showable after all: keep only regular ones
            sents = [s for s in sents if not s.ahead]
        if sents:
            e.meanings[it.meaning].sentences = sents
            filled.append((it.order, it.meaning))
    for e, i in targets:
        if not e.meanings[i].sentences:
            dropped.append(f"entry {e.order} ({e.form}) meaning {i}: still no sentence")
    return filled, dropped


def fill_ahead(gen: "Generator", system: str, entries: list[Entry], vocab: Vocabulary, lang,
               max_order: int, retries: int, people: list[str], label: str
               ) -> tuple[list[tuple[int, int]], list[str]]:
    """Give every sentence-less meaning in `entries` 1-2 ahead sentences (in place)."""
    targets = empty_meanings(entries)
    if not targets:
        return [], []
    prompt = ahead_prompt(targets)
    if people:
        prompt += "\n\nPERSON NAMES TO USE: " + ", ".join(people)
    out = normalize(gen.call(system, prompt, GenAhead, f"{label} ahead attempt 1"), lang)
    msgs, bad = check_ahead(out, targets, vocab, lang, max_order)
    for attempt in range(2, retries + 2):
        if not msgs:
            break
        print(f"    ahead: {len(msgs)} problem(s), retrying", file=sys.stderr)
        out = gen.call(system, prompt + "\n\nYour previous answer is below. The checker found:\n- "
                       + "\n- ".join(msgs) + "\n\nReturn the complete answer again with every "
                       "problem fixed.\n\nPREVIOUS ANSWER:\n" + out.model_dump_json(),
                       GenAhead, f"{label} ahead attempt {attempt}")
        normalize(out, lang)
        msgs, bad = check_ahead(out, targets, vocab, lang, max_order)
    stamp = (f"{PROVENANCE_PREFIX}{', '.join(sorted(gen.served)) or gen.model} "
             f"(tools/generate.py ahead pass, {dt.date.today().isoformat()})")
    filled, dropped = apply_ahead(out, targets, bad, vocab, lang, stamp)
    for d in dropped:
        print(f"    DROPPED {d}", file=sys.stderr)
    gen.log(label=f"{label} ahead", filled=filled, dropped=dropped)
    print(f"    ahead: filled {len(filled)} of {len(targets)} empty meaning(s)", file=sys.stderr)
    return filled, dropped


# ---------------------------------------------------------------------------
# Language review hook and transliteration
# ---------------------------------------------------------------------------


def lang_ready(lang) -> None:
    """Exit before any API call when the language's optional ``check_ready``
    hook says ``review_texts`` can't run (e.g. Hebrew without its nakdan)."""
    hook = getattr(lang, "check_ready", None)
    msg = hook() if hook else None
    if msg:
        sys.exit(msg)


def set_registers(targets: list, lang) -> None:
    """Set ``register`` on sentences/examples `targets` from the language's
    optional ``text_register`` hook (Korean: read from the endings), in place.
    Without the hook nothing changes."""
    hook = getattr(lang, "text_register", None)
    if hook is not None:
        for t in targets:
            t.register = hook(t.text)


def lang_review(targets: list, lang) -> int:
    """Run the language's optional ``review_texts`` hook (texts -> one list of
    comments each) over sentences/examples `targets` and append its comments
    to their ``review``, in place. Returns the number of texts flagged."""
    hook = getattr(lang, "review_texts", None)
    if hook is None or not targets:
        return 0
    n = 0
    for t, comments in zip(targets, hook([t.text for t in targets])):
        for c in comments:
            t.review = _append_review(t.review, c)
        n += bool(comments)
    return n


def translit_prompt(entries: list[Entry]) -> str:
    return ("WRITE THE TRANSLITERATION OF THESE HEADWORDS (order<TAB>form<TAB>English):\n"
            + "\n".join(f"{e.order}\t{e.form}\t{e.translation}" for e in entries))


def check_translit(out: GenTranslit, entries: list[Entry], lang) -> dict[int, list[str]]:
    """Problems per entry order (orders without problems are absent)."""
    check = getattr(lang, "check_translit", None)
    got = {it.order: it.translit.strip() for it in out.items}
    bad: dict[int, list[str]] = {}
    for e in entries:
        t = got.get(e.order)
        msgs = ["missing"] if not t else check(e.form, t) if check else []
        if msgs:
            bad[e.order] = [f"entry {e.order} ({e.form}) {t!r}: {m}" for m in msgs]
    return bad


def fill_translit(gen: "Generator", entries: list[Entry], lang, retries: int, label: str) -> list[str]:
    """Set ``translit`` on `entries` (in place) when the language has a
    ``TRANSLIT`` system prompt. Returns the entries left without one."""
    system = getattr(lang, "TRANSLIT", None)
    if not system or not entries:
        return []
    prompt = translit_prompt(entries)
    out = gen.call(system, prompt, GenTranslit, f"{label} translit attempt 1")
    bad = check_translit(out, entries, lang)
    for attempt in range(2, retries + 2):
        if not bad:
            break
        msgs = [m for ms in bad.values() for m in ms]
        out = gen.call(system, prompt + "\n\nYour previous answer had these problems:\n- "
                       + "\n- ".join(msgs) + "\n\nReturn the complete answer again.\n\n"
                       "PREVIOUS ANSWER:\n" + out.model_dump_json(),
                       GenTranslit, f"{label} translit attempt {attempt}")
        bad = check_translit(out, entries, lang)
    got = {it.order: it.translit.strip() for it in out.items}
    missing = []
    for e in entries:
        if e.order in bad:
            missing.append(f"entry {e.order} ({e.form}): no translit ({'; '.join(bad[e.order])})")
            print(f"    DROPPED translit: {'; '.join(bad[e.order])}", file=sys.stderr)
        else:
            e.translit = got[e.order]
    return missing


def backfill_translit(gen: "Generator", have: dict, orders: list[int], lang, retries: int,
                      label: str) -> tuple[int, list[str]]:
    """Fill ``translit`` on existing entries `orders` that lack one (an earlier
    run dropped it, or predates it) and rewrite their files. Returns the
    number filled and the entries still left without one."""
    if not getattr(lang, "TRANSLIT", None):
        return 0, []
    bare = [have[n][1] for n in orders if n in have and not have[n][1].translit]
    if not bare:
        return 0, []
    missing = fill_translit(gen, bare, lang, retries, f"{label} backfill")
    filled = [e for e in bare if e.translit]
    for e in filled:
        dump_json(e, have[e.order][0])
    print(f"    translit backfilled on {len(filled)} existing entr{'y' if len(filled) == 1 else 'ies'}",
          file=sys.stderr)
    return len(filled), missing


# ---------------------------------------------------------------------------
# Conversion
# ---------------------------------------------------------------------------


def _entry_dict(e: Entry) -> dict:
    from tools.schema import to_dict
    return to_dict(e)


def to_entry(g: GenEntry, code: str, lang=None) -> Entry:
    """The entry, with its sentences' registers set from `lang` (`set_registers`)."""
    d = g.model_dump(exclude_none=True)
    d = {"schema_version": SCHEMA_VERSION, "language": code, **d}
    e = from_dict(Entry, d)
    set_registers([s for m in e.meanings for s in m.sentences], lang)
    return e


def to_concept(g: GenConcept, lang=None) -> GrammarConcept:
    c = from_dict(GrammarConcept, g.model_dump(exclude_none=True))
    set_registers(c.examples, lang)
    return c


def _append_note(old: str | None, new: str) -> str:
    return f"{old} | {new}" if old else new


def _append_review(old: str | None, new: str) -> str:
    return f"{old} {new}" if old else new


def apply_review(entries: list[Entry], concepts: list[GrammarConcept], review: Review) -> list[str]:
    by_order = {e.order: e for e in entries}
    by_id = {c.id: c for c in concepts}
    unplaced = []
    for it in review.issues:
        note = f"REVIEW {it.severity}: {it.issue}"
        try:
            if it.concept_id is not None:
                c = by_id[it.concept_id]
                if it.example is not None:
                    ex = c.examples[it.example]
                    ex.review = _append_review(ex.review, it.issue)
                else:
                    c.notes = _append_note(c.notes, note)
            elif it.order is not None:
                e = by_order[it.order]
                if it.meaning is None:
                    e.notes = _append_note(e.notes, note)
                elif it.sentence is None:
                    m = e.meanings[it.meaning]
                    m.notes = _append_note(m.notes, note)
                else:
                    s = e.meanings[it.meaning].sentences[it.sentence]
                    s.review = _append_review(s.review, it.issue)
            else:
                raise KeyError("no location")
        except (KeyError, IndexError):
            unplaced.append(f"{it.model_dump_json()}")
    return unplaced


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------


@dataclass
class Usage:
    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0            # all cache writes, 1 h ones included
    cache_write_1h: int = 0         # billed at 2x input instead of 1.25x
    batched: Optional["Usage"] = None   # the part sent through the Batches API (half price)

    def add(self, u, batch: bool = False) -> None:
        self.input += u.input_tokens or 0
        self.output += u.output_tokens or 0
        self.cache_read += getattr(u, "cache_read_input_tokens", 0) or 0
        self.cache_write += getattr(u, "cache_creation_input_tokens", 0) or 0
        self.cache_write_1h += getattr(getattr(u, "cache_creation", None),
                                       "ephemeral_1h_input_tokens", 0) or 0
        if batch:
            if self.batched is None:
                self.batched = Usage()
            self.batched.add(u)

    def list_cost(self, model: str) -> float:
        """At standard (non-batch) prices."""
        pi, po, pc = PRICES.get(model, (0.0, 0.0, 0.0))
        w5 = self.cache_write - self.cache_write_1h
        return (self.input * pi + w5 * pi * 1.25 + self.cache_write_1h * pi * 2
                + self.cache_read * pc + self.output * po) / 1e6

    def cost(self, model: str) -> float:
        saved = BATCH_DISCOUNT * self.batched.list_cost(model) if self.batched else 0.0
        return self.list_cost(model) - saved

    def __str__(self) -> str:
        w1h = f", {self.cache_write_1h} of it 1h" if self.cache_write_1h else ""
        b = self.batched
        if b is None:
            bat = ""
        elif (b.input, b.output, b.cache_read, b.cache_write) == (self.input, self.output,
                                                                  self.cache_read, self.cache_write):
            bat = ", batch price"
        else:
            bat = f", batch price on {b.input + b.cache_read + b.cache_write} in / {b.output} out"
        return (f"in {self.input} (+{self.cache_read} cached, +{self.cache_write} cache-write"
                f"{w1h}), out {self.output}{bat}")


def user_content(user: str | list[str], ttl: str | None = None) -> str | list[dict]:
    """A plain string is sent as is. A list of strings becomes text blocks,
    the second-to-last one marked `cache_control` (the stable prefix)."""
    if isinstance(user, str):
        return user
    cc = {"type": "ephemeral", **({"ttl": ttl} if ttl else {})}
    return [{"type": "text", "text": t, **({"cache_control": cc} if i == len(user) - 2 else {})}
            for i, t in enumerate(user)]


class Generator:
    """One structured-output call at a time. `batch_api=True` sends each call
    as a one-request Message Batch (half price) and waits for it; see
    `call_batch`. Other callers (tools.repair, contrib, verbs) use the default."""

    instances: list["Generator"] = []     # for `forget_failed_batch`

    def __init__(self, model: str, effort: str, log_path: Path, batch_api: bool = False,
                 reuse: bool = True):
        key = os.environ.get(KEY_ENV)
        if not key:
            sys.exit(f"error: ${KEY_ENV} is not set (the ticket secret); refusing to "
                     f"fall back to ANTHROPIC_API_KEY")
        self.client = anthropic.Anthropic(api_key=key)
        self.model = model
        self.effort = effort
        self.batch_api = batch_api
        self.reuse = reuse      # batch mode: reuse answers stored by earlier runs
        self.usage = Usage()
        self.served: set[str] = set()   # models that actually answered (fallbacks may differ)
        self.log_path = log_path
        self.batch_dir = log_path.parent / BATCH_DIR
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = log_path.name     # answers stored by this run are not reused in it
        self.touched: set[str] = set()  # records used since `begin_batch`
        self.answered: set[str] = set() # requests answered in this run: never reused again in it
        Generator.instances.append(self)
        if batch_api:
            self._prune()

    def begin_batch(self) -> None:
        self.touched.clear()

    def forget_batch(self) -> None:
        """The current batch failed for good: drop the answers it used, so
        the next run asks again instead of failing the same way."""
        for key in self.touched:
            self._drop_record(key)
        self.touched.clear()

    def log(self, **rec) -> None:
        rec["ts"] = dt.datetime.now().isoformat(timespec="seconds")
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    def call(self, system: str, user: str | list[str], schema: type[BaseModel],
             label: str) -> BaseModel:
        """`user` is the user message: a string, or blocks whose second-to-last
        one is the cached prefix (see `user_content`)."""
        t0 = time.time()
        batch = self.batch_api
        msg, reused, key = self.call_batch(system, user, schema, label) if batch else (None, False, None)
        if msg is not None and msg.stop_reason == "refusal":
            # Batches can't carry the server-side fallback: resend this one directly.
            self.log(label=label, model=msg.model, stop_reason=msg.stop_reason, batch=True,
                     usage="reused" if reused else str(self._count(msg.usage, True)),
                     stop_details=str(getattr(msg, "stop_details", None)))
            print(f"  {label}: refused in the batch, resending directly", file=sys.stderr)
            msg, batch, reused = None, False, False
        if msg is None:
            msg = self.call_direct(system, user, schema)
        u = Usage() if reused else self._count(msg.usage, batch)   # a reused answer was paid before
        if schema is GenBatch or schema is GenAhead:
            self.served.add(msg.model)
        text = "".join(b.text for b in msg.content if b.type == "text")
        prompt = user if isinstance(user, str) else "\n\n".join(user)
        self.log(label=label, model=msg.model, stop_reason=msg.stop_reason,
                 usage=str(u), seconds=round(time.time() - t0, 1), prompt=prompt, response=text,
                 **({"batch": True} if batch else {}), **({"reused": True} if reused else {}))
        try:
            if msg.stop_reason == "refusal":
                raise RuntimeError(f"{label}: model refused ({getattr(msg, 'stop_details', None)})")
            if msg.stop_reason == "max_tokens":
                raise RuntimeError(f"{label}: hit max_tokens")
            out = schema.model_validate_json(text)
        except Exception:
            if key:     # don't keep an unusable answer for the next run
                self._drop_record(key)
            raise
        if key and not reused:      # keep it (a refusal's direct resend too) for a resume
            rec = self._read_record(key) or {"created": dt.datetime.now().isoformat(timespec="seconds")}
            self._write_record(key, {**rec, "run": self.run_id, "direct": not batch,
                                     "message": msg.model_dump(mode="json")})
        print(f"  {label}: {'answer reused from an earlier run' if reused else u}, "
              f"{time.time() - t0:.0f}s"
              + (f" [served by {msg.model}]" if msg.model != self.model else ""), file=sys.stderr)
        return out

    def _count(self, usage, batch: bool) -> Usage:
        u = Usage()
        u.add(usage, batch)
        self.usage.add(usage, batch)
        return u

    def call_direct(self, system: str, user: str | list[str], schema: type[BaseModel]):
        with self.client.beta.messages.stream(
            model=self.model,
            max_tokens=64000,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            thinking={"type": "adaptive"},
            output_config={"effort": self.effort},
            system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_content(user)}],
            output_format=schema,
        ) as stream:
            return stream.get_final_message()

    def batch_params(self, system: str, user: str | list[str], schema: type[BaseModel]) -> dict:
        """The direct call's request as batch params: no `fallbacks` (the
        Batches API rejects it), the same JSON schema as `output_format`
        produces, and the system prompt cached for 1 h, since one-request
        batches can start more than 5 minutes apart."""
        return {
            "model": self.model,
            "max_tokens": 64000,
            "thinking": {"type": "adaptive"},
            "output_config": {"effort": self.effort, "format": to_json_output_format(schema)},
            "system": [{"type": "text", "text": system,
                        "cache_control": {"type": "ephemeral", "ttl": SYSTEM_TTL_BATCH}}],
            "messages": [{"role": "user", "content": user_content(user)}],
        }

    def _record_path(self, key: str) -> Path:
        return self.batch_dir / f"{key}.json"

    def _read_record(self, key: str) -> dict | None:
        try:
            return json.loads(self._record_path(key).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None

    def _write_record(self, key: str, rec: dict) -> None:
        """One file per request, written atomically under a per-process temp
        name, so runs in parallel never touch each other's records."""
        path = self._record_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    def _drop_record(self, key: str) -> None:
        self._record_path(key).unlink(missing_ok=True)

    def _prune(self) -> None:
        cutoff = (dt.datetime.now() - dt.timedelta(days=BATCH_KEEP_DAYS)).isoformat()
        for p in self.batch_dir.glob("*.json"):
            try:
                if json.loads(p.read_text(encoding="utf-8"))["created"] < cutoff:
                    p.unlink()
            except (OSError, ValueError, KeyError):
                pass

    def call_batch(self, system: str, user: str | list[str], schema: type[BaseModel],
                   label: str) -> tuple[anthropic.types.Message, bool, str]:
        """Send the call as a one-request batch, wait, and return its message,
        whether it was reused from an earlier run, and the request's key.

        Resume: `cache/generate/batches/<hash of the request>.json` holds the
        batch id from submission on, and the answer once `call` has
        validated it (a refusal's direct resend included). The same request
        on a later run (prompts are deterministic given the files on disk)
        collects the batch if it is still running, or reuses the stored
        answer (unless `reuse` is off), so a run stopped at any attempt
        rebuilds the same retries and pays for nothing twice. Answers are not
        reused within the run that stored them (a repeated retry prompt gets
        a new answer), and a batch that fails for good drops the answers it
        used (`forget_failed_batch`). A batch that errored on the server,
        expired (24 h), was canceled or whose results are gone is
        resubmitted."""
        params = self.batch_params(system, user, schema)
        key = hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False)
                             .encode()).hexdigest()
        self.touched.add(key)
        for _ in range(BATCH_SUBMITS):
            rec = self._read_record(key)
            if rec and "message" in rec:
                if self.reuse and rec.get("run") != self.run_id and key not in self.answered:
                    # A refusal's direct resend came from the beta stream.
                    cls = anthropic.types.beta.BetaMessage if rec.get("direct") else anthropic.types.Message
                    try:
                        msg = cls.model_validate(rec["message"])
                        self.answered.add(key)
                        return msg, True, key
                    except ValueError:
                        pass    # unreadable (e.g. an SDK change): ask again
                rec = None      # --reroll, a repeat in this run, or unreadable: ask again
            if rec:
                print(f"  {label}: collecting batch {rec['id']} from an earlier run", file=sys.stderr)
            else:
                b = self.client.messages.batches.create(
                    requests=[{"custom_id": "call", "params": params}])
                rec = {"id": b.id, "created": dt.datetime.now().isoformat(timespec="seconds"),
                       "label": label}
                self._write_record(key, rec)
                self.log(label=label, batch_id=b.id, event="batch submitted")
            res = self._wait(rec["id"], label)
            if res is None:     # gone (e.g. results past their 29 days): submit anew
                self._drop_record(key)
                continue
            kind = res.result.type
            if kind == "succeeded":     # `call` stores the answer once it validates
                self.answered.add(key)
                return res.result.message, False, key
            self._drop_record(key)
            self.log(label=label, batch_id=rec["id"], event=f"batch {kind}",
                     error=str(getattr(res.result, "error", "")))
            if kind == "errored" and res.result.error.error.type == "invalid_request_error":
                raise RuntimeError(f"{label}: batch request invalid: {res.result.error.error.message}")
            print(f"  {label}: batch {kind}, resubmitting", file=sys.stderr)
        raise RuntimeError(f"{label}: batch failed {BATCH_SUBMITS} times")

    def _wait(self, batch_id: str, label: str):
        """Poll until the batch ends; return its one result (None if gone)."""
        t0, delay, said = time.time(), BATCH_POLL[0], 0.0
        try:
            while True:
                try:
                    b = self.client.messages.batches.retrieve(batch_id)
                except anthropic.NotFoundError:
                    return None
                except anthropic.APIError as e:
                    if not transient(e):
                        raise
                    print(f"  {label}: {type(e).__name__} while polling, retrying", file=sys.stderr)
                    b = None
                if b is not None and b.processing_status == "ended":
                    break
                if time.time() - said > 300:
                    said = time.time()
                    print(f"  {label}: waiting for batch {batch_id} "
                          f"({(time.time() - t0) / 60:.0f} min)", file=sys.stderr)
                time.sleep(delay)
                delay = min(delay * 1.5, BATCH_POLL[1])
        except KeyboardInterrupt:
            print(f"\n  {label}: interrupted; batch {batch_id} keeps running and is "
                  f"collected when the run is resumed", file=sys.stderr)
            raise
        if not getattr(b, "results_url", None):
            return None         # ended, but its results are no longer available
        for i in range(BATCH_SUBMITS + 1):
            try:
                return next(iter(self.client.messages.batches.results(batch_id)), None)
            except anthropic.NotFoundError:
                return None
            except anthropic.APIError as e:
                if not transient(e) or i == BATCH_SUBMITS:
                    raise
                time.sleep(BATCH_POLL[1])


def transient(e: Exception) -> bool:
    """A network error, rate limit or server error: worth polling again."""
    return (isinstance(e, anthropic.APIConnectionError)
            or (isinstance(e, anthropic.APIStatusError)
                and (e.status_code == 429 or e.status_code >= 500)))


def forget_failed_batch(fn):
    """Around `run` / `run_fill_ahead`: when a batch fails on its content
    (sys.exit: wrong entries, still failing, checker; RuntimeError: refused,
    max_tokens, batch failed; an answer that won't validate), drop the
    stored answers it used, so the next run asks again. API errors, Ctrl-C
    and other crashes keep them: resuming reuses them."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        n = len(Generator.instances)
        try:
            return fn(*args, **kwargs)
        except (SystemExit, RuntimeError, ValueError):     # pydantic's ValidationError is a ValueError
            for gen in Generator.instances[n:]:
                gen.forget_batch()
            raise
        finally:
            del Generator.instances[n:]
    return wrapper


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


def entry_ok(e: Entry, vocab: Vocabulary, lang, registers: list[str] | None = None) -> bool:
    """An existing entry passes the schema limits and the known-words rule
    (resume: only failing or missing entries are regenerated)."""
    if validate_entry(e, f"entry {e.order}", registers):
        return False
    return not any(vocab.check(s.text, e.order, "", lang, ahead=s.ahead)
                   for m in e.meanings for s in m.sentences)


def generate_entries(gen: Generator, system: str, words: WordList, vocab: Vocabulary, lang,
                     code: str, targets: list[int], prior: list, context: list[Entry],
                     people: list[str], retries: int, label: str,
                     registers: list[str] | None = None) -> tuple[GenBatch, Problems]:
    """Generate the entries at `targets`, then retry per entry: each retry asks
    only for the entries that failed (and the concepts they introduce),
    showing the passing ones as context, and merges the answer back."""
    # Every attempt starts with the same prefix block, so retries read it
    # from the prompt cache that attempt 1 wrote.
    prefix, first = batch_blocks(words, targets, prior, context, people)
    batch = normalize(gen.call(system, [prefix, first], GenBatch, f"{label} attempt 1"), lang)
    problems = check_batch(batch, targets, words, vocab, prior, lang, code, registers)
    for attempt in range(2, retries + 2):
        if not problems:
            break
        if problems.wrong_entries:       # nothing usable to keep: redo the lot
            print(f"    wrong entries returned, retrying all", file=sys.stderr)
            batch = normalize(gen.call(system, [prefix, first + "\n\n" + retry_prompt(
                                           batch.entries, batch.new_concepts, problems.messages)],
                                       GenBatch, f"{label} attempt {attempt}"), lang)
        else:
            kept_e, kept_c, bad_e, bad_c = split_batch(batch, problems)
            redo = sorted(e.order for e in bad_e)
            print(f"    {len(problems.messages)} problem(s), retrying entries {redo}",
                  file=sys.stderr)
            sub = gen.call(system, [prefix, partial_retry_block(words, targets[0], redo, kept_c,
                                                                kept_e, code, lang)
                                    + "\n\n" + retry_prompt(bad_e, bad_c, problems.messages)],
                           GenBatch, f"{label} attempt {attempt} ({len(redo)} entries)")
            normalize(sub, lang)
            batch = merge_retry(batch, kept_c, sub, set(redo))
        problems = check_batch(batch, targets, words, vocab, prior, lang, code, registers)
    return batch, problems


def load_grammar(paths: LanguagePaths, code: str) -> Grammar:
    if paths.grammar.exists():
        return load_json(Grammar, paths.grammar)
    return Grammar(schema_version=SCHEMA_VERSION, language=code, concepts=[],
                   notes="Concepts in order of first_entry. Generated by tools/generate.py; "
                         "`review` fields and REVIEW notes come from the automatic reviewer pass.")


def existing_entries(paths: LanguagePaths) -> dict[int, tuple[Path, Entry]]:
    out = {}
    if paths.entries_dir.exists():
        for p in paths.entries_dir.glob("*.json"):
            e = load_json(Entry, p)
            out[e.order] = (p, e)
    return out


def clear_range(paths: LanguagePaths, code: str, lo: int, hi: int) -> None:
    """--force: delete entries and grammar concepts in [lo, hi] before
    regenerating. Entries after hi were written against the old grammar
    (first-use, ids), so they must be regenerated too; refuse rather than
    leave a course that silently mixes the two."""
    have = existing_entries(paths)
    later = sorted(n for n in have if n > hi)
    if later:
        sys.exit(f"--force {lo}..{hi}: entries {later[0]}..{later[-1]} exist after the range and "
                 f"depend on its grammar; use --to {later[-1]} to regenerate them too")
    credited = sorted(n for n, (_, e) in have.items() if n >= lo
                      and any(s.from_reader() for m in e.meanings for s in m.sentences))
    if credited:
        sys.exit(f"--force {lo}..{hi}: entries {credited} hold readers' sentences "
                 f"that regenerating would delete; move them out first")
    for n, (p, _) in have.items():
        if n >= lo:
            p.unlink()
    if paths.grammar.exists():
        g = load_json(Grammar, paths.grammar)
        g.concepts = [c for c in g.concepts if c.first_entry < lo]
        dump_json(g, paths.grammar)
    print(f"--force: cleared entries and concepts {lo}..{hi}", file=sys.stderr)


def checkpoint(paths: LanguagePaths, message: str, push: bool) -> None:
    """Commit what generate wrote (entries + grammar.json) in the language repo; push if asked."""
    if commit(paths.out, [paths.entries_dir, paths.grammar], f"{message}\n\nGenerated by tools/generate.py."):
        print(f"    committed in {paths.out}", file=sys.stderr)
    if push and not push_repo(paths.out, lambda m: print(f"    {m}", file=sys.stderr)):
        print("    push failed; the next batch retries it", file=sys.stderr)


@forget_failed_batch
def run(root: Path, lo: int, hi: int, batch_size: int, model: str, effort: str,
        retries: int, review: bool, force: bool, ahead: bool = True,
        repo: Path | None = None, push: bool = False, git: bool = False,
        batch_api: bool = False, reuse: bool = True) -> int:
    cfg = load_config(root)
    paths = LanguagePaths(root, repo)
    words = load_json(WordList, paths.words)
    lang = load_language_module(root)
    lang_ready(lang)
    vocab = Vocabulary.for_language(words, lang)
    pr = prompts_for(cfg, lang, words)
    system, review_system, a_system, people = pr.system, pr.review, pr.ahead, pr.people
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    gen = Generator(model, effort, REPO / "cache" / "generate" / f"{root.name}-{stamp}-{model}.jsonl",
                    batch_api, reuse)
    print(f"{root}: entries {lo}..{hi}, model {model}, effort {effort}, "
          f"{'Batches API, ' if batch_api else ''}log {gen.log_path}", file=sys.stderr)

    if force:
        clear_range(paths, cfg.code, lo, hi)
        if git:
            checkpoint(paths, f"Content: clear {cfg.name.lower()} {lo}–{hi} (--force)", False)

    all_dropped: list[str] = []
    for b_lo in range(lo, hi + 1, batch_size):
        gen.begin_batch()
        b_hi = min(b_lo + batch_size - 1, hi)
        have = existing_entries(paths)
        # Resume per entry: redo only entries that are missing or fail the check.
        targets = [n for n in range(b_lo, b_hi + 1)
                   if n not in have or not entry_ok(have[n][1], vocab, lang, cfg.registers)]
        kept = [n for n in range(b_lo, b_hi + 1) if n in have and n not in targets]
        n_back, dropped = backfill_translit(gen, have, kept, lang, retries, f"{b_lo}-{b_hi}")
        all_dropped += dropped
        if not targets:
            print(f"batch {b_lo}-{b_hi}: exists and passes, skipping", file=sys.stderr)
            if n_back and git:
                checkpoint(paths, f"Content: {cfg.name.lower()} translit {b_lo:05d}–{b_hi:05d} ({model})", push)
            continue
        redo = set(targets)
        print(f"batch {b_lo}-{b_hi}:" + ("" if len(targets) == b_hi - b_lo + 1
                                          else f" regenerating {targets}"), file=sys.stderr)
        gen.served.clear()

        grammar = load_grammar(paths, cfg.code)
        # Concepts from outside the batch, plus those of entries kept in it.
        prior = [c for c in grammar.concepts
                 if c.first_entry < b_lo or (c.first_entry <= b_hi and c.first_entry not in redo)]
        context = [e for n, (_, e) in sorted(have.items())
                   if b_lo - batch_size <= n <= b_hi and n not in redo]
        batch_names = batch_people(cfg.code, b_lo, people)
        batch, problems = generate_entries(gen, system, words, vocab, lang, cfg.code, targets,
                                           prior, context, batch_names, retries, f"{b_lo}-{b_hi}",
                                           cfg.registers)
        if problems:
            if problems.wrong_entries:
                gen.log(label=f"{b_lo}-{b_hi} fatal", problems=problems.messages)
                sys.exit(f"batch {b_lo}-{b_hi}: model kept returning the wrong entries; aborting")
            batch, dropped = drop_failing(batch, problems, prior)
            leftover = check_batch(batch, targets, words, vocab, prior, lang, cfg.code, cfg.registers)
            if leftover:
                gen.log(label=f"{b_lo}-{b_hi} unfixable", problems=leftover.messages)
                sys.exit(f"batch {b_lo}-{b_hi}: still failing after drops:\n  "
                         + "\n  ".join(leftover.messages))
            all_dropped += dropped
            gen.log(label=f"{b_lo}-{b_hi} dropped", dropped=dropped)
            for d in dropped:
                print(f"    DROPPED {d}", file=sys.stderr)

        entries = [to_entry(e, cfg.code, lang) for e in batch.entries]
        concepts = [to_concept(c, lang) for c in batch.new_concepts]
        stamp_note = (f"{PROVENANCE_PREFIX}{', '.join(sorted(gen.served))} "
                      f"(tools/generate.py, {dt.date.today().isoformat()})")
        for obj in [*entries, *concepts]:
            obj.notes = _append_note(stamp_note, obj.notes) if obj.notes else stamp_note

        if ahead:
            _, dropped = fill_ahead(gen, a_system, entries, vocab, lang, len(words.words), retries,
                                    batch_people(cfg.code, b_lo, people), f"{b_lo}-{b_hi}")
            all_dropped += dropped

        all_dropped += fill_translit(gen, entries, lang, retries, f"{b_lo}-{b_hi}")

        if review:
            listing = {"entries": [_entry_dict(e) for e in entries],
                       "new_concepts": [c.model_dump() for c in batch.new_concepts]}
            rev = gen.call(review_system,
                           f"Known vocabulary (all forms taught up to entry {b_hi}):\n"
                           f"{known_block(words, b_hi)}\n\n"
                           f"CONTENT TO REVIEW:\n{json.dumps(listing, ensure_ascii=False)}",
                           Review, f"{b_lo}-{b_hi} review")
            unplaced = apply_review(entries, concepts, rev)
            n_err = sum(i.severity == "error" for i in rev.issues)
            print(f"    review: {n_err} error(s), {len(rev.issues) - n_err} warning(s)"
                  + (f", {len(unplaced)} unplaced" if unplaced else ""), file=sys.stderr)
            if unplaced:
                gen.log(label=f"{b_lo}-{b_hi} review unplaced", issues=unplaced)
        n_lang = lang_review([s for e in entries for m in e.meanings for s in m.sentences]
                             + [ex for c in concepts for ex in c.examples], lang)
        if n_lang:
            print(f"    {cfg.name} check: {n_lang} text(s) flagged", file=sys.stderr)

        # Write: replace the regenerated entries and the concepts they introduced.
        for n in targets:
            if n in have:
                have[n][0].unlink()
        for e in entries:
            dump_json(e, paths.entry(e.order, e.form))
        grammar.concepts = [c for c in grammar.concepts if c.first_entry not in redo] + concepts
        grammar.concepts.sort(key=lambda c: c.first_entry)
        dump_json(grammar, paths.grammar)

        errs = check_language(root, 1, b_hi, repo)
        if errs:
            for e in errs:
                print(f"    CHECKER {e}", file=sys.stderr)
            sys.exit(f"batch {b_lo}-{b_hi}: sentence checker failed after writing (bug in "
                     f"generate.py's in-process checks)")
        n_sent = sum(len(m.sentences) for e in entries for m in e.meanings)
        print(f"    wrote {len(entries)} entries, {n_sent} sentences, {len(concepts)} new "
              f"concept(s); running cost ${gen.usage.cost(model):.2f}", file=sys.stderr)
        if git:
            checkpoint(paths, f"Content: {cfg.name.lower()} {b_lo:05d}–{b_hi:05d} ({model})", push)

    print(f"done. usage: {gen.usage}; est. cost ${gen.usage.cost(model):.2f}; "
          f"{len(all_dropped)} item(s) dropped", file=sys.stderr)
    return 0


@forget_failed_batch
def run_fill_ahead(root: Path, lo: int, hi: int, batch_size: int, model: str, effort: str,
                   retries: int, review: bool, repo: Path | None = None, push: bool = False,
                   git: bool = False, batch_api: bool = False, reuse: bool = True) -> int:
    """--fill-ahead: add ahead sentences to existing entries in [lo, hi]."""
    cfg = load_config(root)
    paths = LanguagePaths(root, repo)
    words = load_json(WordList, paths.words)
    lang = load_language_module(root)
    lang_ready(lang)
    vocab = Vocabulary.for_language(words, lang)
    pr = prompts_for(cfg, lang, words)
    system, review_system, a_system, people = pr.system, pr.review, pr.ahead, pr.people
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    gen = Generator(model, effort, REPO / "cache" / "generate" / f"{root.name}-{stamp}-{model}-ahead.jsonl",
                    batch_api, reuse)
    have = existing_entries(paths)
    missing = [n for n in range(lo, hi + 1) if n not in have]
    if missing:
        sys.exit(f"--fill-ahead: entries {missing[:5]}... missing; generate them first")
    print(f"{root}: ahead pass {lo}..{hi}, model {model}, log {gen.log_path}", file=sys.stderr)
    all_dropped: list[str] = []
    for b_lo in range(lo, hi + 1, batch_size):
        gen.begin_batch()
        b_hi = min(b_lo + batch_size - 1, hi)
        entries = [have[n][1] for n in range(b_lo, b_hi + 1)]
        if not empty_meanings(entries):
            continue
        print(f"batch {b_lo}-{b_hi}:", file=sys.stderr)
        gen.served.clear()
        filled, dropped = fill_ahead(gen, a_system, entries, vocab, lang, len(words.words), retries,
                                     batch_people(cfg.code, b_lo, people), f"{b_lo}-{b_hi}")
        all_dropped += dropped
        if review and filled:
            touched = [e for e in entries if any(o == e.order for o, _ in filled)]
            rev = gen.call(review_system,
                           f"Known vocabulary (all forms taught up to entry {b_hi}):\n"
                           f"{known_block(words, b_hi)}\n\n"
                           "Review ONLY the sentences marked \"ahead\": true (they are new); "
                           "everything else was reviewed before. Locate issues with order/"
                           "meaning/sentence as usual.\n\n"
                           f"CONTENT TO REVIEW:\n{json.dumps({'entries': [_entry_dict(e) for e in touched], 'new_concepts': []}, ensure_ascii=False)}",
                           Review, f"{b_lo}-{b_hi} ahead review")
            fset = set(filled)
            rev.issues = [i for i in rev.issues
                          if i.order is not None and (i.order, i.meaning) in fset and i.sentence is not None]
            unplaced = apply_review(touched, [], rev)
            print(f"    review: {len(rev.issues)} remark(s)" + (f", {len(unplaced)} unplaced" if unplaced else ""),
                  file=sys.stderr)
        fset = set(filled)
        lang_review([s for e in entries for i, m in enumerate(e.meanings) if (e.order, i) in fset
                     for s in m.sentences], lang)
        for e in entries:
            if any(o == e.order for o, _ in filled):
                dump_json(e, have[e.order][0])
        errs = check_language(root, 1, b_hi, repo)
        if errs:
            for x in errs:
                print(f"    CHECKER {x}", file=sys.stderr)
            sys.exit(f"batch {b_lo}-{b_hi}: sentence checker failed after the ahead pass")
        if git:
            checkpoint(paths, f"Content: ahead sentences {cfg.name.lower()} {b_lo:05d}–{b_hi:05d} ({model})", push)
    print(f"done. usage: {gen.usage}; est. cost ${gen.usage.cost(model):.2f}; "
          f"{len(all_dropped)} item(s) dropped", file=sys.stderr)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.generate", description=__doc__.split("\n\n")[0])
    ap.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
    add_repo_args(ap, push=True)
    ap.add_argument("--no-commit", dest="commit", action="store_false",
                    help="write files but don't commit them in the course repo (trial runs)")
    ap.add_argument("--from", dest="lo", type=int, default=1)
    ap.add_argument("--to", dest="hi", type=int, required=True)
    ap.add_argument("--batch", type=int, default=10, help="entries per API call (default 10)")
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(PRICES))
    ap.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--retries", type=int, default=3, help="retry rounds per batch (default 3)")
    ap.add_argument("--no-review", dest="review", action="store_false")
    ap.add_argument("--force", action="store_true", help="regenerate batches that already exist")
    ap.add_argument("--no-ahead", dest="ahead", action="store_false",
                    help="leave meanings without sentences empty (no ahead pass)")
    ap.add_argument("--fill-ahead", action="store_true",
                    help="only run the ahead pass on existing entries in the range")
    ap.add_argument("--batch-api", action="store_true",
                    help="send each call as a one-request Message Batch: half price, slower")
    ap.add_argument("--reroll", dest="reuse", action="store_false",
                    help="with --batch-api: don't reuse answers stored by earlier runs; ask again")
    a = ap.parse_args(argv)
    if a.push and not a.commit:
        ap.error("--push needs commits; drop --no-commit")
    repo = require_repo(a.repo, git_checkout=a.commit)
    if a.push:
        check_push(repo)
    if a.fill_ahead:
        return run_fill_ahead(a.lang, a.lo, a.hi, a.batch, a.model, a.effort, a.retries, a.review,
                              repo, a.push, git=a.commit, batch_api=a.batch_api, reuse=a.reuse)
    if a.lo != 1 and not existing_entries(LanguagePaths(a.lang, repo)).get(a.lo - 1):
        sys.exit(f"entry {a.lo - 1} missing: generate in order so grammar first-use is known")
    return run(a.lang, a.lo, a.hi, a.batch, a.model, a.effort, a.retries, a.review, a.force, a.ahead,
               repo, a.push, git=a.commit, batch_api=a.batch_api, reuse=a.reuse and not a.force)


if __name__ == "__main__":
    sys.exit(main())
