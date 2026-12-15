---
title: Render the Spanish 1-200 book PDF
status: in_progress
owner: ehsmeng
contexts:
- course/book-pdf
- spanish/content-generation
workflow:
  name: code/with-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: peer-review
    skills: []
    assignee: other-agent
  - name: open-pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 3 (open-pr)
agent: claude
---

## Description

Render `first 200 spanish words.pdf` (book 1-200, already in `[[books]]` in
`spanish/language.toml`) with `tools.pdf` and publish it at the root of
TowerOfLLM-Spanish. This is stage 5 of `course/new-language`. The content and
the 20-verb appendix are finished and pushed.

Done means: the owner has approved the PDF; it is committed and pushed to
TowerOfLLM-Spanish; that repo's README no longer says the sentences and PDF are
missing; `course/book-pdf` and `coga/context.md` are updated; tests pass; and
the hub PR is merged.

Not in this ticket: audio (stage 6).

### Order of work

1. Render to a file that is not committed and check it (list below):
   `.venv-tools/bin/python -m tools.pdf spanish --repo ../TowerOfLLM-Spanish --out cache/pdf/spanish-trial.pdf`
2. Bring the decisions below to the owner, with the trial PDF.
3. Make the approved changes on a hub branch, with tests, and render again.
4. After the owner approves the PDF, run the same command without `--out`
   (it commits the PDF in the course repo), update the README there, and push.
5. Update `course/book-pdf` (a Spanish section: decisions, page count, size)
   and the Spanish status in `coga/context.md`.

### Decisions for the owner

- **ñ in the word index.** `sort_key` in `tools/pdf.py` folds ñ to n, so the
  index has año, años, antes. Spanish dictionaries treat ñ as its own letter
  after n: antes, año, años. Proposed: sort it the Spanish way, through an
  optional hook in `spanish/wordlist.py` with a neutral default. Only these
  three words move in book 1; a later book would have more.
- **English under the persons in the verb tables.** It now reads "you (informal,
  several)" for vosotros and "they / you (formal)" for ustedes, while the example
  translations say "you all" and "you all (formal)". Proposed: keep it.

### Check

- Two-speaker lines (—¿Está Nuria? —No.): no line ends in a dash, ¿ or ¡.
- Accented letters, ñ, ¿ ¡ and « » print in the book fonts (`pdffonts`).
- Verb appendix: the exceptions in `spanish/content-generation` (haber "ha / hay",
  estar "está / estate", missing imperatives) and long forms fit their columns.
- Front matter and colophon read correctly for Spanish.

## Context

### Trial render (2026-12-15)

The current tools render the full book without code changes: 200 entries, 2,128
sentences, 239 concepts, 0 warnings, 326 pages, 3.8 MB. All fonts are embedded
(EB Garamond and Source Sans 3 only). A text search found no line ending in a
dash, ¿ or ¡. The haber page was checked by eye and looks right; the rest of the
book has not been.

### Constraints

- The word list and learning order are final: do not change `words.json` or
  `spanish/order.txt`.
- No LLM calls are needed, so this ticket has no API cost or secret.
- A text error found in the book is fixed in the course data, not in the PDF.
- If anything under `tools/` changes, give it a neutral default and run the proof
  in `course/new-language` ("Proving the other courses did not change").
- The tests overwrite `cache/pdf/de-1-1000.json` with a fixture; see
  `course/book-pdf`, "Verifying a template change".

### Cited, not attached

- `course/new-language`: the stages and the proof script.
- `course/repos`: rules for the course repos.
- `korean/render-the-korean-1-100-book-pdf`: the previous book ticket.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/57
branch: spanish-book-pdf

## Owner decisions (2026-12-15, on the trial PDF)

- ñ files after n in both indexes, through an optional hook (neutral default).
- Person labels in the verb tables stay as they are ("you (informal, several)").
- No hyphenation in Spanish sentences and their translations (ca-sa, Ma-drid, Lon-don
  in the trial); a per-language setting. Explanations (justified) still hyphenate.
- PDF approved by the owner (2026-12-15), with the headword spacing fix below, for all
  Latin-script books.

## Handoff (implement, 2026-12-15)

Published: TowerOfLLM-Spanish b85b6d4 (PDF, 326 pages, 3.8 MB) and f9c47dc (README), pushed.
Left in this ticket: review, PR and merge of the hub branch. Nothing more to do in the course
repo unless review changes what the Spanish book looks like (then re-render there).

- Hooks `INDEX_LETTERS` and `HYPHENATE` in `<lang>/wordlist.py`, read by `tools/pdf.py`
  (`sort_key`, `build_model`) and `tools/book.typ`; in the model only when set.
- Headword: tails of y/q/p overlapped the translation. The owner was told "the amount Korean
  uses" (0.7 em); that still touched on qué, so it is 1 em, with the gap above the rule cut to
  0.4 em so no extra Spanish page spills. Tell-the-owner item: done in the session.
- German and French PDFs in their repos are not re-rendered; they change at the next render.
- Checked by eye: front matter, about 25 word pages, pages from all 20 verbs (all of the
  exceptions), word index. Not every page. Text search: no line ends in — ¿ ¡.
- Pages 50, 174 and 200 hold only 2-3 lines (spill of a long entry), as in the trial.

## Peer review

`/code-review main...spanish-book-pdf` (default effort) ran twice and returned both times.
- Pass 1, head 6f8d061 (rebased on d13304a): one finding, fixed. The 1 em headword leading also
  spread a translation that wraps; only German #638 etwa did, in all three Latin-script books.
- Pass 2, head f67c472, base d13304a: no important findings.
- Seen on rendered pages: Spanish qué, estar, word index (antes, año, años); German möglich, etwa;
  French aujourd'hui. The published Spanish PDF equals a render from the branch at 40 dpi, so
  no re-render is needed.
- Branch is rebased on main and pushed. Next: `coga open-pr`.

## PR

```yaml
title: "Spanish book PDF: ñ order, no hyphenation in sentences, room under headwords"
author: claude
author_evidence: Implement session ran in Claude Code on claude-opus-5-5.
head: f67c4722ca4a9c916656d6cedb6c03aabe8ef2e5
base: d13304a3dab9ff297c12fa07e68053a372244063
depth: skim
rationale: Small layout change in the shared template; the headword spacing also changes German and French at their next render.
implementation: Adds the optional INDEX_LETTERS and HYPHENATE hooks (set for Spanish), widens the space under Latin-script headwords (a translation that wraps keeps normal line spacing), and documents the published Spanish book.
deviations: Headword leading is 1 em, not the 0.7 em first proposed to the owner, because 0.7 em still touched.
limitations: Not every page was checked by eye. The published German and French PDFs keep the old spacing until re-rendered.
files:
  README.md: Spanish course status.
  coga/context.md: Spanish course status and test count.
  coga/contexts/course/book-pdf/SKILL.md: Owner decisions and measurements for the Spanish book.
  spanish/wordlist.py: Sets INDEX_LETTERS and HYPHENATE.
  tools/book.typ: Reads both settings; headword spacing for Latin-script books.
  tools/frequency.py: Documents the two hooks in the wordlist contract.
  tools/pdf.py: Sort key with own letters; both settings in the book model.
  tools/test_pdf.py: Tests for the sort key, the model keys and the Spanish settings.
review:
  reviewer: claude
  kind: self
  status: passed
  head: f67c4722ca4a9c916656d6cedb6c03aabe8ef2e5
  base: d13304a3dab9ff297c12fa07e68053a372244063
  detail: /code-review returned on this head with no important findings. An earlier pass found one (loose spacing in a wrapped translation, German etwa), fixed in this head. Fresh session, but the same agent type as the author.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: f67c4722ca4a9c916656d6cedb6c03aabe8ef2e5
    base: d13304a3dab9ff297c12fa07e68053a372244063
    detail: 457 tests, all OK.
  - command: pdftoppm -r 40, page by page, all five books rendered before and after the review fix
    status: passed
    head: f67c4722ca4a9c916656d6cedb6c03aabe8ef2e5
    base: d13304a3dab9ff297c12fa07e68053a372244063
    detail: Only German page 670 (etwa) changed, as intended. Spanish, French, Hebrew and Korean identical. Run on the same files just before they were committed.
  - command: dump.py from course/new-language, main against the branch, for german french hebrew
    status: not-run
    detail: Not repeated in review. It passed in the implement step with no differences; tools/*.py has not changed since.
```
