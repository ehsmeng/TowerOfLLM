---
title: Record Spanish audio for entries 1-200
status: in_progress
owner: ehsmeng
contexts:
- course/audio
- spanish/content-generation
- spanish/word-list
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
---

## Description

Record the Spanish audio for entries 1-200 in `TowerOfLLM-Spanish` with
`tools/audio.py` (Chatterbox Multilingual; the pinned `.venv` lists `es`). The
owner works in three stages: pick the voice, judge a trial of the first 10
words, and only when happy with that, have the rest recorded.

Done means: the owner picked the voice by ear and `tools/ref_es.wav` exists with
its licence-clean source recorded; the owner approved the 10-word trial; all 200
entries have a matching pushed mp3 in `audio/`, every line Whisper-checked; the
fallback lines are in `REVIEW.md` for the owner; the hub changes are merged by
PR with passing tests
(`.venv-tools/bin/python -m unittest discover tools`), other languages
unaffected.

### Steps under `build/agent-then-review`

- **build**
  1. **Voice candidates.** Render 3-5 candidates through Chatterbox, all
     speaking the same short test (see Context), so the owner judges the real
     output. Record each clip's source and licence URL on the blackboard.
     **Gate:** the owner picks before anything else is recorded.
  2. **Adapt `tools/audio.py` for `es`**, with tests in `tools/test_audio.py`
     (see Context).
  3. **10-word trial** (`--range 1-10`, 132 lines), in a worktree of the course
     repo. Do not push these mp3s before the owner approves them. On the
     blackboard: time per word, tries per line, fallback lines, and what to
     listen for.
- **review**: the owner listens to the 10 mp3s and approves or writes feedback.
- **finalize**: apply the feedback; if the recipe changed, re-record 1-10 and let
  the owner listen again. Once approved, run 11-200 detached and resumable with
  `--push`; record PID, log path and status command on the blackboard. Finish
  only when `status` shows 200 mp3s, `check-push` is clean, the owner has been
  given `REVIEW.md` and its fixes are in, and the hub PR is merged. Add the
  Spanish voice and lessons to `course/audio`, and update the "no audio yet"
  line in the repo context.

## Context

### Voice: Castilian, and licence first

- The owner chose Spain Spanish with a Castilian voice (`spanish/word-list`):
  c/z as in "think", distinct from s.
- The reference clip must be republishable under CC BY 4.0 (`course/audio`).
  Read the licence at the official source first; do not show the owner a
  candidate whose licence is unclear, and never clone an identifiable person
  without consent.
- Leads, from memory and unconfirmed: Piper `es_ES` voices (davefx, sharvard,
  carlfm), checking both the dataset licence and the voice each was fine-tuned
  from; Common Voice Spanish filtered to Spain accents (CC0, needs a Mozilla
  Data Collective account). Include Chatterbox's default voice as a baseline.
- Google FLEURS, used for Hebrew and Korean, has Spanish only as `es_419`
  (Latin American), so it is probably unsuitable.
- Voice test text: a question and answer, a sentence with c/z next to s
  ("gracias", "ciudad", "veces"), one with j/ll/rr, a number, and a few bare
  short headwords. Entries 1-10 contain almost no c/z (2 sentences), so the
  trial will not reveal a wrong accent: settle it here.
- English lines keep Chatterbox's default voice.

### Spanish points in `tools/audio.py`

- Add `es` to `CARRIER` (a noun phrase, e.g. "La palabra: "), `TARGET_DBFS`,
  `PAUSE`, and `number_words` / `spell_symbols`. No course sentence contains
  digits, but Whisper may write number words as digits.
- `TEMPO`: proposal 0.9x for 1-200, as for book 1 in French, Hebrew and Korean.
  The owner confirms by ear in the trial.
- Whisper: start with `small` (good enough for French); use `large-v3-turbo` if
  it mishears. The larger model limits the GPU to one job.
- Accent pairs sound the same: él/el, sí/si, tú/tu, qué/que, cómo/como, más/mas,
  sé/se, mí/mi, dónde/donde, cuándo/cuando, quién/quien, cuál/cual, plus a/ha
  and haber/a ver. Put only true homophones in `spanish/homophones.txt`;
  está/esta and similar stress pairs are not homophones.
- 33 lines are two-speaker dialogues with dashes ("—¿Está Nuria? —No."). Check
  that the dash is not spoken and that the 500 ms `SENTENCE_PAUSE` applies.
- Whisper cannot confirm the accent (c/z against s) or a swallowed sound; only
  listening does. Bare headwords such as a, y, o, ha need the owner's ear.

### Size

200 entries, 2,128 sentences, 4,456 lines. Earlier runs took about 190-280 s per
word, so expect roughly 10-16 hours for the full run and under an hour for the
trial.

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

## Progress

- Step 1 done: the owner picked **C, sharvard-f** (2026-12-15); installed as `tools/ref_es.wav`.
- Step 2 done: `es` in `tools/audio.py`, tests, `spanish/homophones.txt`, `spanish/spelling.txt`, committed and
  pushed on hub branch `spanish-audio` (main merged in; 464 tests OK). No PR yet.
- Step 3 done: the owner **approved the 1-10 trial unchanged** (2026-12-15, asked in the finalize session):
  voice, 0.9x, levels and pauses stay. Pushed to TowerOfLLM-Spanish as be7048e.
- **11-200 recorded** (finished 2026-12-16 11:00, no errors): 200 mp3s, names match the 200 entries, all pushed
  (TowerOfLLM-Spanish 7ab306f), `check-push` OK. 20 fallback lines in 15 words.
- Docs done: voice and lessons in `course/audio`, repo context (both on `spanish-audio`, pushed); course README
  updated and pushed with the Sharvard credit.
- The owner approved the recordings 1-200, fallback lines included (2026-12-16, "All is good"); nothing re-recorded.
- Finished 2026-12-16: PR #58 merged (30d974a), 464 tests OK on main, both worktrees removed. Logs and rejected takes
  stay in `~/TowerOfLLM-Spanish-audio-logs`.

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/58
branch: spanish-audio

## PR

```yaml
title: Add Spanish to the audio tool and document the 1-200 recording
author: claude
author_evidence: Build and finalize sessions ran in Claude Code on claude-opus-5-5.
head: d4bd75acc00ba3b1cafd5f506f70468c018575ba
base: dc05e85ec73815301b184cdc79f7ba277d328af1
depth: skim
rationale: Adds one language behind per-language settings. The full 200-entry run used this code and the owner approved the result by ear.
implementation: Adds the Spanish voice reference, carrier phrase, levels, pauses, 0.9x tempo, number and symbol spelling, syllable count and Whisper model to tools/audio.py, plus homophone and spelling lists, and documents the voice and the lessons of the run.
deviations: Whisper large-v3-turbo instead of the small model the ticket suggested starting with, because small failed correct sentences in the trial.
limitations: 20 of 4,456 lines never passed the Whisper check and ship as their best take; the owner heard them and accepted them. Whisper cannot check c/z against s.
files:
  coga/context.md: Spanish audio status and test count.
  coga/contexts/course/audio/SKILL.md: Spanish voice decision, licence and lessons from the run.
  spanish/homophones.txt: Words Whisper cannot tell apart by sound.
  spanish/spelling.txt: Older accents and the name Zach as heard.
  tools/audio.py: Spanish recipe and checks.
  tools/ref_es.wav: Reference voice, Sharvard corpus female talker, CC BY 3.0.
  tools/test_audio.py: Tests for the Spanish rules.
review:
  reviewer: claude
  kind: self
  status: passed
  head: d4bd75acc00ba3b1cafd5f506f70468c018575ba
  base: dc05e85ec73815301b184cdc79f7ba277d328af1
  detail: Read the tools/audio.py and spanish/ diff in the finalize session; every new branch is limited to Spanish. Same agent type as the author, no independent review.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: d4bd75acc00ba3b1cafd5f506f70468c018575ba
    base: dc05e85ec73815301b184cdc79f7ba277d328af1
    detail: 464 tests, OK (1 skipped).
  - command: re-recording a German, French, Hebrew or Korean word and comparing it
    status: not-run
    detail: The changes outside Spanish settings are limited to Spanish by language code, checked by reading.
```

## Trial results (1-10, 132 lines)

| | Whisper small (trial 1) | large-v3-turbo (trial 2, kept) |
|---|---|---|
| tries | 241 (1.83 per line) | 197 (1.49 per line) |
| time per word | 119 s | 117 s |
| fallback lines | 4 | 0 |

Trial 1 is kept in `~/TowerOfLLM-Spanish-audio-logs/trial1-small/`.

For the owner to judge by ear:
- Headwords: `en` (Whisper heard the cut clip alone as "N") and `no`, `yo`, `él`, `aquí`, `está`, which were cut
  from a doubled take. Clipped or doubled?
- `María está.` runs together ("Mariestá") in natural speech: acceptable for beginners?
- `Zach` is said "Sac"; the check accepts that (`spanish/spelling.txt`).
- Speed (0.9x), and the Spanish level against the English: Spanish is set 3 dB louder, a German setting.
- 1-10 hold almost no c/z, so the accent was settled in the voice test, not here.

## Recipe decisions (2026-12-15)

- Whisper `large-v3-turbo`. `small` was as good on bare headwords but failed whole sentences ("esta" for "está",
  "Estás André" for "Está Sandra"): of 16 such rejected takes turbo heard 10 cleanly, small none.
- Carrier "La palabra: ". With `small`, 24 short headwords x 2 takes: 44/48 heard right once the
  opening "La" may be missing (Whisper drops it; it is cut away anyway: `CARRIER_ARTICLE`), 31/48 without
  that rule. "La palabra es:" 40, "Palabra:" 31; turbo 43 with the same rule. Data: `cache/voice-es/carrier.out`.
- 0.9x for 1-200; levels and pauses are German's until judged by ear.
- `syllables` has a Spanish rule: the French one drops a final -e, so "este" counted as one syllable.
- c/z and s are not listed as homophones, so "vez" heard as "ves" fails the check and may end as a fallback
  even when it is said correctly: listen, don't loosen.

## Voice candidates (2026-12-15)

Files in `cache/voice-es/out/`: `<cand>-test.mp3` (Chatterbox output) and `<cand>-ref.mp3` (the human
clip). Scripts: `cache/voice-es/candidates.py`, `accent.py`. Normal speed, not yet 0.9x.

| Candidate | Source and licence (read at the source) | "caza" takes with a clear th |
|---|---|---|
| A-default | Chatterbox built-in voice, MIT | 0 of 6 |
| B-sharvard-m | Sharvard corpus, unnamed male peninsular talker, CC BY 3.0 | 3 of 6 |
| C-sharvard-f | Sharvard corpus, unnamed female peninsular talker, CC BY 3.0 | 6 of 6 |
| D-dave | OHF-Voice voice-datasets `es_ES-dave`, CC0, 0000000042.webm | 0 of 6 |

- Sharvard: https://datashare.ed.ac.uk/handle/10283/574 (doi 10.7488/ds/75), `dc.rights` = "Creative
  Commons Attribution 3.0 Unported"; credit Aubanel, García Lecumberri, Cooke (2014). Real recordings,
  not the Piper copies: s010 + s008 + s007 + s003 joined with 0.25 s gaps.
- dave: https://github.com/OHF-Voice/voice-datasets (README: CC0).
- Accent test: hiss level (3.5-11 kHz vs the vowel peak) of "Esta casa/caza es buena.", 6 takes each.
  Median s minus z: A 2.8 dB, B 7.7, C 17.4, D -2.2. Real talkers: male 11.3, female 15.4. Whisper writes
  "casa" for both, so it cannot check this.
- Not offered: Piper carlfm (origin of the recordings unclear), MLS voices (LibriVox readers, identifiable,
  no consent to cloning), FLEURS es_419 (Latin American). Common Voice not tried (needs an account).
- Seen on the way: Chatterbox repeats very short two-sentence lines ("La casa. La caza." came out three
  times); Whisper large-v3-turbo writes numbers as digits ("Son las 5 y 10"), ha as "A", and often drops
  "La" from the carrier.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `spanish/record-spanish-audio-for-entries-1-200`
Recorded: 2026-12-16T15:06:41+00:00

    Recorded worktree '~/TowerOfLLM-spanish-hub' does not exist. If the recorded path has a trailing repository note, delimit the path with backticks (for example: worktree: `/path` (other repo)), or put the note on a separate line. A sandbox clone under /tmp does not survive a reboot: if the branch was pushed, fetch it into this checkout and drop the `worktree:` line; otherwise `coga block` the ticket.
