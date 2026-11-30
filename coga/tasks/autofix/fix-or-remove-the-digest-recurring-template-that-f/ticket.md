---
title: Fix or remove the digest recurring template that fails to load
status: active
owner: ehsmeng
agent: claude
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
step: 1 (implement)
---

## Description

### What broke

Every `coga recurring` sweep reports a template load error for `digest`, and the daily digest never runs:

```
## Template errors
- `digest`: Workflow not found: /home/ehsmeng/TowerOfLLM/coga/workflows/digest/post.md
```

The sweep scanned only 3 templates (`autoclose-merged`, `dream`, `skill-update`). `digest` never reached the scan, so nothing gets posted and nothing reads the spool.

### Evidence in the repo

- `coga/recurring/digest/ticket.md` has `workflow: digest/post` on a daily `0 9 * * *` schedule. Its comment says the one workflow step uses the `coga/digest/flush` skill, and that skill's script runs `coga digest`.
- `coga/workflows/` has no `digest/` directory. It contains only `autoclose-merged`, `autonomy`, `build`, `direct`, `review` and `skill-update`.
- In the same sweep, Dream found that the installed Coga CLI has no `coga digest` command (finding U2, recorded in `coga/upstream-coga.md`). Restoring the workflow file alone would only move the failure to run time.
- `coga/recurring/digest/spool.md` keeps growing. Its `consumed_through:` watermark is empty, and 13 records from 2026-11-26 to 2026-11-29 are pending that no consumer will ever read.
- The same Dream run opened PR #4 (https://github.com/ehsmeng/TowerOfLLM/pull/4) to delete `coga/recurring/digest/` (findings S1 and D1). It is marked `pr-required` and still needs an owner decision. Until someone acts on it, every sweep logs this error.

### What a fix must do

Pick one of these:

1. **Remove the digest (recommended unless a Slack digest is wanted).** Merge PR #4, or delete `coga/recurring/digest/` (both `ticket.md` and `spool.md`) by hand. Also remove any `.gitattributes` `merge=union` entry for the spool, and any code that still writes spool records. Look for whatever appends `kind: "done"` events on finalize.
2. **Keep the digest.** Close PR #4. Upgrade the installed Coga to a version that has `coga digest` and ships a packaged `digest/post` workflow and `coga/digest/flush` skill, or add a local `coga/workflows/digest/post.md` that calls a command that exists. Then confirm that `coga recurring` lists `digest` in its scan with no template errors, and that a run moves the spool's `consumed_through:` watermark forward.

Either way, the fix is done when the next sweep shows no `Template errors` section.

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
