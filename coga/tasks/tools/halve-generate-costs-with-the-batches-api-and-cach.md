---
title: Halve generate costs with the Batches API and cached retries
status: draft
owner: ehsmeng
contexts:
- course/new-language
- german/content-generation
- french/content-generation
- hebrew/content-generation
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
step: 1 (implement)
agent: claude
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Cut the token cost of tools.generate (and the other users of its Generator: repair, contrib, verbs) without changing the content it asks for. Run after korean/build-the-korean-word-list is done; Korean content generation is the first big user.

Measured on the French 1-1000 Opus 5.5 run (cache/generate/french-20261206-084004-claude-opus-5-5.jsonl, about $51): first attempts 1.79M in / 1.22M out (about $31; most output is adaptive thinking at effort high), retries 80 calls 2.09M in / 0.14M out (about $11), review 0.85M in / 0.21M out (about $8). Only the ~4k-token system prompt is cached.

1. Message Batches API (about half price on all tokens). Add an opt-in mode, e.g. `--batch-api`, that sends each call as a one-request message batch and waits for it. Batches still run in order: each one needs the grammar and known forms the previous one wrote. First check in the API docs (claude-api skill) that structured outputs (output_format), adaptive thinking, effort and the server-side fallback beta work in batch mode, and what the polling and expiry rules are; keep the usage/cost line in step with the batch price. A crashed or interrupted run must resume as today (entries that pass are kept).

2. Cached retries. A retry today resends the first attempt's prompt uncached (about 26k input tokens per retry). Restructure the user message so the part shared with attempt 1 is a first content block with cache_control and the violations and kept entries follow it, so retries read it from cache; also consider caching the shared block for the review call. Check the minimum cacheable length, and that the prompt text the model sees is unchanged apart from block boundaries.

Done means: both in, the German/French/Hebrew prompt and schema dump from course/new-language "Proving the other courses did not change" shows no differences other than the named block split, the tests pass, and a short pilot shows the cache reads and batch pricing in the usage line. The pilot is a French `--no-commit` trial range of 10-20 entries run with `--batch-api`, which needs at least one retry or review call to show cache reads; leave the French course checkout clean afterwards (owner, 2026-12-13). Korean can't be the pilot: it has no generate hooks yet (`korean/wordlist.py` has no `PROMPT`). Effort and batch size are not changed here (owner, 2026-12-13); a lower-effort pilot is a separate decision.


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
