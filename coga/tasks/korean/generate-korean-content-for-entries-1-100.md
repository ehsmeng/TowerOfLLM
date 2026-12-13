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
step: 3 (open-pr)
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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/46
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
- Sign-off (2026-12-13): the owner doesn't read Korean, saw no obvious
  problems and approved commit + push. TowerOfLLM-Korean pushed, HEAD 2136ebd.

## Run log (2026-12-13, Opus 5.5 high)

- generate 1-10 pilot $0.52 (67 sentences); 11-100 $5.98 (6 items dropped).
- repair grain $0.26 (0 merges), flags $0.60 (fix 23 / drop 0 / reject 18),
  audit $0.58 (29 audited, 10 additions), flags again $0.00, notes $0.24
  (fix 7, keep 1). Total ≈ $8.2.
- Hand fix: entry 92 서, the "-아서/-어서 connector" meaning was dropped
  (Kiwi keeps 와서/가서 whole, so no sentence can show it).
- Result: 100 entries, 931 sentences (658 casual / 273 polite, 34 ahead),
  85 concepts, translit on all 100; checker 0 problems, validate 0 errors,
  no review comments or REVIEW notes left.
- hunspell: 10 texts still flagged by a fresh review_texts run, all rejected
  by repair as correct (polite 요 on non-verbs: 저도요 제가요 오늘요 그냥요
  더요 집에요; vocative 아들아).

## Implement handoff (2026-12-13)

Branch `korean-content-1-100` pushed (head 3098def; rebased to 4fed830 in peer review). No PR yet.
- 6c85ff8 korean: cast and places (names.txt, PEOPLE/CITIES/PLACES/NOT_CAST,
  Kiwi user words, check_text flags names outside the cast) + 3 tests.
- 25997af contexts: new korean/content-generation; korean/word-list known
  gaps closed; course/new-language hook table (split_text, text_register,
  VerbLang text_register); coga/context.md test count 394 and Korean status.
- 3098def contexts: record the 1-100 sign-off.
Course content lives in TowerOfLLM-Korean (already pushed, outside this PR).

Open, not in this ticket (owner to schedule; no ticket created):
- Korean verb appendix (needs a tense × register design; no VERBS).
- Native-speaker check of 1-100 (owner sign-off was not a language review).
- Audio and book PDF for Korean 1-100.

## Peer review

- Form: Claude `/code-review` skill (default effort) on branch
  korean-content-1-100 vs main, run by Claude Opus 5.5 in the attended
  peer-review launch. Same model family as the implementer, so not an
  independent reviewer (self-review).
- Status: **returned**, 0 findings. Covered head 3098def / base 7f5cbc2.
- Reviewer's own read: no must-fix. Nit, not applied: the course/new-language
  Names row says people and places always pass the checker; for Korean,
  check_text now flags names outside the cast.
- Then rebased onto main 459a2d0 (only coga log/ticket commits moved;
  `git range-diff` shows all 3 patches identical) -> head 4fed830, 394 tests OK,
  force-pushed. No terminal/UI surface in the diff.

## PR

```yaml
title: Add the Korean cast and the korean/content-generation context
author: claude
author_evidence: Implemented by Claude Opus 5.5 (claude-opus-5-5) in this attended coga launch.
head: 4fed830147753d0e6059783d08b0fed2ee08a075
base: 459a2d0d8960c3bb925938cd079d5aa13bcafefc
depth: skim
rationale: Small Korean-only code change (cast constants, Kiwi user words, one check_text rule) plus context docs; no shared tools/ code touched.
implementation: Six vowel-final given names and six cities as names.txt person/place lines and korean/wordlist.py PEOPLE/CITIES/PLACES/NOT_CAST; analyze registers them as Kiwi NNP user words; check_text reports any other names.txt person/place. Contexts document the Korean content run and hooks.
deviations: Verb appendix not made (owner decision); entry 92 meaning dropped by hand in the course repo.
limitations: Content was signed off by an owner who doesn't read Korean; audit additions are unreviewed (shared gap).
files:
  korean/names.txt: Cast and places added as person/place lines.
  korean/wordlist.py: Cast constants, Kiwi user words, out-of-cast name check.
  tools/test_korean.py: Tests for cast splitting, NOT_CAST and the out-of-cast check.
  coga/contexts/korean/content-generation/SKILL.md: New Korean content context.
  coga/contexts/korean/word-list/SKILL.md: Closed register and splitter gaps; romanization pointer.
  coga/contexts/course/new-language/SKILL.md: split_text and text_register in the hook table.
  coga/context.md: Test count 394, Korean status, new context listed.
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: 3098def3456592538564025448e9ee402f44a589
  base: 7f5cbc26dba1e0086ff44e424ac6f79dde7014bf
  detail: /code-review at default effort; self-review by the implementer's model family, not independent. 0 findings. Rebased afterwards to 4fed830 on 459a2d0; range-diff shows identical patches, so the review covers the same change.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 3098def3456592538564025448e9ee402f44a589
    base: 7f5cbc26dba1e0086ff44e424ac6f79dde7014bf
    detail: Ran 394 tests, OK.
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 4fed830147753d0e6059783d08b0fed2ee08a075
    base: 459a2d0d8960c3bb925938cd079d5aa13bcafefc
    detail: Ran 394 tests, OK (after rebase).
  - command: python -m tools.checker korean --repo ../TowerOfLLM-Korean; python -m tools.schema validate korean --repo ../TowerOfLLM-Korean
    status: passed
    head: 3098def3456592538564025448e9ee402f44a589
    base: 7f5cbc26dba1e0086ff44e424ac6f79dde7014bf
    detail: 0 problems in entries 1..100; 0 errors (course repo HEAD 2136ebd).
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/generate-korean-content-for-entries-1-100`
Recorded: 2026-12-13T12:55:15+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/generate-korean-content-for-entries-1-100`
Recorded: 2026-12-13T12:55:26+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/generate-korean-content-for-entries-1-100`
Recorded: 2026-12-13T12:55:44+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: depth must be merge, skim, or deep.
