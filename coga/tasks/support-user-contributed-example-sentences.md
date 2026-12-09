---
title: Support user-contributed example sentences
status: in_progress
owner: ehsmeng
contexts:
- german/content-generation
- course/audio
- course/book-pdf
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

Readers will email suggested example sentences for course entries. The owner pastes each suggestion into `json/entries` on a long-lived `contributions` branch in the course repo, one commit per mail. Roughly once a month, a release merges that branch into `main`, re-records the mp3s of the changed entries, rebuilds the PDFs and pushes. This ticket builds the tooling for that loop. Do it for German first. French must work the same way (language-neutral code in `tools/`).

### Owner decisions (2026-12-09)
- **Placement:** a genuinely new sentence goes last in its meaning. A suggestion that only restates an existing sentence is not added.
- **No 10-sentence limit for contributions.** The limit existed only to keep generation time down. Keep 10 as the generator's own cap and remove the check from `tools.schema validate`, rather than exempting contributed sentences.
- **Credit:** a new optional per-sentence field `contributor` (name, only if the contributor wants credit). Contributors agree that their input is CC BY 4.0. The owner states this in the contributor instructions.
- **THANKS.md** at the course repo root: contributor name and number of added sentences, sorted by count, descending. Generated from the `contributor` fields, never hand-edited. Not printed in the PDF.
- **Known-words rule:** a contributed sentence with 1–2 forms beyond its entry gets `ahead: true`. With 3 or more, it is reported to the owner and not rewritten.
- **What contributors send:** required are the word/entry and the target-language sentence. Optional are an English rendering of what they mean and a name for credit. The stored and printed `en` is always ours, written in the course's translation style, never the contributor's English copied. Their English, when given, is a statement of intent for the review.
- **Review pass on contributed sentences.** It reports problems and never rewrites the sentence, so a credited sentence stays the contributor's. It checks:
  - the entry's form actually appears in the sentence (plain string check, no LLM; a sentence using another inflected form belongs to another entry),
  - grammar and idiom (writes the usual printed `review` comment and `grammar_notes`, like generated sentences),
  - which meaning the sentence uses, and moves it if it is filed under the wrong one (`sein` "his" vs "to be"),
  - when the contributor gave English: use it to choose the meaning, and flag a mismatch between what the sentence says and what they meant ("this says X, did you mean Y?") instead of guessing,
  - a sense the entry doesn't have yet: draft a new meaning (`gloss`, `base`, `pos`, optional `morph`), appended after the existing meanings, for owner approval. Never added silently.

### Deliverables
1. `tools/schema.py` + `docs/format.md`: the `contributor` field, the validator's 10-per-meaning check removed (the generator keeps its cap), tests.
2. Checker: unknown-word count for contributed sentences and the ≤2 → `ahead` rule, with >2 reported.
3. Review command for the sentences changed on `contributions` vs `main` (reuse `tools.repair` where it fits). Output: what it flagged, moved, or proposed as a new meaning, for the owner to accept.
4. Release command: merge `contributions` into `main`, find changed entries with `git diff main...contributions -- json/entries`, re-record only those mp3s (audio.py currently skips existing files, so it needs a way to redo named entries), regenerate THANKS.md, rebuild the PDFs, run validate + checker, push with `--push`. Afterwards the branch is reset or recreated for the next round.
5. Course repo README: a short "Suggest a sentence" section covering what to send (required: entry/word and the target-language sentence; optional: what it means in English, and a name for credit) and the CC BY 4.0 grant. The owner may reword it.

### Steps under `build/agent-then-review`
- **build**: implement 1–5 with tests. Try a full round in scratch with 3–4 made-up suggestions, one per case (clean, 1–2 new words → ahead, new meaning, English that contradicts the sentence), and show the owner the review output, THANKS.md and one re-recorded mp3.
- **review**: the owner checks the flow and the outputs.
- **finalize**: apply the feedback, update `german/content-generation` / `course/audio` contexts with the release procedure, push.

## Context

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
