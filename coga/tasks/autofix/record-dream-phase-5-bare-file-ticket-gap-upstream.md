---
title: Record Dream Phase 5 bare-file ticket gap upstream
status: in_progress
owner: ehsmeng
workflow:
  name: direct/body
  steps:
  - name: execute
    skills:
    - direct/body
    assignee: agent
step: 1 (execute)
agent: claude
---

## Description

Dream's Phase 5 cleanup in packaged coga 0.4.1 cannot see bare-file or grouped
tickets. This repo is mostly made of those, so Phase 5 will never clean anything
up here. Report this to Coga's maintainers by appending the entry below to the end of
`coga/upstream-coga.md`. That file is append-only, and
Coga's `recurring/upstream-coga` job sweeps it and files one upstream ticket per
entry, so the entry is the report. Do not open a GitHub issue as well.

Before appending, re-check the entry against the installed coga
(`coga --version`, the packaged `dream_cleanup_orphan_markers.py` and the
packaged `templates/coga/recurring/dream/ticket.md`). Change only facts (version,
line numbers, the date and the id's date prefix); keep the wording otherwise.
If one point (1)-(3) has been fixed, drop it from the entry and say so on the
blackboard. If all three are fixed, append nothing. For the format, check the
existing entries in `coga/upstream-coga.md` and the upstream entry-shape spec in
the packaged Dream template (cited, not attached: search it for
`upstream-coga.md`). Do not edit the local `coga/recurring/dream/ticket.md` or any
packaged file. The local template stays byte-identical to the packaged one.

Done is either of these:
- The entry is the last entry in `coga/upstream-coga.md`, committed and pushed
  directly on `main` (this repo's usual practice for coga state), and the ticket
  is closed with `coga mark done`.
- Upstream has already fixed everything: a blackboard note saying so, no commit,
  and `coga mark done`.

### Entry to append

```markdown
## Dream Phase 5 cleanup cannot see bare-file or grouped tickets

- id: 2026-12-11-dream-phase-5-cleanup-cannot-see-bare-file-or-grouped-tickets
- repo: TowerOfLLM
- date: 2026-12-11
- class: drift
- target: coga/dream_cleanup_orphan_markers.py
- evidence: coga/recurring/dream/ticket.md:449

Coga supports two ticket shapes, a bare `<slug>.md` file and a `<slug>/ticket.md` directory, and slugs can be grouped (`autofix/<name>`). Dream Phase 5 ("cleanup orphan markers") and its recipe handle only one case: an ungrouped directory ticket. (1) The packaged template's Cleanup gate (`templates/coga/recurring/dream/ticket.md`, "Phase 5", near line 449) is worded entirely around "the task directory's `ticket.md`" and a PR that "deletes only the resolved task directory". (2) `dream_cleanup_orphan_markers.find_candidates` iterates only the direct children of `coga/tasks/`, skips anything that is not a directory, and reads `<dir>/ticket.md`. So a done bare-file ticket (`coga/tasks/foo.md`) is never a candidate, and a grouped ticket (`coga/tasks/autofix/foo.md` or `coga/tasks/autofix/foo/ticket.md`) is never reached, because the group directory has no `ticket.md` of its own. (3) `pr_touches_task` matches only `coga/tasks/<slug>/` or `coga/tasks/<slug>`, never `coga/tasks/<slug>.md`. Context, already documented upstream: `render_report` currently ends every run that has eligible candidates with `Result: human-needed`, so Phase 5 deletes nothing for any ticket shape yet. Once that PR-dispatch wiring lands, (1)-(3) decide what it can reach. In this repo (coga 0.4.1), nearly all tickets are bare files, and every ticket is either a bare file or grouped (`autofix/`, `hebrew/`, `tools/`, `recurring/`). Phase 5 therefore has zero reachable candidates, and done tickets with a `## Retro` marker would accumulate unseen. Suggested fix: build the candidate list from `coga.tasks.list_tasks(cfg)`, which already walks both shapes at any group depth (`find_candidates` already has a `Config` in `run_cleanup_orphan_markers_recipe`), and use `TaskRef.id_slug` / `TaskRef.ticket_path`. Word the gate as "the resolved task path" (the file or the directory), and have the PR-overlap check match `<slug>.md` as well. The local copy of the template was deliberately kept byte-identical to the packaged one, so this has to be fixed upstream. Found by code review during this repo's `autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp`.
```

### No new tickets (owner rule)

This ticket must not spawn new tickets: no `coga create` or `coga ticket`, at any
step. Any work that would become a follow-up ticket is done here, as part of this
ticket, overriding the packaged code skills' rule to file open items as drafts.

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

## Run notes (2026-12-11)

- Re-checked against installed coga 0.4.1: (1) packaged Dream Phase 5 gate (lines 447-455) still says "task directory"; (2) `find_candidates` still iterates only direct children of `tasks/` and reads `<dir>/ticket.md`; (3) `pr_touches_task` still lacks `<slug>.md`. `render_report` still ends with `human-needed`. `list_tasks` / `TaskRef.id_slug` / `ticket_path` exist. Local Dream template is byte-identical to packaged.
- No point fixed, so the entry was appended verbatim (no fact changes needed) as the last entry of `coga/upstream-coga.md`.
