---
title: Line timings for every course mp3
status: in_progress
owner: ehsmeng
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
contexts:
- course/audio
- course/repos
- course/new-language
agent: claude
---

## Description

Add per-line audio timings for every course mp3, so an app (first "German 1",
on another machine) can highlight the line being spoken and play one sentence
on tap. Each mp3 holds the headword, then each target-language sentence
followed by its English translation (`lines()` and `Engine.word()` in
`tools/audio.py`); the app needs start/end seconds for each of those lines.
Origin: a draft from the app-side agent, checked against the code on
2026-12-19 and corrected here.

Two parts, one ticket (owner, 2026-12-19):

1. **`tools/timings.py` derives timings for mp3s that already exist**, from
   the silences between lines. No re-recording. All five courses: German
   1-1000, French 1-1000, Hebrew 1-250, Korean 1-100, Spanish 1-250.
2. **`tools/audio.py` writes exact timings** when it builds an mp3, in the
   same format, so future recordings (a course growing, e.g. Korean to 250, or
   a new language) get them with no separate step.

**Compute budget: no Claude API calls.** Everything runs on this machine:
ffmpeg for silences, Whisper on the local GPU (GTX TITAN X, `--device cuda
--asr torch`, as in the audio runs) for verification. Estimated Whisper time:
German about 7 h; all five about 18-20 h, as detached resumable runs.

Done means: `json/timings/` exists and is pushed in all five course repos;
`timings.py check` passes for each; every review-list item is fixed or
explained on the blackboard; `audio.py` writes timings for new mp3s (tested);
`docs/format.md`, each course README's file list and `tools/schema.py validate`
are updated; `course/audio` and `course/new-language` say that timings are part
of recording audio; hub changes merged by PR with tests passing
(`.venv-tools/bin/python -m unittest discover tools`).

### Steps under `build/agent-then-review`

- **build**: write `tools/timings.py` + tests and the `audio.py` change; run
  part 1 on German 1-250 as the worked example (the draft's measured range);
  report aligned / Whisper-verified / review counts, time per file, and the
  smallest gap margin. Show the owner one timings file and the review list.
- **review**: owner approves the method (optionally checks a few files in the
  app).
- **finalize**: run the rest detached with `--push`, language by language,
  German first so the app can start; record PID, log path and status command
  on the blackboard; work the review list; docs, validator, contexts, PR.

## Context

### Output format

One JSON file per entry in the course repo: `json/timings/<NNNNN form>.json`,
same stem as the mp3 and entry JSON (UTF-8, NFC).

```json
{
  "schema_version": 1,
  "language": "de",
  "order": 22,
  "audio": "00022 was.mp3",
  "audio_sha256": "<sha256 of the mp3 bytes>",
  "duration": 33.150,
  "method": "silence",
  "lines": [
    {"kind": "head", "start": 0.000, "end": 0.390},
    {"kind": "target", "sentence": 0, "start": 1.940, "end": 2.840},
    {"kind": "en", "sentence": 0, "start": 3.550, "end": 4.220}
  ]
}
```

- `method`: `"silence"` (part 1) or `"generator"` (part 2).
- `start` = speech onset, `end` = speech offset, seconds on the **mp3's**
  timeline, 3 decimals; the headword's `start` may be 0.
- `sentence` = 0-based index across all meanings, in `lines()` order. If
  stable sentence ids are added to the format later, add an `id` beside it;
  don't block on that.
- `lines` has exactly 1 + 2n entries (n = sentences over all meanings), in
  playback order, sorted, no overlaps.
- `audio_sha256` ties the file to the exact mp3: a re-recorded mp3 (e.g.
  `audio.py --redo` after a contribution) needs new timings; a stale hash is an
  error for consumers.
- Validator (`tools/schema.py validate`): once a course has `json/timings/`,
  every mp3 needs a timings file with a matching hash, 1 + 2n lines, and
  monotonic times inside the duration. A course without the directory is not
  an error, so other languages keep validating.

### Part 1: `tools/timings.py`

- CLI in the style of `audio.py`: `run <lang> --repo DIR [--range 1-250]
  [--entries ...] [--redo] [--push] [--device cuda --asr torch] [--log-dir]`
  and `check <lang> --repo DIR` (hashes and structure, writes nothing). Runs
  in the audio `.venv` (it needs Whisper); the pure parts (silence parsing,
  alignment, format checks) must import without torch so the tests run in
  `.venv-tools`.
- Silences with ffmpeg `silencedetect` (draft used `noise=-45dB:d=0.15`;
  every language has the same `TARGET_DBFS`, so one threshold should do).
- **Alignment uses the text, not only gap lengths.** Expected boundaries per
  file: 1.5 s after the headword, 0.5 s after each target line, 0.9 s after
  each English line (`PAUSE`), the last one being the trailing silence at end
  of file. Inside a target line with k sentences (`sentence_tokens()` in
  `audio.py`), mp3s recorded since 2026-12-12 also have k-1 pauses of exactly
  `SENTENCE_PAUSE` (0.5 s, inserted by `spread()`), the same length as the
  target->English pause, so length alone cannot tell them apart. Whether a
  file has them depends on its recording date, not its language (German and
  French predate it; Korean, Spanish and most or all of Hebrew have them), so
  treat them as optional boundaries the alignment may absorb into the line.
  A fallback take whose sentence break was not found may lack one. Read the
  pause values from `audio.py`; don't hard-code German numbers.
- Draft evidence (German 1-250 at be04df3): gaps >= 0.5 s in order gave
  exactly 2n+1 in 247/250 (exceptions 22, 96, 168: a pause inside a
  two-sentence target line); 139 and 235 have a target->en gap of 0.94 s, so
  length thresholds are unsafe. A dynamic program aligned 250/250: choose
  2n+1 candidate gaps (>= 0.3 s) in time order maximising total gap length
  minus `0.3 * |log(line_duration / expected)|`, expected = characters x
  0.075 s (target) or x 0.06 s (en); headword gap starts before 2 s, last gap
  ends at end of file. Its scripts (`silence_probe.py`, `align_dp.py`) are on
  the app machine, not here; ask the owner to copy them if wanted, or rewrite
  (they are rough evidence code). Character rates differ by script (Hebrew
  pointed text, Hangul), so estimate them per language from the data, and
  account for the 0.9x tempo (`TEMPO`) on slowed entries.
- **Never write a guess.** No 2n+1 solution, implausible line lengths, or a
  weak margin between the chosen and the best rejected gap: write nothing,
  log it to the review list, exit non-zero at the end.
- **Verify with Whisper on each cut line** (same model per language,
  `WHISPER_MODEL`, and the `norm` / `match_ratio` / `same_sounding` helpers
  and the language's names, homophones and respellings, as `audio.py` uses).
  Each segment must transcribe to its own text; a target segment must not
  contain the English or the reverse. This is the check that matters: a
  shifted boundary can still be structurally valid. Lines below the threshold
  go to the review list. A line that was a fallback in its audio run (listed
  in that run's `review.jsonl`) is expected to fail as it did then; compare
  against that rather than flag it twice.
- Resumable: skip entries whose timings exist with a matching hash; `--redo`
  regenerates. Commit and push in batches like the audio run (`checkpoint`,
  which now takes the audio dir; generalise it rather than copy it). Long
  runs use their own worktree of the course repo, as audio does.
- Tests `tools/test_timings.py`: synthetic tones and silences of known
  lengths, including a target line with an inner pause, give exact
  boundaries; a hash mismatch and a wrong line count are rejected; one small
  real fixture if it fits.

### Part 2: `audio.py` writes timings

- In `Engine.word()` the clip lengths are known (`wav.shape[-1]` and the pause
  zeros, after `spread()` and tempo): record each line's start/end while
  building `clips`. After encoding, write the timings file with
  `method: "generator"` and the hash of the **final** mp3, atomically, and
  commit it in the same checkpoint as the mp3. Trimming the silence inside
  each clip (PAD/TAIL) is optional: boundaries only need to fall inside the
  gaps.
- Cross-check: run the part 1 alignment on the fresh mp3 and require agreement
  within 0.1 s per boundary (libmp3lame adds about 50 ms of encoder delay;
  measure it). On disagreement, log and keep the generator values.
- `--redo` replaces the timings with the mp3. A test checks they are written
  together.
- Then timings are part of every audio run: a course growing (Korean to 250)
  or a new language needs no extra step. Say so in `course/audio` and
  `course/new-language` (stage 6).

### Out of scope

- Re-recording audio; word-level timings; anything in the app repo (its
  import of `json/timings/` and hash check is a separate ticket there).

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
branch: tools/line-timings
pr: https://github.com/ehsmeng/TowerOfLLM/pull/63

## Build (2026-12-19) — what exists
Hub branch `tools/line-timings`, uncommitted: `tools/timings.py` (new), `tools/audio.py`
(writes timings, `checkpoint` generalised to (folder, suffix) pairs, `redo` deletes timings),
`tools/test_timings.py` (20 tests), fixture `tools/testdata/timings/00022 was.{mp3,entry.json,json}`
(266 KB, owner OK'd ~200 KB). Full suite: 484 tests OK in `.venv-tools`.
Worked example: German 1-250 in scratch worktree `../TowerOfLLM-German-timings` (detached at
origin/main 0ea6402, nothing committed, nothing pushed), logs `../TowerOfLLM-German-timings-logs/build-1-250/`
(run.log, progress.jsonl, review.jsonl, REVIEW.md; first strict pass kept as review-strict.*).

## Decisions (with reasons)
- Timeline: ffmpeg decodes libmp3lame's encoder delay away via the LAME header; a 1.000 s tone
  encodes and decodes at 1.000042 s. So mp3 time = wav sample time, and no offset constant is needed.
  (The "50 ms" is the stream start pts, 0.046 s.) A player that ignores the LAME header would be ~46 ms late.
- Expected line length = base + chars × rate, not chars alone: the chars-only fit refused 6 files with
  short lines ("Ich?" 0.42 s = 3.75× expected). Fitted by `timings.py rates` on files whose ≥0.45 s
  gaps give exactly 1+2n lines (German: 977/1000): target 0.165 s + 0.072 s/char, en 0.258 + 0.0428.
  Other languages: run `rates` before their run and add a row to RATES (DEFAULT_RATES otherwise).
- Margin = best score minus best with any one chosen gap forbidden; refuse below 0.15. German 1-250:
  250/250 aligned, 211 unique (no alternative at all), smallest margin 0.216 (00096 hatte).
- Whisper verdict per line: exact (audio.py rules), or "near" (heard within ±1 word, ≥0.75 char
  similarity, and no word of a neighbouring line that is not in its own). Reason: a misplaced
  boundary moves a whole stretch of speech between lines; mishearings keep the shape. The strict
  pass held 133/250, all mishearings ("Er geht jetzt." → "Wer geht jetzt?").
- Headword: Whisper cannot judge a bare short word (91 strict fails: "hat" → "Hutt"). It is heard
  together with the first sentence across the 1.5 s pause, which the aligner cannot misplace.
- Fallbacks: `--fallbacks` takes the audio runs' review.jsonl; German = `../TowerOfLLM-audio-logs/review.jsonl`
  + `../TowerOfLLM-audio-b-logs/review.jsonl` (310 lines). 13 fallback lines in 1-250 failed again as expected.
- Part 2: `Engine.word` records each clip's first/last sample above -45 dBFS (the silence
  threshold) + pause lengths; `timings.write_generator` writes the file BEFORE the mp3's atomic
  rename (a crash in between leaves no mp3, so the word is redone), then cross-checks with the
  aligner and only logs if > 0.1 s off. Real test: re-recorded 00022 was in the scratch worktree:
  generator vs silence max 0.040 s, `check` OK; then the published mp3 was restored.

## German 1-250 result
- 237 written, 13 held; 96 lines in 71 files passed as "near". 8.1 s per file (Whisper small, GPU),
  ~34 min for 250 → German 251-1000 ≈ 1.7 h, all five courses (~2,850 files; he/ko/es use
  large-v3-turbo, slower) roughly 6-9 h instead of the ticket's 18-20 h.
- Held (REVIEW.md): 00003 du, 00020 ihr, 00021 Sie, 00040 in, 00073 immer, 00075 mehr, 00088 will,
  00099 können, 00135 mal, 00136 habt, 00143 drei, 00163 Mann, 00247 zurück.
  Second opinion, large-v3-turbo on the same clips: 9 heard right (Du, Wie immer, Immer mehr,
  Er will mehr, Wir können das, Mal sehen, Habt…, Drei…, Zurück…, Mann, war…); still off:
  00020 ihr ("Ihr?" → "Je.", "Ihr hier?" → "Hier hier."), 00021 Sie (head heard "C."),
  00040 in (head not heard). These look like the recordings, not the cuts: listen.
  00163 Mann was a false "neighbour" hit: the English line has "man" too.

## Owner answers (finalize, 2026-12-19)
1. "Near" Whisper matches are accepted.
2. Verification keeps each language's audio-run model (`WHISPER_MODEL`: small for de/fr), not turbo.
   So the 13 German holds stay held.
3. Held files are re-recorded with `audio.py run --entries … --redo`, which writes generator
   timings with the new mp3 (same seeds, so unchanged lines come out the same; German/French
   two-sentence lines gain `SENTENCE_PAUSE`).

## Finalize runs (started 2026-12-19 16:40)
- Rates measured with `timings.py rates` and committed (344eb18): fr 943/1000, he 250/250,
  ko 88/100, es 231/250 files unambiguous.
- Hub code runs from worktree `~/TowerOfLLM-timings-run` (detached at 344eb18); don't edit it.
- Course worktrees `~/TowerOfLLM-<Lang>-timings` (detached, push HEAD:main via checkpoint).
- Chain `~/TowerOfLLM-timings-logs/chain.sh` (PID 230033) runs de 1-1000, fr 1-1000, he 1-250,
  ko 1-100, es 1-250 one after another with `--push`; output `~/TowerOfLLM-timings-logs/chain.out`.
  Per language: `~/TowerOfLLM-<Lang>-timings-logs/run-<range>/{run.log,REVIEW.md,review.jsonl}`.
- Status: `tail ~/TowerOfLLM-timings-logs/chain.out; pgrep -af timings.py`.
- Fallback lists: de audio-logs + audio-b-logs; he trial3 + run-* + fix-*; ko audio-logs +
  release-20261214; es top + 201-250. French audio logs are not on this host: none.
- Next: after each language, re-record its holds with audio.py `--redo` (one GPU job at a time),
  then `timings.py check`; then docs, validator, contexts, PR.

## German holds re-recorded (2026-12-19 16:45-17:38)
- 13 words re-recorded with `audio.py run --entries 3,20,21,40,73,75,88,99,135,136,143,163,247 --redo`
  into `~/TowerOfLLM-German` (main checkout, uncommitted, not pushed); log
  `~/TowerOfLLM-German-timings-logs/rerecord-holds-1/` (REVIEW.md: fallbacks in 00020 ihr x2,
  00073 immer, 00247 zurück). `timings.py check` on them: 13 OK (generator).
- Takes did NOT reproduce: lengths changed by up to 1.8 s. Owner (2026-12-19): push re-records
  now, listen later; applies to every later batch too. Pushed as German 729e7a0.
  To listen: each re-record log dir's REVIEW.md plus the re-recorded words themselves.
  Owner (2026-12-19, later): "consider everything ok" — review-list items and re-records are
  accepted without listening; held files are just re-recorded and pushed. All five languages continue.
  `~/TowerOfLLM-German` still holds the uncommitted README timings line (commit when German is done).
- German timings run: 16 held so far, incl. the 13 above (run-1-1000/run.log, REVIEW.md at the end).

## Done (2026-12-20 23:27)
- All five courses have json/timings/ pushed, with README file lists. `timings.py check` and
  `schema validate`: de 1000, fr 1000, he 250, ko 100, es 250 OK, 0 errors.
- Re-recorded (generator timings, new takes, owner accepts without listening): de 30, fr 120
  (f884c0d), he 94 (5954101), ko 27 (4830bf1), es 17 (6bbe1b4). Logs: `~/TowerOfLLM-<Lang>-timings-logs/`.
- Hub PR #63 merged (d2f285e). Scratch worktrees removed; logs kept.

## Status 2026-12-20 08:00
- German DONE: 733 silence + 30 re-recorded (generator); pushed 729e7a0, 8513946 (with README).
  `timings.py check` 1000 OK; `schema validate` 0 errors.
- Chain ended 01:08. Held: fr 120 (100 whisper, 20 alignment), he 94, ko 27, es 17 (all whisper,
  short-line mishearings). Written and pushed: fr 880, he 156, ko 73, es 233.
- Owner (2026-12-20): re-record all 258 held words.
- Re-record chain `~/TowerOfLLM-timings-logs/rerecord.sh` (PID 382174), output
  `~/TowerOfLLM-timings-logs/rerecord.out`: fr as 2 parallel jobs (logs
  `~/TowerOfLLM-French-timings-logs/rerecord-{a,b}`), then he, ko, es one at a time (turbo:
  one job); runs in the main course checkouts without --push, then commits audio + timings +
  README and pushes per language, then `timings.py check`. Est. ~14 h (done ~22:00).
- PR #63 open (hub branch). Remaining after the chain: `schema validate` per course, merge, mark done.

## For the owner to judge (review step, answered above)
1. Method: silence DP + Whisper exact/near; is "near" acceptable?
2. Whisper model for verification: use large-v3-turbo for every language (resolves 9 of 13 German holds;
   ~2× slower) instead of WHISPER_MODEL (small for de/fr)? The ticket said same model; my proposal: turbo.
3. The 4 remaining German holds: listen to 00020 ihr, 00021 Sie, 00040 in; then write their
   timings by hand-checked alignment (the DP's spans are in review.jsonl) or re-record.
4. Sample file: `tools/testdata/timings/00022 was.json`.
