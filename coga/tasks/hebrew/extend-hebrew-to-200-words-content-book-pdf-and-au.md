---
title: 'Extend Hebrew to 200 words: content, book PDF and audio for 101-200'
status: in_progress
owner: ehsmeng
contexts:
- hebrew/word-list
- hebrew/content-generation
- german/content-generation
- course/book-pdf
- course/audio
- course/repos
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
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Extend the Hebrew course in `TowerOfLLM-Hebrew` from 100 to 200 words
(owner request, 2026-12-14; the owner was very happy with 1-100):

1. Example sentences and grammar for entries 101-200.
2. One book, "The First 200 Hebrew Words", that replaces the 1-100 PDF.
3. mp3s for entries 101-200, recorded with the existing Hebrew voice and recipe.

The word list and learning order are final. Do not change `words.json` or
`hebrew/order.txt` (memory: word lists are final). Entries 1-100 stay as they
are, apart from what the known-words rule or a real error forces; ask the
owner first.

### Steps under `build/agent-then-review`

- **build**
  1. Generate 101-200 with Opus 5.5, as in `hebrew/content-generation`
     (`tools.generate hebrew --from 101 --to 200`). Then repair in the
     documented order: grain, flags (repeat until no flags are left), audit,
     notes. Reject the known nakdan false positives. Record the cost per pass
     on the blackboard (the 1-100 total was about $10.9).
  2. Run `tools.checker` and `tools.schema validate` until both are clean.
     Then run the niqqud rerun over 101-200 and list every remaining flag for
     the owner, as in the 1-100 owner review.
  3. Regenerate the verb appendix (`verbs.json`) if new verbs enter in
     101-200, following the 1-100 verb-appendix ticket.
  4. In the hub `hebrew/language.toml`, change the `[[books]]` entry to
     `id = "1-200"`, title "The First 200 Hebrew Words", file
     `first 200 hebrew words`, `last = 200`. Update the comments that say
     100. Render the PDF locally. Commit in the course repo locally, but do
     not push.
  5. Write a short owner-review brief on the blackboard: counts (entries,
     sentences, ahead sentences, concepts), the remaining niqqud flags, a
     sample of entries worth reading, and the PDF path.
- **review**: the owner reads the new content and the PDF, and approves or
  writes feedback.
- **finalize**
  1. Apply the feedback (repair where possible) and re-render the PDF.
  2. Push the course repo: entries 101-200, the new PDF, `git rm` of
     `first 100 hebrew words.pdf`, and a README update (200 words).
  3. Record audio for 101-200 detached, with checkpoint pushes, using the
     voice and settings from `course/audio` / the 1-100 audio ticket. Record
     the PID, log path and status command on the blackboard. List fallback
     lines in `REVIEW.md`.
  4. Land the hub changes (`hebrew/language.toml`, plus any `tools/` or
     context edits) on a branch and PR. Tests must pass
     (`.venv-tools/bin/python -m unittest discover tools`).
  5. Update `hebrew/content-generation` (cost and counts for 101-200; the
     open list) and the repo brief (Hebrew = 200 words).
  6. Run `coga bump` only when all of these hold: 200 entries, 200 mp3s
     pushed, `check-push` clean, PDF pushed, and the hub PR merged.

## Context

- Prior tickets to mirror: `hebrew/generate-hebrew-content-for-entries-1-100`,
  `hebrew/owner-review-and-push-hebrew-1-100-course-content`,
  `hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`,
  `hebrew/record-hebrew-audio-for-entries-1-100`,
  `hebrew/generate-the-hebrew-verb-appendix`.
- Course repo state at ticket creation: HEAD 3bad5f3 "Book: The First 100
  Hebrew Words (100 entries)", with 100 entries and 100 mp3s.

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
