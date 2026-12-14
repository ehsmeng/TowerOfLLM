---
title: 'Extend Hebrew to 200 words: content, book PDF and audio for 101-200'
status: in_progress
owner: ehsmeng
contexts:
- hebrew/word-list
- hebrew/content-generation
- german/content-generation
- course/book-pdf
- course/audio
- course/repos
workflow:
  name: build/agent-then-review
  steps:
  - name: build
    skills: []
    assignee: agent
  - name: review
    skills: []
    assignee: owner
  - name: finalize
    skills: []
    assignee: agent
step: 3 (finalize)
agent: claude
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Extend the Hebrew course in `TowerOfLLM-Hebrew` from 100 to 200 words
(owner request, 2026-12-14; the owner was very happy with 1-100):

1. Example sentences and grammar for entries 101-200.
2. One book, "The First 200 Hebrew Words", that replaces the 1-100 PDF.
3. mp3s for entries 101-200, recorded with the existing Hebrew voice and recipe.

The word list and learning order are final. Do not change `words.json` or
`hebrew/order.txt` (memory: word lists are final). Entries 1-100 stay as they
are, apart from what the known-words rule or a real error forces; ask the
owner first.

### Steps under `build/agent-then-review`

- **build**
  1. Generate 101-200 with Opus 5.5, as in `hebrew/content-generation`
     (`tools.generate hebrew --from 101 --to 200`). Then repair in the
     documented order: grain, flags (repeat until no flags are left), audit,
     notes. Reject the known nakdan false positives. Record the cost per pass
     on the blackboard (the 1-100 total was about $10.9).
  2. Run `tools.checker` and `tools.schema validate` until both are clean.
     Then run the niqqud rerun over 101-200 and list every remaining flag for
     the owner, as in the 1-100 owner review.
  3. Regenerate the verb appendix (`verbs.json`) if new verbs enter in
     101-200, following the 1-100 verb-appendix ticket.
  4. In the hub `hebrew/language.toml`, change the `[[books]]` entry to
     `id = "1-200"`, title "The First 200 Hebrew Words", file
     `first 200 hebrew words`, `last = 200`. Update the comments that say
     100. Render the PDF locally. Commit in the course repo locally, but do
     not push.
  5. Write a short owner-review brief on the blackboard: counts (entries,
     sentences, ahead sentences, concepts), the remaining niqqud flags, a
     sample of entries worth reading, and the PDF path.
- **review**: the owner reads the new content and the PDF, and approves or
  writes feedback.
- **finalize**
  1. Apply the feedback (repair where possible) and re-render the PDF.
  2. Push the course repo: entries 101-200, the new PDF, `git rm` of
     `first 100 hebrew words.pdf`, and a README update (200 words).
  3. Record audio for 101-200 detached, with checkpoint pushes, using the
     voice and settings from `course/audio` / the 1-100 audio ticket. Record
     the PID, log path and status command on the blackboard. List fallback
     lines in `REVIEW.md`.
  4. Land the hub changes (`hebrew/language.toml`, plus any `tools/` or
     context edits) on a branch and PR. Tests must pass
     (`.venv-tools/bin/python -m unittest discover tools`).
  5. Update `hebrew/content-generation` (cost and counts for 101-200; the
     open list) and the repo brief (Hebrew = 200 words).
  6. Run `coga bump` only when all of these hold: 200 entries, 200 mp3s
     pushed, `check-push` clean, PDF pushed, and the hub PR merged.

## Context

- Prior tickets to mirror: `hebrew/generate-hebrew-content-for-entries-1-100`,
  `hebrew/owner-review-and-push-hebrew-1-100-course-content`,
  `hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`,
  `hebrew/record-hebrew-audio-for-entries-1-100`,
  `hebrew/generate-the-hebrew-verb-appendix`.
- Course repo state at ticket creation: HEAD 3bad5f3 "Book: The First 100
  Hebrew Words (100 entries)", with 100 entries and 100 mp3s.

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

## Build progress

- 2026-12-14: generate 101-200 started detached, PID 2983810, Opus 5.5,
  log `cache/run/hebrew-101-200-generate.out` (+ `cache/generate/hebrew-*.jsonl`).
  Checkpoint commits are local in ../TowerOfLLM-Hebrew (no --push). Resume:
  rerun the same command; kept entries are skipped.
- Hub (uncommitted, main working tree): `hebrew/language.toml` book -> id 1-200,
  "The First 200 Hebrew Words", file `first 200 hebrew words`, last 200.
  `tools/audio.py` TEMPO he -> (200, 0.9): owner chose 0.9x for all of book 1
  (2026-12-14); 1-100 is not re-recorded.
- Verb appendix: the PDF prints the top 20 verbs by corpus count
  (`APPENDIX_VERBS`), independent of the book range, so 101-200 does not
  change it by itself; check after generation which verbs 101-200 teach.
- generate 101-200 done: $8.27, 0 dropped; commits e4e92e2..2a4bc1f (local).

## Cost per pass (101-200, Opus 5.5, 2026-12-14)

| Pass | Cost | Result |
|---|---|---|
| generate 101-200 | $8.27 | 0 dropped |
| repair grain | $0.42 | 60 concepts, nothing to apply |
| repair flags | $0.79 | fix 16, drop 0, reject 25, re-flagged 1 |
| repair flags again | $0.02 | 1 rejected; none left |
| repair audit | $0.74 | 14 additions (5 new meanings) |
| repair flags (after audit) | $0 | no flags |
| repair notes | $0.38 | fix 4 |
| **total** | **$10.62** | (1-100: ~$10.9) |

Logs: cache/run/hebrew-*.out, cache/generate/hebrew-20261214-002257-*.jsonl, cache/repair/hebrew-*-20261214-*.jsonl.
Course repo commits (local only, not pushed): e4e92e2..3cf8848, ending with
"Book: The First 200 Hebrew Words (200 entries)". Entries 1-100 untouched
(diff vs 3bad5f3: only new entry files; grammar.json insertions only).

## Owner-review brief (build, 2026-12-14)

**Counts.** Book 1-200: 200 entries, 1,928 sentences (28 ahead), 133 concepts.
New in 101-200: 100 entries, 159 meanings, 1,013 sentences (5 ahead),
60 concepts with 178 examples, translit on all 100. No review comments
and no REVIEW notes left. Checker 0 problems, schema 0 errors.

**PDF:** `../TowerOfLLM-Hebrew/first 200 hebrew words.pdf`, 286 pages, 4.1 MB,
~4 s (1-100 book: 172 pages). Committed locally; the old
`first 100 hebrew words.pdf` is still there (git rm in finalize).

**Niqqud rerun over 101-200** (all 1,191 texts = 1,013 sentences + 178
grammar examples): 26 flagged texts, one word each (21 sentences + 5
grammar examples that repeat them).
- Known nakdan errors, keep (agent): רוֹצֶה/רוֹצָה after אֲנִי ×13
  (111, 114, 125, 126, 138, 149, 154, 161, 170, 173, 186 + 2 examples);
  עוֹשֶׂה read as עוֹשָׂה after הָיִיתָ ×2 (173); נִרְאֶה/נִרְאָה (141, present
  "he looks"); לְחַיִּים → לַחַיִּים (119 + example; the toast is לְחַיִּים);
  לִמְכוֹנִית → לַמְּכוֹנִית (139, "for a car" is indefinite, text right);
  לַיְּלָדִים → לִילָדִים (142 "for the kids", 150 + example; English is
  definite, text right).
- **Decision for the owner: הַיְלָדִים vs הַיְּלָדִים.** Entry 120 (יְלָדִים)
  writes הַיְלָדִים without the article dagesh in 3 sentences + 1 grammar
  example (plural.vowel_change); everywhere else in 1-200 the course writes
  הַיְּלָדִים / לַיְּלָדִים / מֵהַיְּלָדִים (~25 times), as the nakdan does.
  Both are attested (yod with shva may drop the dagesh, Gen 33:5), but the
  book is inconsistent. Agent recommends a hand fix of those 4 texts to
  הַיְּלָדִים (no API, no regeneration).

**Verb appendix:** not regenerated. The PDF prints the top 20 verbs by
corpus count, independent of the book range; every verb taught in 101-200
is already among them except עָזַר (143 לַעֲזוֹר) and צָרִיךְ (127, 131;
a modal adjective, like 1-100). Adding עָזַר would mean widening the appendix
(a hub change) — owner call; agent suggests leaving it.

**Worth reading** (audit additions are not checked by the reviewer, only the
nakdan): 120 יְלָדִים (the dagesh point; PDF p. 133); 147 אַחֲרֵי (new
spatial meaning "follow"); 149 בְּלִי (new "without + infinitive"); 155
עָלַיי and 159 עָלֶיךָ (new "on me/you, worn" meaning); 171 בּוֹ (new "with
it"); 173 הָיִיתָ (conditional "would"); 138 כִּי (formal "that");
135 אֵיזֶה (colloquial "some").

**Hub (uncommitted on main's working tree, PR in finalize):**
hebrew/language.toml (book 1-200), tools/audio.py TEMPO he (200, 0.9),
tools/test_audio.py; 428 tests OK.

## Dev
branch: hebrew-200-words
(local only, not pushed: hebrew/language.toml, tools/audio.py TEMPO, tools/test_audio.py; moved off main after the build session ended with them uncommitted. PR in finalize.)

## Owner decisions (review, 2026-12-14)
- Entry 120: הַיְלָדִים -> הַיְּלָדִים in its 3 sentences + the plural.vowel_change
  example (hand fix, no API). Checker 0, schema 0, nakdan now agrees on 120.
  Course repo 1e64076; PDF re-rendered a0314d1 (local, not pushed).
- Verb appendix: leave as is (top 20; עָזַר not added).
- Remaining niqqud flags in 101-200: the 22 known nakdan errors listed above, kept.
- Owner asked to push the PDF (2026-12-14): TowerOfLLM-Hebrew main pushed to a0314d1 (all 101-200 content + first 200 hebrew words.pdf). Still to do in finalize: git rm first 100 hebrew words.pdf, README (200 words), audio, hub PR.

## Finalize (2026-12-14)
- Course repo: README -> 200 words (status: audio 101-200 being recorded),
  `git rm first 100 hebrew words.pdf`; pushed d7a5db1.
- Hub branch hebrew-200-words rebased onto main (6859ee9); code worktree
  `cache/hub-hebrew-200` (TEMPO he (200, 0.9)). Don't edit tools/audio.py there while the run is up.
- Audio 101-200 started 08:36, python PID 2992735, from `cache/hub-hebrew-200`:
  `tools/audio.py run hebrew --repo ../TowerOfLLM-Hebrew-audio --range 101-200 --device cuda --asr torch --push --log-dir ../TowerOfLLM-Hebrew-audio-logs/run-101-200`
  (run.log, run.out, REVIEW.md; push every 10 words). Expect ~7 h (246 s/word on 1-100).
- Status: `.venv/bin/python tools/audio.py status hebrew --repo ../TowerOfLLM-Hebrew-audio`
- If it dies: rerun the same command (skips finished mp3s).
- Hub PR #52 (https://github.com/ehsmeng/TowerOfLLM/pull/52): language.toml, TEMPO, test, contexts
  (content-generation 101-200 cost/counts, word-list, book-pdf, audio, repo brief). 428 tests OK.
- #52 merged by the owner (90667f0).
- Still to do: audio finishes (status 200, check-push clean); README status line
  ("audio for 101-200 is being recorded" -> complete); fallback list to the owner; then bump;
  remove worktree cache/hub-hebrew-200 after the run.

## Finalize result (2026-12-14 16:50)
- Audio 101-200 done 16:04: 100 mp3s in 26,852 s (~269 s/word), last push 1a4685e. status 200/200,
  check-push clean. README "entries, audio and book" pushed (88a9845).
- Fallbacks: 60 lines in 36 words (55 Hebrew, 5 English); 3 headwords (מִדַּי 101, עִיר 172, הָיִיתָ 173).
  List for the owner: `../TowerOfLLM-Hebrew-audio-logs/run-101-200/REVIEW.md` (takes under rejected/).
- Not checked by ear: words that differ only in niqqud (Whisper can't tell them apart).
- Worktree cache/hub-hebrew-200 and local branch hebrew-200-words removed.
