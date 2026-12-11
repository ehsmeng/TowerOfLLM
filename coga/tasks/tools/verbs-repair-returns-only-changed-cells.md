---
title: verbs repair returns only changed cells
status: in_progress
owner: ehsmeng
workflow:
  name: code/with-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: peer-review
    skills: []
    assignee: other-agent
  - name: open-pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 3 (open-pr)
agent: claude
---

## Description

Make the tools.verbs repair call return only the cells it changes, not the whole verb, to cut output tokens.

Today `GenRepair` (tools/verbs.py) is `{verb: GenVerb, actions}`: every repair call, and every retry of one, re-emits the full table (all tenses, persons, forms, examples, translations), even when it fixes one example. On the Hebrew top-20 run (hebrew/generate-the-hebrew-verb-appendix, 2026-12-11) output tokens were ~85% of the cost; after 5 verbs, repair + repair retries had written 50k of 125k output tokens, mostly unchanged cells copied back. Pointed Hebrew makes this worse (each niqqud mark costs tokens).

Proposed: the repair schema returns a list of cell patches (tense, person, and the new form / example / translation, plus the verb's top-level fields such as translation, or binyan/infinitive for Hebrew, when needed) alongside `actions`; `repair_verb` applies them to the previous verb, then runs the same checks, kaikki cross-check and re-review as now. Retries resend only the patches. Keep the Repair cache format readable (cached repaired verbs must still load), or document a one-time migration.

Done when: (1) repair output is a patch list and `repair_verb` applies it, with unit tests for applying patches (incl. an unknown tense/person and a patch that breaks the checks), and the existing tests that build `GenRepair(verb=...)` rewritten for the new shape; (2) the full suite passes; (3) the GenRepair request-schema change for German/French is deliberate and the pinned hashes in tools/test_verbs.py are updated with a note; German/French verbs.json still rebuild from their caches unchanged (repair is only called for uncached verbs); (4) a small paid trial (e.g. 2 Hebrew verbs into a scratch cache, not the course repo) reports repair output tokens and cost before vs after on the blackboard.

Out of scope: the generate retries (whole-table regeneration on failed checks, ~28% of output on the same run); file separately if wanted.

## Context

<!-- Ticket guide — keep this comment when filling in or updating the ticket.
It documents field shapes; these are examples, not values to copy into every
ticket. Omit optional fields and sections until needed. Editing rules come
from the base prompt; body regions from coga/tickets; blackboard conventions
(superseded designs, draft cleanup, oversized notes) from coga/blackboard.
Write requirements under ### subheadings of Description or Context; any other
level-two heading above the fence does not reach the launch prompt.

FRONTMATTER
The real values are in this ticket's YAML header. Required ordinary-ticket
keys are title, status, owner, and workflow. A minimal draft has workflow: null.

    title: Fix retry diagnostics           # What the work is called; identity comes from the file path.
    status: draft                          # CLI state: draft, active, in_progress, paused, blocked, done, canceled.
    owner: human-name                      # Accountable human; receives notifications and owner gates.
    agent: codex                           # Optional configured main agent; activation supplies the default if absent.
    contexts:                              # Optional facts to include in every launch; attach only what is needed.
      - service/retries
    skills:                                # Optional ticket-wide procedures, in addition to workflow step skills.
      - infra/testing-conventions
    workflow: code/with-review             # Draft reference or null; live tickets have the frozen mapping below.
    secrets:                               # Optional environment names mapped to references, never credentials.
      - API_TOKEN: env:LOCAL_API_TOKEN
      - SERVICE_KEY: op://automation-vault/service/api-key

The agent choice is not the current operator or the ticket interviewer.
Omit empty contexts, skills, and secrets lists. Each secrets entry has exactly
one unique name (no COGA_ prefix); env: reads the operator's environment and
op:// reads a 1Password item at launch, exposing the value under the left-hand
name. An unavailable reference prevents launch. Never put a literal secret here.

A workflow must be selected before activation. Creation with --workflow, or
activation of a draft reference, freezes its steps. CLI transitions manage step;
do not rewrite a live snapshot or advance it by editing YAML. Frozen example:

    workflow:
      name: code/with-review                # Selected workflow name.
      steps:
        - name: implement                  # Ordered step name.
          skills:                          # Optional procedures for this step; plural, never skill.
            - code/implement
          assignee: agent                  # Role: owner, agent, or other-agent (the configured peer).
          requires: branch                 # Optional completion gate: branch or pr.
    step: 1 (implement)                    # One-based position plus name; CLI removes this on completion.

An omitted step assignee inherits the previous role; the first defaults to
owner. The current step determines who holds the ticket. There is no top-level
assignment field. Removed keys slug, human, assignee, and watchers are invalid.
There is no execution-mode field: a sibling ticket.py supplies a script phase.

Repo extensions are string fields declared under [ticket.fields.<name>] in
coga.toml: description explains the field, values restricts its choices,
default seeds it, and required prevents activation while it is empty. Actual
values live below the extensions marker comment in the YAML header. Preserve
them; do not invent extension fields or change their definitions in config.

Machine-owned fields: delegate freezes a recurring parent's bootstrap/<name>
target; period_generation identifies its materialized run. Both belong only on
period tasks directly under tasks/recurring/. launch_generation is megalaunch's
session claim. Preserve these fields; do not add or clear them yourself.

BLACKBOARD (BELOW THE FENCE)
Keep current decisions and their reasons, verification, next actions, and
blockers here. Update current values in place instead of appending stale copies.

Optional ## Dev: branch: <name> when created; pr: <full /pull/ URL> when opened;
worktree: <path> only for a sandbox clone. One field per line, notes on separate
lines, omit unknown values. For multiple owned branches, the first branch is
the workflow branch.

Optional ## PR: one fenced YAML mapping of PR-preparation receipts (title,
author, head/base OIDs, review depth, files, review, checks). Record only actual
implementation and evidence, never placeholders; coga/internals/pr-publication/
preparation owns the fields and the publishing workflow the review rules.

Optional ## Blockers and ## Blocker reminders are CLI-maintained. Preserve
blocker IDs, timestamps, actor names, resolved answers, and reminder fingerprints
with last_reminded timestamps; use lifecycle commands to block or resolve them.

Recurring parents (coga/recurring/<name>/ticket.md) take schedule and related
template settings owned by coga/recurring/templates; do not add them to an
ordinary ticket.
-->

### Code pointers (tools/verbs.py, as of 2026-12-11)

- `GenRepair` is `{verb: GenVerb, actions: list[RepairAction]}`. `repair_model(lang)`
  returns `GenRepair` for German/French (`lang.model is GenVerb`) and builds the same
  shape with `pydantic.create_model` around `lang.gen_model` for Hebrew
  (`HebrewGenVerb` in `hebrew/wordlist.py`, which has extra fields beyond `GenVerb`).
  The patch model must therefore work for any `gen_model`: table cells keyed by
  (tense, person), plus the verb's top-level scalar fields (whatever that model has),
  not a hard-coded `GenVerb` field list.
- `GenVerb.tenses[]` holds `forms[]` (person, form) and `examples[]` (person, text,
  en) as separate lists, so a cell patch touches up to two list items.
- `repair_verb(gen, g, first, p, rounds, retries, lang, verbs)` loops rounds; each
  attempt calls `gen.call(lang.prompts["repair"], repair_prompt(g, issues, problems),
  repair_model(lang), ...)`, then `normalize_verb`, `check_verb` and the `crosscheck`
  mismatch delta against the pre-repair verb. On a failed retry, `repair_prompt` sends
  the full verb again plus the problems. A failed last attempt keeps the previous verb
  and leaves its issues open. That behaviour stays; only what the model returns, and
  how it is applied, changes. Apply patches to a *copy* of `g`, so a rejected repair
  never mutates the kept verb.
- An unknown tense/person in a patch should become a check problem that triggers a
  retry, the same way a broken form does, not an exception.

### Patch design decisions to settle in implement (from the cold review)

- A cell patch carries optional `form`, `text` and `en` and may touch both lists of
  its tense. A patch that leaves a cell with a form but no example (or the reverse)
  is a check problem.
- Top-level field patches: `base` must not be patchable. Every other scalar on
  `GenVerb`/`HebrewGenVerb` is a str, so a `{field, value}` patch works. Prefer an
  enum (Literal) of the allowed field names, built per `gen_model`, so structured
  output cannot name a field that doesn't exist.
- Today a full-table repair *can* drop or add a person or tense (an impersonal verb,
  an optional present or imperative). Patches as proposed cannot. Either decide that
  is acceptable and say so in the PR, or add a delete op. Record the choice on the
  blackboard.
- Patch a deep copy (`g.model_copy(deep=True)`): `review_verb(..., prev)` and the
  `review_texts` hook compare the new verb with `prev` to find rewritten examples, so
  shared lists would make nothing look changed.
- The repair *instructions* live in each language's `VERBS["prompts"]["repair"]`
  (`_VERB_REPAIR` in `german/wordlist.py`, `french/wordlist.py`,
  `hebrew/wordlist.py`) and currently ask for the whole table. They must change to
  ask for patches, so the pinned German and French prompt hashes in
  `tools/test_verbs.py` (`test_prompts_pinned`, `test_french_prompts_pinned`; Hebrew
  prompts are not hash-pinned) move along with the `GenRepair` schema hash in
  `FrenchAndSchemasUnchanged.test_request_schemas_pinned`. Update every pin in the
  same commit, with a comment saying the 2026-12 change to the repair request was
  deliberate. The gen/review/shares pins must not change.
- Repair cache: `Repair.to_json`/`from_json` stores the *final* verb plus `rounds`
  (issues, actions, rejected) under `cache/verbs/<lang>/repair/<base>.json`. Keep
  storing the full final verb so existing cache files load unchanged. Logging the
  patches in each round is optional, but it must not break `from_json` on old files.
  The report code (`run`, near `fx.rounds`) reads `r["actions"]` and `r["rejected"]`.

### Measuring before/after (done criterion 4)

- Baseline ("before"): every API call is logged to `cache/verbs/hebrew/api.jsonl`
  with its label (`repair <base> r<n>[ retry k]`) and usage (`in … out …`). The
  2026-12-11 top-20 run is in there, so per-verb repair output tokens can be summed
  for the trial verbs without paying for a "before" run. Its total was $9.17
  (out 380,026 tokens; Opus 5.5, effort high, retries 2, repair rounds 2).
- "After": `CACHE_ROOT` is a fixed `cache/verbs`, the CLI commits verbs.json, and
  `run()` always writes `<repo>/json/verbs.json`. It also loops over **all** top-N
  verbs and pays for any verb (or shares) missing from the cache. So:
  copy the whole `cache/verbs/hebrew/` (without `api.jsonl`) to a scratch dir under
  `cache/dev/`, delete only the 2 trial verbs' `repair/` files there, point the run at
  it (patch `CACHE_ROOT`, or add a small `--cache` option if cleaner), and pass a
  scratch copy of `../TowerOfLLM-Hebrew` as `repo` so the real course repo is
  untouched. Call `tools.verbs.run(...)` directly, as the earlier Hebrew run did, with
  the same model/effort/retries/rounds. Pick 2 verbs that had several repair calls in
  the baseline. Reusing the cached gen+review makes the repair input identical to the
  baseline's. Even so, the model's output varies between runs, so report per-call
  output tokens as well as totals. Never touch `cache/verbs/hebrew/` itself.
- The key comes from `TOWER_ANTHROPIC_KEY` only (repo default). The trial costs about
  a dollar: ask the owner before spending (attended), or `coga block` with the
  planned command and estimate (unattended) and wait for `coga unblock`.

### Gotchas

- German and French verbs.json are rebuilt from their caches (`cache/verbs/german`,
  `cache/verbs/french`), so repair never runs for them. Check done criterion 3 by
  calling `tools.verbs.run(...)` directly for each (the CLI commits verbs.json in the
  course repo) against a scratch copy of the course repo. `run()` writes today's date
  into the file notes and into every verb's note (`generated by … (tools/verbs.py,
  <today>)`), so a plain diff against the committed file always fails: compare the
  rebuild on main with the rebuild on the branch (same day), or diff with dates
  masked. `Generator` refuses to start without
  `TOWER_ANTHROPIC_KEY`, but a fully cached run makes no calls, so set it to a dummy
  value: an accidental API call then fails loudly. No new `api.jsonl` lines should
  appear. Do not commit or push in the course repos.
- Tests: `.venv-tools/bin/python -m unittest discover tools`, not `.venv`.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/35
branch: verbs-repair-patches

## Plan (agreed with owner 2026-12-11)

- `GenRepair = {patches: [CellPatch], fields: [FieldPatch], actions}`; CellPatch{tense, person, form?, text?, en?};
  FieldPatch{field: Literal[str fields of gen_model minus base], value}. Hebrew built per gen_model.
- Apply to a deep copy; a patch naming a tense/person not in the verb is a check problem (retry).
- Retry: prompt shows original verb + issues + previous patches + failed checks; model returns a full
  replacement patch list applied to the original verb.
- Decision: no add/delete ops — repair cannot add or drop a cell or tense (gen builds structure,
  check_verb enforces it); such reviewer issues get dismissed or stay open. State in PR.
- Cache keeps full final verb; round log gains additive `patches` key.

## Handoff (implement, 2026-12-11)

Done on branch `verbs-repair-patches` (commit 6b0443d, pushed; no PR yet).
- `tools/verbs.py`: `CellPatch`, `patch_fields(model)`, `_repair_model(model)` (GenRepair =
  {patches, fields, actions}; FieldPatch.field is a Literal of the model's str fields minus base),
  `apply_patches(g, out)` -> (deep copy, problems), `repair_prompt(..., last)` quotes previous
  patches on a retry, `repair_verb` logs `patches` per round. Repair cache format unchanged
  (full final verb); old files load (test).
- Prompts: the "Return the complete verb" paragraph of `_VERB_REPAIR` in de/fr/he now asks for
  patches only and says cells/tenses cannot be added or removed.
- Pins in `tools/test_verbs.py`: de repair 402fda50cf07464d, fr repair 2bc0def84463b5cc,
  GenRepair schema b561940363a9a4cf (was 17dc070c138a113a), each with a 2026-12-11 comment.
  gen/review/shares pins unchanged.
- Decision (owner-approved): no add/delete ops; structural issues get dismissed or stay open.

### Verification
- `.venv-tools/bin/python -m unittest discover tools`: 301 tests OK (at 6b0443d).
- Criterion 3: scratch trees of main and branch (`git archive`), French cache copied, German cache
  seeded from committed verbs.json with `cache/dev/seed_de.py` (no German gen cache exists on this
  machine), `run(...)` with TOWER_ANTHROPIC_KEY=dummy: German and French verbs.json byte-identical
  main vs branch, no api.jsonl written. French also equals the committed file with dates masked;
  German differs from the committed file on main too (count drift since 2026-11-28 / seeded cache),
  unrelated to this change.
- Criterion 4 (paid trial, owner-approved): הִגִּיעַ + יָדַע, repair caches deleted in scratch
  `cache/dev/repair-patches-trial/` (gen+review reused, so repair input = baseline), repo = scratch
  copy, Opus 5.5 high, retries 2, rounds 2. Script `cache/dev/repair-patches-trial/trial.py`
  (run with PYTHONPATH=.). Repair calls only:

  | run | calls | output tokens per call | out total | cost |
  |--|--|--|--|--|
  | before, 09–10h (with retries) | 8 | 4323 4200 3525 3432 4903 4671 3834 3661 | 32,549 | $0.793 |
  | before, 12h (no retries) | 4 | 3881 3403 4679 3754 | 15,717 | $0.386 |
  | after (patches) | 8 | 1383 766 370 253 1749 1302 378 392 | 6,593 | $0.286 |

  Same 8-call shape as the 09h run: output −80%, repair cost −64% (input now dominates).
  Per call ~820 vs ~4,000 output tokens (incl. adaptive thinking). Every repair retried once:
  the model re-pointed the feminine past (יָדַעַתְּ, הִגַּעַתְּ), kaikki rejected it, the retry
  dismissed; same pattern as the 09h baseline. Both verbs: 0 mismatches, 0 open. Whole trial
  incl. 4 re-reviews ~$0.44.

### Follow-ups / notes
- Not fixed here: generate retries regenerate the whole table (ticket out of scope).
- Bare `python cache/dev/.../trial.py` can't import `tools` (script dir on sys.path); use PYTHONPATH=.

## Peer review

- Form: `/code-review` (default effort) run by Claude Code, claude-opus-5-5. The review **returned**.
  It is self-review, not independent: the implementer is also Claude.
- Covered head 85ade0e (branch rebased onto main 64b5c6e; the rebase changed no code, since main only
  added coga log commits). Pushed with --force-with-lease. 301 tests OK on 85ade0e.
- Findings: 4 nits, no must-fix, so nothing was applied:
  1. Repair can't add or drop cells. Intended and owner-approved; the repair prompts already say so.
  2. Duplicate patches for one cell or field: the last one silently wins (could report this as a problem).
  3. A verb with a repeated tense id: only its last copy gets patched (check_verb rejects such verbs anyway).
  4. The `test_prompts_pinned` docstring still says "byte-identical to 2026-11-28"; the pin comment
     explains the repair change, but the docstring doesn't.
- The owner asked for nits 2 and 4 after the review. Both were applied in cb922f0: apply_patches now
  reports a second patch for the same cell or field as a problem (the first one is applied, and a retry
  follows), with a new test; the docstring now mentions the repair change. I rebased onto main 1a31253
  and pushed; 302 tests OK. Nits 1 and 3 were left as they are.
- No terminal or UI surface is touched, so tests plus the earlier rebuild and trial checks cover it.

## PR

```yaml
title: Return only changed cells from the verbs repair call
author: claude
author_evidence: Implement session ran Claude Code on claude-opus-5-5 (attended by the owner).
head: cb922f0a67d4d4891a22d562b54d39fafa79d40c
base: 1a3125309c77def2c8a6f0e1bdd93ffdc4ded263
depth: deep
rationale: Changes the repair request schema and prompts for all three languages and the
  apply/retry logic; German/French outputs are verified unchanged, behaviour change is limited
  to repair being unable to add or drop cells.
implementation: GenRepair becomes cell patches plus field patches plus actions, built per verb
  model; apply_patches applies them to a deep copy, turning unknown tense/person into check
  problems; retries quote the previous patches; round logs gain a patches key.
deviations: None from the ticket. Repair can no longer add or drop a cell or tense (owner-approved).
limitations: German verbs.json rebuild checked against a cache seeded from the committed file
  (no real German gen cache on this machine). Trial is 2 verbs; model output varies per run.
files:
  tools/verbs.py: Patch models, per-model repair schema, apply_patches (rejects duplicate patches), retry prompt, round log, docstring.
  tools/test_verbs.py: Rewrite repair tests for patches; apply/unknown-cell/duplicate/broken-check/old-cache tests; update pins with notes.
  german/wordlist.py: Repair prompt asks for patches instead of the whole verb.
  french/wordlist.py: Repair prompt asks for patches instead of the whole verb.
  hebrew/wordlist.py: Repair prompt asks for patches instead of the whole verb.
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: 85ade0ed8343bbde74f35b56364abb0c578469e3
  base: 64b5c6e05f18396f6c4b001ec8c0cf77702e82e9
  detail: Same agent family as the implementer, so not independent. Returned 4 nits, no must-fix.
    This receipt covers 85ade0e, an older revision. After the review, the owner asked for nits 2 and 4,
    and they were applied in cb922f0 (duplicate-patch problems in apply_patches, plus a docstring).
    That commit was not re-reviewed by the tool.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: cb922f0a67d4d4891a22d562b54d39fafa79d40c
    base: 1a3125309c77def2c8a6f0e1bdd93ffdc4ded263
    detail: Ran 302 tests, OK, on the final head after the nit fixes and the rebase.
  - command: tools.verbs.run(...) for german and french on main and branch scratch trees, dummy key
    status: passed
    head: 6b0443d37674253ef048ce904efe0ef1ea54b959
    base: a89f6fd5fb3b03dda2956b8551e8cbd2e0e72832
    detail: verbs.json byte-identical main vs branch for both languages; no API calls. Run at 6b0443d. Later code changes are limited to the duplicate check in apply_patches, which runs only during repair and never during a cached rebuild.
  - command: PYTHONPATH=. .venv-tools/bin/python cache/dev/repair-patches-trial/trial.py
    status: passed
    head: 6b0443d37674253ef048ce904efe0ef1ea54b959
    base: a89f6fd5fb3b03dda2956b8551e8cbd2e0e72832
    detail: Run at 6b0443d, before the duplicate-patch check, which did not exist yet. Paid 2-verb Hebrew trial; repair output 6,593 vs 32,549 tokens for the same 8-call shape; 0 mismatches, 0 open.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/verbs-repair-returns-only-changed-cells`
Recorded: 2026-12-11T13:12:24+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/verbs-repair-returns-only-changed-cells`
Recorded: 2026-12-11T13:12:30+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/verbs-repair-returns-only-changed-cells`
Recorded: 2026-12-11T13:12:36+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/verbs-repair-returns-only-changed-cells`
Recorded: 2026-12-11T13:12:55+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: depth must be merge, skim, or deep.
