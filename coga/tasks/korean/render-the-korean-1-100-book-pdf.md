---
title: Render the Korean 1-100 book PDF
status: in_progress
owner: ehsmeng
agent: claude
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
---

## Description

Render 'first 100 korean words.pdf' (book 1-100, already in korean/language.toml [[books]]) with tools.pdf and tools/book.typ into TowerOfLLM-Korean, commit and push it there, and land any hub tools/ changes on a branch and PR.

Done when the Korean PDF is pushed to TowerOfLLM-Korean, the hub PR (template,
fonts, `course/book-pdf` update) is open with tests passing and German, French
and Hebrew proven unchanged, and the owner has approved the register look on a
pilot page.


### Requirements
- Hangul in a font under an open licence (candidate: Noto Serif KR / Noto Sans KR,
  SIL OFL; must be downloaded and vendored, see Context). Add it the way Hebrew's script font
  was added (`script-fonts` in `tools/book.typ`, credited in the colophon), not as
  a Korean branch. Check by eye on a pilot page that Hangul sits well next to EB
  Garamond (size, baseline, line height) and that the romanization line reads
  cleanly, including hyphenated particle forms such as `-eun`, `-ieyo`.
- Register: every Korean sentence carries `register` (casual / polite), but
  `book.typ` prints none today. Show it compactly in the sentence rows and
  explain it once in the how-to-use section. Grammar examples (and
  `WordListItem`s) carry `register` too; propose whether they get the mark. Language-neutral: driven by
  `registers` in `language.toml`, so German/French/Hebrew (no registers) are
  unaffected. Propose the look to the owner on a pilot page before the full run.
- Line breaking: Korean breaks between words (spaces), not between any two
  syllables; make sure Typst doesn't break inside a word. `lang: "ko"` alone
  probably does not do it (Unicode line breaking allows a break between any
  two Hangul syllables, and Typst has no `keep-all`). Test it; the fallback is
  to box each word with a show rule, as the RTL rule boxes phrases.
- Check by tool, not only by eye (the owner does not read Korean): text
  extracted from the PDF shows no line ending mid-word, and `pdffonts` lists
  the Korean fonts as embedded.
- No verb appendix (Korean has no `json/verbs.json`; the book must render without one).
- Prove the German, French and Hebrew book models (`cache/pdf/*.json`) and PDFs unchanged.
- Tests pass: `.venv-tools/bin/python -m unittest discover tools`.
- Pilot gate: during implement, show the owner a pilot page (`--to`) with the
  register options and the Hangul setting, and wait for approval before the
  full run. In an attended session ask directly; unattended, `coga block`.
- Push (owner, 2026-12-13): after the pilot is approved, render the full book
  and push it to TowerOfLLM-Korean origin/main at the end of implement, ahead
  of peer review and the hub PR, as Hebrew did; re-render and push again if
  review changes the template.
- Record the Korean decisions (fonts, register look, line breaking) in a new
  "Korean" section of `course/book-pdf`, in the same PR.

### Inputs
- TowerOfLLM-Korean: 100 entries, 931 sentences (658 casual / 273 polite), 85
  grammar concepts, translit on all entries; pushed at 2136ebd (hub PR #46).
- Owner doesn't read Korean: rendering issues must be checked by tooling or
  described plainly, not left to the owner's eye.

## Context

### Cited, not attached
- `coga/contexts/course/book-pdf/SKILL.md` (ref `course/book-pdf`): read it
  first. This ticket edits it, so it is not attached. The sections you need:
  "Right-to-left books" (how Hebrew's script fonts were added: listed after EB
  Garamond / Source Sans 3 so they supply only the missing script, OFL texts
  vendored in `fonts/`) and "Verifying a template change".
- `korean/content-generation` and `course/repos`: cited for provenance only.
  The facts this task uses are copied below.

### Code facts (2026-12-13)
- `tools/book.typ`: `serif` / `sans` are font fallback lists
  (`("EB Garamond", "Noto Serif Hebrew")`). `script-fonts` pairs a regex on
  `D.language.native_name` with the fonts the colophon credits. Korean needs a
  Hangul entry (U+AC00–D7AF, plus U+1100–11FF and U+3130–318F) and its fonts
  added to `serif`/`sans`. `target()` sets `lang: L` on target-language text.
- `pdf.compile_pdf` sets `ignore_system_fonts=True` with
  `font_paths=[fonts/]`, so installed system fonts (only Noto CJK `.ttc` here)
  are never used. Download the Korean-only Noto Serif KR / Noto Sans KR (OFL)
  into `fonts/` with their OFL texts, as was done for Hebrew. Static KR files
  are several MB per weight: vendor only the weights the template uses, and
  report the total added size to the owner at the pilot (a variable font or a
  subset is the alternative if it is too large).
- Neither `tools/pdf.py` nor `book.typ` reads `register` today. Put it in the
  model only for languages with `registers` in `language.toml`, so the
  German/French/Hebrew models stay byte-identical (like `language.dir` and
  `translit`).
- `korean/language.toml` has `registers = ["casual", "polite"]` and the
  `[[books]]` entry id `1-100`, file `first 100 korean words`.
- TowerOfLLM-Korean `json/` has `entries/`, `grammar.json` and `words.json`
  but no `verbs.json`. The book does NOT render without one today:
  `tools/pdf.py` (verbs loading, near line 320) falls back to
  `docs/example/<lang>/json/verbs.json`, which exists only for German, so
  Korean raises `BookError`; and `book.typ` prints the verb appendix (near
  line 370) unconditionally. Both need a guard for "no verbs" that keeps the
  German (illustrative example), French and Hebrew models unchanged.

### Korean facts (from `korean/content-generation`)
- Each sentence uses one register, casual (반말) or polite (해요체, -ㅂ니다).
  Forms 1-28 are almost all casual; the first polite verb is 있어요 (#29).
- Hangul only: numbers as words, no Latin, no Hanja, no quotation marks,
  standard spacing.
- Romanization: one per headword, Revised Romanization as pronounced,
  lowercase. A leading hyphen on particles, copula forms and plural 들
  (`-eun`, `-ieyo`, `-deul`).
- Register look: the owner has no preference and asked the agent to propose
  options on the pilot page. The owner does not read Korean.

### Verification recipe (Hebrew ticket, PR #40)
- Rebuild the German, French and Hebrew models before and after the change and
  diff them (identical except `built`). Compare the full PDFs after stripping
  CreationDate/ModDate, `/ID` and XMP ids; two runs of unchanged code differ
  only there.
- The unit tests overwrite `cache/pdf/<code>-<book>.json` with the fixture, so
  rebuild the models after running the tests and before diffing.
- `python -m tools.pdf korean --repo ../TowerOfLLM-Korean --push` commits and
  pushes the PDF; `--to` / `--out` pilots are not committed.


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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/47
branch: korean-book

## Implement handoff (2026-12-13)

Done in implement (attended; owner present):
- Hub branch `korean-book` pushed, head 694bd8b (one commit on origin/main 7c6d51b).
  Changes: `tools/book.typ` (Noto Serif/Sans KR in serif/sans + script-fonts;
  Hangul word-boxing show rule; register mark; how-to-use register paragraph with
  the first polite sentence as sample; appendix guard; Hangul index initials by
  initial consonant; 0.7em headword leading for Hangul), `tools/pdf.py`
  (`language.registers` + `register` on sentences/examples only when language.toml
  has registers; no verbs.json and no illustrative copy -> `appendix: null`;
  docstring), `tools/test_pdf.py` (new `Registers` class, 4 tests), fonts (5 KR
  OTFs subset to Hangul, 15 MB, + 2 OFL texts), `docs/format.md` (verbs.json
  optional), `coga/context.md` (398 tests), `course/book-pdf` new "Korean" section.
- Korean PDF pushed to TowerOfLLM-Korean origin/main 5a46c40 (114 pages, 1.5 MB).
  Also there: 9aa25d2 drops entry 14 는's sentence-less present-modifier meaning.

Owner decisions (this session):
- Register look: option C, grey ` · polite` after the English; casual (first
  register) unmarked; grammar examples marked the same way; no headword mark.
  Rejected: A (small-caps POLITE after the Korean, non-default only), B (tag on every sentence).
- Fonts: keep all weights (Serif R/M/SB, Sans R/M; 15 MB). Rejected: drop Serif
  Medium (11 MB), 2,350-syllable cut (3 MB).
- Entry 14: owner first asked for ahead sentences; `tools.generate --fill-ahead`
  failed 4 attempts ("does not use the form 는": the modifier is always written
  on a verb, 있는/하는 are separate forms). Owner then said "do what you think is
  best": meaning dropped, taught on 있는 (#72, grammar modifier.present_neun).

Verification:
- Line breaking: Typst `lang: "ko"` alone breaks mid-word (tested). With the
  box rule, a tool check over `pdftotext` output (line-end tokens vs Hangul
  words in the model) finds 0 mid-word breaks (1 false positive: title "건 = 거 + 는"
  followed by its paragraph); the same check finds 17 without the rule.
  (`pdftotext -raw` drops inter-word spaces in all books; use default mode.)
- `pdffonts`: all 5 KR fonts embedded (subset).
- German/French/Hebrew: models identical except `built`; full PDFs byte-identical
  after stripping dates/IDs (baseline rendered before any change).
- Korean data: `tools.schema validate` 0 errors, `tools.checker` 0 problems.

Next steps: peer review is done (see below). Next: open the hub PR (`open-pr` step).

## Peer review (2026-12-13)

- Form: Claude `/code-review` (default effort) on `main...korean-book`, run as a
  forked skill in an attended peer-review session. It **returned**. It covered head
  a275bfd (694bd8b rebased onto main f1a0477; the rebase only moved coga state).
  This was a self-review: the same agent family (Claude Opus 5.5) implemented the
  change, so the review is not independent.
- Findings, both confirmed and fixed in 94f86db:
  1. Index: `str.to-unicode(upper(c))` crashed the build when `upper()` returned
     more than one character (ß -> SS; reproduced). The Hangul initial is now taken
     from the raw first codepoint, before `upper()`.
  2. A missing verbs.json with no illustrative copy dropped the appendix silently.
     It now gives an `m.warn` ("the book has no verb appendix"). The test asserts the warning.
     Warnings are not printed in the book, so PDFs are unchanged.
- The fixes were checked by this session, not by a second review run (small diff).
- After the fixes: 398 tests OK. de/fr/he models are identical to main's except
  `built`. Their PDFs differ from main's only in Info dates, XMP dates/ids and
  the trailer /ID; every differing byte was checked. The Korean re-render matches
  the pushed 5a46c40 the same way, so no re-push was needed.

## PR

```yaml
title: "Render Korean books: Hangul fonts, registers, word-level line breaks"
author: claude
author_evidence: Attended implement session (Claude Opus 5.5, coga launch); review fixes in the attended peer-review session. See Implement handoff.
head: 94f86db060916f9afafd586828c2eb0ecd8ac73f
base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
depth: deep
rationale: >
  Template and model change shared by every language; risk is regressions in
  the German/French/Hebrew books, covered by the byte-level model/PDF diff.
  Review was a self-review, and the final fix commit was checked by the session, not re-reviewed.
implementation: >
  Language-neutral additions keyed on the data: Hangul in native_name (fonts,
  word boxing, index initials, headword leading), language.toml registers
  (register marks), missing verbs.json (no appendix, with a warning).
deviations: >
  Index initials grouped by Hangul initial consonant (not in the ticket; needed for a usable Korean index).
  Korean data change (entry 14 meaning dropped), owner-approved, in the course repo.
limitations: >
  Fonts add 15 MB to the hub (owner accepted). The register explanation sentence is worded
  for casual/polite only (shown only when registers are exactly those). Every Korean build
  prints one warning (no verb appendix); intended.
files:
  tools/book.typ: Hangul fonts, word boxing, register marks and legend, appendix guard, index initials (ß-safe)
  tools/pdf.py: register in model only with registers; no-verbs appendix null with warning; docstring
  tools/test_pdf.py: Registers tests (model keys, no-verbs warning, compile)
  fonts/NotoSerifKR-Regular.otf: Hangul serif font (OFL, subset)
  fonts/NotoSerifKR-Medium.otf: Hangul serif font (OFL, subset)
  fonts/NotoSerifKR-SemiBold.otf: Hangul serif font (OFL, subset)
  fonts/NotoSansKR-Regular.otf: Hangul sans font (OFL, subset)
  fonts/NotoSansKR-Medium.otf: Hangul sans font (OFL, subset)
  fonts/OFL-NotoSerifKR.txt: licence with subset note
  fonts/OFL-NotoSansKR.txt: licence with subset note
  docs/format.md: verbs.json optional
  coga/context.md: test count 398
  coga/contexts/course/book-pdf/SKILL.md: Korean decisions, measured size
review:
  reviewer: claude
  kind: self
  status: passed
  head: a275bfd0feb6a893ca18ad6a265b6974c250c98a
  base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
  detail: >
    Claude /code-review (default effort), forked skill, returned with 2 important findings
    (index ß crash; silent missing appendix), both fixed in 94f86db. Self-review: same agent
    family as the implementer. The fix commit was checked by the session, not by a second review run.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 94f86db060916f9afafd586828c2eb0ecd8ac73f
    base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
    detail: Ran 398 tests, OK.
  - command: render de/fr/he from a main worktree and from 94f86db, diff models and PDFs
    status: passed
    head: 94f86db060916f9afafd586828c2eb0ecd8ac73f
    base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
    detail: Models identical except built; PDFs differ only in Info/XMP dates, XMP ids, trailer /ID.
  - command: render Korean at 94f86db vs pushed TowerOfLLM-Korean 5a46c40 PDF
    status: passed
    head: 94f86db060916f9afafd586828c2eb0ecd8ac73f
    base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
    detail: Identical except dates/IDs; no re-push needed.
  - command: pdffonts + pdftotext line-break check on the pushed Korean PDF
    status: passed
    head: 94f86db060916f9afafd586828c2eb0ecd8ac73f
    base: f1a04770c0f3edb654d77aea4cd865a9a2ba4271
    detail: 5 KR fonts embedded (subset); 0 mid-word breaks (17 without the box rule). Run in implement; template output unchanged since.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/render-the-korean-1-100-book-pdf`
Recorded: 2026-12-13T14:15:59+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: author must be a string.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/render-the-korean-1-100-book-pdf`
Recorded: 2026-12-13T14:16:07+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.
