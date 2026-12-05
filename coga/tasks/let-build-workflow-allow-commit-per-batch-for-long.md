---
title: Let build workflow allow commit-per-batch for long resumable runs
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
    checkout: create-or-reuse
  - name: peer-review
    skills:
    - code/peer-review
    assignee: other-agent
    checkout: reuse-required
  - name: open-pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
    checkout: control
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
    checkout: reuse-required
step: 3 (open-pr)
agent: claude
---

## Description

Filed by Dream run 2026-11-30 (Phase 2 knowledge scan, shard k1, class: gap, target: coga/workflows/build/agent-then-review.md).

The client-owned workflow build/agent-then-review says 'Don't commit yet' in its build step. Five tickets had to override that in their own Context or blackboard, because long, resumable, API-spending runs must checkpoint: credits or usage limits can stop them mid-step. The tickets: generate-german-content-for-words-101-400 ('commit per batch (ticket rule overrides build step's don't commit)'), -401-700 and -701-1000 ('Commits per batch per the ticket's resumability rule'), review-pass-over-german-words-1-1000 ('commit per range ... overriding the build step's don't commit yet'), and the open generate-german-audio-files ('overrides the workflow's don't commit').

Decide between two options:
(a) Add a sentence to the build step, e.g. 'Long resumable runs may commit per batch/checkpoint when the ticket says so; record each checkpoint on the blackboard.'
(b) Add a sibling workflow (e.g. build/batched-run: build in checkpointed batches -> review -> finalize) that carries the rules now pasted into each ticket: resume, skip finished items, commit per batch, and a blackboard progress line per batch.

Evidence tickets were retired by the same Dream run (git history holds them); the batching rules are also captured in the german/content-generation context proposed in Dream PR #6.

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
          checkout: create-or-reuse        # Entry checkout: control, create-or-reuse, reuse-required, manual.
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
implementation and evidence, never placeholders; coga/pr-publication/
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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/9
branch: workflow-checkpoint-commits
reviewed: cf2b891198e3afc8131c031e298d112f28c5a293

## Plan

- Owner chose option (a) on 2026-12-05: no sibling workflow. Add a
  checkpoint-commit exception to the `build` step of
  `coga/workflows/build/agent-then-review.md`, and a matching note in
  `finalize` (commit only what the checkpoints left). Reason: the batching
  details already live in `german/content-generation`; a sibling workflow
  would duplicate review/finalize.

## Handoff (implement, 2026-12-05)

- Changed only `coga/workflows/build/agent-then-review.md` (commit cf2b891,
  pushed on `workflow-checkpoint-commits`):
  - `build`: "Don't commit yet" now has an exception. When the ticket marks
    the work as a long, resumable run, commit (and push, if the ticket says
    so) at each checkpoint the ticket defines, and add a blackboard progress
    line per checkpoint so a later session can resume and skip finished items.
  - `finalize`: "commit the work (after checkpoint commits, only what they
    left uncommitted)".
- Opt-in on purpose: the ticket defines the checkpoint (batch size, what is
  committed, whether to push). Domain detail stays in contexts such as
  `german/content-generation` ("Cost and large runs").
- Only future tickets are affected: workflows are frozen at activation, so
  `generate-german-audio-files` keeps its own override text.
- Pre-existing, unrelated: `tools/test_generate.py` fails to import in
  `.venv` (`ModuleNotFoundError: anthropic`; that venv is the pinned audio
  venv). Same failure on `main`. Not fixed here.

## PR

```yaml
title: Allow checkpoint commits in build/agent-then-review for long runs
author: claude
author_evidence: Implement session ran as Claude Code (claude-opus-5-5), attended by the owner.
head: cf2b891198e3afc8131c031e298d112f28c5a293
base: e78ccfc5307831216496241686ee56a9d5abbc1e
depth: skim
rationale: Wording-only change to one workflow's prose; read the two edited sentences.
implementation: Adds an opt-in checkpoint-commit exception to the build step and makes finalize commit only what checkpoints left.
deviations: None; owner chose option (a), not a sibling workflow, on 2026-12-05.
limitations: Applies only to tickets activated after the merge; existing frozen snapshots keep the old text.
files:
  coga/workflows/build/agent-then-review.md: Build-step checkpoint exception and matching finalize wording.
review:
  reviewer: claude
  kind: self
  status: passed
  head: cf2b891198e3afc8131c031e298d112f28c5a293
  base: e78ccfc5307831216496241686ee56a9d5abbc1e
  detail: >-
    Peer-review session (Claude Code, claude-opus-5-5, attended by the owner, launch
    753fc549) read the full base..head diff and the whole resulting workflow file.
    Overlap disclosure: same agent and model as the implement session, so recorded as
    self-review; separate session sharing only the ticket and blackboard. Conclusions:
    exception is opt-in and ticket-scoped, keeps the default "don't commit yet", requires
    a per-checkpoint blackboard progress line, and finalize wording matches. No must-fix
    findings. Non-blocking nit: the exception text sits in build only; a ticket that runs
    its long work in finalize (the audio ticket's pattern) relies on finalize's
    "after checkpoint commits" parenthetical. Out of scope: review/word-list still says
    "Don't commit yet" (different workflow, not part of this gap).
checks:
  - command: coga validate --json
    status: passed
    head: cf2b891198e3afc8131c031e298d112f28c5a293
    base: e78ccfc5307831216496241686ee56a9d5abbc1e
    detail: No errors; 1 pre-existing warning (oversized blackboard on another ticket), same as main.
  - command: .venv/bin/python -m unittest discover -s tools -p 'test_*.py' -t .
    status: failed
    head: cf2b891198e3afc8131c031e298d112f28c5a293
    base: e78ccfc5307831216496241686ee56a9d5abbc1e
    detail: 97 ran, 1 error, 1 skipped; the error is the pre-existing tools.test_generate import failure (no anthropic in .venv), identical on main. The change touches no code.
```
