---
title: Render the Hebrew 1-100 book PDF right-to-left
status: in_progress
owner: ehsmeng
contexts:
- course/book-pdf
- course/repos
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
---

## Description

Render 'first 100 hebrew words.pdf' (book 1-100) with tools.pdf and tools/book.typ.

### Requirements
- Right-to-left layout for Hebrew with correct bidi in mixed Hebrew/English lines (translations, grammar notes, parenthetical glosses). Typst supports RTL; book.typ currently assumes LTR throughout. Add text direction as a language setting with an LTR default, not a Hebrew branch.
- A font with good niqqud placement under an open license (candidates: Noto Serif Hebrew, SBL Hebrew; check licenses). Check dagesh/shin-dot rendering by eye on a pilot page.
- Prove the German and French book models (cache/pdf/*.json) and PDFs unchanged.
- See course/book-pdf.
- Verb appendix (`json/verbs.json` exists; built by hebrew/generate-the-hebrew-verb-appendix): `tools/book.typ` prints the Hebrew `participles.infinitive` as "infinitive participle <form>"; label it as the infinitive. Render present cells of אֲנִי / אֲנַחְנוּ written "a / b" (both genders) cleanly. Deferred from the hebrew/hebrew-verb-appendix peer review (2026-12-11).

## Context

### Inputs (ready 2026-12-11)
- Content uses the Israeli cast (יוֹסִי, דָּנִי, עִידּוֹ, רוֹנִית, מָאיָה, לִיאַת)
  and Israeli cities, with entry 60 (כְּ) fixed: TowerOfLLM-Hebrew 238fc67
  (hub PR #27).
- `json/verbs.json` is pushed: TowerOfLLM-Hebrew 2c24f76 (hub PR #34). Tense
  labels come from the `tense_label` hook (e.g. the literary present of הָיָה).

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

branch: hebrew-rtl-book

## Plan (owner decisions, 2026-12-11)

- Pairs (sentences, grammar examples) and verb tables mirror for an rtl
  language: Hebrew column flush right, English flush left.
- Book frame stays an English LTR book (left binding, header number left of
  headword, English headings/indexes).
- Print `translit` under the headword before the translation, for any entry
  that has one.
- Fonts: Noto Serif Hebrew + Noto Sans Hebrew (OFL) as fallbacks after
  EB Garamond / Source Sans 3. SBL Hebrew rejected: not an open license.
- Direction comes from the existing `DIRECTION` hook in `<lang>/wordlist.py`
  (default "ltr").
