---
title: Re-record German audio with a CC0 Thorsten voice
status: in_progress
owner: ehsmeng
contexts:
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
step: 1 (build)
agent: claude
---

## Description

Replace the German voice with one cloned straight from Thorsten Müller's own
CC0 recordings. First make a few test files. If the owner likes the sound,
re-record all 1,000 German entries in that voice; if not, change nothing.

**Why:** today's `tools/ref_de.wav` was made with Piper `de_DE-thorsten-high`,
a model fine-tuned from the US "lessac" voice, whose dataset licence allows
"Research Purposes only". Whether that reaches our audio is unsettled. A
reference cut from the CC0 recordings removes the question.

Done means either: the owner rejected the test files and nothing was published;
or all 1,000 entries have a new mp3 and new timings on `main` in
`TowerOfLLM-German`, all in the new voice, every line Whisper-checked, the
owner has been through `REVIEW.md`, and credits and docs match the new voice.

### Steps under `build/agent-then-review`

- **build** (test files only; publish nothing)
  1. Cut 3-4 candidate reference clips of about 6-10 s from the dataset (see
     Context). Record each clip's subset, id and text on the blackboard.
  2. Have Chatterbox speak the same short German test with each candidate, and
     with today's `ref_de.wav` as the baseline. Include bare short headwords, a
     question, ä/ö/ü/ß, both ch sounds (ich, ach) and one longer sentence.
  3. With the best candidate, record 10 real entries, spread over 1-1,000, using
     `tools/audio.py` unchanged, so the owner hears finished course files.
     Work in a separate worktree of the course repo, without `--push`.
  4. On the blackboard: the full path of every test file, which candidate you
     recommend and why, tries per line, seconds per word, fallback lines.
- **review**: the owner listens, then picks a voice, asks for other clips, or
  rejects. This is the only gate before the full run.
- **finalize**: if rejected, say so on the blackboard and stop. If approved:
  1. Install the chosen clip as `tools/ref_de.wav` and record all 1,000 entries,
     detached and resumable (see "The full run").
  2. Give the owner `REVIEW.md`; fix what they flag.
  3. Publish the course repo in one push, then update the docs listed below.

## Context

### Source recordings

- Dataset: https://huggingface.co/datasets/Thorsten-Voice/TV-44kHz-Full, licence
  `cc0-1.0` on the card, not gated (read 2026-12-22). 44.1 kHz mono.
- Start with subset `TV-2022.10-Neutral`: "natural speech flow". `TV-2021.02-Neutral`
  is "very clear and precise, but low in speech flow". Skip the Emotional and
  Hessisch subsets.
- The 2022.10 subset is 3.2 GB in parquet shards; one shard should be enough.
  Keep it under `cache/voice-de/` (gitignored). Read parquet from a throwaway
  venv, never by adding packages to the pinned `.venv`.
- Prepare clips as for `ref_he.wav`: trim silence, 24 kHz, peak-normalise.
  Chatterbox takes pace and accent from the first 6 s and timbre from the first 10 s.
- Use the recordings themselves, not a Piper or other TTS model trained on them.

### The full run

- Size: 1,000 entries, 21,842 lines. The first German run took about 2 days with
  two jobs on the GPU; refine this from the test files.
- **Never use `--push`.** It pushes to `main` every 10 words, which would leave the
  public course with two voices for days. Record without it and publish at the end.
- `run` skips entries that already have an mp3. In a fresh worktree of the course
  repo, on its own branch, remove the 1,000 old mp3s and their `json/timings/` files
  once, before the first start (not in the normal checkout). After that a restart
  resumes by itself; do not use `--redo`, which deletes again at every start.
- Use a new log dir, so old `failed.jsonl` / `review.jsonl` records do not mix in.
- Two jobs: the ranges 1-500 and 501-1000, each with its own worktree and log dir;
  bring both halves together before publishing. Do not edit `tools/audio.py` or
  `tools/ref_de.wav` while they run.
- Before publishing: 1,000 mp3s and 1,000 timings, `schema validate` and
  `timings.py check` clean, no old mp3 left, and `origin/main` checked for entries
  edited meanwhile (re-record those).
- Publishing adds about 380 MB to a 318 MB `.git`, once. Avoid pushing partial or
  repeated full sets: GitHub advises staying under 1 GB.

### Keep the recipe

- "Simply re-process": keep `LEGACY`, levels, pauses and normal speed for German.
  Entry text, word list and learning order do not change.
- Expected differences besides the voice: the end-of-line cut fix (8ecdd4c) and
  `SENTENCE_PAUSE` are newer than the first run, so clipped line endings should
  mostly go away.
- This replaces the 2026-12-05 decision against a bulk German re-record.
- English lines keep Chatterbox's default voice.

### Docs to update with the new voice

- `tools/audio.py` (`voice_ref` docstring) and `course/audio`: new source, the
  reason for the change, lessons from the run.
- `TowerOfLLM-German/README.md`: the "Audio voice" credit names Piper today; replace
  it with the Thorsten-Voice recordings (CC0; he appreciates a citation).
- Same README, "The audio is synthetic": change "a short reference clip, itself made
  with a synthetic voice trained on recordings of a real speaker" to "a short reference
  recording of a real speaker". Do this only when the new audio is published.
- Hub `README.md`, License section, "Voice clips": replace the `ref_de.wav` entry
  (Piper, "lessac", "We grant no license") with the Thorsten-Voice recording: subset
  and id, CC0, and the changes made to the clip. Do this when `tools/ref_de.wav` is
  replaced.
- The old clip and old mp3s stay in git history: hub history is never rewritten.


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
