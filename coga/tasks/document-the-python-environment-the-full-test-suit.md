---
title: Document the Python environment the full test suite needs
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

Filed by Dream 2026-12-10, Phase 2 knowledge scan, shard k3, finding G1 (gap).

coga/context.md only says 'Tests: python -m unittest discover tools'. Several done tickets (fill-the-repo-base-context-with-the-project-brief, let-build-workflow-allow-commit-per-batch-for-long, build-the-french-frequency-word-list-in-1990-spell, point-generator-scripts-at-per-language-output-rep, generate-french-verbs-json-for-the-verb-appendix) each rediscovered that the suite doesn't pass in the environment at hand. The repo .venv is the pinned audio venv (tools/audio-requirements.txt) and lacks anthropic, so tools.test_generate fails to import. Other tickets needed a scratch venv built from requirements.txt, or had to install simplemma. Two tickets recorded the failure as 'pre-existing' in their PR receipts.

Decide how to fix it: document it in coga/context.md (e.g. 'tests need pip install -r requirements.txt in their own venv; .venv is audio-only'), add a make/script target, or make the audio venv a superset. Then make the change. Note Dream PR #16 also edits coga/context.md; rebase on it.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/29
branch: docs-test-venv

## Plan (agreed with owner 2026-12-10)

Document, don't change envs. A fresh venv from requirements.txt alone runs
all 275 tests OK; the audio .venv runs 207 (test_contrib/test_generate/
test_repair fail: no anthropic). Decision: tests use their own gitignored
`.venv-tools` built from requirements.txt; update coga/context.md Tests
bullet, docs/format.md test_*.py line, .gitignore. Not making .venv a
superset: its torch/httpx/pydantic pins are fragile. PR #16 already merged.

## Handoff (implement, 2026-12-10)

Changed on `docs-test-venv` (one commit, 8cf134f):
- coga/context.md: Tests bullet now says to run in `.venv-tools` built from
  requirements.txt (uv one-liner), expects 275 OK, and explains why `.venv`
  (audio) fails 3 modules on `anthropic` — wrong env, not a pre-existing bug.
- docs/format.md: test_*.py line points at the requirements.txt venv.
- .gitignore: `/.venv-tools/` (comment on its own line; gitignore has no
  trailing comments).
Verified by following the documented commands verbatim: built .venv-tools
locally, 275 tests OK. Audio .venv untouched. No adjacent bugs found.

## Peer review

- Form: `/code-review` skill (default effort, not ultra), run by
  claude-opus-5-5 in an attended session. Same model family as the
  implementer, so not independent of the author.
- **Returned** 2026-12-10, covering head b6494d7 (the implement commit rebased
  onto 7bde724) against base main 7bde724.
- Findings (3 important, all applied in 01a3638):
  1. course/audio context told agents to run tests with system `python3`.
     It now names `.venv-tools/bin/python`.
  2. german/content-generation Environment bullet was vague. It now names
     `.venv-tools` and the setup one-liner.
  3. `uv venv .venv-tools` didn't pin Python. tomllib (tools/schema.py,
     contrib.py) needs 3.11+, so the recipe now uses `-p 3.11` like the audio venv.
- Skipped as a nit: the course/book-pdf line 78 mention of
  `python -m unittest discover tools` describes a side effect, not an env.
- The fixes in 01a3638 were not re-reviewed: 3 one-line docs edits, verified
  by building a fresh venv with the exact recipe (275 OK).
- No terminal/UI surface; docs only.

## PR

```yaml
title: Document the venv the test suite needs
author: claude-opus-5-5
author_evidence: Attended implement session and peer-review fixes both ran on claude-opus-5-5; see Handoff and Peer review notes.
head: 01a36386ab9bd4dbbc8b4ae64ac714b64f75e595
base: 7bde7247fef605b126aec2cd2ef1cb09910cb1e2
depth: skim
rationale: >-
  Docs, agent contexts and .gitignore only; no code paths change. The review
  receipt covers b6494d7; the final head adds only the review-finding doc fixes.
implementation: >-
  Documented a dedicated .venv-tools (Python 3.11, from requirements.txt) for
  tests instead of making the pinned audio venv a superset (owner agreed;
  audio pins are fragile). No script/make target. Contexts that named a test
  env now point at .venv-tools.
deviations: None.
limitations: uv is assumed (already used for the audio venv recipe).
files:
  coga/context.md: Tests bullet gains env setup (-p 3.11) and the .venv explanation
  docs/format.md: test_*.py layout line names the right venv
  .gitignore: ignore the new .venv-tools directory
  coga/contexts/course/audio/SKILL.md: test command moves from system python3 to .venv-tools
  coga/contexts/german/content-generation/SKILL.md: Environment bullet names .venv-tools and its setup
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: b6494d7fef208371ceee3464b47638535c838cda
  base: 7bde7247fef605b126aec2cd2ef1cb09910cb1e2
  detail: >-
    /code-review (default effort), same model as author so not independent;
    returned with 3 important findings, all fixed in 01a3638 (fixes not
    re-reviewed).
checks:
  - command: uv venv -p 3.11 <fresh> && uv pip install -p <fresh>/bin/python -r requirements.txt && <fresh>/bin/python -m unittest discover tools
    status: passed
    head: 01a36386ab9bd4dbbc8b4ae64ac714b64f75e595
    base: 7bde7247fef605b126aec2cd2ef1cb09910cb1e2
    detail: OK, 275 tests, fresh venv in scratchpad.
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: b6494d7fef208371ceee3464b47638535c838cda
    base: 7bde7247fef605b126aec2cd2ef1cb09910cb1e2
    detail: OK, 275 tests.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `document-the-python-environment-the-full-test-suit`
Recorded: 2026-12-10T19:33:37+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review must be a mapping.
