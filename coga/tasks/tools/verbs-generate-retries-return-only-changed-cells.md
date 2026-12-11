---
title: verbs generate retries return only changed cells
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

Make a failed generate check in tools.verbs retry with cell patches instead of regenerating the whole verb table, to cut output tokens. Follow-up to tools/verbs-repair-returns-only-changed-cells, which did this for repair (PR #35).

Today generate_verb (tools/verbs.py) retries by sending retry_prompt (the full previous verb plus the problems, from check_verb and the kaikki cross-check) and taking back a complete GenVerb (lang.model). On the Hebrew top-20 run (2026-12-11, 09:31-10:21 in cache/verbs/hebrew/api.jsonl), 9 generate retries wrote 36,306 output tokens (3.5k-5.4k each), about 10% of that run's ~380k output. Most of those retries fix a few kaikki mismatches, yet re-emit every tense, form and example. (The repair ticket estimated ~28%; the log shows ~10%, so the expected saving is smaller than first thought.)

Proposed: reuse the repair patch machinery (CellPatch / FieldPatch, apply_patches, built per gen_model) for generate retries. A retry returns patches that apply to a deep copy of the previous verb, then runs the same check_verb and crosscheck. Problems that patches cannot fix (wrong or missing tenses or persons, a wrong base, from check_verb) fall back to today's full-table retry. Decide in implement whether one retry schema with a structural fallback is cleaner than two prompts, and record the choice on the blackboard.

Done when: (1) a generate retry for cell-level problems asks for and applies patches, with unit tests for the patch path, the structural fallback, and a patch that still fails the checks; (2) the full suite passes (.venv-tools/bin/python -m unittest discover tools); (3) German/French verbs.json still rebuild from their caches unchanged (generate only runs for uncached verbs; check as in the repair ticket, scratch course-repo copies, dummy TOWER_ANTHROPIC_KEY, no new api.jsonl lines). Any pinned prompt or request-schema hash that moves in tools/test_verbs.py moves deliberately, with a dated comment; gen/review/shares/repair pins that are unaffected must not change. (4) A small paid trial (owner approval first) reports generate-retry output tokens and cost before vs after on the blackboard, using the baseline per-call numbers in cache/verbs/hebrew/api.jsonl and a scratch cache under cache/dev/, never cache/verbs/hebrew/ itself.

Out of scope: the first generate call (a whole table by design) and the reviewer.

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

### Code as of this writing (tools/verbs.py)

- `generate_verb` loops `retries + 1` times: `check_verb` (structural problems: tenses,
  persons, base) plus `crosscheck` (kaikki mismatches). Structural problems left after the
  last retry raise; mismatches left over are returned, not fatal. Each retry is
  `gen.call(lang.prompts["gen"], hinted(retry_prompt(...)), lang.model, ...)`: the gen
  system prompt plus a user message built in code by `retry_prompt`. That message is
  not in `lang.prompts`, so changing it may move no prompt pin. Changing the request
  schema moves a pin in `test_request_schemas_pinned`.
- Repair machinery to reuse, from PR #35: `CellPatch` (tense, person, optional
  form/text/en), `patch_fields(model)` (str fields other than `base`), `_repair_model` /
  `repair_model(lang)` (builds `GenRepair` per `gen_model`, which also carries `actions`,
  a repair-only field), and `apply_patches(g, out)` -> (deep copy, problems). A patch for
  a cell that does not exist is reported as a problem, not raised. A generate-retry
  schema probably wants patches + fields without `actions`. Decide whether to build it
  with the same factory.
- On a repair retry, `repair_prompt(..., last)` quotes the previous rejected patches.
  Decide whether a generate retry needs the same.

### Decisions settled at authoring (2026-12-11)

- Mixed problems: if a retry has any structural `check_verb` problem, it is a full-table
  retry. Patches are only for cell- or field-level problems (kaikki mismatches and the like).
- A failed patch retry follows the repair loop: it uses up one retry, the next attempt sends
  fresh patches against the original verb and quotes the previous patches, and
  `apply_patches` problems count as failed checks.
- The gen system prompt (`lang.prompts["gen"]`) asks for a full table, so a patch retry
  under it would contradict itself. Implement chooses either a new retry system prompt
  (new pin) or a reuse of the repair prompt's wording, and records the choice on the
  blackboard.
- A new retry request schema gets a new entry in `test_request_schemas_pinned` (a new pin,
  not a moved one). The existing GenShares/GenVerb/VerbReview/GenRepair pins and
  `repair_model(lang) is GenRepair` stay as they are.
- Paid trial: the candidates are יָכוֹל and נָתַן, the only baseline verbs with 2 generate
  retries. Ask the owner before spending, during the implement step. Do not leave it
  for owner review.

### Verifying (lessons from tools/verbs-repair-returns-only-changed-cells)

- Criterion 3: call `tools.verbs.run(...)` directly, not the CLI, which commits in the
  course repo. Use scratch trees of main and of the branch (`git archive`) and scratch
  copies of the course repos, with `TOWER_ANTHROPIC_KEY=dummy` so an accidental API call
  fails loudly. `run()` writes today's date into the notes, so compare main vs branch on
  the same day, or mask the dates. There is no German gen cache on this machine. Seed
  one from the committed verbs.json with `cache/dev/seed_de.py`. German already differs
  from the committed file on main (drift since 2026-11-28), so main vs branch is the
  check, not branch vs the committed file. Do not commit or push in the course repos.
- Criterion 4: `cache/dev/repair-patches-trial/trial.py` (run with `PYTHONPATH=.`) is the
  template: a scratch copy of the Hebrew cache plus a scratch copy of
  `../TowerOfLLM-Hebrew`, with `tools.verbs.run(...)` called using the same
  model/effort/retries/rounds. To exercise generate retries, delete the trial verbs'
  gen-cache files in the scratch copy. Pick 2 verbs that needed several generate retries
  in the baseline (09:31-10:21 in `cache/verbs/hebrew/api.jsonl`). The first gen call is
  re-run and its output varies, so a trial verb may need no retry at all. Report per-call
  output tokens for retries only, plus totals and cost. Ask the owner before spending
  (about $1-2).
- Tests: `.venv-tools/bin/python -m unittest discover tools` (not `.venv`).

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/39
branch: verbs-gen-retry-patches

## Decisions (owner, 2026-12-11, implement)

- Patch retry = `lang.prompts["repair"]` system prompt + `repair_model(lang)` (GenRepair,
  actions included), unchanged: no new prompt or schema pins. The problems go in as
  the issues list; the model fixes or dismisses each. Cost: a few action tokens, and
  repair's shorter rules summary instead of the gen prompt's.
- Fallback rule (prefix): patches only if every problem's head (text before the first
  ": ") is an existing cell `tense.person`, a patchable field name, or `participle.*`,
  and no problem is a "kaikki has no such form" cell (a patch cannot remove a cell).
  Anything else (missing persons, tense order, base, tenses omitted, not in kaikki
  index) = full-table retry, as today.
- Patch mode patches the last full table; a failed patch attempt re-patches that same
  table, quoting previous patches + their problems (as repair_verb does).

## Handoff (implement, 2026-12-11)

- `tools/verbs.py`: new `patchable(g, problems)` (the prefix rule, plus the
  `NO_SUCH_FORM` constant that crosscheck now uses) and `fix_prompt(...)` (problems shown as
  issues + the vs-kaikki note). `generate_verb` retries patchable failures with the
  repair prompt + `repair_model(lang)` (label `verb <base> retry N patches`) and the rest
  with today's full-table `retry_prompt`. The previous-patches tail of `repair_prompt`
  moved into `_retry_tail`, shared by both (repair's text is byte-identical; repair tests
  pass). Out of retries with a patched table that fails a check: keep the table it
  patched (then raise only if that table fails check_verb, as before).
- Tests: `GenerateRetry` in tools/test_verbs.py covers the patch path, the structural
  fallback, failed patches re-patching the same table while quoting the previous ones
  (including an unknown-cell patch), the last patch failing (keeps the table or raises),
  and `patchable`. 310 tests OK. No prompt or schema pin moved.
- Criterion 3: scratch trees of main and the branch (`cache/dev/gen-retry-c3/`), with
  scratch course-repo copies, `TOWER_ANTHROPIC_KEY=dummy` and `tools.verbs.run(...)` for
  German and French (top 20). verbs.json and caches are byte-identical main vs branch, and
  api.jsonl gained no lines. French differs from the committed file only in dates; German
  shows the known drift. (Run on f763f7d; the rebase only brought in Coga state, so
  the code tree is the same.)
- Criterion 4: owner approved. Paid trial `cache/dev/gen-retry-trial/` (scratch Hebrew
  cache + repo, `trial.py יָכוֹל נָתַן`, review off, force on those two). One run, $0.37 in total.
  Both verbs end with 0 mismatches.

  | generate retries (יָכוֹל, נָתַן) | calls | out tokens | out/retry | cost | cost/retry |
  |---|---|---|---|---|---|
  | before (baseline api.jsonl) | 4 | 16,483 | 4,121 | $0.385 | $0.096 |
  | after (patches) | 3 | 1,295 | 432 | $0.085 | $0.028 |

  Output per retry is down 90% and cost per retry down 71% (input, about 4k uncached, now
  dominates). Scaled to the baseline run's 36k retry output tokens, that saves roughly
  32k of ~380k output tokens (~8%).
- Observation: on נָתַן the model first *dismissed* the kaikki mismatch (no patch). The next
  retry quotes the empty patches but not the dismissal reason, and the model then complied.
  That is the same persistence as today's full retries, only cheaper. Not changed here.

## Peer review (2026-12-11)

- Form: `/code-review` (default effort) on `main...verbs-gen-retry-patches` at head 740e63e
  (base 9abd191, after an unconditional rebase), run by Claude Opus 5.5, the same model
  that implemented the change, so this is a self-review. The tool **returned** 4 findings.
  The owner (attending) agreed to fix 1 and 2:
  1. Fixed. When the last patch retry broke a check, the code fell back to the original
     table and raised, even though an earlier patched table had passed the checks. It now
     keeps the original if that passes check_verb, otherwise the last patched table that
     did. Test: `test_last_patch_fails_keeps_earlier_passing_patch`.
  2. Fixed. The repair system prompt allows dismissals, so a hard check error could be
     dismissed. `fix_prompt` (user message, no pin) now says that only 'vs kaikki' notes may be
     dismissed and every other issue must be fixed with a patch.
  3. No change: a last-attempt table with new kaikki mismatches is kept. Today's full
     retries do the same, and mismatches are always reported.
  4. No change: duplicate-patch notes count as a failed attempt. That is the rule settled at
     authoring and what repair_verb does.
- The fixes are in 3d7a763 ("peer-review: apply review findings"). I read the fix diff
  directly but did not re-run the tool on the final head. 311 tests OK. Rebased on
  origin/main 9abd191 and pushed. No prompt or schema pin moved. Criterion 3 is unaffected
  (only uncached verbs reach generate). There is no terminal or UI surface.

## PR

```yaml
title: "verbs: retry cell-level generate failures as patches"
author: claude-opus-5-5
author_evidence: Implemented in an attended Claude Code session (Opus 5.5), launch b743cdef; peer-review fixes by Claude Opus 5.5 in launch f5cf76d3.
head: 3d7a763ef13cd08e76854ab37fc695cff6430b26
base: 9abd19185c07db68101f6f67ed44f4240e98bd99
depth: deep
rationale: Changes the generate retry loop's control flow and request routing, and the only review is a same-model self-review; read generate_verb and patchable closely. Prompts and schemas are unchanged.
implementation: generate_verb routes retries whose problems all name existing cells, patchable fields or participles to the repair prompt + GenRepair, applying patches to a copy of the last full table; structural problems keep the full-table retry. A failed patch retry re-patches the same table and quotes the previous patches. If the last patch retry breaks a check, the table it patched is kept when it passes check_verb, else the last patched table that did. The retry message says check failures (other than kaikki notes) must be fixed, not dismissed.
deviations: Owner chose the repair prompt + unchanged GenRepair (actions included) over a new schema, so there are no new pins; the ticket expected a possible new pin.
limitations: The classification uses message prefixes ("tense.person:", field, "participle.") plus the NO_SUCH_FORM marker; a new check message with an unusual prefix falls back to a full retry (safe, just not cheaper). A dismissal reason is not quoted on the next retry. A last-attempt table may carry new kaikki mismatches (reported, as with full retries). The paid trial ran before the peer-review fixes.
files:
  tools/verbs.py: patchable, fix_prompt, _retry_tail, NO_SUCH_FORM and the patch path in generate_verb (with the passing-patch fallback); module docstring.
  tools/test_verbs.py: GenerateRetry tests for the patch path, fallback, failed patches, the passing-patch fallback, the no-dismiss wording and patchable.
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: 740e63e
  base: 9abd19185c07db68101f6f67ed44f4240e98bd99
  detail: /code-review (default effort) returned 4 findings on 740e63e; 2 fixed in 3d7a763 (fix diff read directly, tool not re-run), 2 judged no-change with the owner. Same model as the author, so not independent.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 3d7a763ef13cd08e76854ab37fc695cff6430b26
    base: 9abd19185c07db68101f6f67ed44f4240e98bd99
    detail: Ran 311 tests, OK.
  - command: TOWER_ANTHROPIC_KEY=dummy python c3.py (tools.verbs.run german/french top 20, main vs branch scratch trees)
    status: passed
    head: f763f7d
    base: 3f8411d970f9c4e9b7bf2887d775012ee336d4e9
    detail: verbs.json and caches identical main vs branch, no new api.jsonl lines. Historical; the peer-review fixes touch only the generate retry path, which cached verbs never reach.
  - command: PYTHONPATH=. python cache/dev/gen-retry-trial/trial.py יָכוֹל נָתַן
    status: passed
    head: f763f7d
    base: 3f8411d970f9c4e9b7bf2887d775012ee336d4e9
    detail: Historical paid trial (before the peer-review fixes); 3 patch retries, 1,295 output tokens ($0.085) vs a baseline of 4 retries with 16,483 ($0.385); both verbs end with 0 mismatches.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/verbs-generate-retries-return-only-changed-cells`
Recorded: 2026-12-11T16:55:55+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
