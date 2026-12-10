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
step: 3 (open-pr)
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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/27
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

## Handoff (implement, 2026-12-10)

Hub branch `hebrew-israeli-cast` (pushed, one commit 20ea2d0):
- `hebrew/names.txt`: cast section (6 people, 6 cities). Old persons/places
  kept (out of the word list), headers say they are out of course text.
- `hebrew/wordlist.py`: `PEOPLE` / `CITIES` dicts (unpointed -> pointed);
  `PLACES` = the six pointed cities; `NOT_CAST` = every names.txt person
  minus PEOPLE (Hebrew-only; shared tools/generate.py untouched, so no
  German/French prompt-hash check needed). Guard: `check_text` flags any
  person/place outside the cast once `bind_words` ran ("name outside the
  cast"), so the checker rejects old names. Prompt examples לְיוֹסִי,
  (יוֹסִי, רוֹנִית); niqqud_diffs / _is_name docstrings updated.
- Tests: test_checker Hebrew (cast names behind prefixes, guard), test_generate
  Hebrew prompt (people == the six, cities in the prompt).

Course repo `../TowerOfLLM-Hebrew` (pushed to origin/main with owner OK, head 238fc67):
- a723f52 Word list: 5000 forms — rebuilt; the 5,000 forms are identical
  (checked programmatically), only the notes counts change (candidates
  50157->50150, excluded 112->119: the new names, rare in the corpus).
- 238fc67 content: 275 units changed (sentences; grammar concepts as one
  unit) by a scratch script (not committed: one-off). 1 gender override
  (7 m1s3 "Is she Ziri?" -> Ronit). One sentence note fixed by hand
  (22: "What happened in Eilat?"). Entry 60: m2 כָּזֶה / m3 כַּיּוֹם removed;
  m1 stilted כְּסֵפֶר, זֶה טוֹב מְאוֹד replaced by הַסֵּפֶר הַזֶּה כְּבַיִת לִי.
  ("This book is like a home to me."). grammar prefix.ke rewritten to
  match (no כָּזֶה/כַּיּוֹם split; notes spoken "like" is usually כְּמוֹ),
  example replaced by the same sentence.
- Prefix rule self-test: the script's prefix-pointing rules reproduce every
  reviewed old prefixed name in 1-100 (only a geresh case differs, unused).
  Nakdan on the new name forms: agrees except וּמָאיָה (nakdan וּמֵאיָה),
  מִירוּשָׁלַיִם (nakdan מִיְּרוּשָׁלַיִם), לִיאַת (aleph unpointed): kept ours.

Verification:
- checker: 0 problems; schema validate: 0 errors; unit tests 275 OK.
- No old name left (token scan + English grep incl. notes).
- Nakdan review over all 1,127 texts: 21 flagged = the 15 accepted + 6 new,
  all the same nakdan error classes: 24 m1s2 / 24 m1s6 אַתְּ->אֶת(ְּ);
  33 m1s5 עִם->עַם; 58 m1s6 רוֹצֶה->רוֹצָה (man speaking); 60 m1s1 and
  grammar prefix.ke ex1 כְּבַיִת->כַּבַּיִת ("like a home" is indefinite).
  12 m2s1 gained a second word (nakdan אוכֵל, vav unpointed). Not resolved
  through `repair flags` (that calls the API); reviewed by hand here.
- Spot read: all changed English lines read through for gender/sense.

Open / next:
- Context `hebrew/word-list` should record PEOPLE/CITIES + the guard:
  filed as draft `hebrew/record-the-israeli-cast-in-the-hebrew-word-list-co`
  (not discharged by the merge).

## Peer review (2026-12-10)

- Form: `/code-review` (default effort) run as a Claude subagent (Claude Opus
  5.5): the same model as the implementer, so this counts as self-review.
  It **returned** and covered the rebased head f9f54b3 on base 325bc93.
  4 findings, all checked against the code:
  1. check_text flags words spelled like an old name (דָּן "judges", עַד תּוֹם).
     Rejecting them is correct: names are dropped from the word list, so these
     never were forms (before, they passed as names). Only the message misled:
     fixed (now "name outside the cast, or a word not in the list").
  2. The shared prompt says "names of people and places always pass", which is
     no longer true for Hebrew. Fixed (owner OK): a Hebrew `extra_rules` line
     saying only the batch names and listed places pass; the comment in
     `generate.py` was updated. The German/French prompts are unchanged.
  3. A wrongly pointed word (לָאָן) can split to prefix + old name (אן). Same
     root as 1; the new message covers it.
  4. Cast pointing (דָּנִי vs דַּנִי) is not enforced. Skipped (owner OK):
     known limitation, because the pointing changes behind a prefix
     (בִּירוּשָׁלַיִם, מִטְּבֶרְיָה). Current content is consistent (written by
     a script).
- Fix commit 9e8f86e (`peer-review: apply review findings`) was read by the
  peer-review session itself (self), not re-run through `/code-review`.
- After the fixes: 275 unit tests OK; the checker reports 0 problems for
  hebrew, german and french. The branch is rebased on origin/main 325bc93 and
  pushed.
- No terminal or rendered surface in the diff.

## PR

```yaml
title: Switch the Hebrew cast to Israeli names and cities
author: claude
author_evidence: Implement session ran Claude Opus 5.5 (claude-opus-5-5), attended by the owner; the peer-review fix commit was made by a Claude Opus 5.5 peer-review session.
head: 9e8f86e0afb9d4f88e059580dbc320db284dc6ad
base: 325bc935f5b8c3f7cd74108cde3f869615956aca
depth: skim
rationale: A Hebrew-only data/config change plus a small checker guard. The review returned 4 findings (3 fixed, 1 accepted as a limitation). All checks pass on the final head. The review was self-review (same model), so a skim of the description is advised.
implementation: Adds the Israeli cast (PEOPLE, CITIES) to names.txt and hebrew/wordlist.py, and derives PLACES and NOT_CAST from it. check_text flags any other person or place, so old Tatoeba names cannot return. The Hebrew prompt says that only the cast passes. Prompt examples use the new cast.
deviations: Old names stay in names.txt (owner decision) so they never enter words.json. The cast is enforced through NOT_CAST plus the check_text guard instead of a shared generate.py hook. The shared prompt's "names always pass" line is overridden by a Hebrew extra_rules line rather than edited, which keeps the German/French prompts unchanged.
limitations: Course content (TowerOfLLM-Hebrew 238fc67, a723f52) was switched by a one-off scratch script that is not committed. The 6 new nakdan flags were reviewed by hand, not through repair flags. Cast-name pointing is not enforced (any pointing of יוסי passes). Words spelled like an old name (דן, תום) are rejected as not in the list.
files:
  hebrew/names.txt: Add the six cast names and six cities; note that old names are out of course text.
  hebrew/wordlist.py: PEOPLE/CITIES, derived PLACES/NOT_CAST, check_text cast guard and message, Hebrew prompt rule that only the cast passes, prompt and docstring examples.
  tools/generate.py: Comment only; a language's check_text may narrow which names pass.
  tools/test_checker.py: Cast names behind prefixes pass; old names and places are flagged; cast entries are in names.txt.
  tools/test_generate.py: Hebrew prompt suggests exactly the six people and lists the new cities.
review:
  reviewer: claude
  kind: self
  status: passed
  head: f9f54b3
  base: 325bc935f5b8c3f7cd74108cde3f869615956aca
  detail: code-review skill (default effort) run by a Claude Opus 5.5 subagent. 4 findings. 3 fixed in 9e8f86e (prompt contradiction, guard message for homographs and mis-pointed words). Pointing enforcement was skipped as a limitation (owner OK). The fix commit was read in the same session, not re-reviewed by the tool.
checks:
  - command: python -m unittest discover tools
    status: passed
    head: 9e8f86e0afb9d4f88e059580dbc320db284dc6ad
    base: 325bc935f5b8c3f7cd74108cde3f869615956aca
    detail: Ran 275 tests, OK.
  - command: python -m tools.checker hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: 9e8f86e0afb9d4f88e059580dbc320db284dc6ad
    base: 325bc935f5b8c3f7cd74108cde3f869615956aca
    detail: 0 problems in entries 1..end (course repo 238fc67); german and french are also at 0 problems.
  - command: python -m tools.schema validate hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: f9f54b3
    base: 325bc935f5b8c3f7cd74108cde3f869615956aca
    detail: 0 errors (course repo 238fc67); the later fix does not touch the schema.
  - command: python -m tools.frequency hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: 20ea2d050dcf05d8bef3f966e6228e1401ad763c
    base: 07ef929542851e75061dd8b534a19b3cc3eab898
    detail: words.json rebuilt; all 5000 forms identical, only the notes counts changed (course commit a723f52). The later commits do not touch names.txt.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/switch-to-the-israeli-cast`
Recorded: 2026-12-10T19:09:38+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid YAML under ## PR: mapping values are not allowed here
      in "<unicode string>", line 7, column 103:
         ... . The review returned 4 findings: 3 fixed, 1 accepted as a limit ... 
                                             ^

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/switch-to-the-israeli-cast`
Recorded: 2026-12-10T19:09:48+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/switch-to-the-israeli-cast`
Recorded: 2026-12-10T19:09:55+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/switch-to-the-israeli-cast`
Recorded: 2026-12-10T19:09:59+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.
