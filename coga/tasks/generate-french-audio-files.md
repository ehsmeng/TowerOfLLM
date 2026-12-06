---
title: Generate French audio files
status: in_progress
owner: ehsmeng
contexts:
- course/audio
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
agent: claude
step: 1 (build)
---

## Description

Generate one mp3 per French word entry for book 1 (forms 1–1,000), in the same
format as the German course: the headword, then each French sentence followed
by its English translation. Output is `audio/<stem>.mp3` in the
`TowerOfLLM-French` course repo, with the same stem as the entry JSON. The
French content and PDF are finished, so audio is the last missing output.

The English lines keep the American voice used in the German audio. That is
Chatterbox's default voice, which `tools/audio.py` already uses for every
`en` line, so nothing changes there. The French voice and the other
parameters are not settled: they are sorted out on a 25-word trial
(`--range 1-25`) before the full run.

Done means every entry in `TowerOfLLM-French/json/entries/` (1,000 files) has
a matching, pushed mp3 in `audio/`, every line was Whisper-checked, the lines
that fell back to a best take are listed for the owner in `REVIEW.md` in the
log dir, and the hub's `tools/` changes are committed with passing tests
(`python3 -m unittest discover tools`, which must still pass for German).

### Steps under `build/agent-then-review`

- **build**
  1. Make a few candidate French reference clips (e.g. Piper French voices,
     male and female, about 6 s each, as `ref_de.wav` was made) and have the
     owner pick one. It becomes `tools/ref_fr.wav`. Record on the blackboard
     how the chosen clip was made and its source voice's licence.
  2. Adapt `tools/audio.py` for French (see Context), with tests.
  3. Run the 25-word trial, detached, with checkpoint pushes to the course
     repo. Write on the blackboard: timing per word, attempts per line, the
     failed and fallback lines, and the points the owner should judge by ear
     (French voice, French vs. English loudness, headword cuts, pauses).
- **review**: the owner listens to the trial and approves or writes feedback.
- **finalize**: apply the feedback. If the recipe changed, delete and
  regenerate the trial mp3s and let the owner listen again; expect more than
  one round (German needed three pilots). When the owner approves, start the
  full run for 1–1,000 as a detached process, record its PID, log path and
  status command on the blackboard, and end the session. A later session runs
  `coga mark done` only after `status` shows 1,000 mp3s and `check-push` is
  clean.

## Context

### Decisions (owner, 2026-12-06)

- Scope is all 1,000 forms, as in German; the first 25 are the trial.
- English voice: unchanged (Chatterbox default, the American voice).
- French voice: the agent proposes candidate clips, the owner picks.
- One ticket for trial and full run, as in German: tuning rounds after the
  review happen inside finalize.
- Homophones: a heard homophone counts as a match on the headword line, via a
  per-language table (details below).
- No target fallback rate is set; report the trial's rate and let the owner
  judge.
- Trial mp3s are pushed to `TowerOfLLM-French` as they are generated. This
  overrides the workflow's "don't commit yet": the run is long and resumable.
- Run host is this machine (`super`): GTX TITAN X 12 GB, 32 cores, venv
  `~/TowerOfLLM/.venv` (Python 3.11, torch 2.6.0+cu124). Run with
  `--device cuda`.
- The run works in a dedicated git worktree of the course repo,
  `~/TowerOfLLM-French-audio`, so checkpoint commits never touch
  `~/TowerOfLLM-French`. Code and venv come from the hub checkout. Logs go to
  `~/TowerOfLLM-French-audio-logs/` (the tool's default, `DIR/../<name>-logs/`).

### What has to change in `tools/audio.py`

Usage and the recipe are in the module docstring and constants. It is
language-neutral in its interface (`run french --repo DIR`) but these parts
only know German. Treat the list as a starting point and grep for more:

- `voice_ref`: `run` exits with "no voice reference" until
  `tools/ref_fr.wav` exists.
- Number words (`_UNITS`, `_TENS`, `_BIG`, `_ONE`, `number_words`): only `de`
  and `en`. Whisper writes number words as digits, so without a French
  mapping such a line fails every retry. French needs its own composition
  rules (`vingt et un`, `soixante-dix`, `quatre-vingts`, `un`/`une`).
  The entries contain no digits, so the exposure is Whisper writing digits
  for number words; `un`/`une` are everywhere as articles, so the French
  `_ONE` list matters most. The `$` handling in `Engine.check` is
  English-only.
- Transcript normalising (`norm`): accented letters and `œ` already survive
  because `\w` is Unicode, and apostrophes and hyphens are stripped on both
  sides (`l'école` becomes `lécole`). The real risks are Whisper writing
  `oe` for `œ` and splitting hyphenated forms (`États-Unis`, `peut-être`)
  or elisions into two words. Apostrophe headwords are `aujourd'hui` and
  `quelqu'un`.
- Homophone headwords: `Engine.check` requires the last heard word of the
  headword line to equal the headword exactly. French has many headwords
  that sound alike (`il`/`ils`, `elle`/`elles`, `est`/`es`/`et`, `ce`/`se`,
  `a`/`à`, `ou`/`où`, `la`/`là`), and seven of them are in the first 25
  (`il`, `est`, `elle`, `et`, `es`, `ils`, `elles`). Unhandled, each burns
  all 12 `HEADWORD_ATTEMPTS` and falls back. Add a French homophone table
  (keyed by language, headword line only) so a heard homophone counts as a
  match. Sentence lines keep the exact match.
- `CARRIER = "Das Wort: "` in `headword_spellings`: needs a French carrier
  phrase, and `pause_cut` assumes the carrier ends in the "t" closure of
  "Wort". The capitalised variant gives `A.` for `a`. About 43 headwords
  have two letters or fewer, the case that hallucinated most in German.
- `TARGET_DBFS` and `PAUSE` are keyed by line kind, not language, and were
  set by ear for the lower German voice. Make them per language so French
  can differ while German keeps its values.
- Defaults such as `code: str = "de"`, the argparse help and docstrings.
- Names: the name-tolerant match reads the hub's `french/names.txt`.

Keep every change keyed by language code so German output is unaffected.
`tools/test_audio.py` covers the pure helpers; add French cases there.

### Lessons from the German run

- Never edit `tools/audio.py` while a run is using it: the process keeps the
  old code, and a restart costs the word in progress.
- Verify before the long run that the worktree can push non-interactively
  (`check-push`). `check_push` rebases the worktree onto origin/main first.
- A word whose line never passes gets a best-take mp3 plus a `review.jsonl`
  record with its takes in `rejected/<word>/`; the owner listens to those.
  `failed.jsonl` is for unexpected errors only.
- German on this GPU: about 9 s per try and 330–340 s per word for one job,
  6.5–8 s per try with two jobs sharing the GPU (12 GB fits two, split by
  `--range`, each with its own worktree and log dir; `REVIEW.md` is per log
  dir, so merge them at the end). That is roughly 4 days for one job and 2
  for two. Measure the trial and put a French estimate on the blackboard.
- Run command used for German on this machine (adapt paths and range):
  `cd ~/TowerOfLLM-audio && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8
  setsid nohup ~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py run
  german --repo ~/TowerOfLLM-audio --range 1-600 --push --device cuda
  --asr torch >> <log dir>/run.out 2>&1 < /dev/null &`. `--asr torch` runs
  Whisper on the GPU; the default faster-whisper backend is CPU-only and
  slow here (no AVX2).
- The audio venv has no `anthropic`, so run the test suite with system
  `python3 -m unittest discover tools`, not `.venv/bin/python`.
- Piper is not installed. Put it in a throwaway venv under `cache/`, never
  in the pinned `.venv`. Piper voice licences vary per voice: read the
  chosen voice's model card before using its clip.
- The German ticket (`coga/tasks/generate-german-audio-files/ticket.md`,
  done) holds the full history of the recipe if a decision needs its reason.

### Out of scope

- Changing the TTS engine or the English voice.
- Forms beyond 1,000, and regenerating any German audio.

### Context to correct in the same change

`coga/contexts/course/audio/SKILL.md` is attached and partly stale. Where it
disagrees with this ticket, the ticket wins; fix it in finalize:
"`number_words` only knows German and English", "a word with a line that
never passes gets no mp3" (the tool now ships the best take and logs it),
"the owner chose CPU on a separate machine", and the two-week estimate.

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
