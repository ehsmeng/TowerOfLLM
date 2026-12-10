---
title: Record the Israeli cast in the hebrew word-list context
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

Follow-up from hebrew/switch-to-the-israeli-cast. Update the hebrew/word-list context: the cast lives in hebrew/wordlist.py as PEOPLE / CITIES (unpointed -> pointed), PLACES and NOT_CAST are derived from them, and check_text flags any person or place outside the cast ('name outside the cast, or a word not in the list'), so old Tatoeba names and words spelled like them (דן, תום) are rejected. The Hebrew prompt overrides the shared 'names always pass' line. Known limitation: cast pointing is not enforced. Do this after the PR for hebrew/switch-to-the-israeli-cast is merged.

### Requirements

- Edit coga/contexts/hebrew/word-list/SKILL.md only; no code changes.
- Describe the cast as it is in hebrew/wordlist.py on main (PR #27, merge 1b167c8): PEOPLE / CITIES, how PLACES and NOT_CAST derive from them, and that names.txt keeps the old Tatoeba names so they never enter words.json.
- Describe the check_text guard and its message, and that homographs of old names (דן "judges", עד תום) are now rejected as not in the list.
- Note the Hebrew extra_rules line that overrides the shared "names always pass" prompt rule (German/French prompts unchanged).
- Note the known limitation: cast pointing is not enforced (prefixed forms like בִּירוּשָׁלַיִם, מִטְּבֶרְיָה change the pointing).
- Replace or remove any statement in the context that is now wrong (old cast names, "any name passes").
- Verify every claim against the code on main before writing it.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/28
branch: hebrew-cast-context

Plan: rewrite the cast bullets of coga/contexts/hebrew/word-list/SKILL.md into a "Course cast" section verified against hebrew/wordlist.py (PEOPLE, CITIES, PLACES, NOT_CAST, check_text) on main; add the pointing gap to Known gaps.

## Handoff (implement)

Changed only `coga/contexts/hebrew/word-list/SKILL.md` (commit 30318c1):
- Owner-decision cast bullet trimmed to the decision (Israeli non-word names,
  single-word cities, spares, name-that-is-a-word rule); the name lists moved
  to a new "Course cast (`hebrew/wordlist.py`)" section. Spares noted as not in
  code yet (must be added to PEOPLE + names.txt before use) — they are in
  neither file on main.
- New section: PEOPLE / CITIES (unpointed key -> pointed), PLACES and NOT_CAST
  derivation, names.txt keeping old Tatoeba names, check_text guard + message,
  homographs of old names (דָּן, עַד תּוֹם) rejected, Hebrew extra_rules
  overriding the shared "names always pass" lines (generate + repair).
- Known gaps: cast pointing not enforced (`_name` unpointed; niqqud review
  skips names via `_is_name`); prefixes change the pointing.

Verified on main 820acb2: check_text("עַד תּוֹם") flags תּוֹם, "הוּא דָּן" flags
דָּן, mispointed "לְיוֹסֵי" passes (bind_words with a toy form set).

## Peer review

- Form: Claude `/code-review` (default effort) on `hebrew-cast-context`.
  **Returned**, covering head 30318c1 / base 820acb2 (diff identical to the
  rebased 2e1dd5e). Same model family as the implementer, so self-review.
- Finding (important, confirmed in code): the context said `PEOPLE` maps to
  "the pointed spelling shown to the model". Wrong for people: `prompts_for`
  builds `people` from the names.txt keys, so the batch prompts
  (generate.py:440, repair.py:424/775) list them unpointed. Only `CITIES`
  reach the model pointed (via `PLACES`).
- Fix (4ae7c65, docs only): the Course cast bullet now says which spellings
  reach the model; the Known gap adds that batch person names are given
  unpointed. I checked the fix directly against main's code (self-review);
  the tool did not re-run on 4ae7c65.
- Other claims re-checked directly against main: CAST, PLACES/NOT_CAST,
  the check_text message, the test_checker categories, the shared "always
  pass" lines (generate.py:285/393, repair.py:216), and Hebrew extra_rules
  reaching both prompts. The spares are in neither PEOPLE nor names.txt.
- Branch rebased onto origin/main 7761d17 and pushed. No terminal/UI
  surface (docs only).

## PR

```yaml
title: "docs: record the Israeli cast in the hebrew/word-list context"
author: claude
author_evidence: Implement step ran Claude (claude-opus-5-5) in an attended coga launch; see Handoff (implement).
head: 4ae7c6581dea892afeb3c1eb31be40968c91a913
base: 7761d17ce1e8338e07af8178ca23db92e1574d85
depth: skim
rationale: Docs-only edit to one context file, with every claim checked against main's code. The review was a self-review, and the tool's receipt covers the pre-fix revision, so read the Course cast section once.
implementation: Moves the cast name lists out of the owner-decision bullets into a new "Course cast (hebrew/wordlist.py)" section (PEOPLE/CITIES, derived PLACES/NOT_CAST, names.txt keeping old Tatoeba names, the check_text guard and message, homographs such as דָּן / עַד תּוֹם being rejected, and the Hebrew extra_rules overriding the shared "names always pass" lines). Adds a Known gap that cast pointing is not enforced.
deviations: None. Spares are noted as not in the code yet.
limitations: The Known gaps note that batch person names reach the model unpointed. This is documented, not fixed (the ticket allows no code changes).
files:
  coga/contexts/hebrew/word-list/SKILL.md: The ticket's only target, the hebrew/word-list context.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 30318c1d18a01049a7a99b5e86e0c0114aa7cf43
  base: 820acb26b87ef52e29d6f210c08ca54f00f7a577
  detail: Claude /code-review returned with one important finding (people listed unpointed in prompts, not pointed). It was fixed in 4ae7c65, and the fix was checked directly against main's code, not by a fresh tool run. Both implementer and reviewer are Claude, so this is not an independent review.
checks:
  - command: python -m unittest discover tools
    status: passed
    head: 4ae7c6581dea892afeb3c1eb31be40968c91a913
    base: 7761d17ce1e8338e07af8178ca23db92e1574d85
    detail: Ran 275 tests, OK (pytest is not installed here; unittest is the repo's documented runner).
  - command: ad-hoc check_text / bind_words calls on hebrew/wordlist.py
    status: passed
    head: 30318c1d18a01049a7a99b5e86e0c0114aa7cf43
    base: 820acb26b87ef52e29d6f210c08ca54f00f7a577
    detail: Implement step. עַד תּוֹם flags תּוֹם, הוּא דָּן flags דָּן, and a mispointed לְיוֹסֵי passes. The code is unchanged since.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/record-the-israeli-cast-in-the-hebrew-word-list-co`
Recorded: 2026-12-10T19:23:13+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
