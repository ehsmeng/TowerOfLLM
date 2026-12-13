---
title: 'Korean book: Reading Korean overview and sound-rule boxes'
status: in_progress
owner: ehsmeng
contexts:
- course/book-pdf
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

Add a 'Reading Korean' overview (korean/script.toml, like Hebrew) before the word pages of the Korean book, and a 'Sound' box for each Korean sound-change rule on the first entry (1-50) whose headword or sentences show it, placed by tools.pdf at render time.

Done when: the Korean book (`first 100 korean words.pdf`) has the overview and
the sound boxes, re-rendered and pushed to TowerOfLLM-Korean; the hub change is on a
branch with a PR, tests passing, German/French/Hebrew proven unchanged (models
identical except `built`); the owner has approved the look on a pilot.

### Owner decisions (2026-12-13, bootstrap/orient chat)
- Letter sounds go in a "Reading Korean" overview before the word pages, the
  Hebrew way (`korean/script.toml`, existing `Script` schema and template
  section). No per-letter boxes: letters cluster in entries 1-4 (entry 2 brings
  8 new letters, entry 4 brings 13) and boxes would bury those pages.
- Sound-change rules get a box, styled like the grammar concept box but
  labelled as a sound rule (e.g. "Sound"), on the first entry where the rule
  occurs in the headword or any sentence. Detection stops after entry 50
  (owner: "here we could assume we have seen all combos"); make the cut-off a
  setting, not a hard-coded 50.
- Re-processing must be cheap when sentences are added: placement is computed
  deterministically at render time by `tools.pdf` (no LLM, nothing stored in
  the entry JSON), so a plain re-render moves boxes. The render prints which
  rule landed on which entry and which rules never fired before the cut-off.
- The owner said the idea may turn out bad and be rolled back: keep it one
  hub branch/PR plus one Korean re-render, easy to revert.

### Requirements
- Hand-written reference file (proposal: `korean/sounds.toml`, or a section of
  `korean/script.toml`): ~15-20 rules, each with an id, an English title and a
  short explanation. Candidates: ㅇ silent at syllable start vs "ng" at the end;
  final-consonant neutralisation (ㅅ/ㅆ/ㅈ/ㅊ/ㅌ/ㅎ final = t, ㄱ/ㄲ/ㅋ = k, ㅂ/ㅍ = p);
  linking (연음: final consonant moves onto a following ㅇ, 집에 -> ji-be); ㅎ
  silent between vowels/after ㄴㄹㅁㅇ (좋아, 괜찮아); aspiration (ㄱㄷㅂㅈ + ㅎ);
  tensing (경음화, 있다 -> it-tta); nasalisation (합니다 -> ham-ni-da); ㄹ as r
  between vowels vs l at the end, ㄹㄹ; ㄴ+ㄹ / ㄹ+ㄴ -> ll; plain ㄱㄷㅂㅈ voiced
  between vowels (여기 yeo-gi); double finals (ㅄ in 없어); readings of 의; 에/애
  sound the same in modern Seoul speech. The owner checks the wording.
- Detection per rule in code on jamo-decomposed Hangul, within one written word
  (no cross-word sandhi). Language-specific code belongs in `korean/` (e.g. a hook
  in `korean/wordlist.py`), with `tools/pdf.py` and `tools/book.typ` staying
  language-neutral: other books get no new model key.
- The box shows the triggering word from that entry as its example (with
  romanisation if available), so it stays correct wherever the box moves.
  Optional manual "show at entry N" override for rules spelling cannot detect
  (e.g. tensing after a future modifier, 할 거야); add only if needed.
- `tools/schema.py` loader + validation, tests in `tools/test_pdf.py` (and
  `tools/test_korean.py` for detectors), `docs/format.md` and `course/book-pdf`
  updated.
- Verify the way `course/book-pdf` "Verifying a template change" says.

## Context

### Prototype findings (orient chat, 2026-12-13)

A throwaway scan of entries 1-50 (headword + sentences, within-word,
spelling-only detectors) found the first occurrence of rules at:
- #4 에: linking (있어, 서울에, 부산에, 밤에, 집에)
- #7 뭐: ㄶ + ㅇ, silent ㅎ (괜찮아)
- #21 그: tensing ㅆ+ㄷ (있다)
- #34 없어: double final ㅄ + linking
- #39 것: final ㅅ linking (것이에요), tensing ㅅ+ㄷ (것도)
- #46 좋아: ㅎ + ㅇ silent ㅎ
No nasalisation, aspiration or ㄴ/ㄹ lateralisation before 50 in current data.
Neutralisation (final ㅅ/ㅆ = t) and voicing between vowels need their own
detectors (not in the prototype); voicing fires at #3 여기.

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
pr: https://github.com/ehsmeng/TowerOfLLM/pull/51
branch: korean-sound-boxes

## Plan (owner approved 2026-12-13)
- `korean/script.toml` overview (Script schema): syllable blocks, consonants (ㅇ silent/ng, ㄹ r/l), vowels (에=애, readings of 의). Script table sign/example columns right-aligned only for RTL.
- `korean/sounds.toml` (new `Sounds` schema): `detect_until = 50`, ~11 rules (id, title, explanation, fixed example + translit, optional `entry` override). One override: tensing after -ㄹ modifier (할 수) on #38 수.
- Detectors `korean/sounds.py`, hook `sound_rules(word)` in `korean/wordlist.py`; tools.pdf scans headword then sentences, attaches `sounds` only to entries with a box; prints placements and never-fired rules.
- book.typ "Sound" box like the grammar box; "In this entry: <word>" with translit when the word is a course headword.
- Prototype placements: voicing #3 여기, linking #4 있어, double final + silent ㅎ #7 괜찮아, ㄹ→n #18 강릉이야, tensing + neutralisation #21 있다; none before 50: aspiration, nasalisation, ㄴㄹ→ll, palatalisation.

## Handoff (implement, 2026-12-14)
Done, on branch `korean-sound-boxes` (pushed, head da6a350):
- `korean/script.toml`: "Reading Korean" overview (Script schema): syllable blocks, 19 consonants, 21 vowels. Prints on pages 4-7. In LTR books the overview's sign/example columns are flush left (book.typ `script-table`); Hebrew is still flush right.
- `korean/sounds.toml` + `Sounds`/`SoundRule`/`load_sounds` in tools/schema.py: `detect_until = 50`, `label = "Sound"`, 12 rules (11 detected + `tensing-modifier` placed by hand on #38).
- `korean/sounds.py`: jamo detectors, `rules(text) -> [(id, word)]`, `RULES`; exposed as `sound_rules` / `SOUND_RULES` in korean/wordlist.py.
- tools/pdf.py `place_sounds`: searches entries 1..detect_until (from entry 1, whatever the book's range), headword then sentences; the box word is romanized from a course headword of that form when one exists; prints placements and never-shown rules to stderr; `sounds` key only on entries with a box. Fails loud: sounds.toml without the hook; a rule without `entry` that the hook can't return.
- book.typ `sound-box`: grammar-box style, SOUND label, fixed example "sounds like" pronunciation, "On this page: <word> · translit". Placed after the grammar boxes.
- Placements now: voicing #3 (여기), linking #4 (있어), double-finals + silent-h #7 (괜찮아), r-to-n #18 (강릉이야), final-stops + tensing #21 (있다), tensing-modifier #38 (by hand). No box: aspiration, nasalisation, double-l, palatalisation.
- Owner approved the pilot look (2026-12-14). Full book re-rendered and pushed to TowerOfLLM-Korean: 5f3d20d, 120 pages (was 114), 1.6 MB. That repo was 8 commits behind (audio only, no json changes); `--push` rebased before rendering.
- Verification: German, French and Hebrew book models were rebuilt before and after (build_model, `built` dropped) and are byte-identical. The Korean model is identical apart from `script` and `sounds`. 428 tests OK.
- Owner checked the full re-rendered PDF, wording included, and is happy with everything (2026-12-14, peer-review session). Possible follow-ups the owner raised nothing on: a different stripe colour for Sound boxes; KO_SPACE widening jamo lists in explanations.
- Rollback = revert the hub PR, then re-render the Korean book.

## Peer review
- Form: Claude `/code-review` (default effort, forked agent) on branch `korean-sound-boxes` vs `main`, head da6a350f684ab75d36445539388364c4819af9fe. It **returned** with 2 important findings, both in korean/sounds.py, and both fixed in 4e85c35:
  1. Voicing fired on ㄹ + plain consonant, so a tensed -ㄹ ending (할게 hal-kke) could become the box word. Fix: ㄹ no longer triggers voicing (the explanation, which mentions ㄹ, is still true).
  2. Final-stops fired before ㅎ or ㄴ ㅁ ㄹ (못해 mo-tae, 있는 in-neun). Fix: excluded those leads.
  Regression asserts added to test_no_false_alarms.
- Fix commit not re-reviewed by the tool; the reviewer checked it: 428 tests OK on 4e85c35; Korean book model byte-identical before and after the fix (same placements), so the pushed PDF (TowerOfLLM-Korean 5f3d20d) is still current.
- The reviewer also rebuilt German/French/Hebrew models on main and on da6a350: byte-identical; Korean differs only by script and sounds.
- Branch rebased on origin/main 64287cd and pushed (force-with-lease). Owner said they're happy with the PDF and asked to bump after the review.

## PR
```yaml
title: Add Reading Korean overview and sound-change boxes to the Korean book
author: claude
author_evidence: Implement session ran as Claude Opus 5.5 (claude-opus-5-5), attended by the owner; review fixes by the peer-review session (also Claude Opus 5.5).
head: 4e85c35b73682cefd17be92ee1374cb07082e914
base: 64287cd6a676d227eddb79b46bbf51917bbc4205
depth: deep
rationale: New schema, model key and template box plus hand-written linguistic content. The owner approved the rendered book and its wording; the code review ran on the previous head, and its two findings are fixed in the last commit.
implementation: korean/script.toml overview (existing Script schema); korean/sounds.toml rules (new Sounds schema) placed at render time by tools.pdf place_sounds using the korean sound_rules hook (jamo detectors in korean/sounds.py); book.typ sound-box; script table flush left in LTR books.
deviations: The box line reads "On this page" rather than "In this entry". 의 readings and 에/애 are in the overview, not boxes (owner agreed in plan).
limitations: Detection is by spelling within one written word; the -ㄹ modifier tensing is placed by hand, and ㄹ + plain consonant is never taken as voicing. A sentence word is romanized only when it is itself a course headword.
files:
  coga/context.md: Test count 398 -> 428.
  coga/contexts/course/book-pdf/SKILL.md: Owner decisions for Reading Korean and Sound boxes; measured Korean size.
  docs/format.md: korean/ script.toml, sounds.toml, sounds.py in the layout.
  korean/script.toml: Reading Korean overview content.
  korean/sounds.toml: Sound-change rules, detect_until, one hand placement.
  korean/sounds.py: Jamo sound-change detectors (review fixes for voicing after ㄹ and final-stops before ㅎ/ㄴ/ㅁ/ㄹ).
  korean/wordlist.py: sound_rules / SOUND_RULES hooks.
  tools/book.typ: sound-box; script table alignment by direction.
  tools/pdf.py: place_sounds and the sounds model key; docstring.
  tools/schema.py: Sounds, SoundRule, load_sounds, LanguagePaths.sounds.
  tools/test_korean.py: Detector tests (each rule, false alarms incl. review regressions, within-word).
  tools/test_pdf.py: SoundBoxes tests (placement, cut-off, earlier-book rules, failures, compile).
review:
  reviewer: claude-opus-5-5
  kind: self
  status: failed
  head: da6a350f684ab75d36445539388364c4819af9fe
  base: cc4bfecac7eb2c3f1678b3c2550a338fe4ed1e97
  detail: "/code-review at default effort in the peer-review session, same model family as the implementer, so not independent of the author. 2 important findings in korean/sounds.py, both fixed in 4e85c35 (not re-reviewed by the tool; covered by tests and a model diff)."
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 4e85c35b73682cefd17be92ee1374cb07082e914
    base: 64287cd6a676d227eddb79b46bbf51917bbc4205
    detail: Ran 428 tests, OK (skipped=1).
  - command: build_model for german, french, hebrew, korean on main and on the branch, `built` dropped, cmp
    status: passed
    head: da6a350f684ab75d36445539388364c4819af9fe
    base: 64287cd6a676d227eddb79b46bbf51917bbc4205
    detail: german, french, hebrew identical; korean differs only by script and sounds. The fix commit leaves the korean model byte-identical (checked at 4e85c35's tree) and touches only korean/ and tests.
  - command: python -m tools.pdf korean --repo ../TowerOfLLM-Korean --push
    status: passed
    head: da6a350f684ab75d36445539388364c4819af9fe
    base: cc4bfecac7eb2c3f1678b3c2550a338fe4ed1e97
    detail: "100 entries, 120 pages, pushed as TowerOfLLM-Korean 5f3d20d. Still current at 4e85c35: the model is unchanged by the fix. Owner approved the PDF."
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/korean-book-reading-korean-overview-and-sound-rule`
Recorded: 2026-12-13T23:15:52+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid YAML under ## PR: mapping values are not allowed here
      in "<unicode string>", line 46, column 98:
         ... f3d20d. Still current at 4e85c35: the model is unchanged by the  ... 
                                             ^

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/korean-book-reading-korean-overview-and-sound-rule`
Recorded: 2026-12-13T23:16:11+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/korean-book-reading-korean-overview-and-sound-rule`
Recorded: 2026-12-13T23:16:19+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
