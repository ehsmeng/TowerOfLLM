---
title: Refresh drifted dream, onboarding and _rem coga templates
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

Local Coga templates drifted from the coga 0.4.1 packaged copies (resources/templates/coga/). Found while fixing autofix/adopt-the-packaged-script-backed-skill-update-temp, left out of that PR to keep it minimal.

- coga/recurring/dream/ticket.md still pins the removed autonomy: interactive key and describes the old single-pass scan (packaged: sharded scans, agent capability preflight, Phase 4 deletes only eligible tickets). Diff is whole-file.
- coga/workflows/build/onboarding.md differs substantially from the packaged copy.
- coga/recurring/_rem/ticket.md (placeholder) still advertises autonomy: auto, which 0.4.1 removed; a template becomes script-backed only through a sibling ticket.py.

Decide per file: adopt the packaged copy byte-identical, or keep a deliberate local adaptation and say why. Check that any adopted template needs no other repo setup first.

Done when each of the three files is either byte-identical to its packaged twin (or, for `_rem`, which has no twin, fixed or removed), or carries a deliberate local adaptation whose reason is in the PR description; `coga validate` passes; and the change is merged via PR.

## Context

### Where the packaged copies are

Installed coga 0.4.1 is a uv tool. Templates live at
`~/.local/share/uv/tools/coga/lib/python3.11/site-packages/coga/resources/templates/coga/`
(resolve with the uv tool's python: `files('coga.resources').joinpath('templates','coga')`;
the repo's `.venv` python has no coga). These are the `coga init` copies; init
copies them once and never refreshes, which is why the local files drifted.
Twins: `recurring/dream/ticket.md`, `workflows/build/onboarding.md`. There is
**no** packaged `recurring/_rem/` — the placeholder exists only locally.

### Per-file findings (from authoring, 2026-12-11)

- **dream** — local is ~12.6 KB vs ~43 KB packaged. Packaged drops
  `autonomy: interactive`, adds an agent capability preflight, shards the
  knowledge scan and contract audit to subagents, runs Phases 1 and 5 as
  `coga run validate-drift` / `coga run cleanup-orphan-markers` directly
  from the Dream task (no child worker tasks), gates deletion via
  `coga run delete-task`, and Phase 4 deletes only *eligible* done tickets.
  All four recipes are registered in 0.4.1 (`coga run <recipe> --help`
  works). It also reads `bootstrap/dream/...` skills from the package, so it
  needs no local skills. Check repo setup, not just `coga/coga.toml` (which
  has only the `dream` alias): the packaged agent capability preflight needs
  the git common dir, a remote, and `gh`; it also assumes the scheduler runs
  Dream last in a sweep.
- **build/onboarding** — packaged resolves `<contexts-dir>` from
  `[layout] contexts`, creates starter drafts with an explicit `--workflow`
  (`code/design-then-implement` or `draft-for-human`, both bundled), and
  publishes with `coga run publish-state` instead of ending in
  `coga mark done`. Local still has the `create_task` /
  `marketing/coga-ticket-creates` bare-draft text. No known local reason to
  keep the drift.
- **_rem** — inert (`_`-prefixed dirs are skipped by `coga recurring`) but
  advertises the removed `autonomy:` key and its `script`/`auto`/`interactive`
  modes, and its body says to replace the "assignee" (also a removed key).
  Nothing depends on it (other tickets mention it in prose only). Options: delete it (it has no upstream twin), or remove the
  `autonomy` line, its comment and the "assignee" mention, and say that a
  template becomes script-backed via a sibling `ticket.py` (as `recurring/skill-update/` and
  `recurring/autoclose-merged/` now do). Decide and justify in the PR.

### Related

- Sibling `autofix/adopt-the-packaged-script-backed-skill-update-temp`
  (PR #37, merged) did the same byte-identical adoption for skill-update;
  follow its shape.
- `coga/upstream-coga.md` has entries `2026-11-30-local-build-onboarding-md-is-an-outdated-shadow-of-the-packaged-workflow`
  and `2026-12-10-follow-up-to-the-2026-11-30-onboarding-and-digest-entries`
  about this drift. The file is append-only: do not edit those entries;
  optionally append a short entry noting the local copies were refreshed
  (or mention it in the PR only).
- Out of scope: other drifted templates (e.g. autoclose-merged prose about
  the digest spool) and upstream fixes to coga itself.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/38
branch: refresh-coga-templates

Plan (owner-approved 2026-12-11): adopt packaged coga 0.4.1 `recurring/dream/ticket.md`
and `workflows/build/onboarding.md` byte-identical; delete `recurring/_rem/` (no
packaged twin; 0.4.1 init no longer ships it). Dream preflight prerequisites
verified here: git common dir writable, `git ls-remote origin main` ok, `gh auth
status` ok; recipes validate-drift / cleanup-orphan-markers / delete-task /
publish-state all registered.

## Handoff (implement, 2026-12-11)

Commit 78eab9e on `refresh-coga-templates` (pushed, rebased on origin/main c8b37bc):
- `coga/recurring/dream/ticket.md` — now byte-identical to coga 0.4.1 packaged
  (`cmp` clean). Drops `autonomy: interactive`; adds agent capability preflight,
  sharded scans, recipe-run phases 1/5, eligible-only Phase 4 deletes. Repo
  setup for it already holds (preflight checks pass, recipes registered,
  `bootstrap/dream/*` skills package-backed).
- `coga/workflows/build/onboarding.md` — byte-identical to packaged. Uses
  `[layout] contexts`, `--workflow` on starter drafts, `coga run publish-state`
  then `coga bump`. No local reason found to keep the old text.
- `coga/recurring/_rem/ticket.md` — deleted (owner decision). No packaged twin;
  0.4.1 neither ships nor references it; nothing depends on it.
- Did not append to `coga/upstream-coga.md`; mention the refresh in the PR.

## Self-QA (2026-12-11)

Review form: `/code-review` (default effort) invoked as a forked Claude skill agent
against `main...refresh-coga-templates` at pre-rebase head 78eab9e — it **returned**.
Self-review (same agent family as implement), not independent. `/simplify` ran
(4 parallel reviewers: reuse, simplification, efficiency, altitude) — all **returned**.
I also reviewed the diff directly (cmp against packaged copies, `_rem` reference sweep,
coga 0.4.1 path-resolution code).

Findings and disposition:
- **Pre-review publication (process, important):** state sync commit `a31050d`
  ("Sync coga state before checkout return") on main already carried the Dream
  refresh and the `_rem` deletion, so they reached main without PR review
  (`coga/internals/state-publication` "Pre-review state publication hazard").
  Content is identical to what was owner-approved, so no revert; rebased the branch
  onto origin/main 7b7c7d4 and the PR now carries only `build/onboarding.md`.
  The PR body must say Dream/_rem landed via a31050d.
- `/code-review`: Dream template line ~451 (Phase 5 cleanup gate) assumes a
  directory ticket (`<dir>/ticket.md`), so bare-file tickets can never match. Not
  fixed here: an edit breaks byte-identity, and the recipe that actually implements
  Phase 5 (`coga/dream_cleanup_orphan_markers.py:132-135`) has the same
  directory-only scan and currently always ends `human-needed` (line 284), so a
  prose fix would change nothing. Upstream coga issue — candidate entry for
  `coga/upstream-coga.md`.
- `/simplify` simplification: `coga/coga.toml:10-13` comment still points at the
  `autonomy: auto` skip-permissions config, which 0.4.1 rejects. Outside the diff and
  agents may not edit coga.toml — follow-up for the owner.
- `/simplify` reuse/altitude: no findings. Copying is the right depth: coga 0.4.1
  only falls back to the package for contexts and skills, not recurring templates or
  `build/onboarding`, and no command refreshes them.
- `/simplify` efficiency: no actionable findings (Dream Phase 4 per-branch
  `ls-remote` is an upstream nicety).
- No code edits from the QA pass; only the rebase and a reworded commit message.

## Follow-ups filed (pr step, 2026-12-11)

Obligations the merge will not discharge, filed as drafts:
- `autofix/fix-stale-autonomy-auto-comment-in-coga-toml` — coga.toml comment (owner edit).
- `autofix/record-dream-phase-5-bare-file-ticket-gap-upstream` — Dream Phase 5 upstream gap.

Checks at head c76794b (base 7b7c7d4): cmp of both files vs packaged — identical;
`_rem` absent; `coga validate` — All good (21 tasks); unittest — Ran 305, OK.
No terminal-only surfaces touched (Markdown templates only).

## PR

```yaml
title: Refresh drifted build/onboarding coga workflow template
author: claude
author_evidence: Implement and self-QA sessions ran as Claude Opus 5.5 (claude-opus-5-5) under coga launch, COGA_EXPECTED_AGENT=claude.
head: c76794b8d625bed194859ee8e2837dd3e43a4870
base: 7b7c7d4fa02bc83e6d8cd7eaa2939df12f6d1d1c
depth: skim
rationale: The single remaining file is a verbatim copy of the installed coga 0.4.1 template (verifiable with cmp); no code changes.
implementation: Copies packaged workflows/build/onboarding.md over the drifted local copy byte-identical. The Dream template refresh and recurring/_rem deletion from the same ticket already reached main through coga state-sync commit a31050d before review; their content is byte-identical to packaged (Dream) and owner-approved (_rem deletion).
deviations: Dream and _rem changes are not in this PR's diff because state sync published them to main ahead of the PR (pre-review state publication hazard). Reviewers can verify them on main with cmp.
limitations: coga build and Dream were not run end to end; Dream preflight prerequisites and recipe registration were checked by hand. Known upstream issue left unfixed to keep byte-identity - Dream Phase 5 cleanup gate (template ~line 451 and recipe dream_cleanup_orphan_markers.py) only handles directory tickets, not bare-file tickets; the recipe currently always ends human-needed. Follow-up outside scope - coga/coga.toml lines 10-13 comment still references the removed autonomy auto skip-permissions config. Re-check with cmp after any coga upgrade.
files:
  coga/workflows/build/onboarding.md: Adopt coga 0.4.1 packaged build/onboarding workflow byte-identical (contexts dir from [layout] contexts, --workflow on starter drafts, coga run publish-state then coga bump).
review:
  reviewer: claude
  kind: self
  status: passed
  head: 78eab9e15ea19364ca4cc438740448b0b0154d71
  base: c8b37bc7cd37dd80a426185cda0b6e6675d69440
  detail: Claude Opus 5.5 /code-review (default effort, forked skill agent) plus /simplify (4 reviewer subagents) returned; no must-fix findings. Reviewed main...branch before rebase (all three files). One finding (Dream Phase 5 bare-file tickets), dispositioned as upstream; no edits. Rebase onto 7b7c7d4 only dropped hunks already on main; onboarding.md content unchanged, so coverage carries over.
checks:
  - command: cmp <packaged>/recurring/dream/ticket.md coga/recurring/dream/ticket.md && cmp <packaged>/workflows/build/onboarding.md coga/workflows/build/onboarding.md && test ! -e coga/recurring/_rem
    status: passed
    head: c76794b8d625bed194859ee8e2837dd3e43a4870
    base: 7b7c7d4fa02bc83e6d8cd7eaa2939df12f6d1d1c
    detail: Both files identical to coga 0.4.1 resources/templates/coga copies; _rem absent.
  - command: coga validate
    status: passed
    head: c76794b8d625bed194859ee8e2837dd3e43a4870
    base: 7b7c7d4fa02bc83e6d8cd7eaa2939df12f6d1d1c
    detail: All good (21 tasks checked).
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: c76794b8d625bed194859ee8e2837dd3e43a4870
    base: 7b7c7d4fa02bc83e6d8cd7eaa2939df12f6d1d1c
    detail: Ran 305 tests, OK (no Python touched).
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp`
Recorded: 2026-12-11T15:03:15+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.
