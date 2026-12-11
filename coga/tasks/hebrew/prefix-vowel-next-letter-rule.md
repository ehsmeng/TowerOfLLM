---
title: Prefix vowel next-letter rule
status: in_progress
owner: ehsmeng
contexts:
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
step: 3 (open-pr)
agent: claude
---

## Description

Follow-up from hebrew/owner-review-and-push-hebrew-1-100-course-content (owner decision 2026-12-10). Add the refined option b ("b+") prefix-vowel rule to hebrew/wordlist.py so a prefix vowel that is legal for its letter but wrong before the next letter (הָבַּיִת, בִּבַּיִת) no longer splits and passes. Hub code only; zero effect on committed 1-100 content; does not gate the book or audio tickets.

## Context

### Source

Design and measurements: blackboard of
`coga/tasks/hebrew/owner-review-and-push-hebrew-1-100-course-content.md`,
"Review brief" section 4. The prototype was scratch only; rebuild it.

### Requirements

- In `_split_known` / `_prefix_vowels_ok` (`hebrew/wordlist.py`), check the
  prefix vowel against the next letter ("b+"):
  - patach: always allowed (the nakdan itself drops the article's dagesh,
    e.g. בַּדָבָר, so do not demand it);
  - qamats: only before א ע ר ה ח, or before ז (pretonic בָּזֶה, לָזוֹ);
  - segol: only before ה ח ע;
  - a vowel copying the next letter's hataf is allowed (לַעֲבוֹדָה,
    בֶּאֱלוֹהִים);
  - hiriq (ב כ ל ו): only before a shva or before י (בִּימֵי).
- Must reject הָבַּיִת and בִּבַּיִת as splits. Lexicon-first still keeps
  word-list forms whole (בָּשָׂר #673).
- Expected effect (from the prototype): 0 of 4,177 tokens change in
  1-100; on corpus segmenter splits ~142 disagreements (0.08%), nearly all
  segmenter/nakdan errors. Re-measure and report.
- Tests for each rule and the exceptions. Hub code only, German/French
  untouched. Does not gate the book or audio tickets.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/30
branch: prefix-vowel-next-letter

## Handoff (implement, 2026-12-10)

Commit 9c4a3aa on `prefix-vowel-next-letter` (pushed, rebased on main).

What changed (`hebrew/wordlist.py`):
- `_prefix_vowels_ok(prefix, stem="")` now also runs `_fits_next` per prefix
  letter against the letter after it (next prefix letter or the stem's first
  letter). The table `PREFIX_VOWELS` is unchanged. New: `HATAF`, `BEFORE`,
  `_vowel`, `_fits_next`. Only `_split_known` passes the stem;
  `_split_segmented` (corpus build) is untouched, so `words.json` does not change.
- Rules as in the ticket: patach free; qamats on ה ב כ ל only before
  א ע ר ה ח ז; segol on ה ב כ ל only before ה ח ע; hiriq on ב כ ל ו only
  before a shva or י; a vowel copying the next letter's hataf always passes.
  מ and ש are not checked (מִ / מֵ / שֶׁ are their own vowels).

Two judgment calls beyond the ticket text (owner confirmed both, 2026-12-10):
1. **ו is exempt from the qamats/segol rules** (hiriq rule still applies, as
   the ticket lists). Applied to ו, qamats refused 84 correct corpus tokens:
   וָשׁוּב (45), וָלַיְלָה (13), וָשָׁם, וָמַעְלָה, וָשֵׁשׁ … (pretonic וָ).
2. **Names skip the next-letter rule** (`_split_known`: stem passed as "" when
   `_name(stem)`); the per-letter table still applies. Reason: the existing
   `niqqud_diffs` test לָמַרִי vs לְמֶרִי (prefix before names is unreliable in
   the nakdan, deliberate in a9b397c) failed otherwise. Cost: a mispointed
   prefix before a cast name (לָיוֹסִי) still passes; cast pointing is already
   a known gap. 1-100 is unaffected either way (measured).

Test changes (`tools/test_checker.py`, class Hebrew): `FORMS` extended at the
end (no order shifts); the old assertion לִבַּיִת -> לְ + בַּיִת became
לִשְׁנַיִם (לִבַּיִת is now rightly refused); 5 new tests, one per rule /
exception.

Measured (scratch script, all 5,000 forms bound):
- 1-100 (entries + grammar.json in ../TowerOfLLM-Hebrew): 0 of 5,255 tokens
  change (prototype counted 4,177 tokens; different string selection).
- Corpus (nakdan cache, segmenter splits whose parts are all forms and not
  kept whole by lexicon-first): 175,823 tokens. b+ newly disagrees with the
  segmenter on 138 (57 distinct), prototype ~142. Top: הָמוּם 39, הֶרְגֵּל 21,
  הָדּוֹר 6, בִּמָקוֹם 6, הָשֵׁב 3, בִּזָוִוית 3, כִּנָשִׂיא 3, בִּשָׁלוֹשׁ 3,
  בָּכֵן 2, בָּגִיר 2 … nearly all nakdan/segmenter errors, rightly unsplit.

For retro: the `hebrew/word-list` context could note the two exemptions
above under "Known gaps" (וָ free; prefix before a name unchecked).

## Peer review (2026-12-11)

`/code-review` (default effort, Claude Opus 5.5) **returned**, covering
head 14b6d2d (the implement commit rebased onto main 5f368e0). Not
independent: the same model implemented the change. Two findings:
1. Pretonic qamats (לָלֶכֶת, לָדַעַת, כָּכָה, לָכֵן) no longer split:
   **dismissed**. All are word-list forms (#88, #200, #1074, #760), so
   lexicon-first keeps them whole; checked with the full 5,000 forms bound:
   וְלָלֶכֶת -> וְ + לָלֶכֶת.
2. וֶ (segol) passed before any letter (וֶבַּיִת -> וְ + בַּיִת):
   **fixed** in d6c7e96 with owner approval in session. Only qamats on ו is
   exempt now; the segol rule applies to ו (the hataf rule still passes
   וֶאֱ). Re-measured: 0 course tokens affected; 22 corpus וֶ tokens newly
   unsplit, all stem-initial ו (וֶרֶד, וֶקְטוֹר, וֶתֶק …), rightly whole.
   Test added. Fix commit self-reviewed only (not re-run through /code-review).
No terminal/rendered surface involved; tests cover it.

## Follow-ups (not discharged by the merge)

- `hebrew/note-prefix-vowel-exemptions-in-word-list-context` (draft): add the two exemptions (וָ free; prefix before a name unchecked) to the `hebrew/word-list` context.

## PR

```yaml
title: Check Hebrew prefix vowels against the next letter
author: claude
author_evidence: Implement and peer-review sessions ran as Claude Opus 5.5 (claude-opus-5-5) under coga launch.
head: d6c7e9683b29479ef08b0f0db70d5093fe2d640a
base: 5f368e04b9e3dc8c9c1c5f6b2454d4e397037dec
depth: skim
rationale: Hub-only checker rule with tests and a measured zero effect on committed content; read the two exemptions (ו qamats, names).
implementation: _prefix_vowels_ok checks each prefix letter's vowel against the next letter (b+); _split_known passes the stem, except before a name.
deviations: The qamats on ו is exempt from the next-letter rule, and names from the whole check; neither is in the ticket text, owner confirmed both, reasons on the blackboard.
limitations: Patach without the article dagesh stays accepted by design; a wrong prefix vowel before a cast name still passes; a pretonic qamats on a form outside the word list does not split.
files:
  hebrew/wordlist.py: The b+ next-letter rule in _prefix_vowels_ok / _split_known.
  tools/test_checker.py: Tests for each rule and exception; the old hiriq-before-ב assertion is now a refusal.
review:
  reviewer: claude
  kind: self
  status: failed
  head: 14b6d2d
  base: 5f368e04b9e3dc8c9c1c5f6b2454d4e397037dec
  detail: /code-review at default effort. Two findings; one dismissed (lexicon-first keeps pretonic qamats forms whole), one fixed in d6c7e96 (segol rule on ו). The fix commit was self-reviewed, not re-run through the tool.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: d6c7e9683b29479ef08b0f0db70d5093fe2d640a
    base: 5f368e04b9e3dc8c9c1c5f6b2454d4e397037dec
    detail: Ran 280 tests, OK.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/prefix-vowel-next-letter-rule`
Recorded: 2026-12-11T06:13:29+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/prefix-vowel-next-letter-rule`
Recorded: 2026-12-11T06:13:34+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/prefix-vowel-next-letter-rule`
Recorded: 2026-12-11T06:13:45+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.
