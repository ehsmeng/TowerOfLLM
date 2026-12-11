---
title: Generate the Hebrew verb appendix
status: in_progress
owner: ehsmeng
contexts:
- hebrew/content-generation
- hebrew/word-list
workflow:
  name: build/agent-then-review
  steps:
  - name: build
    skills: []
    assignee: agent
  - name: review
    skills: []
    assignee: owner
  - name: finalize
    skills: []
    assignee: agent
step: 1 (build)
agent: claude
---

## Description
Run the Hebrew verb appendix built by hebrew/hebrew-verb-appendix (which must
be merged first): `python -m tools.verbs hebrew --repo ../TowerOfLLM-Hebrew`
for the top 20 verbs (`DEFAULT_TOP`). This is split from that ticket so the
paid run happens only after the hooks and prompts have passed peer review.

Done when `json/verbs.json` holds the top 20 verbs, every form and example is
fully pointed and passes the nakdan `review_texts` check (or each remaining
flag is listed on the blackboard for the owner), `python -m tools.schema
validate hebrew --repo ../TowerOfLLM-Hebrew` passes, the actual API cost is
reported on the blackboard (no cap), and the owner has reviewed it. Commit in
TowerOfLLM-Hebrew after owner review; push only when the owner says so.

## Context
The run is long and spends API credit, so it is resumable: model output is
cached under `cache/verbs/hebrew/`, and `cache/verbs/hebrew/report.md` holds
the ranking and kaikki mismatches. For the review, put the open flags, the
ranking and points for the owner to judge on the blackboard. Owner decisions
on tenses, the 10 person rows, the present tense and no translit are in
hebrew/hebrew-verb-appendix's Description. LLM calls use
`TOWER_ANTHROPIC_KEY`.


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

## Build (2026-12-11)
- PR #33 (hooks) merged 2026-12-11 08:28Z; this step runs on main.
- Run: `tools.verbs.run(...)` called directly (same args as the CLI default: top 20, claude-opus-5-5,
  effort high, retries 2, review on, repair rounds 2) instead of `python -m tools.verbs`, because the
  CLI commits verbs.json at once and the ticket says to commit only after owner review. Commit later with
  the CLI's message ("Verbs: conjugation tables").
- Resumable: per-verb cache in cache/verbs/hebrew/{gen,review,repair}/; rerunning the same command
  skips finished verbs. Log: cache/verbs/hebrew/logs/run1.log.
- Trial outputs from hebrew/hebrew-verb-appendix (cache/dev/he-trial, הָיָה + דִּיבֵּר) not reused:
  their repair format differs (extra first_review round); all 20 are generated fresh.
