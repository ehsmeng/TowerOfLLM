---
title: 'Extend Korean to 250 words: content, book PDF, and audio'
status: in_progress
owner: ehsmeng
agent: claude
contexts:
- korean/word-list
- korean/content-generation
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
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
step: 3 (finalize)
---

## Description

Extend the Korean course in `TowerOfLLM-Korean` from 100 to 250 words, as
was done for Spanish and Hebrew (owner request, 2026-12-21):
1. Example sentences and grammar for entries 101-250.
2. One book, "The First 250 Korean Words", that replaces the 1-100 PDF.
3. mp3s for entries 101-250, each with its `json/timings/` file, recorded
   with the existing Korean voices and recipe.

The word list and learning order are final. Do not change `words.json` or
`korean/order.txt` (memory: word lists are final). Entries 1-100 stay as they
are, apart from what the known-words rule or a real error forces. Make no
such change during build: list each proposed change in the owner-review
brief, and apply it in finalize only if the owner approves.

Done means: the course repo holds 250 entries, 250 mp3s with 250 timings
files, and `first 250 korean words.pdf` (the 100-word PDF removed), all
pushed with an updated README. Checker, validator and `check-push` are clean.
The hub PR is merged with tests passing.

### Out of scope
- The Korean verb appendix (owner, 2026-12-21: leave it out for now).
- Extra sentences from the 흙 set in `TestTyska`: that repo is gone, so
  ignore it (owner, 2026-12-21).

### Steps under `build/agent-then-review`
- **build**
  1. Generate 101-250 with Opus 5.5, as in `korean/content-generation`
     (`python -m tools.generate korean --repo ../TowerOfLLM-Korean --from 101
     --to 250 --model claude-opus-5-5`; the default model is Sonnet, so pass
     `--model`). This is a long run that
     spends API credit, so commit in the course repo locally at checkpoints
     (do not push) and add a progress line per checkpoint to the blackboard.
     Then repair in the documented order: grain, flags (repeat until nothing
     is flagged), audit, notes. Reject the known hunspell false positives
     (polite 요 on non-verbs, vocatives). Record the cost per pass on the
     blackboard (1-100 cost about $8.2, $0.65 per 10 words).
  2. Expect new ending fragments and homographs in 101-250 that Kiwi cannot
     split out (see "Splitting limits"). Give them only meanings Kiwi
     produces as a separate form, and list each one for the owner. Cast names
     stay the six vowel-final names. If a consonant-final name or 씨 now
     appears in the word list, note it but do not change the cast.
  3. Run `tools.checker` and `tools.schema validate` until both are clean.
     Check that both registers are well represented in 101-250.
  4. In the hub `korean/language.toml`, change the `[[books]]` entry to
     `id = "1-250"`, title "The First 250 Korean Words", file
     `first 250 korean words`, `last = 250`, and update the comments that say
     100. Check `korean/sounds.toml` (the "Sound" boxes): whether
     `detect_until` (50) or an `entry =` override (38) should change for
     101-250. New sentences can move a box; a re-render is enough. Render the PDF
     locally. Commit in the course repo locally, but do not push.
  5. Write a short owner-review brief on the blackboard: counts (entries,
     sentences, casual/polite, ahead sentences, concepts), the remaining
     hunspell flags, splitting decisions, a sample of entries worth reading,
     and the PDF path. The owner does not read Korean, so point out anything
     the owner can judge without reading it (English, layout, notes).
- **review**: the owner reads the new content and the PDF, and approves or
  writes feedback.
- **finalize**
  1. Apply the feedback (repair where possible) and re-render the PDF.
  2. Push the course repo: entries 101-250, the new PDF, `git rm` of
     `first 100 korean words.pdf`, and a README update (250 words).
  3. In `tools/audio.py`, raise the Korean entry in `TEMPO` from
     `(100, 0.9)` to `(250, 0.9)`, as Hebrew and Spanish did. Add any new
     lines only a woman would say to `korean/female.txt`. Then record audio
     for 101-250 detached, with checkpoint pushes, with the two FLEURS voices
     and settings from `course/audio`. Every mp3 is committed with its
     `json/timings/` file. Record the PID, log path and status command on the
     blackboard. `tools/audio.py` writes the fallback lines to `REVIEW.md`
     in the run's log directory; give the owner its path and contents.
  4. Land the hub changes (`korean/language.toml`, `tools/audio.py`,
     `korean/female.txt`, any `tools/` or context edits) on a branch and PR.
     Tests must pass (`.venv-tools/bin/python -m unittest discover tools`).
  5. Update `korean/content-generation` (cost and counts for 101-250, the
     open list), `course/audio` if anything changed, the repo brief
     `coga/context.md` (Korean = 250 words, PDF and audio published) and the
     hub `README.md` line "Korean (100 words)".
  6. Finish with `coga mark done` only when all of these hold: 250 entries,
     250 mp3s and timings pushed, `check-push` clean, PDF pushed, and the hub
     PR merged.

## Context

- Spanish 200→250 and Hebrew 200→250 were done in orient sessions on
  2026-12-18 and 2026-12-19 with this same shape. Hebrew 100→200 is the
  closest ticket to mirror:
  `hebrew/extend-hebrew-to-200-words-content-book-pdf-and-au`.
- Prior Korean tickets: `korean/generate-korean-content-for-entries-1-100`,
  `korean/render-the-korean-1-100-book-pdf`,
  `korean/record-korean-audio-for-entries-1-100`,
  `korean/korean-book-reading-korean-overview-and-sound-rule`.
- Course repo state at ticket creation: HEAD 4830bf1 "Audio: re-record the
  words held by the timings check, with their timings; README lists
  json/timings". It has 100 entries, 100 mp3s, and `first 100 korean words.pdf`.
- Owner decision (2026-12-14): a Korean entry may have more than 10 example
  sentences. Richer is better, so the reader gets a feel for the word.
- Audio comes after the owner review, as for 1-100: the owner hears 101-250
  only after it is pushed. The hub PR is merged by the owner. If the
  recording is finished and only the merge is left, ask the owner to merge.
- `german/content-generation` is attached because `korean/content-generation`
  takes its shared setup (API key, model and effort, reviewer limits,
  resumable runs, repair order) from there.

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

## Dev
branch: korean/extend-to-250
pr: https://github.com/ehsmeng/TowerOfLLM/pull/64

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Build progress

- Generation 101-250 started 2026-12-21 08:12, detached, PID 711443, Opus 5.5 high, local commits per batch (no push).
  Out: `cache/korean-101-250/generate.out`; API log: `cache/generate/korean-20261221-081218-claude-opus-5-5.jsonl`.
  Status: `tail cache/korean-101-250/generate.out; git -C ../TowerOfLLM-Korean log --oneline -3`.
  Resume after a stop: rerun the same command (finished batches are skipped).
- Word-list notes for the brief: 씨 is #105 (cast unchanged, per ticket). Likely ending fragments: 죠 111, 어 126, 엔 153, 데 155, 적 179, 시 241.

### Checkpoints
- All 15 batches 101-250 committed locally (a796917 .. a9ab4eb, not pushed); run exited 0, 0 items dropped.
  1,481 sentences, 111 new concepts; generate cost $9.12 ($0.61 per 10 words). 22 texts flagged by the Korean check (171-180: 10), for repair flags.
- Repair 2026-12-21 (Opus 5.5 high), 101-250: grain $0.32 (111 concepts, nothing to merge/delete);
  flags $0.88 (82 items: fix 54, drop 2, reject 26, keep 0); flags again $0 (0 flagged);
  audit $0.48 (14 audited, 8 additions); flags again $0 (0); notes $0.31 (17 items: fix 16, reject 1).
  Repair total $1.99. Generate + repair = $11.11 ($0.74 per 10 words; 1-100 was $0.82).
- Checker 0 problems, validator 0 errors (1..250). Entries 1-100 and their concepts are byte-unchanged (git diff vs 4830bf1).
- Hub `korean/language.toml` changed to book 1-250: committed d0c21b5 on local branch `korean/extend-to-250` (not pushed), so main stays clean.
  Finalize: add TEMPO/female.txt/context edits on that branch, push it and open the PR.
- PDF rendered and committed locally: ef70a1d "Book: The First 250 Korean Words". `first 100 korean words.pdf` still in the repo (git rm in finalize).
- Course repo: 31 local commits on top of 4830bf1 (a796917 .. ef70a1d), nothing pushed.

## Owner-review brief

**What to open:** `../TowerOfLLM-Korean/first 250 korean words.pdf` (284 pages, 3.7 MB; was 120 pages for 1-100).
New words start on PDF page 117 (entry 101 그래서). Example: entry 105 씨 on PDF page 121 (printed 113).

**Counts, 101-250:** 150 entries, 242 meanings, 1,494 sentences (avg 10 per entry), 944 casual / 550 polite
(37% polite; 1-100 was 29%), 13 ahead sentences, 111 new grammar concepts, translit on all 150.
No review comments and no REVIEW notes left. Whole book: 2,471 sentences, 196 concepts.

**Hunspell flags:** 0 left. 26 flags rejected as false positives, all correct particle stacks or colloquial forms
hunspell doesn't know: 잠깐만요 (x4), 너뿐이야/둘뿐이야/... (뿐 attached to a noun, x9), 뭘요 (x2), 정말요, 저보고 (x2),
오늘처럼만, 친구들이지, 아직이에요; plus 5 rejected reviewer comments that only asked for metadata/notes.
Dropped 2: 129 '그것을 다시 해 봐.' (stiff), 163 '여기 몇 사람 있어요.' (unnatural; needs 명).

**Splitting decisions (ending fragments / homographs):** each entry got only meanings Kiwi produces as a separate form.
- 데 (155): only "place, spot" (좋은 데); NOT the -는데 connector (Kiwi keeps 있는데 whole).
- 시 (241): o'clock, poem, city; no honorific -시- meaning.
- 어 (126): interjection only (yeah; oh, huh), not the -어 ending.
- 죠 (111) / 이죠 (147) / 이지 (158): sentence endings written after a separate word (거죠, 사람이죠).
- 엔 (153) = 에 + 는; 적 (179): -ㄴ 적 있다 + enemy; 자 (145): "here, okay" + sleep; 오 (180): five + oh!;
  온 (219): came + whole; 이나 (188): or / just / any / as many as; 하지 (154), 있지 (229), 그렇지 (228), 보고 (184, incl. 나보고 "to me").
- 씨 is #105 (Mr./Ms. + seed). Cast unchanged (six vowel-final names); 씨 now lets polite sentences name people (지수 씨).
  No consonant-final name entered the list.

**Owner decision (2026-12-21, orient session):** item 1 approved: set `detect_until = 250` in
`korean/sounds.toml` (on hub branch korean/extend-to-250, update its "by entry 50" comment) and
re-render the PDF in finalize. No mp3 is affected (audio.py never reads sounds.toml).
Splitting decisions accepted as is (no -는데 / honorific -시- meanings or "not to be confused" notes;
neither has a grammar concept yet, a candidate for a later book). Rest of the review still open.

**Proposed, not applied (owner decides):**
1. `korean/sounds.toml` detect_until 50 -> 250 would add three Sound boxes now never printed: nasalisation on #65 과 (집만),
   aspiration on #76 어떻게 (headword), palatalisation on #139 같이 (headword). double-l still never shows.
   Boxes in 1-50 don't move either way (new sentences are all 101+). `entry = 38` (수) stays right.
2. No changes to entries 1-100 are needed (known-words rule cannot be broken by later entries).

**Worth reading (English, notes, layout; no Korean needed):**
- 105 씨 (PDF p.121): polite title; check the English drops "Mr./Ms." naturally ("Jisu, where are you?").
- 164 보다: audit added "seem, I guess" (있나 보다) with 2 ahead sentences. Audit additions are unreviewed (known gap): also
  105 (seed), 110, 154, 191 ("Don't just do it blindly; know what you're doing."), 206 (마음에 들어, ahead), 214 (emphatic -이라고).
- 175 위해 and 214 이라고 each have one meaning with only 1 sentence.
- 104 그녀 (translationese, accepted at word-list time): its sentences were nudged to the written style by flags.
- 201 안녕 / 238 안녕하세요, 237 고마워 / 244 고마워요: casual vs polite pairs; check the "· polite" marks read sensibly.

**Not done here (finalize):** push, git rm of the 100-word PDF, README, TEMPO 250, female.txt, audio, hub PR, contexts

## Finalize

- Owner feedback applied: `korean/sounds.toml` detect_until 250 (hub 056f863); PDF re-rendered (e040a31):
  284 pages, new Sound boxes nasalisation #65, aspiration #76, palatalisation #139; double-l never shows.
- Course repo pushed 2026-12-21 (HEAD 025e97d): entries 101-250, new PDF, `git rm` of the 100-word PDF, README.
  Checker 0, validator 0, `check-push` OK before the push.
- Hub PR #64 merged by the owner 2026-12-21 21:06 (tests 489 OK; tempo test moved to 250): language.toml, sounds.toml, TEMPO ko (250, 0.9),
  female.txt comment (scan of 101-250: no line only a woman would say; run.log "0 female-voice lines").
- Audio 101-250 started 2026-12-21 13:57 from hub worktree `cache/hub-korean-audio` (056f863), course worktree
  `../TowerOfLLM-Korean-audio` at origin/main 025e97d, `--push`. Job PID 717802.
  Log dir `/home/ehsmeng/TowerOfLLM-Korean-audio-logs/101-250/` (run.out, run.log, REVIEW.md at the end).
  Status: `cd cache/hub-korean-audio && /home/ehsmeng/TowerOfLLM/.venv/bin/python tools/audio.py status korean --repo ../../../TowerOfLLM-Korean-audio`
  Expected ~8-8.5 h (1-100: ~190-200 s per word). Resume: rerun the same command without --redo.
- Audio run ended 2026-12-21 23:03: 150 written, 41 with fallback lines, 32,754 s (218 s/word, 9.1 h).
  60 fallback lines (46 ko, 14 en), 12 headwords. REVIEW.md: `/home/ehsmeng/TowerOfLLM-Korean-audio-logs/101-250/REVIEW.md`,
  given to the owner to listen to. origin/main 1fd8d2a: 250 mp3s, 250 timings; status and check-push OK.
- Course README "entries, book and audio" pushed (dab1a64). Hub worktree cache/hub-korean-audio removed.
- Follow-up docs PR #65 merged by the owner 2026-12-22. Owner: all good, close the ticket.
.
