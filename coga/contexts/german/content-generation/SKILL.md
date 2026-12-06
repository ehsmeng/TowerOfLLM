---
name: german/content-generation
description: Owner decisions, cost profile, reviewer limits, editorial policy and known gaps for generating and repairing German course content (entries, grammar.json, verbs.json) with the Anthropic API.
---

# German content generation

How the tools work is in their module docstrings: `tools/generate.py`
(entries + grammar.json), `tools/verbs.py` (verb appendix), `tools/checker.py`
(known-words rule). Data shape and limits are in `docs/format.md`. All three
read and write the course repo: `--repo ../TowerOfLLM-German` (entries,
grammar.json, verbs.json at `json/`); inputs such as `german/names.txt` stay
in the hub. This topic
keeps what those files do not: why it is set up this way, what it costs, where
the automatic reviewer is wrong, and the owner's editorial policy.

## Fixed setup (owner decisions)

- API key: the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly to the
  client. Never use `ANTHROPIC_API_KEY`, so Coga's own `claude` sessions stay
  on the subscription. Applies to ad-hoc scripts too.
- Model: Opus 5.5 at effort `high` (`DEFAULT_MODEL`; the CLI comment in the
  docstring still says Sonnet — stale). An A/B on 1–20 found Sonnet ~2.5×
  cheaper but stiff and padded; effort `medium` saved ~23% of output tokens
  but gave fewer sentences and concepts. Local models were rejected (4 GB GPU,
  poor German).
- Generate strictly in learning order: each batch's allowed vocabulary is
  everything before it.
- Numbers are written as known words; digits are forbidden (the model used
  "Vor 8 …" to dodge an unknown "acht").
- Always list a form's main meanings, even when the known words can't show
  them yet; the ahead pass then gives them `ahead: true` sentences. Many
  ahead sentences in 1–100 are accepted (no nouns exist before ~100).
- Names: a random draw per batch from `person` names in `german/names.txt`
  minus `NOT_CAST`. To add cast names, add them to `names.txt`.

## Cost and large runs

- Opus/high costs ~$0.55–0.60 per 10 words (101–1,000 cost $17.24, $17.00,
  $16.34 per 300 words; the 1–1,000 review pass another ~$18).
- Output tokens are ~85% of cost and ~2/3 of output is adaptive thinking, so
  savings come from retrying only failing entries and precomputing allowed
  vocab, not from compacting JSON.
- Long runs are resumable and checkpoint: `tools/generate.py` runs the
  checker over `1..hi` after each batch and commits it in the course repo
  (`Content: german 00101–00110 (<model>)`); `--push` pushes each batch.
  Add a progress line on the ticket blackboard per checkpoint. Earlier runs
  used gitignored driver scripts (`cache/run-<lo>-<hi>.sh`) for this.
- Known bug (unfixed): log filenames use a seconds timestamp
  (`cache/generate/<lang>-<YYYYmmdd-HHMMSS>-<model>.jsonl`), so two runs
  started in the same second share one log. Don't run two at once.

## Reviewer limits

The reviewer pass checks one sentence at a time. It misses meanings that are
missing altogether (check small preposition/contraction entries such as beim,
zum, im, am for core uses), and some flags are just wrong (e.g. 372 "zwei ganz
andere Dinge" is idiomatic). Any repair must be allowed to reject a flag. A
"fix" that only adds an unprinted `notes` text is not a fix.

## Review and repair policy (owner, 2026-11-29)

Aim for no review comments in the PDF. For each flagged sentence, in order:
1. resolve it (apply a fix, delete the comment);
2. drop the sentence if its meaning keeps another unflagged sentence;
3. reject a wrong comment (keep the sentence; no trace in the data);
4. keep it printed only as a last resort, and list it for the owner.

After any drop, re-check that the concept keeps ≥3 examples and the word keeps
an example. Audit thin entries too: every preposition/contraction entry and
every meaning with ≤1 sentence. The 1–1,000 pass ended with 0 comments left.
That German pass used gitignored scripts; the pass is now `tools/repair.py`
(`grain`, then `flags`, then `audit`; see its docstring), first used for
French 1–1,000. Grammar examples are never dropped there (a concept keeps its
examples), and a fix may make a meaning's only regular sentence `ahead`.

## Grammar-concept grain (owner, 2026-11-29)

- Merge only concepts for the same word with the same `first_entry`. Never
  merge families across entries: the merged box would be explained before the
  later forms are taught.
- Delete a concept only when it adds nothing beyond the entry's gloss; keep
  anything that teaches a pattern, a contrast with English, or a usage note
  (e.g. `expression.hunger_haben`). Merges and deletions must fix `related`
  refs and sentences' `grammar_notes`.
- Narrow early examples (e.g. `noun.gender@106`, all "die Zeit") are accepted;
  don't move `first_entry` to widen them.
- Borderline deletions that could be restored from git if wanted:
  `pronoun.man.generic`, `preposition.nach`, `preposition.ueber.about`,
  `conjunction.damit`.

## Verb appendix (owner, 2026-11-28)

- No reviewer comments are printed in the appendix: every flag is fixed or
  dismissed by the repair loop in `tools/verbs.py`.
- Konjunktiv I forms identical to the indicative stay as they are, with no
  per-tense note.
- Count-split statistics stay in the data (`count_splits`) but are not
  printed ("nobody cares about the statistics").
- Modal and separable verbs get no special rule.
