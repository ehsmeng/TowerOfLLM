---
title: verbs generate retries return only changed cells
status: draft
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
step: 1 (implement)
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

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.
