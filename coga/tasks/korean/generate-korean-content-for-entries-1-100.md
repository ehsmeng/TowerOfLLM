---
title: Generate Korean content for entries 1-100
status: in_progress
owner: ehsmeng
contexts:
- korean/word-list
- german/content-generation
- hebrew/content-generation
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
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Depends on korean/add-korean-register-and-word-splitting-support-to (tooling merged). Generate entries 1-100, grammar notes and verbs for the Korean course with tools.generate / tools.repair / tools.verbs, then write the korean/content-generation context.

### Requirements
- Starts only after the tooling ticket is merged.
- Generate entries 1-100 (sentences, grammar notes, verbs) into
  `../TowerOfLLM-Korean/json`, with every sentence marked casual or polite and
  both registers represented across the book.
- `tools.checker` and `tools.schema validate` pass; known-words violations are
  fixed or flagged `ahead: true` with a reason.
- Run the repair pass; spot-check spelling with hunspell `ko_KR`.
- Record cost and run notes on the blackboard, then write the
  `korean/content-generation` context (Korean counterpart of
  `hebrew/content-generation`).
- Owner reviews the 1-100 output before the audio and book PDF tickets start.
- Carried over from the tooling ticket (not done there):
  - Choose the cast and places: Hebrew-style `PEOPLE`/`NOT_CAST` and
    `PLACES` in `korean/wordlist.py` (today `prompts_for` offers all 364
    `names.txt` persons, mostly foreign film names). Cast names must be in
    `names.txt`, or hunspell flags them.
  - Add the cast as Kiwi user words and decide how name + 이 is handled
    (지민이가 analyses as 지민이 NNP+XSN and fails "not in word list").
  - Update contexts: `korean/word-list` "Known gaps" (register and splitter
    bullets are closed), the `course/new-language` hook table (`split_text`,
    `text_register`, `VerbLang.text_register`), and the test count in
    `coga/context.md` (275 is stale; 391 after the tooling ticket).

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

### Cited, not attached

- `french/content-generation` (`coga/contexts/french/content-generation/SKILL.md`):
  read its sections on spelling, numbers, register and cast, and typography as a
  checklist of the editorial decisions Korean needs from the owner (romanization
  style, numbers as Hangul words or digits, register mix, cast, spacing and
  punctuation). Its French rules themselves do not apply.
- `course/new-language` (`coga/contexts/course/new-language/SKILL.md`): this
  ticket edits its hook table, so read the file directly; stage 3 (content) and
  stage 4 (verbs) give the order and the gates.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev

branch: korean-content-1-100

## Owner decisions (2026-12-13, attended)

- Cast: six vowel-final Korean names, 민수 준호 현우 (male), 유나 지수 미나
  (female): no name+이 suffix (지민이가 splits as one NNP+XSN word). Added
  to names.txt as person (none is a word-list form, so words.json is
  unchanged) and as Kiwi user words; check_text flags any other name.
- Places: 서울 부산 제주 대구 인천 강릉 (names.txt place; 경주 left out,
  it is form #4204).
- Verb appendix: left out of this ticket (Korean inflects for tense ×
  register, not person; needs its own design). Open item for the owner.
- Run: paid pilot 1-10, owner review, then 11-100 + repair. Course repo
  commits stay local until the owner has reviewed 1-100.
