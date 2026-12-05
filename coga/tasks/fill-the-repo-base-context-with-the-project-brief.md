---
title: Fill the repo base context with the project brief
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

Filed by Dream run 2026-11-30 (Phase 2 knowledge scan, shards k1+k2, class: gap, target: coga/context.md).

coga/context.md, the repo base context, is still the unfilled 'coga init' placeholder ('Describe what this repo is...'). Meanwhile about 14 tickets under coga/tasks/ open their Context with the same hand-copied 'Project: German vocabulary course for English speakers, ...' paragraph, and the copies have already drifted. Older tickets say 'Target: 5,000 word forms' and 'german/first 5k german words.pdf'; later ones say 1,000 words and 'first 1000 german words.pdf' after the 2026-11-28 scope change, whose finalize had to hand-edit every live ticket's Context.

Decide what belongs in the shared project brief and fill coga/context.md, so new tickets can stop pasting the paragraph. Note: per the current coga agent guide, no context is composed into every ticket automatically, so also check how coga/context.md actually reaches launched prompts, or whether the brief belongs in a project context (e.g. coga/contexts/project/brief) that tickets list under contexts:.

Candidate content (verify against german/language.toml, docs/format.md and tools/ before writing):
- TowerOfLLM uses an LLM to build language courses for English speakers. First course: German (german/). Later languages (e.g. french/) mirror the layout and reuse language-neutral code in tools/. Code MIT, course content CC BY 4.0.
- Word frequencies come from Tatoeba German sentences (CC BY 2.0 FR): counts only; every course sentence is newly written.
- german/json/words.json keeps 5,000 ranked forms (word_count). Book 1 covers 1-1,000 ([[books]] in german/language.toml); a second book may follow.
- Learning order = frequency order moved at most max_reorder (50) positions (reorder_exempt: ja, nein). It is final before content and audio exist because it drives the entry and audio filenames.
- Core rule: a sentence in entry N uses only forms 1..N, except flagged ahead sentences.
- Where things are: docs/format.md (format, layout, limits); tool usage in module docstrings (tools.frequency, tools.generate, tools.verbs, tools.schema validate, tools.checker, tools.pdf, tools/audio.py); tests: python -m unittest discover tools.
- LLM calls use the ticket secret TOWER_ANTHROPIC_KEY, passed explicitly, never ANTHROPIC_API_KEY. Large gitignored state lives under /cache/.

Related open Dream knowledge PRs (#5-#8) add german/word-list, german/content-generation, course/book-pdf and course/audio contexts; the brief can point to them once they merge.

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
pr: https://github.com/ehsmeng/TowerOfLLM/pull/10
branch: fill-repo-context
reviewed: 4349de32ff262b17cedf914caa939171df4ee1c7

## Plan
- coga/context.md is composed into launched prompts (it appears as "Repo context" in this launch's prompt), so the brief goes there, not in a separate project/brief context.
- Facts verified against german/language.toml, docs/format.md, README.md, tool docstrings, .gitignore. Point to existing contexts german/word-list, german/content-generation, course/book-pdf, course/audio (already merged).

## Handoff (implement)
- Filled coga/context.md with the shared brief: what the repo is, licenses, Tatoeba source, scope (5,000 ranked forms, book 1 = 1-1,000), learning-order and known-words rules, where things are, pointers to the german/word-list, german/content-generation, course/book-pdf and course/audio contexts, and agent defaults (TOWER_ANTHROPIC_KEY, cache/).
- Decision: kept it in coga/context.md and did not add a project/brief context, because this launch's prompt shows coga/context.md composed as "Repo context". The agent guide's "no context is composed into every ticket" applies to contexts/, not this base file.
- Only one ticket still has the pasted paragraph (generate-german-audio-files, already done), so no live tickets needed cleanup.
- Tests: 97 ran, 1 skipped, 1 error. test_generate fails to import because the `anthropic` package is missing from this Python env. That predates this change; the diff touches no code.

## PR
```yaml
title: "docs: fill repo base context with the project brief"
author: claude-opus-5-5
author_evidence: Written by claude-opus-5-5 in an attended coga launch of the implement step.
head: 4349de32ff262b17cedf914caa939171df4ee1c7
base: eca99b05ed3bc229833b2896983d1207cb0f208c
depth: skim
rationale: coga/context.md was still the coga init placeholder while about 14 tickets pasted their own drifting copies of the project paragraph. The brief now lives once in the repo base context, which coga launch composes into every prompt as "Repo context".
implementation: Replaced the placeholder with the shared brief covering what the repo is, licenses, the Tatoeba frequency source, scope (5,000 ranked forms, book 1 = 1-1,000), learning-order and known-words rules, where things are, pointers to the german/word-list, german/content-generation, course/book-pdf and course/audio contexts, and agent defaults (TOWER_ANTHROPIC_KEY, cache/). Facts checked against german/language.toml, docs/format.md, README.md, tool docstrings and .gitignore.
deviations: Did not add a separate project/brief context, because coga/context.md already reaches launched prompts as "Repo context".
limitations: Only one ticket still carries the pasted paragraph (generate-german-audio-files, done), so no live tickets were edited. The test run has one environment error (anthropic not installed) unrelated to this doc-only diff.
files:
  coga/context.md: replace coga init placeholder with the project brief
review:
  kind: self
  reviewer: claude-opus-5-5
  status: passed
  head: 4349de32ff262b17cedf914caa939171df4ee1c7
  base: eca99b05ed3bc229833b2896983d1207cb0f208c
  detail: Peer-review step in a separate attended session by the same model (not independent). Read the full diff and checked each claim against german/language.toml, german/order.txt, entry and audio filenames, docs/format.md, README.md, tools/checker.py, tools/schema.py, tools/generate.py, tools/verbs.py, tools/pdf.py, .gitignore and coga/contexts/. Approved with no must-fix corrections.
checks:
  - command: python -m unittest discover tools
    status: failed
    head: 4349de32ff262b17cedf914caa939171df4ee1c7
    base: eca99b05ed3bc229833b2896983d1207cb0f208c
    detail: 97 run, 1 skipped, 1 error. test_generate ImportError because anthropic is not installed in this env; same result in implement and peer review. Diff touches no code.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `fill-the-repo-base-context-with-the-project-brief`
Recorded: 2026-12-05T18:31:45+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
