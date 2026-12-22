---
title: 'Timings schema v2: record the text of each line'
status: draft
owner: ehsmeng
workflow: direct/body
agent: claude
---

## Description

A timings file (`json/timings/`) says when each line of an mp3 is spoken, but not what the
line said when it was recorded. If an entry's headword or sentence is edited in place, or its
sentences are reordered, without re-recording, `audio_sha256` and the 1 + 2n line count still
match, and an app highlights text the audio does not say. Record the text in the file
(`schema_version: 2`) so this can be detected, and move all five courses to it.

Requested by the app repo (TowerOfLLM-App, ticket
`disable-highlighting-when-sentence-text-changed-bu`; owner-approved 2026-12-20). No new audio,
no GPU, no Claude API calls.

### Format

- `schema_version` is 2, and every object in `lines` gets a `text` field:
  `head` = the entry's `form`; `target` = the sentence's `text`; `en` = its `en`.
- `text` is the **raw entry string** the line was made from, in UTF-8 NFC. It is not the spoken
  string: outside German, `audio.lines()` drops parenthesised remarks (`spoken_text`), and
  consumers compare `text` with the entry as it is.
- Any difference counts as a mismatch, including an edit only to a remark that is not spoken. The
  remedy is always to re-record the entry; there is no text-only refresh.
- Nothing else changes: times, `method`, `audio_sha256`, one line object per file line.

### Done when

1. `tools/audio.py` (`timings.write_generator`) and `tools/timings.py run` write v2.
2. `schema.check_timings` / `validate` and `timings.py check` report a line whose `text` differs
   from the entry, naming the line; tests cover an edited sentence, a reorder, a changed headword,
   and a non-German line with a parenthesised remark (which must pass).
3. Timings have their own version constant. `SCHEMA_VERSION` in `tools/schema.py` is shared with
   entries and the other JSON files, which stay at 1.
4. The `tools/contrib.py` flow (add, review, release) works with timings present; see Context.
5. `docs/format.md` documents v2, including the raw-versus-spoken rule and what a mismatch means;
   `course/audio` is updated and the fixture `tools/testdata/timings/00022 was.json` is v2.
6. All five courses are backfilled to v2, pass `validate` and `timings.py check`, and are
   pushed.

## Context

### No compatibility work (owner, 2026-12-22)

Nothing uses the timings files yet, so nothing needs protecting from breakage. Move all five
courses, German included, to v2 in one go: no waiting for the app ticket, no v1 support in the
validator, no transition period. Prefer the simplest route to done: one session, committing and
pushing the hub and the five course repos on `main`, without a review stop.

`coga/contexts/course/audio/SKILL.md` is cited, not attached, because this ticket edits it. Read
its "Line timings" and "Contribution releases" sections. Never edit `tools/audio.py` while an audio
run is using it; check that none is running first.

### Backfill

- Only `schema_version` and `text` change; keep times, `method` and `audio_sha256` as they are.
- Copying the current entry text is right only if it has not changed since the mp3 was recorded;
  otherwise the backfill marks stale audio as good. So for each entry, compare form, sentence
  texts and `en` now with the entry at the commit that last changed its mp3. Do not backfill
  entries that differ; list them on the blackboard for the owner.
- That comparison was run on 2026-12-22 against each course's `origin/main`: 0 of 2,750 entries
  differ (de 1000, fr 1000, he 250, ko 250, es 250). Repeat it just before the backfill.
- `timings.py run` skips a file whose `audio_sha256` still matches, whatever its version, and
  `--redo` would derive new times. Use a one-off script that changes only the two fields; do not
  add it to `tools/`, where a later run could mark stale audio as good.
- All 2,750 files were v1 on that date. The French, Hebrew and Spanish checkouts on the app
  machine were behind their remotes; pull first.

### Code pointers

- `tools/timings.py`: `expected_lines` builds `Line`s from `audio.lines()`, so `Line.text` is the
  spoken text and must stay so for alignment and Whisper; carry the raw text separately.
  `build_doc` writes the rows. `check_doc` gets `Line`s, not the entry, and calls
  `schema.check_timings`; `write_generator`, `run` and `check` all go through it.
- `tools/schema.py`: `check_timings` gets only the sentence count today and needs the entry's
  text. `_validate_timings` calls it for a whole course.

### `contrib.py` validates before it re-records

Confirmed by reading the code on 2026-12-22, not by running it. `tools/test_contrib.py` has no
timings in its fixtures, so nothing covers this today.

- `add`, `review` and `apply` run `validate_language` on the `contributions` branch, where entries
  are changed and the audio is re-recorded only at `release`. `release` itself runs
  `checker.check_contributions` (which calls `validate_language` through `check_language`) on that
  branch before merging. An added sentence already breaks the 1 + 2n check at each of these points
  in any course with timings; a text check also catches edited sentences. Pass a flag
  through `check_contributions`, `check_language` and `validate_language` that skips the timings
  check altogether in this flow, while validation on `main` stays strict, including the `check_language` call
  at the end of `release`.
- `release` runs `audio.py` without `--push`, so `audio.py` commits nothing, and then commits
  `audio_dir`, THANKS.md and the PDFs but not `json/timings/`. The new timings stay uncommitted, and
  the pushed `main` has mp3s whose timings hashes do not match. The dirty checkout also makes the
  next `release` or `ensure_branch` refuse to run.
- Add tests with timings present for `add` and `release`, with the audio run and PDF build stubbed.
- Korean has a `contributions` branch, 81 commits behind `main` with nothing of its own.
  `ensure_branch` switches to it without updating it, so fast-forward it after the Korean backfill.

### Out of scope

Stable sentence ids; re-recording audio; word-level timings; changes in the app repo.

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

## Evaluator review

(Reviewed before the owner dropped the German gate.)

**Verdict:** well specified and its hub code claims hold up, but settle the first four points before launch.

1. **The workflow and the German gate collide.** `build` says don't commit; `finalize` commits, then ends with `coga mark done`. The ticket never says which step pushes the four courses or how to pause. Suggested wording:
   - `build`: code plus a sample v2 file per course; push nothing.
   - `finalize`: commit the code, backfill and push four courses, then `coga block` with the app question. After unblocking: German backfill, remove v1 acceptance, mark done.

   That removal commit lands after owner review; say whether that is acceptable.

2. **v1 acceptance is too wide.** As worded, a stray v1 file in any course passes without a text check. Limit it to `de`. Add its removal to Done when; it appears only under Context.

3. **An edit the audio never speaks has no remedy (owner question).** Raw comparison also flags a changed parenthesised remark, though the mp3 is still right. A count of current entries finds remarks in 673 Hebrew, 220 French and 78 Spanish strings. Is the fix a re-record or a text-only refresh? If the backfill becomes a permanent subcommand, it could also bless stale audio, so it needs a guard or should be a one-off script.

4. **`contrib.py` is the largest hidden piece.** The described faults are real: `cmd_add`, `cmd_review` and `cmd_apply` validate before re-recording, and `cmd_release` commits `audio_dir` but not `json/timings/`. Also:
   - The leftover timings make the checkout dirty, so the next `cmd_release` or `ensure_branch` refuses to run.
   - `test_contrib.py` has no `cmd_release` test. "Works with timings present" needs a named one, with audio and PDF stubbed.
   - Decide how stale timings are allowed, e.g. a parameter through `check_contributions`, `check_language` and `validate_language`. Should it skip only the line-count and text errors, or all timings errors?

5. **The German recording ban lives only in this ticket.** Once v2 code is on the hub's `main`, any other ticket recording German writes v2. Put a temporary warning in `course/audio` in the same commit.

**Contexts**
- `course/audio` is 5173 of 12012 tokens (43%), over the trim threshold, and Done-when 5 edits it. Cite `coga/contexts/course/audio/SKILL.md`, naming its "Line timings" and "Contribution releases" sections. Copy in one fact: never edit `tools/audio.py` while a run uses it.
- `course/repos` is small but barely relevant, as no course repo is being created. Drop it.
- Nothing is missing: `coga/context.md` already covers the test venv. No cite uses size as its justification.

**Clarity and done-ness:** the Description stands alone, and the criteria are mostly checkable. Done-when 6 should also require zero v1 files, because `validate` will accept v1 during the transition.

**Scope:** coherent, though the `contrib.py` repair is separable: adding a sentence already fails today, without v2. It can stay, since the text check widens the fault; make it its own commit. German stays, per the owner.

**Checked against code and data**
- Correct: `expected_lines` uses spoken text; `check_timings` gets only a sentence count; `SCHEMA_VERSION` is shared; `timings.run` skips on hash alone.
- `check_doc` receives `Line`s, not the entry, so `Line` needs a raw field (or the signature changes); `write_generator`, `run` and `check` all call it.
- Re-ran the backfill comparison on local `origin/main` refs (not fetched): 0 of 2,750 differ. All timings files are v1, and all entry strings are already NFC.
- Korean `contributions` is 81 behind, 0 ahead, as stated.
- Not verified: the app-side claims (`_checkSchema`, import from `main`). There is no `TowerOfLLM-App` checkout beside the hub, so the agent must rely on the owner for the gate.
