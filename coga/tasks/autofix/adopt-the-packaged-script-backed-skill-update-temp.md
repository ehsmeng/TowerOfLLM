---
title: Adopt the packaged script-backed skill-update template
status: in_progress
owner: ehsmeng
workflow:
  name: code/with-self-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: self-qa
    skills:
    - code/self-qa
    assignee: agent
  - name: pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 4 (review)
agent: claude
---

## Description

The local `coga/recurring/skill-update/ticket.md` still declares `autonomy: auto` with a comment about a script step that runs `bootstrap/skill-update`, and has no `ticket.py`. coga 0.4.1 removed `autonomy:` and no longer ships that skill. A recurring template is deterministic only via a sibling `ticket.py`, so this one needs an agent and a TTY. Any unattended run will exit 2, exactly like autoclose-merged did (see autofix/fix-autoclose-merged-script-step-exiting-2-before). It next fires Mon 2026-12-14 09:00.

Fix the same way: copy the packaged `recurring/skill-update/ticket.md`, `recurring/skill-update/ticket.py` and `workflows/skill-update/run.md` from the installed coga package (`resources/templates/coga/`), byte-identical. Its `ticket.py` runs `run_recipe(..., "skill-update")` then `coga bump`. Check whether the packaged files need any other repo setup first.

Lower-cost drift found alongside (prose only, decide whether to include): `coga/recurring/dream/ticket.md` (pins `autonomy: interactive`, outdated scan description), `coga/workflows/build/onboarding.md`, and the placeholder `coga/recurring/_rem/ticket.md` (still advertises `autonomy: auto`).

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

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/37
branch: adopt-packaged-skill-update

Plan (agreed with owner): copy packaged `recurring/skill-update/ticket.md`,
`recurring/skill-update/ticket.py`, `workflows/skill-update/run.md` from coga
0.4.1 byte-identical. Drift in dream / build/onboarding / _rem is out of scope,
filed as autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp.

## Handoff (implement)

Changed (commit 0e268d3, pushed): `coga/recurring/skill-update/ticket.md`,
new `coga/recurring/skill-update/ticket.py`, `coga/workflows/skill-update/run.md`
— each `cmp`-identical to coga 0.4.1 `resources/templates/coga/`.

Repo-setup check: none needed. The workflow's `bootstrap/skill-update` skill is
still bundled in 0.4.1 (`bootstrap/skills/bootstrap/skill-update`);
`run_recipe("skill-update")` is registered in `coga.runner`; `coga/skills/`
holds only local `code/`, `direct/` overrides, so the run is a no-op update
then `coga bump`. Launch runs ticket.py via `sys.executable`, so the packaged
0644 mode is kept (autoclose-merged's is 0755; harmless either way).

Scope decision (owner): dream / build/onboarding / _rem drift excluded; filed
as draft autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp.

## PR

```yaml
title: "chore(coga): adopt packaged script-backed skill-update template"
author: claude
author_evidence: Implement and self-qa sessions ran Claude Code (claude-opus-5-5), attended launch; see Handoff (implement).
head: 37e1dfb8204938550fa5fc2969ec661619dd303c
base: 448bbe96dce0faacb827cf7057fefbd472630f79
depth: skim
rationale: Files copied byte-identical from the installed coga 0.4.1 package; no hub code changed.
implementation: Replace the local skill-update template (removed autonomy key, no ticket.py) with packaged copies so unattended runs need no agent or TTY.
deviations: None.
limitations: >-
  No live recurring run exercised (next fire Mon 2026-12-14 09:00).
  ticket.md and ticket.py already reached main via coga state sync 5ba44e1,
  byte-identical to the branch; after rebasing onto main the PR diff is only
  run.md. Until it merges, main has the new ticket.py with the old run.md
  prose; behavior is unaffected (prose only).
files:
  coga/workflows/skill-update/run.md: Packaged workflow prose matching the script-backed ticket.py.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 0e268d3bbc9e2ed46741c8550131e4de315a8407
  base: 017d318a958a286ec0583f6d1fc76948988be11b
  detail: >-
    /code-review (forked agent, default effort) returned with no findings;
    /simplify (4 agents) returned with no edits. Same model family as author,
    so self-review. Reviewed pre-rebase 0e268d3; rebase to 37e1dfb changed no
    file bytes (cmp 3/3 vs package).
checks:
  - command: for f in recurring/skill-update/ticket.md recurring/skill-update/ticket.py workflows/skill-update/run.md; do cmp "$PKG/$f" "coga/$f"; done
    status: passed
    head: 37e1dfb8204938550fa5fc2969ec661619dd303c
    base: 448bbe96dce0faacb827cf7057fefbd472630f79
    detail: Identical 3/3 against coga 0.4.1 resources/templates/coga.
  - command: coga validate --json
    status: passed
    head: 37e1dfb8204938550fa5fc2969ec661619dd303c
    base: 448bbe96dce0faacb827cf7057fefbd472630f79
    detail: ok_count 21, issues 0.
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 37e1dfb8204938550fa5fc2969ec661619dd303c
    base: 448bbe96dce0faacb827cf7057fefbd472630f79
    detail: Ran 305 tests, OK.
```

## Self-QA

- Review form: `/code-review` skill invoked (forked agent, default effort) on
  main...adopt-packaged-skill-update — **returned, no findings**. Self-review.
- `/simplify` ran (4 cleanup agents) — **returned**; no edits. Skipped:
  run.md/ticket.md duplicate the exit-code contract, and ticket.md carries
  coga-repo history (skill-creator, clarity) — both upstream template matters,
  fixing them would break byte-identity. Altitude: replacing whole template is
  the right depth.
- Verified independently: byte-identity 3/3 vs coga 0.4.1 package;
  `skill-update` recipe registered in coga.runner; `COGA_TASK_SLUG` set by
  launch; `dev/checkout-cleanup/branch-sweep` context is bundled.
- Reconciliation: main had moved (state sync 5ba44e1 published ticket.md +
  ticket.py). Rebased onto origin/main 448bbe9 → 37e1dfb, force-pushed with
  lease; PR diff is now only run.md. Tests 305 OK, validate clean at 37e1dfb.
- No QA commit (nothing to fix). No TTY-only surface touched.
- Noted (out of scope, already in draft
  autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp): dream/ticket.md
  still has `autonomy: interactive`; parked _rem has `autonomy: auto`.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/adopt-the-packaged-script-backed-skill-update-temp`
Recorded: 2026-12-11T14:47:13+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid YAML under ## PR: mapping values are not allowed here
      in "<unicode string>", line 26, column 30:
          - tool: /simplify (4 agents: reuse, simplification, efficie ... 
                                     ^

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/adopt-the-packaged-script-backed-skill-update-temp`
Recorded: 2026-12-11T14:47:26+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review must be a mapping.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/adopt-the-packaged-script-backed-skill-update-temp`
Recorded: 2026-12-11T14:47:50+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: depth must be merge, skim, or deep.
