---
title: Generate Hebrew content for entries 1-100
status: in_progress
owner: ehsmeng
contexts:
- french/content-generation
- german/content-generation
- course/repos
- hebrew/word-list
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

Depends on hebrew/build-the-hebrew-word-list-with-niqqud (learning order signed off). Generate entries 1-100, grammar notes and verbs for the Hebrew proof of concept with tools.generate / tools.repair / tools.verbs, adding hooks in hebrew/wordlist.py where Hebrew needs them (PROMPT, normalize_text, check_text) and proving German/French prompts and outputs unchanged.

### Requirements
- Every Hebrew sentence and headword is fully pointed (niqqud), in the spelling convention the word-list ticket settled.
- Niqqud check: run the same local nakdan over every generated sentence; where the LLM's pointing and the nakdan's disagree, flag it for review (check_text or a repair-pass rule). Do not trust LLM niqqud unchecked.
- Known-words rule (tools.checker): match tokens after prefix-clitic splitting and niqqud normalization (strip cantillation, NFC, consistent mark order), so the rule works on pointed text.
- Headword transliteration: decided (owner, 2026-12-10) as an optional
  `translit` field on the entry, filled by this ticket (romanization on the
  headword only, not on sentences); add it to `tools/schema.py` and
  `docs/format.md`.
- Owner reviews the 1-100 output before the book and audio tickets start.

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

branch: hebrew-content

## Plan (owner-approved 2026-12-10)

- Checker: `bind_words` hook (called by `Vocabulary.for_language`) gives
  hebrew/wordlist.py the word-list forms; `split_clitics` splits an unmarked
  token lexicon-first (whole known form wins, else peel ו ה ב ל מ כ ש / כש …
  and point the stem with `_stem`). Matching key: NFC, no cantillation/meteg,
  qamats qatan = qamats.
- Niqqud check: optional `review_texts` hook (generate, after the reviewer;
  repair flags requires a fix to agree) runs the nakdan and writes
  disagreements to `review`; `repair flags` resolves them. Review flags, not
  violations, so a wrong nakdan can be overruled.
- `translit` on Entry; in the generation schema only for languages that opt in
  (German/French request unchanged). Style (owner): modern Israeli, kh for ח/כ,
  ts for צ, ' only for a glottal stop between vowels, prefixes hyphenated
  (ha-, be-), stress marked with an acute accent (aní, éfo, ha-yóm).
- Verbs: split to a follow-up ticket (owner).
- Course repo: commit locally, do not push until the owner has reviewed 1-100.
