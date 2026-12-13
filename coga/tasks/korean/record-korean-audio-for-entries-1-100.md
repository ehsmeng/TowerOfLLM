---
title: Record Korean audio for entries 1-100
status: in_progress
owner: ehsmeng
contexts:
- course/audio
- korean/content-generation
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
step: 1 (build)
agent: claude
---

## Description

Record the Korean audio for entries 1-100 in `TowerOfLLM-Korean` with
`tools/audio.py` (Chatterbox Multilingual; confirm it lists `ko`). The owner
first picks the Korean voice from short test clips, as for French and Hebrew.

Done means: `tools/ref_ko.wav` exists, its source is recorded as licence-clean
(see Context), and the owner picked it by ear. A 25-word trial was approved by
the owner. Every entry in `TowerOfLLM-Korean/json/entries/` (1-100) has a
matching pushed mp3 in `audio/`, and every line was Whisper-checked (the run
logs show it). Fallback lines are listed in `REVIEW.md` for the owner. The
hub's `tools/` changes and `tools/ref_ko.wav` land on a branch and PR, with
passing tests (`.venv-tools/bin/python -m unittest discover tools`; German,
French and Hebrew unaffected).

### Steps under `build/agent-then-review`

- **build**
  1. **Voice candidates.** Make 3-5 candidate reference clips (~6-10 s) and
     have the owner pick one; gender does not matter. Each candidate speaks the
     same short Korean test, rendered through Chatterbox with that reference,
     so the owner judges the actual output, not only the clip: one casual and
     one polite sentence (e.g. -아/어 vs. -아요/어요 endings), a number, and a
     few short bare headwords. Sources to try, licence first (see Context):
     Google FLEURS `ko_kr` (the Hebrew voice came from FLEURS), Zeroth-Korean
     (OpenSLR 40), Common Voice Korean, and Chatterbox's default voice speaking
     Korean as a baseline. If the owner supplies a recording of a consenting
     speaker, include it. Record on the blackboard how each clip was made and
     the exact licence text or URL for its source. **Gate:** the owner picks
     the voice before anything else in build runs. Ask them if they are
     present; otherwise `coga block --task <id> --reason "pick the Korean
     voice"` and continue after `unblock`. Never run the trial on a voice the
     owner has not heard.
  2. **Adapt `tools/audio.py` for `ko`**, with tests in `tools/test_audio.py`:
     `CARRIER` (a noun-phrase carrier, e.g. "단어:"), `TARGET_DBFS`, `PAUSE`,
     `TEMPO` (0.9x for book 1, as French and Hebrew), Korean `number_words`,
     the Whisper model, and the Whisper match (see Context).
  3. **25-word trial** (`--range 1-25`), detached, with checkpoint pushes.
     Write on the blackboard: timing per word, attempts per line, failed and
     fallback lines, and what the owner should judge by ear (voice, Korean vs.
     English loudness, headword cuts, casual vs. polite endings, numbers).
- **review**: the owner listens to the trial and approves or writes feedback.
- **finalize**: apply the feedback; if the recipe changed, regenerate the trial
  and let the owner listen again. Once approved, run 26-100, record PID, log
  path and status command. Finish only after `status` shows 100 mp3s,
  `check-push` is clean and the hub PR is merged. Update `course/audio` with
  the Korean voice decision and lessons.

## Context

### Licence rule (hard requirement, owner 2026-11-26)

The reference voice must be republishable under CC BY 4.0 (see `course/audio`).
Read the licence from the official source before making a candidate; a
candidate with an unclear licence is not shown to the owner. Licences below are
from memory and must be confirmed:

- **Candidates:** Google FLEURS `ko_kr` (CC BY 4.0; credit "Google FLEURS");
  Zeroth-Korean, openslr.org/40 (believed CC BY 4.0); Mozilla Common Voice
  Korean (CC0; anonymous CC0 donor clips count as consented, owner
  2026-12-11; the download needs a Mozilla Data Collective account, and the
  Korean set is small); Chatterbox's own default voice (MIT).
- **Ruled out:** KSS dataset (CC BY-NC-SA), Meta MMS-TTS (CC BY-NC),
  ElevenLabs (use policy, see `course/audio`). Piper has no Korean voice.
  Do not clone any identifiable person without their consent.
- English lines keep Chatterbox's default voice, unchanged.

### Korean-specific audio points

- Check how Chatterbox's tokenizer handles Hangul (it may decompose syllables
  into jamo) and whether any optional Korean dependency is missing from
  `.venv`; adding one to `tools/audio-requirements.txt` is an explicit decision.
- Whisper may space words differently from the course (particles, auxiliary
  verbs, compounds). Do not fail a line on spacing alone, but keep the match
  strict on the syllables themselves; put real homophones in
  `korean/homophones.txt` and spelling variants in `korean/spelling.txt`.
- Whisper writes numbers as digits or in either number system (Sino-Korean
  일/이/삼, native 하나/둘/셋); `number_words` must accept the forms the
  course uses.
- Name the Whisper model used (Hebrew needed `large-v3-turbo`, which leaves
  room for only one job on the 12 GB GPU) and expect a fallback rate between
  French and Hebrew.
- `names.txt` needs the Latin spellings of the cast too, for English lines
  (Hebrew lesson).
- Korean is non-LEGACY, so it gets the stricter headword checks; the carrier
  must be a noun phrase. Bare short headwords and endings (particles such as
  이/가, 은/는) will be hard for Whisper; owner listening to `REVIEW.md` is
  part of the job.
- Korean book 1 is 1-100 only; `korean/language.toml` has `code = "ko"` and
  `registers = ["casual", "polite"]`.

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
