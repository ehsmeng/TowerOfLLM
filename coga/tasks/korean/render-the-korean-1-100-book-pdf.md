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
step: 1 (implement)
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

branch: korean-book

Plan: vendor Noto Serif/Sans KR (OFL) as script fonts; register in the model only for languages with `registers`; Korean word-boxing show rule for line breaking; guard for missing verbs.json; pilot (--to) for owner approval before the full run.
