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
- `--push` runs `tools.repo.check_push` before the run, which fetches and
  rebases onto origin/main. It refuses while the course repo has unstaged
  changes (for example, deletions left by a regeneration), and the fetch fails
  on an empty remote. In those cases run without `--push`, then commit and push
  by hand.
- A running `tools.generate` keeps the code it started with: a checker fix
  merged mid-run does not reach later batches. Regenerate the affected
  entries afterwards (French 125 aujourd'hui, 184 quelqu'un, 2026-12-06).
  Don't run `tools.repair` while `tools.generate` is writing the same course
  repo.
- Environment: the repo `.venv` is the pinned audio venv
  (`tools/audio-requirements.txt`) and has no `anthropic`. Run
  `tools.generate`, `tools.repair` and the full test suite from
  `.venv-tools/bin/python`, built from the hub `requirements.txt`:
  `uv venv -p 3.11 .venv-tools && uv pip install -p .venv-tools/bin/python -r requirements.txt`.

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
Known gap (French 1–1,000, 2026-12-06): meanings and sentences that `audit`
adds are not passed through the reviewer themselves, so audit additions are
unreviewed.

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

## Reader-contributed sentences (owner, 2026-12-09/10)

Tool: `tools/contrib.py` (its docstring has the whole loop). Readers mail
`tower.of.llm.<language>@engene.se` a small TOML snippet described in the
course repo's `CONTRIBUTING.md` (README only points there).

- Never describe how to contribute in the PDF: contributions must be
  switchable off by editing GitHub alone. A names-only thanks line on the
  PDF credits page is fine (built from `contributor`, most sentences first).
- The sentence stays the reader's: nothing rewrites it. Our review adds the
  printed `review` comment, our `en` (the reader's English only picks the
  meaning; a mismatch becomes a question for the owner), `ahead`, and may move
  it to the right meaning. A new sense is drafted and applied only by the
  owner (`review --apply FILE`).
- Restatement = the same sentence word for word with only a name or number
  swapped; anything else is a new sentence ("show a word in various
  situations"). New sentences go last in their meaning.
- Known words: 1-2 later forms -> `ahead: true`; 3 or more -> reported,
  never rewritten.
- Validator no longer enforces 10 per meaning, the ahead/regular mix or 2
  ahead per meaning; the generator still keeps all three.
- Protected: `Sentence.from_reader()` (contributor set or the contrib.py
  review stamp, so anonymous ones too) are skipped by `repair flags`, and
  `generate --force` refuses to delete entries holding them.
- Procedure, per mail: `contrib add <lang> MAIL.toml`; when a batch is in:
  `contrib review <lang>`, read `cache/contrib/<lang>-review-*.md`, apply the
  kept proposals with `--apply`; about monthly: `contrib release <lang>
  --device cuda --asr torch --push` (see `course/audio` for the audio part).
  THANKS.md is generated, sorted by count, never hand-edited.
