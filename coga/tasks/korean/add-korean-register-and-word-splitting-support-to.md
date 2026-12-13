---
title: Add Korean register and word-splitting support to the content tools
status: in_progress
owner: ehsmeng
contexts:
- korean/word-list
- hebrew/content-generation
- french/content-generation
- course/new-language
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

Tooling prerequisite for korean/generate-korean-content-for-entries-1-100. Close the gaps listed under Known gaps in korean/word-list so tools.generate can run on Korean: register support, a Korean splitter for the known-words rule, and the translit field. No course content is generated here.

### Requirements
- Registers: the content tools write `register` (`casual` / `polite`, from
  `registers` in `korean/language.toml`) on every Korean sentence and example,
  and every `validate_entry` call passes the language's registers. Cover
  `tools.generate`, `tools.repair`, `tools.contrib` and `tools.verbs`.
- Known-words rule: `tools.checker` splits Korean sentences into word-list
  forms (a splitter against the word list, as Hebrew's `bind_words`, or Kiwi
  itself), so entry N's sentences are checked against forms 1..N.
- Headword romanization: `translit` is filled for Korean headwords; decide and
  document the romanization scheme (Revised Romanization is the default).
- Korean hooks go in `korean/wordlist.py` (PROMPT, normalize_text, check_text,
  as Hebrew did); optionally a hunspell `ko_KR` spelling check in check_text.
- German, French and Hebrew prompts and outputs are unchanged
  (course/new-language); all tests pass, with new tests for the Korean paths.
- No Korean course content is written; a tiny smoke run on 2-3 entries is
  allowed but not committed to the course repo.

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

branch: korean-content-tools

## Plan (owner decisions, 2026-12-13, attended session)

- Register: derived by code from the text (Kiwi endings, same rules as the
  word-list marks); a sentence mixing casual and polite is a violation.
- Splitter: Kiwi per whole sentence via a new optional neutral hook in
  tools.checker.tokenize; unanalyzed Hangul, Latin letters, Hanja are violations.
- Hunspell ko_KR: review_texts flag (like Hebrew's nakdan), overrulable by repair flags.
- translit: Revised Romanization as pronounced (in-word sound changes), lowercase;
  particles, copula and plural 들 get a leading hyphen (-eun, -ieyo, -deul).
  Model-written via TRANSLIT, letters checked by check_translit.
