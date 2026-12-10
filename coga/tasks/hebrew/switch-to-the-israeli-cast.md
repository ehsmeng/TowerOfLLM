---
title: Switch to the Israeli cast
status: in_progress
owner: ehsmeng
contexts:
- hebrew/word-list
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

Follow-up from hebrew/owner-review-and-push-hebrew-1-100-course-content (owner decisions 2026-12-10). Replace the Tatoeba Western cast in the Hebrew 1-100 content with the Israeli cast יוֹסִי, דָּנִי, עִידּוֹ (male) and רוֹנִית, מָאיָה, לִיאַת (female), and the Western places with Israeli single-word cities ירושלים, חיפה, אילת, נתניה, טבריה, עכו, by mechanical substitution (no regeneration). Also fix entry 60 (כְּ). The book (hebrew/render-the-hebrew-1-100-book-pdf-right-to-left) and audio (hebrew/record-hebrew-audio-for-entries-1-100) tickets wait for this one.

## Context

### Source

Plan: blackboard of `coga/tasks/hebrew/owner-review-and-push-hebrew-1-100-course-content.md`,
"Review brief" section 1 (entry 60) and section 3 (cast switch), plus "Owner
decisions". Content was pushed at TowerOfLLM-Hebrew 6301f06.

### Requirements

- `hebrew/names.txt`: keep every old person name (deleting them would put
  תום, מרי … into words.json). Add `יוסי דני עידו רונית מאיה ליאת` as
  `person` and `ירושלים חיפה אילת נתניה טבריה עכו` as `place`. No multi-word
  city (תל אביב, באר שבע, רמת גן contain word-list forms).
- `hebrew/wordlist.py`: put every old person name in `NOT_CAST` (or add an
  explicit cast hook; that touches shared `tools/generate.py` and needs the
  German/French prompt-hash check). Replace `PLACES` with the six cities.
  Update prompt examples (`extra_rules` תּוֹם/מֶרִי, `clitic_rule` לְתוֹם, the
  `niqqud_diffs` docstring מַייק).
- Substitute names in 1-100 with a script, no API calls: Hebrew text, `en`,
  and grammar explanations; gender for gender (male → יוֹסִי/דָּנִי/עִידּוֹ,
  female → רוֹנִית/מָאיָה/לִיאַת); distinct old names in one text stay
  distinct; places likewise (London/Rome/Paris/Tokyo/Berlin/Boston →
  cities). Scale at review time: 182 of 1,129 texts in 75 entries use a
  person name; ~154 place mentions. Watch prefix vowels before a changed
  name (וּ / בִּ rules); ירוּשָׁלַיִם needs the ‑ayim pointing.
- Add a guard so old names cannot come back (e.g. a check note for a person
  name outside the cast).
- Entry 60 (כְּ): remove meanings m2 (כָּזֶה) and m3 (כַּיּוֹם) and their
  ahead sentences; add a comparison ("like") sentence to m1, e.g.
  הַסֵּפֶר הַזֶּה כְּבַיִת לִי ("This book is like a home to me"); optionally
  drop the stilted כְּסֵפֶר, זֶה טוֹב מְאוֹד and note that spoken "like" is
  usually כְּמוֹ.
- Verify: `python -m tools.checker hebrew --repo ../TowerOfLLM-Hebrew` 0
  problems; nakdan review (`repair flags`) shows no new flags beyond the
  15 accepted ones (or explains each); rebuild the word list and confirm
  `words.json` is unchanged; unit tests pass; spot-read substituted texts.
- Unblocks: hebrew/render-the-hebrew-1-100-book-pdf-right-to-left and
  hebrew/record-hebrew-audio-for-entries-1-100.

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

branch: hebrew-israeli-cast

## Plan (owner-confirmed 2026-12-10)

- Fixed old→new map, gender for gender, balanced by frequency:
  Dan/Sami/Bob→דָּנִי Dani; Mike/Tom/Bill/Yani/Fadil/Jack→יוֹסִי Yossi;
  John/Tony/Ziri/Marco→עִידּוֹ Ido; Mari/Mary/Maria→מָאיָה Maya (keeps the
  וּמָאיָה example in prefix.ve); Kate/Ann/Judy→רוֹנִית Ronit;
  Linda/Emily/Lucy/Betty→לִיאַת Liat. Collision in one unit (sentence, or
  a whole grammar concept): the next free name of that gender. Names used
  for the other gender in a text ("Is she Ziri?") are fixed by hand.
- Places one to one: London→חֵיפָה Haifa, Rome→עַכּוֹ Akko (owner: "Akko",
  not "Acre"), Paris→יְרוּשָׁלַיִם Jerusalem, Tokyo→אֵילַת Eilat,
  Berlin→נְתַנְיָה Netanya, Boston→טְבֶרְיָה Tiberias.
  prefix.mi override London→Tiberias, Rome→Haifa (מִטְּבֶרְיָה doubles,
  מֵחֵיפָה). prefix.be keeps plain בְּ (בְּחֵיפָה).
- Prefix vowels recomputed by rule (בִּירוּשָׁלַיִם, וּנְתַנְיָה, מֵעַכּוֹ).
