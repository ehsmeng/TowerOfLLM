"""Review pass over generated content: repair reviewer flags, audit thin
entries, and clean up the grammar-concept grain.

Three subcommands, run in this order after ``tools.generate`` (each one reads
and writes the course repo given as ``--repo``; never run one while
``tools.generate`` is writing the same repo):

``grain``  Ask the model which grammar concepts with ``first_entry`` in the
    range to merge or delete, under the owner's grain policy: merge only
    concepts with the same ``first_entry`` (never across entries: the merged
    box would be explained before the later forms are taught); delete only a
    concept that adds nothing beyond the entry's gloss or repeats an earlier
    concept. The proposal is checked (ids, same first_entry, merged examples
    pass the known-words rule) and written to ``cache/repair/`` for a human to
    read; ``--apply FILE`` applies it: ``related`` refs and sentences'
    ``grammar_notes`` are renamed or removed.

``flags``  Every sentence or grammar example with a ``review`` comment (the
    automatic reviewer's flag, printed in the PDF) gets one decision, in the
    owner's order of preference:
      1. ``fix``: rewrite text/en so the flag no longer applies;
      2. ``drop``: remove the sentence (only if its meaning keeps another
         unflagged sentence and it introduces no grammar concept; grammar
         examples are never dropped, so concepts keep their examples);
      3. ``reject``: the flag is wrong; the sentence stays, the comment goes,
         no trace is left in the data;
      4. ``keep``: last resort; the comment stays printed and is listed.
    Fixes go through the same checks as generation (known-words rule, uses
    the entry's form, language ``normalize_text``); a fix that still fails
    after ``--retries`` rounds becomes ``keep``. Sentences that are dropped
    or rewritten can't empty a meaning, and entries keep an example.

``audit``  The reviewer checks one sentence at a time, so it misses meanings
    that are missing altogether. Audited: every entry with a preposition
    (UPOS ``ADP``, which includes contractions such as au/du, zum/beim) and
    every entry with a meaning shown by only one regular sentence. The model
    may add sentences to existing meanings (known words only) and add a
    missing core meaning (1-2 sentences, ``ahead`` if the known words can't
    show it). Audited entries get an ``audited`` line in their ``notes`` so a
    re-run skips them.

Usage (the hub's language input dir, then the course repo):
    python -m tools.repair grain french --repo ../TowerOfLLM-French --from 101 --to 1000
    python -m tools.repair grain french --repo ../TowerOfLLM-French --apply cache/repair/<file>.json
    python -m tools.repair flags french --repo ../TowerOfLLM-French --from 1 --to 1000 --push
    python -m tools.repair audit french --repo ../TowerOfLLM-French --from 1 --to 1000 --push

Each group of ``--batch`` entries is committed in the course repo as it is
done (``--no-commit`` for trial runs; ``--push`` pushes each commit). The API
key is ``TOWER_ANTHROPIC_KEY`` (via ``tools.generate.Generator``); raw calls
are logged as JSONL under ``cache/repair/``. Kept flags and anything dropped
are printed at the end for the owner.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel

from tools.checker import Vocabulary
from tools.frequency import load_language_module
from tools.generate import (DEFAULT_MODEL, POS, PRICES, PROMPT_DEFAULTS, REPO, GenExample,
                            Generator,
                            _entry_dict, batch_people, existing_entries, known_block,
                            load_grammar, prompts_for, uses_form, vocab_block)
from tools.repo import add_repo_args, check_push, commit, require_repo
from tools.repo import push as push_repo
from tools.schema import (GRAMMAR_ID_RE, MAX_AHEAD_PER_MEANING, MAX_GRAMMAR_EXAMPLES,
                          MAX_SENTENCES_PER_MEANING, Entry, Example, Grammar, GrammarConcept,
                          LanguagePaths, Meaning, Sentence, WordList, dump_json, load_config,
                          load_json)

AUDITED = "audited"          # marker in Entry.notes written by the audit pass


def stamp(model: str, what: str) -> str:
    return f"{what} by {model} (tools/repair.py, {dt.date.today().isoformat()})"


def _note(old: str | None, new: str) -> str:
    return f"{old} | {new}" if old else new


def _top(vocab: Vocabulary) -> int:
    """The last order in the word list (an ahead sentence may use any form)."""
    return max(vocab.order.values())


def _fix(lang, text: str) -> str:
    f = getattr(lang, "normalize_text", None)
    return f(text) if f else text


# ---------------------------------------------------------------------------
# Model I/O
# ---------------------------------------------------------------------------


class FlagDecision(BaseModel):
    ref: str
    action: Literal["fix", "drop", "reject", "keep"]
    text: Optional[str] = None
    en: Optional[str] = None
    reason: str


class FlagAnswer(BaseModel):
    decisions: list[FlagDecision]


class AuditSentence(BaseModel):
    text: str
    en: str


class AuditAddition(BaseModel):
    order: int
    meaning: Optional[int]          # existing 0-based meaning index, or null for a new meaning
    gloss: Optional[str] = None     # new meaning only
    base: Optional[str] = None
    pos: Optional[POS] = None
    morph: Optional[str] = None
    sentences: list[AuditSentence]
    reason: str


class AuditAnswer(BaseModel):
    additions: list[AuditAddition]


class GrainMerge(BaseModel):
    ids: list[str]
    new_id: str
    title: str
    explanation: str
    examples: list[GenExample]
    reason: str


class GrainDelete(BaseModel):
    id: str
    reason: str


class GrainAnswer(BaseModel):
    merges: list[GrainMerge]
    deletes: list[GrainDelete]


COMMON = """\
You are a careful native-speaker editor of a {name} vocabulary course for \
English speakers. Words are taught one form at a time in a fixed learning \
order; the VOCABULARY below lists every form with its order.

THE KNOWN-WORDS RULE (checked by code): a sentence in entry N may use only \
forms with order <= N, exactly as spelled (proper names of people and places \
always pass). A sentence marked ahead may borrow later forms (as few and as \
low-order as possible), but must borrow at least one. A grammar concept's \
examples may use only forms with order <= its first_entry. No digits: numbers \
are written as known words. Every sentence must use its entry's form, in the \
meaning it is listed under. Write natural, correct modern standard {name} \
({spelling}) that a native speaker would say, punctuated fully; "en" is a \
natural English translation that keeps the meaning.
{extra_rules}{review_rules}
"""

FLAGS_TASK = """
TASK: an automatic reviewer flagged the items below (its comment is under \
"review"). The reviewer reads one sentence at a time and is sometimes wrong. \
For each item, return one decision with its ref, in this order of preference:
1. "fix": the flag is right and a rewrite solves it. Give the full new text \
and en. Keep the item's purpose: same entry form and meaning, and if it \
carries grammar_notes, it must still show that concept. Change as little as \
needed.
2. "drop": the flag is right, no good rewrite exists within the allowed \
words, and the item says drop is allowed.
3. "reject": the flag is wrong (the sentence is correct and natural, the \
translation fine). Say why in reason.
4. "keep": only if none of the above works; the comment stays printed.
A fix may change only the English when only the translation is wrong. A \
fix that only adds a note is not a fix; never answer "fix" with both text \
and en unchanged.
"""

AUDIT_TASK = """
TASK: check whole entries for missing or under-shown meanings. For each entry:
- If a main meaning a learner must know is missing altogether (prepositions \
and contractions: check their core uses), add it: gloss, base, pos (UPOS), \
morph (or null), and 1-2 sentences. Use only known words if you can; \
otherwise the sentences may borrow later forms (they become "ahead").
- If a meaning is shown by only one regular sentence, add 1-2 more that show \
it clearly, using known words only. Skip it if the known words can't give \
natural, distinct sentences.
- Don't add rare or advanced meanings; don't duplicate existing sentences. \
Return nothing for an entry that is fine.
Each addition: order, meaning (existing 0-based index, or null for a new \
meaning plus its gloss/base/pos/morph), sentences, and a short reason.
"""

GRAIN_TASK = """
TASK: clean up the grain of the grammar concepts listed under CONCEPTS. The \
owner's policy:
- Merge only concepts that are about the same word and have the same \
first_entry, when one box reads better than two. Never merge concepts with \
different first_entry values.
- Delete a concept only when it adds nothing beyond the entry's gloss (e.g. \
"X means Y" with nothing about pattern, form, word order, a contrast with \
English, or usage), or when it repeats an earlier concept. Keep anything \
that teaches a pattern, a contrast with English, or a usage note.
- Narrow examples are fine; don't change first_entry.
For a merge, give the ids, a new id (dotted lowercase; may reuse one of the \
ids), title, a merged explanation (2-5 plain sentences with tiny inline \
examples), up to {max_ex} examples using only forms with order <= the \
first_entry, and a reason. For a delete, the id and reason. Most concepts \
should stay: return empty lists if nothing needs changing.
"""


def system_prompt(cfg, lang, words: WordList, task: str) -> str:
    slots = {**PROMPT_DEFAULTS, **getattr(lang, "PROMPT", {})}
    return (COMMON.format(name=cfg.name, spelling=slots["spelling"],
                          extra_rules=slots["extra_rules"], review_rules=slots["review_rules"])
            + task.format(max_ex=MAX_GRAMMAR_EXAMPLES)
            + "\nVOCABULARY (order<TAB>form):\n" + vocab_block(words, len(words.words)) + "\n")


# ---------------------------------------------------------------------------
# flags
# ---------------------------------------------------------------------------


@dataclass
class Item:
    """One flagged sentence (order, meaning, sentence) or example (concept, index)."""
    ref: str
    review: str
    order: int = 0
    mi: int = -1
    si: int = -1
    concept: str | None = None
    ex: int = -1

    @property
    def is_example(self) -> bool:
        return self.concept is not None


def flagged_items(entries: dict[int, Entry], concepts: list[GrammarConcept],
                  lo: int, hi: int) -> list[Item]:
    out = []
    for n in sorted(entries):
        if not lo <= n <= hi:
            continue
        for mi, m in enumerate(entries[n].meanings):
            for si, s in enumerate(m.sentences):
                if s.review:
                    out.append(Item(f"S{n}.{mi}.{si}", s.review, order=n, mi=mi, si=si))
    for c in concepts:
        if lo <= c.first_entry <= hi:
            for j, ex in enumerate(c.examples):
                if ex.review:
                    out.append(Item(f"X{c.id}.{j}", ex.review, order=c.first_entry,
                                    concept=c.id, ex=j))
    return out


def can_drop(it: Item, entries: dict[int, Entry], resolved: set[str]) -> bool:
    """A sentence may be dropped if it introduces no concept and its meaning
    keeps another sentence that is unflagged or whose flag is resolved
    (`resolved`: refs fixed or rejected in the same answer)."""
    if it.is_example:
        return False
    m = entries[it.order].meanings[it.mi]
    if m.sentences[it.si].grammar_notes:
        return False
    return any(j != it.si and (not s.review or f"S{it.order}.{it.mi}.{j}" in resolved)
               for j, s in enumerate(m.sentences))


def may_go_ahead(it: Item, entries: dict[int, Entry]) -> bool:
    """A regular sentence's fix may borrow later forms (and become ahead) when
    it is its meaning's only regular sentence, introduces no concept, and the
    meaning has room for one more ahead sentence."""
    if it.is_example:
        return False
    m = entries[it.order].meanings[it.mi]
    s = m.sentences[it.si]
    if s.ahead:
        return True
    others = [t for j, t in enumerate(m.sentences) if j != it.si]
    return (not s.grammar_notes and not any(not t.ahead for t in others)
            and sum(t.ahead for t in others) < MAX_AHEAD_PER_MEANING)


def flags_prompt(items: list[Item], entries: dict[int, Entry], concepts: dict[str, GrammarConcept],
                 words: WordList, people: list[str]) -> str:
    orders = sorted({it.order for it in items})
    shown = [_entry_dict(entries[n]) for n in orders if n in entries]
    lines = []
    for it in items:
        if it.is_example:
            c = concepts[it.concept]
            ex = c.examples[it.ex]
            lines.append(json.dumps({"ref": it.ref, "kind": "grammar example",
                                     "concept": c.id, "title": c.title,
                                     "explanation": c.explanation, "first_entry": c.first_entry,
                                     "limit": f"forms with order <= {c.first_entry}",
                                     "text": ex.text, "en": ex.en, "review": it.review,
                                     "drop_allowed": False}, ensure_ascii=False))
        else:
            e = entries[it.order]
            m = e.meanings[it.mi]
            s = m.sentences[it.si]
            lines.append(json.dumps({"ref": it.ref, "kind": "sentence", "entry": e.order,
                                     "form": e.form, "meaning": it.mi, "gloss": m.gloss,
                                     "ahead": s.ahead,
                                     "limit": (f"forms with order <= {e.order}; or, if the "
                                               "meaning can't be shown with those, any form "
                                               "(the sentence then becomes ahead)")
                                              if may_go_ahead(it, entries)
                                              else f"forms with order <= {e.order}",
                                     "grammar_notes": s.grammar_notes,
                                     "text": s.text, "en": s.en, "review": it.review,
                                     "drop_allowed": can_drop(it, entries, set())},
                                    ensure_ascii=False))
    return ("ENTRIES (context; items refer to them):\n"
            + json.dumps(shown, ensure_ascii=False)
            + (f"\n\nPERSON NAMES YOU MAY USE: {', '.join(people)}" if people else "")
            + "\n\nFLAGGED ITEMS (one decision per ref):\n" + "\n".join(lines))


def check_decisions(ans: FlagAnswer, items: list[Item], entries: dict[int, Entry],
                    concepts: dict[str, GrammarConcept], vocab: Vocabulary, lang
                    ) -> tuple[dict[str, FlagDecision], dict[str, list[str]]]:
    """Normalize fix texts in place; return (passing decisions by ref, problems by ref)."""
    by_ref = {it.ref: it for it in items}
    good: dict[str, FlagDecision] = {}
    bad: dict[str, list[str]] = {}
    for d in ans.decisions:
        if d.ref not in by_ref:
            continue
        it = by_ref[d.ref]
        probs = []
        if d.action == "fix":
            if not (d.text and d.text.strip() and d.en and d.en.strip()):
                probs.append("fix needs non-empty text and en")
            else:
                d.text = _fix(lang, d.text.strip())
                d.en = d.en.strip()
                if it.is_example:
                    old = concepts[it.concept].examples[it.ex].text
                    old_en = concepts[it.concept].examples[it.ex].en
                    probs += [f"{v.token!r} {v.reason}"
                              for v in vocab.check(d.text, concepts[it.concept].first_entry, "", lang)]
                else:
                    e = entries[it.order]
                    old = e.meanings[it.mi].sentences[it.si].text
                    old_en = e.meanings[it.mi].sentences[it.si].en
                    upto = _top(vocab) if may_go_ahead(it, entries) else e.order
                    probs += [f"{v.token!r} {v.reason}" for v in vocab.check(d.text, upto, "", lang)]
                    if not uses_form(d.text, e.form, lang):
                        probs.append(f"does not use the form {e.form!r}")
                if (d.text, d.en) == (old, old_en):
                    probs.append("fix returned the unchanged text and en")
        if not probs:
            good[d.ref] = d
        else:
            bad[d.ref] = probs
    resolved = {r for r, d in good.items() if d.action in ("fix", "reject")}
    for r, d in list(good.items()):
        if d.action == "drop" and not can_drop(by_ref[r], entries, resolved):
            del good[r]
            bad[r] = ["drop not allowed here (it introduces a grammar concept, is a grammar "
                      "example, or its meaning would keep no unflagged sentence): fix, reject "
                      "or keep instead"]
    for it in items:
        if it.ref not in good and it.ref not in bad:
            bad[it.ref] = ["missing decision"]
    return good, bad


def apply_decisions(decisions: dict[str, FlagDecision], items: list[Item],
                    entries: dict[int, Entry], concepts: dict[str, GrammarConcept],
                    vocab: Vocabulary, lang, model: str) -> dict[str, list[str]]:
    """Apply in place. Returns a report: action -> list of descriptions."""
    report: dict[str, list[str]] = {"fix": [], "drop": [], "reject": [], "keep": []}
    drops: dict[tuple[int, int], set[int]] = {}
    for it in items:
        d = decisions.get(it.ref) or FlagDecision(ref=it.ref, action="keep",
                                                  reason="no passing decision")
        if it.is_example:
            target = concepts[it.concept].examples[it.ex]
            where = f"grammar {it.concept} example {it.ex}"
        else:
            target = entries[it.order].meanings[it.mi].sentences[it.si]
            where = f"entry {it.order} ({entries[it.order].form}) meaning {it.mi}"
        desc = f"{where}: {target.text!r} [{it.review}] -> {d.action}: {d.reason}"
        if d.action == "fix":
            desc += f" => {d.text!r} / {d.en!r}"
            target.text, target.en, target.review = d.text, d.en, None
            target.notes = _note(target.notes, stamp(model, "repaired"))
            if not it.is_example:
                target.ahead = bool(vocab.later(d.text, it.order, lang))
        elif d.action == "reject":
            target.review = None
        elif d.action == "drop":
            drops.setdefault((it.order, it.mi), set()).add(it.si)
        report[d.action].append(desc)
    for (n, mi), sis in drops.items():
        m = entries[n].meanings[mi]
        m.sentences = [s for j, s in enumerate(m.sentences) if j not in sis]
    return report


# ---------------------------------------------------------------------------
# audit
# ---------------------------------------------------------------------------


def audit_targets(entries: dict[int, Entry], lo: int, hi: int) -> list[int]:
    out = []
    for n in sorted(entries):
        e = entries[n]
        if not lo <= n <= hi or (e.notes and AUDITED in e.notes):
            continue
        prep = any(m.pos == "ADP" for m in e.meanings)
        thin = any(sum(not s.ahead for s in m.sentences) == 1 for m in e.meanings)
        if prep or thin:
            out.append(n)
    return out


def audit_prompt(targets: list[int], entries: dict[int, Entry], words: WordList,
                 people: list[str]) -> str:
    form = {w.order: w.form for w in words.words}
    t0 = targets[0]
    return (f"KNOWN FORMS (allowed in every entry below):\n{known_block(words, t0 - 1)}\n\n"
            + (f"PERSON NAMES YOU MAY USE: {', '.join(people)}\n\n" if people else "")
            + "ENTRIES TO AUDIT (each with the forms also allowed in it, on top of the KNOWN FORMS):\n"
            + "\n".join(f"{n}\t{form[n]}\talso allowed: "
                        f"{' '.join(form[k] for k in range(t0, n + 1))}\n"
                        + json.dumps(_entry_dict(entries[n]), ensure_ascii=False)
                        for n in targets))


def check_additions(ans: AuditAnswer, targets: list[int], entries: dict[int, Entry],
                    vocab: Vocabulary, lang) -> tuple[list[tuple[AuditAddition, list[Sentence]]], list[str]]:
    """Return the usable additions (with checked Sentence objects) and problems."""
    ok: list[tuple[AuditAddition, list[Sentence]]] = []
    probs: list[str] = []
    room: dict[tuple[int, int], int] = {}
    for a in ans.additions:
        loc = f"entry {a.order} meaning {a.meaning if a.meaning is not None else 'new'}"
        if a.order not in targets:
            probs.append(f"{loc}: entry was not requested")
            continue
        e = entries[a.order]
        new = a.meaning is None
        if new and not (a.gloss and a.base and a.pos):
            probs.append(f"{loc}: a new meaning needs gloss, base and pos")
            continue
        if not new and not 0 <= a.meaning < len(e.meanings):
            probs.append(f"{loc}: no such meaning")
            continue
        sents: list[Sentence] = []
        for g in a.sentences:
            text, en = _fix(lang, g.text.strip()), g.en.strip()
            sloc = f"{loc} {text!r}"
            if not text or not en:
                probs.append(f"{sloc}: text and en must be non-empty")
                continue
            if not uses_form(text, e.form, lang):
                probs.append(f"{sloc}: does not use the form {e.form!r}")
                continue
            later = bool(vocab.later(text, e.order, lang))
            if later and not new:
                probs.append(f"{sloc}: uses later forms "
                             + ", ".join(f for f, _ in vocab.later(text, e.order, lang))
                             + " (only known words for an existing meaning)")
                continue
            vs = vocab.check(text, _top(vocab) if later else e.order, "", lang)
            if vs:
                probs.append(f"{sloc}: " + "; ".join(f"{v.token!r} {v.reason}" for v in vs))
                continue
            if any(text == s.text for m in e.meanings for s in m.sentences):
                probs.append(f"{sloc}: duplicates an existing sentence")
                continue
            sents.append(Sentence(text=text, en=en, ahead=later))
        if new:
            if any(not s.ahead for s in sents):
                sents = [s for s in sents if not s.ahead]
            sents = sents[:MAX_AHEAD_PER_MEANING] if all(s.ahead for s in sents) else sents
        else:
            key = (a.order, a.meaning)
            free = room.get(key, MAX_SENTENCES_PER_MEANING - len(e.meanings[a.meaning].sentences))
            sents = sents[:max(free, 0)]
            room[key] = free - len(sents)
        if sents:
            ok.append((a, sents))
    return ok, probs


def apply_additions(ok: list[tuple[AuditAddition, list[Sentence]]], entries: dict[int, Entry],
                    model: str) -> list[str]:
    report = []
    note = stamp(model, "added")
    for a, sents in ok:
        e = entries[a.order]
        for s in sents:
            s.notes = note
        if a.meaning is None:
            e.meanings.append(Meaning(gloss=a.gloss, base=a.base, pos=a.pos, morph=a.morph,
                                      sentences=sents, notes=note))
            report.append(f"entry {e.order} ({e.form}): new meaning {a.gloss!r} with "
                          f"{[s.text for s in sents]} ({a.reason})")
        else:
            e.meanings[a.meaning].sentences += sents
            report.append(f"entry {e.order} ({e.form}) meaning {a.meaning}: added "
                          f"{[s.text for s in sents]} ({a.reason})")
    return report


# ---------------------------------------------------------------------------
# grain
# ---------------------------------------------------------------------------


def grain_prompt(concepts: list[GrammarConcept], earlier: list[GrammarConcept],
                 entries: dict[int, Entry]) -> str:
    def gloss(n):
        e = entries.get(n)
        return f"{e.form}: " + "; ".join(m.gloss for m in e.meanings) if e else "?"
    return ("EARLIER CONCEPTS (context only; don't merge or delete these):\n"
            + "\n".join(f"{c.id}\t(entry {c.first_entry})\t{c.title}" for c in earlier)
            + "\n\nCONCEPTS:\n"
            + "\n".join(json.dumps({"id": c.id, "first_entry": c.first_entry,
                                    "entry": gloss(c.first_entry), "title": c.title,
                                    "explanation": c.explanation,
                                    "examples": [x.text for x in c.examples]},
                                   ensure_ascii=False) for c in concepts))


def check_grain(ans: GrainAnswer, concepts: list[GrammarConcept], all_ids: set[str],
                vocab: Vocabulary, lang) -> tuple[GrainAnswer, list[str]]:
    """Keep the valid merges/deletes of `ans`; return them and the problems."""
    by_id = {c.id: c for c in concepts}
    used: set[str] = set()
    probs: list[str] = []
    merges, deletes = [], []
    for mg in ans.merges:
        ids = list(dict.fromkeys(mg.ids))
        p = []
        if len(ids) < 2:
            p.append("a merge needs two or more ids")
        if any(i not in by_id for i in ids):
            p.append(f"unknown or out-of-range id in {ids}")
        elif len({by_id[i].first_entry for i in ids}) != 1:
            p.append(f"{ids}: different first_entry values")
        if used & set(ids):
            p.append(f"{ids}: an id is already used by another merge or delete")
        if not GRAMMAR_ID_RE.match(mg.new_id) or (mg.new_id in all_ids and mg.new_id not in ids):
            p.append(f"bad or clashing new_id {mg.new_id!r}")
        if not 1 <= len(mg.examples) <= MAX_GRAMMAR_EXAMPLES:
            p.append(f"needs 1-{MAX_GRAMMAR_EXAMPLES} examples")
        if not p:
            first = by_id[ids[0]].first_entry
            for x in mg.examples:
                x.text = _fix(lang, x.text.strip())
                for v in vocab.check(x.text, first, "", lang):
                    p.append(f"example {x.text!r}: {v.token!r} {v.reason}")
        if p:
            probs += [f"merge {mg.new_id}: {m}" for m in p]
            continue
        mg.ids = ids
        used |= set(ids)
        merges.append(mg)
    for dl in ans.deletes:
        if dl.id not in by_id or dl.id in used:
            probs.append(f"delete {dl.id}: unknown, out of range, or also merged")
            continue
        used.add(dl.id)
        deletes.append(dl)
    return GrainAnswer(merges=merges, deletes=deletes), probs


def apply_grain(ans: GrainAnswer, grammar: Grammar, entries: dict[int, Entry], model: str
                ) -> set[int]:
    """Apply merges/deletes in place; return the orders of entries changed."""
    by_id = {c.id: c for c in grammar.concepts}
    ren: dict[str, str | None] = {}
    note = stamp(model, "grain cleanup")
    for mg in ans.merges:
        olds = [by_id[i] for i in mg.ids]
        rel: list[str] = []
        for c in olds:
            for r in c.related:
                if r not in mg.ids and r not in rel:
                    rel.append(r)
        merged = GrammarConcept(id=mg.new_id, title=mg.title, explanation=mg.explanation,
                                first_entry=olds[0].first_entry, related=rel,
                                examples=[Example(text=x.text, en=x.en) for x in mg.examples],
                                notes=f"merged from {', '.join(mg.ids)}; {note}")
        grammar.concepts[grammar.concepts.index(olds[0])] = merged
        for c in olds[1:]:
            grammar.concepts.remove(c)
        for i in mg.ids:
            ren[i] = mg.new_id
    for dl in ans.deletes:
        grammar.concepts.remove(by_id[dl.id])
        ren[dl.id] = None
    for c in grammar.concepts:
        rel = []
        for r in c.related:
            r = ren.get(r, r)
            if r and r != c.id and r not in rel:
                rel.append(r)
        c.related = rel
    changed = set()
    for n, e in entries.items():
        seen: set[str] = set()
        for m in e.meanings:
            for s in m.sentences:
                out = []
                for g in s.grammar_notes:
                    g2 = ren.get(g, g)
                    if g2 is not None and g2 not in seen:
                        seen.add(g2)
                        out.append(g2)
                if out != s.grammar_notes:
                    s.grammar_notes = out
                    changed.add(n)
    return changed


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------


@dataclass
class Ctx:
    root: Path
    paths: LanguagePaths
    cfg: object
    lang: object
    words: WordList
    vocab: Vocabulary
    people: list[str]
    gen: Generator
    retries: int
    git: bool
    push: bool
    report: dict[str, list[str]] = field(default_factory=dict)

    def entries(self) -> tuple[dict[int, Entry], dict[int, Path]]:
        have = existing_entries(self.paths)
        return {n: e for n, (_, e) in have.items()}, {n: p for n, (p, _) in have.items()}

    def save(self, entries: dict[int, Entry], files: dict[int, Path], orders, grammar: Grammar | None,
             message: str) -> None:
        for n in orders:
            dump_json(entries[n], files[n])
        if grammar is not None:
            dump_json(grammar, self.paths.grammar)
        if self.git and commit(self.paths.out, [self.paths.entries_dir, self.paths.grammar],
                               f"{message}\n\nRepaired by tools/repair.py ({self.gen.model})."):
            print(f"    committed: {message}", file=sys.stderr)
            if self.push and not push_repo(self.paths.out, lambda m: print(f"    {m}", file=sys.stderr)):
                print("    push failed; the next commit retries it", file=sys.stderr)

    def add(self, report: dict[str, list[str]]) -> None:
        for k, v in report.items():
            self.report.setdefault(k, []).extend(v)


def run_flags(x: Ctx, lo: int, hi: int, batch: int) -> None:
    system = system_prompt(x.cfg, x.lang, x.words, FLAGS_TASK)
    entries, files = x.entries()
    grammar = load_grammar(x.paths, x.cfg.code)
    items_all = flagged_items(entries, grammar.concepts, lo, hi)
    print(f"flags: {len(items_all)} flagged item(s) in {lo}..{hi}", file=sys.stderr)
    for g_lo in range(lo, hi + 1, batch):
        g_hi = min(g_lo + batch - 1, hi)
        entries, files = x.entries()
        grammar = load_grammar(x.paths, x.cfg.code)
        concepts = {c.id: c for c in grammar.concepts}
        items = flagged_items(entries, grammar.concepts, g_lo, g_hi)
        if not items:
            continue
        label = f"flags {g_lo}-{g_hi}"
        people = batch_people(x.cfg.code, g_lo, x.people)
        prompt = flags_prompt(items, entries, concepts, x.words, people)
        ans = x.gen.call(system, prompt, FlagAnswer, f"{label} attempt 1")
        good, bad = check_decisions(ans, items, entries, concepts, x.vocab, x.lang)
        for attempt in range(2, x.retries + 2):
            if not bad:
                break
            todo = [it for it in items if it.ref in bad]
            print(f"    {len(bad)} decision(s) failed, retrying", file=sys.stderr)
            retry = (flags_prompt(todo, entries, concepts, x.words, people)
                     + "\n\nYour previous decisions for these refs failed the checks:\n"
                     + "\n".join(f"- {r}: {'; '.join(p)}" for r, p in bad.items())
                     + "\nDecide these refs again.")
            ans2 = x.gen.call(system, retry, FlagAnswer, f"{label} attempt {attempt}")
            g2, bad = check_decisions(ans2, todo, entries, concepts, x.vocab, x.lang)
            good.update(g2)
            # drops are judged against all resolutions of the group
            resolved = {r for r, d in good.items() if d.action in ("fix", "reject")}
            for r, d in list(good.items()):
                it = next(i for i in items if i.ref == r)
                if d.action == "drop" and not can_drop(it, entries, resolved):
                    del good[r]
                    bad[r] = ["drop not allowed here"]
        x.gen.log(label=f"{label} failed", failed=bad)
        report = apply_decisions(good, items, entries, concepts, x.vocab, x.lang, x.gen.model)
        x.add(report)
        print(f"  {label}: " + ", ".join(f"{k} {len(v)}" for k, v in report.items())
              + f"; running cost ${x.gen.usage.cost(x.gen.model):.2f}", file=sys.stderr)
        x.save(entries, files, sorted({it.order for it in items if not it.is_example}),
               grammar if any(it.is_example for it in items) else None,
               f"Review pass: {x.cfg.name.lower()} {g_lo:05d}–{g_hi:05d} flags")


def run_audit(x: Ctx, lo: int, hi: int, batch: int) -> None:
    system = system_prompt(x.cfg, x.lang, x.words, AUDIT_TASK)
    entries, _ = x.entries()
    print(f"audit: {len(audit_targets(entries, lo, hi))} entr(y/ies) to audit in {lo}..{hi}",
          file=sys.stderr)
    for g_lo in range(lo, hi + 1, batch):
        g_hi = min(g_lo + batch - 1, hi)
        entries, files = x.entries()
        targets = audit_targets(entries, g_lo, g_hi)
        if not targets:
            continue
        label = f"audit {g_lo}-{g_hi}"
        people = batch_people(x.cfg.code, g_lo, x.people)
        prompt = audit_prompt(targets, entries, x.words, people)
        ans = x.gen.call(system, prompt, AuditAnswer, f"{label} attempt 1")
        ok, probs = check_additions(ans, targets, entries, x.vocab, x.lang)
        for attempt in range(2, x.retries + 2):
            if not probs:
                break
            print(f"    {len(probs)} problem(s), retrying", file=sys.stderr)
            ans = x.gen.call(system, prompt + "\n\nYour previous answer is below. The checker "
                             "found:\n- " + "\n- ".join(probs) + "\n\nReturn the complete answer "
                             "again with every problem fixed (or the failing additions left "
                             "out).\n\nPREVIOUS ANSWER:\n" + ans.model_dump_json(),
                             AuditAnswer, f"{label} attempt {attempt}")
            ok, probs = check_additions(ans, targets, entries, x.vocab, x.lang)
        if probs:
            x.add({"audit dropped": [f"{label}: {p}" for p in probs]})
        report = apply_additions(ok, entries, x.gen.model)
        for n in targets:
            entries[n].notes = _note(entries[n].notes, stamp(x.gen.model, AUDITED))
        x.add({"audit added": report})
        print(f"  {label}: {len(targets)} audited, {len(report)} addition(s); running cost "
              f"${x.gen.usage.cost(x.gen.model):.2f}", file=sys.stderr)
        x.save(entries, files, targets, None,
               f"Review pass: {x.cfg.name.lower()} {g_lo:05d}–{g_hi:05d} audit")


def run_grain(x: Ctx, lo: int, hi: int, chunk: int) -> Path:
    system = system_prompt(x.cfg, x.lang, x.words, GRAIN_TASK)
    entries, _ = x.entries()
    grammar = load_grammar(x.paths, x.cfg.code)
    all_ids = {c.id for c in grammar.concepts}
    merges, deletes = [], []
    for g_lo in range(lo, hi + 1, chunk):
        g_hi = min(g_lo + chunk - 1, hi)
        cs = [c for c in grammar.concepts if g_lo <= c.first_entry <= g_hi]
        if not cs:
            continue
        earlier = [c for c in grammar.concepts if c.first_entry < g_lo]
        label = f"grain {g_lo}-{g_hi}"
        prompt = grain_prompt(cs, earlier, entries)
        ans, probs = check_grain(x.gen.call(system, prompt, GrainAnswer, f"{label} attempt 1"),
                                 cs, all_ids, x.vocab, x.lang)
        for attempt in range(2, x.retries + 2):
            if not probs:
                break
            print(f"    {len(probs)} problem(s), retrying", file=sys.stderr)
            raw = x.gen.call(system, prompt + "\n\nYour previous answer had these problems:\n- "
                             + "\n- ".join(probs) + "\nReturn the complete answer again, fixed."
                             "\n\nPREVIOUS ANSWER:\n" + ans.model_dump_json(),
                             GrainAnswer, f"{label} attempt {attempt}")
            ans, probs = check_grain(raw, cs, all_ids, x.vocab, x.lang)
        merges += ans.merges
        deletes += ans.deletes
        print(f"  {label}: {len(cs)} concepts, {len(ans.merges)} merge(s), "
              f"{len(ans.deletes)} delete(s); running cost ${x.gen.usage.cost(x.gen.model):.2f}",
              file=sys.stderr)
    out = REPO / "cache" / "repair" / f"{x.root.name}-grain-{lo}-{hi}.json"
    out.write_text(GrainAnswer(merges=merges, deletes=deletes).model_dump_json(indent=2) + "\n",
                   encoding="utf-8")
    print(f"proposal written to {out}; review it, then run with --apply {out}", file=sys.stderr)
    return out


def apply_grain_file(x: Ctx, path: Path) -> None:
    entries, files = x.entries()
    grammar = load_grammar(x.paths, x.cfg.code)
    all_ids = {c.id for c in grammar.concepts}
    ans = GrainAnswer.model_validate_json(path.read_text(encoding="utf-8"))
    # Re-check against the current data: the file may be stale or hand-edited.
    ans, probs = check_grain(ans, grammar.concepts, all_ids, x.vocab, x.lang)
    if probs:
        sys.exit("grain proposal no longer applies:\n  " + "\n  ".join(probs))
    changed = apply_grain(ans, grammar, entries, x.gen.model)
    print(f"grain: {len(ans.merges)} merge(s), {len(ans.deletes)} delete(s); "
          f"{len(changed)} entr(y/ies) updated", file=sys.stderr)
    x.save(entries, files, sorted(changed), grammar,
           f"Review pass: {x.cfg.name.lower()} grammar grain ({path.name})")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.repair", description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=["flags", "audit", "grain"])
    ap.add_argument("lang", type=Path, help="language input directory in this hub, e.g. french")
    add_repo_args(ap, push=True)
    ap.add_argument("--no-commit", dest="commit", action="store_false")
    ap.add_argument("--from", dest="lo", type=int, default=1)
    ap.add_argument("--to", dest="hi", type=int)
    ap.add_argument("--batch", type=int, default=None,
                    help="entries per call (flags/audit default 10, grain default 100)")
    ap.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(PRICES))
    ap.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--retries", type=int, default=2)
    ap.add_argument("--apply", type=Path, help="grain: apply this proposal file")
    a = ap.parse_args(argv)
    if a.push and not a.commit:
        ap.error("--push needs commits; drop --no-commit")
    if a.apply and a.mode != "grain":
        ap.error("--apply is for grain")
    if not a.apply and a.hi is None:
        ap.error("--to is required")
    repo = require_repo(a.repo, git_checkout=a.commit)
    if a.push:
        check_push(repo)
    cfg = load_config(a.lang)
    paths = LanguagePaths(a.lang, repo)
    words = load_json(WordList, paths.words)
    lang = load_language_module(a.lang)
    t = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    gen = Generator(a.model, a.effort,
                    REPO / "cache" / "repair" / f"{a.lang.name}-{a.mode}-{t}-{a.model}.jsonl")
    x = Ctx(a.lang, paths, cfg, lang, words, Vocabulary.for_language(words, lang),
            prompts_for(cfg, lang, words).people, gen, a.retries, a.commit, a.push)
    print(f"{a.lang}: {a.mode}, model {a.model}, effort {a.effort}, log {gen.log_path}",
          file=sys.stderr)
    if a.mode == "flags":
        run_flags(x, a.lo, a.hi, a.batch or 10)
    elif a.mode == "audit":
        run_audit(x, a.lo, a.hi, a.batch or 10)
    elif a.apply:
        apply_grain_file(x, a.apply)
    else:
        run_grain(x, a.lo, a.hi, a.batch or 100)
    for k, v in x.report.items():
        if k in ("keep", "drop", "audit added", "audit dropped") and v:
            print(f"\n{k.upper()} ({len(v)}):\n  " + "\n  ".join(v), file=sys.stderr)
    print(f"\ndone. {', '.join(f'{k} {len(v)}' for k, v in x.report.items())}; "
          f"usage: {gen.usage}; est. cost ${gen.usage.cost(gen.model):.2f}", file=sys.stderr)
    gen.log(label="report", report=x.report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
