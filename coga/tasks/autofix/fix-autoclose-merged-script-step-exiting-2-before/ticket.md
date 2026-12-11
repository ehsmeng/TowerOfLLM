---
title: Fix autoclose-merged script step exiting 2 before the sweep runs
status: in_progress
owner: ehsmeng
agent: claude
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
step: 2 (self-qa)
---

## Description

### What broke

The on-demand run `coga recurring launch autoclose-merged` on 2026-12-11 13:18 failed with **exit code 2**. The sweep never ran: the period task `recurring/autoclose-merged` is still `active` at step `1 (sweep)`, and its blackboard holds only the default placeholder ("The blackboard is a notepad…"). No tickets were closed and nothing records why it failed.

### Evidence

- Run record: `recurring/autoclose-merged — failed`, exit code 2, status after the run `active`.
- In `coga/log.md`, the 2026-12-11 period has only two lines: `created (status=active)` and `created recurring/autoclose-merged for 2026-12-11`. There is no `started`, `launched`, `task done` or usage line. It failed after the period task was materialized and before any step ran.
- The earlier periods (2026-11-30, 12-05, 12-10) all ran as **agent sessions** (`launched (operator=claude, agent=claude)`, `exit_kind: done`, exit 0). So the template used to work when an agent ran it.
- The template `coga/recurring/autoclose-merged/ticket.md` now says `autonomy: auto` and `workflow: autoclose-merged/sweep`. Its comment says the step is a **script step**: the skill `coga/autoclose/sweep` has a `script:` that calls `coga.autoclose.sweep_merged`, with no agent involved. `coga/workflows/autoclose-merged/sweep.md` says the same and promises that the command "exits successfully when there is nothing to close."
- There is no local copy of the `coga/autoclose/sweep` skill under `coga/skills/`, which holds only `code` and `direct`. It has to come from the installed coga package.

Exit code 2 together with no launch line points at the script-step dispatch, not at the sweep logic. One of these is the likely cause:
1. the `coga/autoclose/sweep` skill or its `script:` entry doesn't resolve from the installed coga package (version drift between this repo's template or workflow and the installed coga);
2. the `script:` command is called with arguments the target CLI doesn't accept (argparse/click usage errors exit with 2);
3. `coga.autoclose.sweep_merged` isn't importable or callable under that name.

### Where to look

- `coga/recurring/autoclose-merged/ticket.md` and `coga/workflows/autoclose-merged/sweep.md`, the local template and workflow.
- The packaged `coga/autoclose/sweep` skill, its `script:` frontmatter, and the `coga.autoclose` module in the installed coga version.
- The recurring runner's code path for `autonomy: auto` script steps: how it resolves a step's skill `script:`, runs it, and handles a non-zero exit.

### What a fix must do

- Reproduce with `coga recurring launch autoclose-merged` and capture the stderr that gave exit 2.
- Make the script step resolve and run `coga.autoclose.sweep_merged`. That means aligning the template and workflow with what the installed coga provides, or fixing the packaged skill's `script:` or arguments. If script steps aren't supported by the installed version, go back to the agent-run form that worked before.
- On a quiet day (no merged final-step tickets) the run must exit 0 and finish the period task, not leave it `active`.
- Make script-step failures leave evidence: write the failing command and its stderr to the task's log or blackboard, so the next failure can be diagnosed from the run record.
- Clean up or re-run the stuck 2026-12-11 period task `recurring/autoclose-merged` once the fix is in.

---

Written by the `coga recurring` autofix loop from the sweep this
ticket's `run-log.md` records. The finding is an agent's
reading of that run, not a verified diagnosis: confirm it against
`run-log.md` before changing anything, and close the ticket
through the workflow's already-satisfied path if the problem was
transient or already fixed.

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

branch: autoclose-agent-run

## Diagnosis (2026-12-11)

- Installed coga 0.4.1 has no `autonomy:` field (removed in #503) and the
  packaged `coga/autoclose/sweep` skill has no `script:` frontmatter. A
  recurring task is deterministic only via a sibling `ticket.py`; the local
  template has none, so the runner treats it as an agent template.
- The 13:18 on-demand run exited 2 before any `launched` line. Most likely
  cause (inferred, not reproduced): no TTY, so the runner refused to spawn the
  agent. Not re-run, to avoid a forced period, Slack posts, and another autofix ticket.
- The stuck 2026-12-11 period task is already `done`: a 13:20 session ran
  `coga run autoclose` by hand (exit 0, nothing to close).

## Decision

The owner (ehsmeng) runs this template only by hand from a terminal, so it stays
agent-run (the smaller fix). The packaged `ticket.py` template was rejected:
it adds checkout disposal (deletes worktrees and branches) and is only needed
for unattended runs.
Plan: remove the stale `autonomy`/`script:` wording from
`coga/recurring/autoclose-merged/ticket.md`. Rewrite
`coga/workflows/autoclose-merged/sweep.md` so the agent runs
`coga run autoclose`, and on a non-zero exit records the command, exit code,
and stderr on the period blackboard before escalating.

## Implement handoff (2026-12-11)

Done on `autoclose-agent-run` (commit 8199bfb, pushed, rebased on main):
- `coga/recurring/autoclose-merged/ticket.md`: removed `autonomy: auto` and the
  `script:` comment. The new comment says the template is agent-run on purpose
  and needs a terminal; the description now names `coga run autoclose`.
- `coga/workflows/autoclose-merged/sweep.md`: the agent step runs
  `coga run autoclose`. Exit 0 → one-line note, then bump. Non-zero → a
  `## Sweep failure` section on the period blackboard (command, exit code,
  stderr), no bump, escalate.

Acceptance mapping: the period task was already cleaned up by hand (done
13:20). Quiet day exits 0 and bumps (verified by the 13:20 run and the
earlier periods). Failure evidence now comes from the workflow instruction.
Not reproduced: the exact exit-2 stderr (see Diagnosis).
Limitation: a no-TTY / cron sweep still cannot run this template; that is the
owner's accepted tradeoff.

## PR

```yaml
title: Keep autoclose-merged agent-run and drop stale script-step wording
author: claude
author_evidence: Implement session ran as Claude (claude-opus-5-5), attended by ehsmeng.
head: 8199bfb3d453915374e55eeb5d03ed5c02e3640b
base: c2e9295ada27e9fd5afc233f131cfe2e9286280b
depth: skim
rationale: Two Coga template/workflow prose files, no code; the behaviour change is the agent's instructions.
implementation: Removes the unsupported `autonomy`/`script:` claims and makes the workflow step tell the agent to run `coga run autoclose` and record failures on the period blackboard.
deviations: Chose the agent-run form over adopting the packaged ticket.py template, at the owner's direction (manual runs only; avoids new checkout disposal).
limitations: The exit-2 run was not reproduced (a forced recurring launch has Slack/git/autofix side effects); the no-TTY cause is inferred from coga 0.4.1 source. Unattended runs still cannot run this template.
files:
  coga/recurring/autoclose-merged/ticket.md: Drop stale autonomy/script-step claims; say the template is agent-run and needs a terminal.
  coga/workflows/autoclose-merged/sweep.md: Agent step runs `coga run autoclose` and records the command, exit code, and stderr on failure.
review:
  kind: none
  status: not-run
  detail: No code review has run yet; the workflow's later review step owns it.
checks:
  - command: coga validate
    status: passed
    head: 8199bfb3d453915374e55eeb5d03ed5c02e3640b
    base: c2e9295ada27e9fd5afc233f131cfe2e9286280b
    detail: "All good (19 tasks checked). Run on the identical uncommitted tree just before the commit."
  - command: coga recurring list
    status: passed
    head: 8199bfb3d453915374e55eeb5d03ed5c02e3640b
    base: c2e9295ada27e9fd5afc233f131cfe2e9286280b
    detail: Template loads with its schedule; frontmatter parses (schedule, schedule_comment, title, workflow).
  - command: .venv-tools/bin/python -m unittest discover tools
    status: not-run
    detail: The change touches no tools/ code; only Coga template prose.
```
