---
title: Note prefix-vowel exemptions in word-list context
status: draft
owner: ehsmeng
workflow: direct/body
---

## Description

Follow-up from hebrew/prefix-vowel-next-letter-rule (done). The
`hebrew/word-list` context only points at that ticket ("Prefix vowels: adopt
the next-letter rule 'b+'"). It states neither the rule nor its two
owner-confirmed exemptions, so a later agent can't tell an intentional pass
from a missed check. This is a context-only edit: no code, no tests.

Done when `coga/contexts/hebrew/word-list/SKILL.md` has these changes:

- The "Prefix vowels" bullet in the decisions list states the b+ rule in a
  sentence or two (see Context), with the ו-qamats exemption as part of
  the rule: qamats on ו is not checked against the next letter, because
  pretonic וָ is legitimate (וָשׁוּב, יוֹם וָלַיְלָה).
- The existing Known gaps bullet "Cast pointing is not enforced …" also says
  that a prefix before a `names.txt` person or place skips the next-letter
  rule, so a mispointed prefix before a name (e.g. לָיוֹסִי) still passes.
- The edit follows the context's existing style: terse bullets, with code
  details left to `hebrew/wordlist.py`, which the context already names as
  the home of the prefix-split detail.

## Context

### What to edit

`coga/contexts/hebrew/word-list/SKILL.md` (ref `hebrew/word-list`). It is
deliberately left off `contexts:` because this ticket edits it: read the file
directly. The two places to change are the "Prefix vowels: adopt the
next-letter rule" bullet in the decisions list (just above `## Course cast`)
and the "Cast pointing is not enforced" bullet under `## Known gaps`.

### The rule, as implemented

Source: `hebrew/wordlist.py`, the comment above `HATAF` / `BEFORE` and the
functions `_fits_next`, `_prefix_vowels_ok`, `_split_known`. Tests:
`tools/test_checker.py`, `test_prefix_vowel_fits_the_next_letter`,
`test_prefix_hiriq_needs_a_shva_or_yod`, `test_prefix_vowel_copies_a_hataf`,
`test_prefix_vav_qamats_before_any_letter` (exemption 1),
`test_next_letter_rule_skipped_before_a_name` (exemption 2).

- `PREFIX_VOWELS` first limits which vowels each prefix letter can carry.
  Then b+ requires that vowel to also fit the letter after it (in the prefix
  or the stem). Only ו ה ב כ ל are checked.
- Only qamats, segol and hiriq are restricted. Patach is free, because the
  nakdan drops the article's dagesh itself (בַּדָבָר). Tsere, shva and shuruk
  are free too, since they are not in `BEFORE`. Don't write "only patach".
- On ה ב כ ל, qamats only before the gutturals א ע ר ה ח, or before ז
  (pretonic בָּזֶה, לָזוֹ). Segol only before ה ח ע (also on ו).
- Hiriq on ב כ ל ו only before a shva or a yod (בִּשְׁבִיל, בִּימֵי).
- A vowel copying the next letter's hataf always fits (לַעֲבוֹדָה,
  בֶּאֱלוֹהִים).
- A prefix reading that fails is not split off. If no shorter prefix
  works either, the token stays one unknown word and the checker rejects it
  (הָבַּיִת, בִּבַּיִת).

Exemptions (owner-confirmed):

1. Qamats on ו is never checked against the next letter: pretonic וָ
   (וָשׁוּב, יוֹם וָלַיְלָה). This is an explicit branch in `_fits_next`.
2. Before a `names.txt` **person or place** the next-letter rule is
   skipped. `_name` matches `CAST`, the names.txt entries of those two
   categories: the course cast and the old Tatoeba people and places.
   Country, brand and other entries are not exempt. In `_split_known` the
   stem is passed as empty when it is such a name, because names have no
   standard pointing. The per-letter `PREFIX_VOWELS` check
   still applies. So לָיוֹסִי passes, but a vowel no prefix can take is
   still rejected.

### Out of scope

Any code change, including enforcing prefix pointing before names. Don't
rewrite other bullets.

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

## Evaluator review

Ready to launch after small fixes; one factual imprecision, a few minor gaps.

- **Clarity:** Good. File, both target bullets, rationale, style constraint, and out-of-scope are named. A no-context agent can start immediately.
- **Done:** Clear and checkable (three bullets: rule + exemption 1 in the "Prefix vowels" decision, exemption 2 in the "Cast pointing is not enforced" known gap, terse style).
- **Workflow:** direct/body fits a one-file, no-code edit. One unstated assumption: how the change lands. Recent history uses PRs; direct/body has no `requires: branch`. State "commit to main" or "branch + PR" explicitly, or the agent will guess.
- **Contexts:** Correctly empty. No style/meta context in `coga/contexts/` is needed.
- **Accuracy vs code:** Mostly exact (PREFIX_VOWELS first; only ו ה ב כ ל; patach free; BEFORE qamats = א ע ר ה ח ז, segol = ה ח ע incl. on ו; hiriq needs shva/yod; hataf copy fits; ו-qamats is an explicit `_fits_next` branch, placed after the hataf/hiriq checks, which doesn't change the outcome). Issues:
  - **Mismatch:** Exemption 2 says "a `names.txt` name", but `_name` checks `CAST` = only `person`/`place` entries (wordlist.py:319). names.txt also has `country` (30), `brand`, `other`, `unsplit` — those do not skip the rule. Reword to "a `names.txt` person or place" (it also covers old Tatoeba names, not just the cast).
  - **Minor:** "A failing token is not split" — true only for that prefix length; `_split_known` still tries shorter prefixes. Harmless for a context bullet.
  - **Minor:** Tsere, shva and shuruk are also free (not in `BEFORE`); the ticket only says patach is "always free". Fine for a terse bullet, but don't write "only patach".
  - **Test list** omits `test_prefix_vav_qamats_before_any_letter` (direct test for exemption 1) and `test_prefix_hiriq_needs_a_shva_or_yod`. Add both.
- **Scope:** Reasonable, tightly bounded.
- **Assumptions to question:** landing mechanism (above); whether the owner wants to see the wording, since direct/body has no review step (acceptable for a doc edit); exemption 2 under Known gaps vs. next to the decision (the ticket's choice is sensible).
- **Prompt size:** No layer over 40% (task_context ~34%, base_prompt ~31%); most of task_context is the required field-guide comment. No trim needed.
