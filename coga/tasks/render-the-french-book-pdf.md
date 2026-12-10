---
title: Render the French book PDF
status: done
owner: ehsmeng
contexts:
- course/book-pdf
- french/content-generation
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
---

## Description

Render "The First 1000 French Words" (`first 1000 french words.pdf`, book `1-1000` in `french/language.toml`) into TowerOfLLM-French with `tools/pdf.py` + `tools/book.typ`, the way the German book was made: same layout and owner decisions (`course/book-pdf`), with the French typography fixed.

The data is complete: entries 1–1,000, `grammar.json` (617 concepts) and `verbs.json` (20 verbs). A trial render on 2026-12-06 already works without code changes (`python -m tools.pdf french --repo ../TowerOfLLM-French --out <scratch>.pdf`: 1,196 pages, 12.5 MB, 8 s, 0 warnings), so this ticket is about what that render gets wrong, not about porting the tool.

### Steps under `build/agent-then-review`
- **build**: fix the template and `pdf.py` points below, render the full book to a scratch path (not committed), and put sample pages in front of the owner: the title page and legend, an early entry (1–20, many `ahead` notes), a grammar-heavy entry, an entry with `« »`, two verb-appendix pages (être, aller) and one page of each index. On the blackboard: what changed, page count/size/time, and the points for the owner to judge.
- **review**: the owner reads the scratch PDF and approves it or writes feedback.
- **finalize**: apply the feedback, re-run tests and validation, render the book at its default path (this commits it in TowerOfLLM-French), push both repos.

### Deliverables
- **No NOTE boxes in the book.** The 65 reviewer flags in the French `notes` are cleared by `clear-the-reviewer-flags-in-french-notes`, which must be done first. Verify that the data has 0 `REVIEW` parts left (or only the ones that ticket lists as kept) and that the render shows no NOTE box; if not, stop and say so rather than fixing data here.
- **French spacing.** The data has a plain space before `? ! : ;` and inside `« »` (`normalize_text`). In the PDF these must be non-breaking so a line never starts with `?` or ends with `«`: narrow no-break space (U+202F) before `? ! ;` and no-break space (U+00A0) before `:` and inside `« »`, unless the owner prefers narrow throughout. Do it in the book model for target-language strings only (English text is untouched), driven by the language (hook or `language.toml`), not hard-coded for French. German output must not change.
- **Apostrophes in the verb form column.** Forms print a straight `'` (`j'étais allé(e)`) next to examples with `’`, because `form` isn't typeset by `smart_quotes`. Make them consistent; check the participles line and index entries too.
- **Index order.** `sort_key` folds diacritics but not ligatures, so `œil`, `œufs` sort after `z` and `cœur`, `sœur` after `cz…`/`sz…`. Fold `œ → oe`, `æ → ae` (keep `ß → ss`).
- **Legend and template text.** `book.typ`'s "How to read this book" page has German samples in every language's book: the ahead-note sample word `Beispiel` and "The English is freer than the German here." Take them from the data or the language config. The paragraph about ochre reviewer notes should not be printed when the book has none (`stats.reviews` and notes-level flags both 0). Check the rest of the front and back matter (title page, colophon, appendix intro, running heads) for German-only wording and that the colophon names the French source.
- **Verb appendix layout.** Check all 20 verbs at full size: the longest forms fit the 31 mm form column without wrapping (`que vous soyez`, `étaient allé(e)s`, `auraient voulu`), a tense table never splits across pages, pouvoir (no imperative) and the `il/elle/on`, `ils/elles` rows read well. "you (informal, one person)" wraps to two lines in the 25 mm person column: widen the column or accept it, and say which.
- **Hyphenation.** Confirm French text is set with `lang: "fr"` (Typst's French patterns) and that elided words and hyphenated inversions (`a-t-il`, `est-ce`) break sensibly or not at all.
- **Tests and docs.** Tests in `tools/test_pdf.py` for the spacing rule, the form apostrophe, the ligature sort and the legend samples; `python -m unittest discover tools` stays green. Add French examples to the `tools/pdf.py` docstring, the French measurements and decisions to `course/book-pdf`.
- **German unchanged.** Rebuild the German book model before and after the code changes and diff `cache/pdf/de-1-1000.json`: identical except `built`. Don't re-render or commit the German PDF.
- **Checks before the final render**: `python -m tools.schema validate french --repo ../TowerOfLLM-French` and `python -m tools.checker french --repo ../TowerOfLLM-French` report 0; the render prints 0 warnings.

### Out of scope
- Changes to the course data (reviewer flags are `clear-the-reviewer-flags-in-french-notes`); French audio (next ticket, after the owner has proofread the PDF); forms beyond 1,000; layout changes that would also change the German book (raise them on the blackboard); re-rendering the German PDF.

### Notes for the launch
- No LLM calls and no secret are needed.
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

## Build (2026-12-06) — ready for owner review

**Read these** (gitignored, in the hub; nothing is committed in either repo yet):
- `cache/pdf/review/first 1000 french words (review).pdf` — the full book.
- `cache/pdf/review/french-sample-pages.pdf` — 15 pages: title, colophon, legend, entry 1 `il` (ahead notes),
  14 `le`, 45 `maison` (5 grammar boxes), 385 `sujet` (`« »`), être (2 pages), aller (3 pages), word index
  (first page and the O page with œil/œufs), grammar index.

Measured: 1,196 pages, 12.6 MB, 8.3 s, 0 warnings. `schema validate` 0 errors, `checker` 0 problems,
`unittest discover tools` 201 OK. Hub working tree has the edits uncommitted (5 files); main had not moved.

### What changed
- `french/wordlist.py`: new hook `typeset_text` — U+202F before `? ! ;`, U+00A0 before `:` and inside `« »`.
- `tools/pdf.py`: `typeset_strings` runs that hook on `text`, `title`, `explanation` (`TARGET_KEYS`), never on
  `en`/`gloss`; `form`, `base` and participles now go through `smart_quotes` (`j’ai`, `aujourd’hui`);
  `sort_key` folds œ→oe, æ→ae (ß→ss kept); docstring has the French commands and the typography rules.
- `tools/book.typ`: legend sample = the book's first real ahead note (French: `est (2), ici (29)`); ochre
  paragraph and the colophon's "remarks are printed, marked NOTE" only when the book has reviewer notes,
  otherwise "…and the points it raised were resolved before printing"; index headings fold accented and
  ligature initials (À, É, Ç, Œ no longer get their own heading); "German" gone from text and comments.
- `tools/test_pdf.py`: spacing hook, where it applies, form apostrophes, ligature sort, template wording.
- `coga/contexts/course/book-pdf/SKILL.md`: French decisions and measurements.

### Owner decisions taken in this session
- Spacing also applies to concept titles and explanations (161 explanations and 10 titles quote French
  sentences), not only to sentences and examples.
- Mixed widths (narrow before `? ! ;`, full before `:` and inside `« »`), not narrow throughout.
- The legend/colophon changes apply to German too at its next render (model unchanged; PDF not re-rendered).

### Verified
- No NOTE box other than the 99 ahead notes; data has 0 `REVIEW` parts (the one grep hit is the file-level
  `notes` of `grammar.json`); model has 0 review items.
- German model `cache/pdf/de-1-1000.json` before vs after: identical (same `built` date too). German PDF
  not re-rendered into its repo, nothing committed there.
- No line starts with `? ! ; : »` or ends with `«`; no straight `'` or `"` left anywhere in the PDF text.
- Hyphenation: French text is set with `lang: "fr"` (it breaks `puis-sions`). In the sentence columns only
  4 lines end in a hyphen, all compounds (là-/bas, après-/midi ×2, grand-/mère); no inversion (`a-t-il`,
  `est-ce`) and no elision is split.
- Verb appendix: widest form 28.9 mm (`que nous trouvions`) in the 31 mm column, so nothing wraps; tense
  tables are unbreakable blocks; pouvoir has 9 tenses and reads fine; 5 pages per verb.
- Front/back matter: title page, colophon (names Tatoeba French, claude-opus-5-5), appendix intro, running
  heads carry no German wording.

### For the owner to judge
1. Colophon wording when there are no reviewer notes: "An automatic reviewer then read everything, and the
   points it raised were resolved before printing." New published wording; 25 French flags were rejected
   rather than fixed, which "resolved" is meant to cover.
2. Person column: kept at 25 mm, so "you (informal, one person)" wraps to two lines, as in the German book.
   A trial at 27.5 mm removes the wrap and fits three tense tables per page: French 1,196 → 1,176 pages
   (4 pages per verb, not 5), German 1,142 → 1,140, at the cost of a 2.5 mm narrower example column (a few
   more examples wrap). Not done because it changes the German layout. Say if you want it.
3. Pre-existing, also in the German book: in the verb heading the participles line sits tight under the
   24 pt verb name (descenders nearly touch). A fix would change German pages too; left alone.
4. U+202F is not in EB Garamond; Typst takes it from Source Sans 3 by fallback. It is blank and looks right
   (see `livre ?` on the `sujet` page), but the width is Source Sans's.
5. Entry 1's ahead note cites `pleut (1181)`, a word outside this book. Same behaviour as German.
6. Legend page: with the ochre paragraph gone, the page ends on the sample note.

### Owner review (2026-12-06)
1. Say it more plainly, for example: "An automatic reviewer then read
   everything; what it flagged was corrected or checked and left as is."
2. Ok, change to 27.5mm
3. Yes please fix.
4. It is ok as it is.
5. It's ok
6. ok

Notes for finalize (agent, same day; read with the review above):
- 1: wording goes in `tools/book.typ` colophon, the `else` branch of `#if has-reviews`.
- 2: `tense-table` grid in `tools/book.typ`, `columns: (25mm, 31mm, 1fr)` → `27.5mm`. Trial result: French
  1,196 → 1,176 pages, German 1,142 → 1,140, 0 warnings.
- 3: verb heading in the appendix loop of `tools/book.typ` (`block(below: 0.4em, …)` before the participles
  line); show the owner an être heading page after the fix.
- 2 and 3 change the German layout at its next render. The owner approved them knowing that; the German PDF
  is still not re-rendered in this ticket. The German model diff must stay empty. Note:
  `python -m unittest discover tools` overwrites `cache/pdf/de-1-1000.json` with the 2-entry fixture, so
  rebuild the German model after running tests before diffing.
- Update `coga/contexts/course/book-pdf/SKILL.md`: it still says the 25 mm column is kept, and the French
  page count and the colophon wording change.
- Hub `main` has the build commit `f4a7f18` unpushed.
### Finalize (2026-12-06) — done
Applied the owner review, all in `tools/book.typ` (items 4–6 needed nothing):
- 1: colophon without reviewer notes now reads "An automatic reviewer then read everything; what it
  flagged was corrected or checked and left as is."
- 2: person column 25 mm → 27.5 mm. "you (informal, one person)" is on one line; every verb takes 4 pages.
- 3: gap under the verb name 0.4em → 0.95em; checked on the être and passer headings.

Result: `first 1000 french words.pdf` in TowerOfLLM-French, commit `8859e7f`, pushed. 1,176 pages, 12.5 MB,
0 warnings. Before the render: `unittest discover tools` 201 OK, `schema validate` 0 errors, `checker` 0
problems. German model built from the committed code and from the edited tree is byte-identical; a scratch
German render gives 1,140 pages (was 1,142), 0 warnings; nothing rendered or committed in TowerOfLLM-German.
`course/book-pdf` updated (27.5 mm column, heading gap, colophon wording, French measurements).

Left for later: the German PDF still has the old layout, legend sample and colophon until its next render.


## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: Context: book-pdf German-unchanged check (unit tests overwrite the cached German model)
