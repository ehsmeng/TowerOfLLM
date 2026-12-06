---
title: Render the French book PDF
status: draft
owner: ehsmeng
contexts:
  - course/book-pdf
  - french/content-generation
  - german/content-generation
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
---

## Description

Render "The First 1000 French Words" (`first 1000 french words.pdf`, book `1-1000` in `french/language.toml`) into TowerOfLLM-French with `tools/pdf.py` + `tools/book.typ`, the way the German book was made: same layout and owner decisions (`course/book-pdf`), with the French typography and the leftover reviewer notes fixed first.

The data is complete: entries 1–1,000, `grammar.json` (617 concepts) and `verbs.json` (20 verbs). A trial render on 2026-12-06 already works without code changes (`python -m tools.pdf french --repo ../TowerOfLLM-French --out <scratch>.pdf`: 1,196 pages, 12.5 MB, 8 s, 0 warnings), so this ticket is about what that render gets wrong, not about porting the tool.

### Steps under `build/agent-then-review`
- **build**: clear the reviewer notes in the data, fix the template and `pdf.py` points below, render the full book to a scratch path (not committed), and put sample pages in front of the owner: the title page and legend, an early entry (1–20, many `ahead` notes), a grammar-heavy entry, an entry with `« »`, two verb-appendix pages (être, aller) and one page of each index. On the blackboard: what changed, page count/size/time, any notes kept, and the points for the owner to judge.
- **review**: the owner reads the scratch PDF and approves it or writes feedback.
- **finalize**: apply the feedback, re-run tests and validation, render the book at its default path (this commits it in TowerOfLLM-French), push both repos.

### Deliverables
- **No NOTE boxes in the book.** The French data still has 65 reviewer flags stored as `REVIEW <severity>: …` in `notes`: 50 grammar concepts, 14 meanings, 1 entry (e.g. `question.inversion.complex` at 37, `article.definite` at 45, `verb.avoir.present` at 28). `tools.repair flags` only handled `review` on sentences and examples, so these were never looked at, and `pdf.py` prints each one as an ochre NOTE. Apply the owner's repair policy (`german/content-generation` § Review and repair policy): fix the explanation or gloss, or reject a wrong flag; either way remove the flag from `notes`. A fix must not use forms that aren't known at the concept's `first_entry` in its examples, and must keep ids, `related` and `grammar_notes` intact. Prefer extending `tools/repair.py` (e.g. a `notes` subcommand, language-neutral) over a one-off script; German has 0 such flags and must stay unchanged. Commit the data fix in the course repo before rendering. List on the blackboard every flag with its decision, and any kept as a last resort.
- **French spacing.** The data has a plain space before `? ! : ;` and inside `« »` (`normalize_text`). In the PDF these must be non-breaking so a line never starts with `?` or ends with `«`: narrow no-break space (U+202F) before `? ! ;` and no-break space (U+00A0) before `:` and inside `« »`, unless the owner prefers narrow throughout. Do it in the book model for target-language strings only (English text is untouched), driven by the language (hook or `language.toml`), not hard-coded for French. German output must not change.
- **Apostrophes in the verb form column.** Forms print a straight `'` (`j'étais allé(e)`) next to examples with `’`, because `form` isn't typeset by `smart_quotes`. Make them consistent; check the participles line and index entries too.
- **Index order.** `sort_key` folds diacritics but not ligatures, so `œil`, `œufs` sort after `z` and `cœur`, `sœur` after `cz…`/`sz…`. Fold `œ → oe`, `æ → ae` (keep `ß → ss`).
- **Legend and template text.** `book.typ`'s "How to read this book" page has German samples in every language's book: the ahead-note sample word `Beispiel` and "The English is freer than the German here." Take them from the data or the language config. The paragraph about ochre reviewer notes should not be printed when the book has none (`stats.reviews` and notes-level flags both 0). Check the rest of the front and back matter (title page, colophon, appendix intro, running heads) for German-only wording and that the colophon names the French source.
- **Verb appendix layout.** Check all 20 verbs at full size: the longest forms fit the 31 mm form column without wrapping (`que vous soyez`, `étaient allé(e)s`, `auraient voulu`), a tense table never splits across pages, pouvoir (no imperative) and the `il/elle/on`, `ils/elles` rows read well. "you (informal, one person)" wraps to two lines in the 25 mm person column: widen the column or accept it, and say which.
- **Hyphenation.** Confirm French text is set with `lang: "fr"` (Typst's French patterns) and that elided words and hyphenated inversions (`a-t-il`, `est-ce`) break sensibly or not at all.
- **Tests and docs.** Tests in `tools/test_pdf.py` for the spacing rule, the form apostrophe, the ligature sort and the legend samples; `python -m unittest discover tools` stays green. Add French examples to the `tools/pdf.py` docstring, the French measurements and decisions to `course/book-pdf`, and note the notes-flag pass in `french/content-generation` (its "no review comments left" line was true for sentences only).
- **German unchanged.** Rebuild the German book model before and after the code changes and diff `cache/pdf/de-1-1000.json`: identical except `built`. Don't re-render or commit the German PDF.
- **Checks before the final render**: `python -m tools.schema validate french --repo ../TowerOfLLM-French` and `python -m tools.checker french --repo ../TowerOfLLM-French` report 0; the render prints 0 warnings.

### Out of scope
- French audio (next ticket, after the owner has proofread the PDF); forms beyond 1,000; layout changes that would also change the German book (raise them on the blackboard); re-rendering the German PDF.

### Notes for the launch
- Clearing the 65 flags needs LLM calls (Opus 5.5 / high, expected a few dollars; ask before going past $10): add the ticket secret `TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY` before activating. Never read `ANTHROPIC_API_KEY`.
- `pdf.py` commits a full book at its default path, so during build always pass `--out` (or `--to`); only finalize renders to the default path.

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
