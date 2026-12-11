---
title: Record Hebrew audio for entries 1-100
status: draft
owner: ehsmeng
contexts:
  - course/audio
  - course/repos
workflow: build/agent-then-review
---

## Description

Record the Hebrew audio for entries 1-100 in `TowerOfLLM-Hebrew` with
`tools/audio.py` (Chatterbox Multilingual, which lists Hebrew). The owner first
picks the Hebrew voice from short test clips, as for French, because German's
first voice was bad and went unnoticed until late.

Done means: `tools/ref_he.wav` exists, its source is recorded as licence-clean
(see Context), and the owner picked it by ear. A 25-word trial was approved by
the owner. Every entry in `TowerOfLLM-Hebrew/json/entries/` (1-100) has a
matching pushed mp3 in `audio/`, and every line was Whisper-checked. Fallback
lines are listed in `REVIEW.md` for the owner. The hub's `tools/` changes are
committed with passing tests (`.venv-tools/bin/python -m unittest discover
tools`, German and French unaffected).

### Steps under `build/agent-then-review`

- **build**
  1. **Voice candidates.** Make 3-5 candidate reference clips (~6-10 s) and
     have the owner pick one; gender does not matter. Each candidate speaks the
     same short Hebrew test: one pointed sentence plus a few niqqud-only
     homographs (e.g. סֵפֶר / סִפֵּר), rendered through Chatterbox with that
     reference, so the owner judges the actual output, not only the clip.
     Sources to try, licence first (see Context): Chatterbox's own default
     voice speaking Hebrew; a CC0/CC BY Hebrew speech corpus clip (e.g. Mozilla
     Common Voice Hebrew, licence to be confirmed from the official source);
     a bootstrapped clip (Chatterbox output from one of those, re-used as the
     reference). If the owner supplies a recording of a consenting speaker,
     include it. Record on the blackboard how each clip was made and the exact
     licence text or URL for its source.
  2. **Adapt `tools/audio.py` for `he`**, with tests in `tools/test_audio.py`:
     `CARRIER` (a noun-phrase carrier, e.g. "הַמִּלָּה:"), `TARGET_DBFS`,
     `PAUSE`, number words if needed, and the Whisper match (see Context).
     Whether Chatterbox reads pointed or unpointed text better is a trial
     question: try both on the candidates' homographs.
  3. **25-word trial** (`--range 1-25`), detached, with checkpoint pushes.
     Write on the blackboard: timing per word, attempts per line, failed and
     fallback lines, and what the owner should judge by ear (voice, Hebrew vs.
     English loudness, headword cuts, homograph pronunciation).
- **review**: the owner listens to the voice pick result and the trial and
  approves or writes feedback.
- **finalize**: apply the feedback; if the recipe changed, regenerate the trial
  and let the owner listen again (French needed two trials). Once approved,
  run 26-100, record PID, log path and status command, and finish with
  `coga bump` only after `status` shows 100 mp3s and `check-push` is clean.
  Record the homograph spot-check findings and update `course/audio` with the
  Hebrew voice decision and lessons.

## Context

### Licence rule (hard requirement, owner 2026-12-11)

The reference voice must be republishable under CC BY 4.0 (see `course/audio`).
Read the licence from the official source before making a candidate; a
candidate with an unclear licence is not shown to the owner.

- **Ruled out: Piper `he_IL-saspeech-medium`**, the only Piper Hebrew voice.
  It is trained on SASPEECH (openslr.org/134), "Custom non-commercial", owned
  by the Israeli Public Broadcast Corporation, and it is the voice of a real,
  identifiable journalist. Do not clone it or any other identifiable person
  without their consent.
- **Ruled out:** Meta MMS-TTS (CC BY-NC).
- English lines keep Chatterbox's default voice, unchanged.

### Hebrew-specific audio points

- Whisper returns unpointed Hebrew: compare after stripping niqqud and
  normalising. Check that prefix clitics (ו, ה, ב, ל, מ, ש, כ) and plene vs.
  defective spelling do not cause false mismatches. `hebrew/spelling.txt`
  already exists; add `hebrew/homophones.txt` only for real homographs.
- Niqqud-only homographs (סֵפֶר sefer / סִפֵּר siper) pass Whisper either way:
  only listening catches a wrong reading. Spot-check them and record findings.
- The headword carrier must be a noun phrase (imperatives make verbs read as
  commands), and Hebrew is non-LEGACY, so it gets the stricter headword checks.
- Hebrew book 1 is 1-100 only; `hebrew/language.toml` has `code = "he"`.
- The run host, two-job GPU setup and worktree rules are in `course/audio`.

### Out of scope

- Changing the TTS engine or the English voice; entries beyond 100.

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

## Waits for hebrew/switch-to-the-israeli-cast (2026-12-10)

Owner decision at hebrew/owner-review-and-push-hebrew-1-100-course-content:
the 1-100 content (pushed, TowerOfLLM-Hebrew 6301f06) switches to an Israeli
cast and Israeli cities, and entry 60 (כְּ) changes. That rewrites ~180
sentences, so do not start until hebrew/switch-to-the-israeli-cast has
landed in TowerOfLLM-Hebrew.
