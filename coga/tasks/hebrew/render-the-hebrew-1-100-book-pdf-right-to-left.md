---
title: Render the Hebrew 1-100 book PDF right-to-left
status: in_progress
owner: ehsmeng
contexts:
- course/book-pdf
- course/repos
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

Render 'first 100 hebrew words.pdf' (book 1-100) with tools.pdf and tools/book.typ.

### Requirements
- Right-to-left layout for Hebrew with correct bidi in mixed Hebrew/English lines (translations, grammar notes, parenthetical glosses). Typst supports RTL; book.typ currently assumes LTR throughout. Add text direction as a language setting with an LTR default, not a Hebrew branch.
- A font with good niqqud placement under an open license (candidates: Noto Serif Hebrew, SBL Hebrew; check licenses). Check dagesh/shin-dot rendering by eye on a pilot page.
- Prove the German and French book models (cache/pdf/*.json) and PDFs unchanged.
- See course/book-pdf.
- Verb appendix (`json/verbs.json` exists; built by hebrew/generate-the-hebrew-verb-appendix): `tools/book.typ` prints the Hebrew `participles.infinitive` as "infinitive participle <form>"; label it as the infinitive. Render present cells of אֲנִי / אֲנַחְנוּ written "a / b" (both genders) cleanly. Deferred from the hebrew/hebrew-verb-appendix peer review (2026-12-11).

## Context

### Inputs (ready 2026-12-11)
- Content uses the Israeli cast (יוֹסִי, דָּנִי, עִידּוֹ, רוֹנִית, מָאיָה, לִיאַת)
  and Israeli cities, with entry 60 (כְּ) fixed: TowerOfLLM-Hebrew 238fc67
  (hub PR #27).
- `json/verbs.json` is pushed: TowerOfLLM-Hebrew 2c24f76 (hub PR #34). Tense
  labels come from the `tense_label` hook (e.g. the literary present of הָיָה).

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/40
branch: hebrew-rtl-book

## Plan (owner decisions, 2026-12-11)

- Pairs (sentences, grammar examples) and verb tables mirror for an rtl
  language: Hebrew column flush right, English flush left.
- Book frame stays an English LTR book (left binding, header number left of
  headword, English headings/indexes).
- Print `translit` under the headword before the translation, for any entry
  that has one.
- Fonts: Noto Serif Hebrew + Noto Sans Hebrew (OFL) as fallbacks after
  EB Garamond / Source Sans 3. SBL Hebrew rejected: not an open license.
- Direction comes from the existing `DIRECTION` hook in `<lang>/wordlist.py`
  (default "ltr").

## Implement handoff (2026-12-11)

Done on `hebrew-rtl-book` (f12b098, pushed). Decisions and how it works are
recorded in `coga/contexts/course/book-pdf` § "Right-to-left books" (committed
with the code).

- `tools/pdf.py`: reads `DIRECTION` (BookError unless ltr/rtl); model gets
  `language.dir` only when rtl, entry `translit` only when set (in
  `SMART_KEYS`), so LTR models stay byte-identical.
- `tools/book.typ`: `RTL` flag; `target()` sets dir rtl; `quoted()` boxes
  target words in English lines (ahead note, "of <base>", "form of",
  participles); `over()` stacks target/English as separate paragraphs for RTL;
  pairs and tense tables mirror; § marks boxed LTR; doc-level show rule boxes
  RTL phrases in English strings (fixed `שֶׁל + 1st person` morph jumbling);
  headword leading 0.9em for RTL (niqqud touched the translit line); index
  initials use the first codepoint (no niqqud); colophon credits Noto Hebrew
  when native_name is Hebrew script; "infinitive" key prints as "infinitive".
- Fonts vendored: Noto Serif Hebrew Regular/Medium/SemiBold/Bold, Noto Sans
  Hebrew Regular/SemiBold, OFL texts (notofonts/hebrew releases
  NotoSerifHebrew-v2.004, NotoSansHebrew-v3.001, `full/ttf`).
- Verification: German and French models rebuilt before/after are
  byte-identical; full PDFs identical after stripping CreationDate/ModDate,
  /ID and XMP ids (two runs of unchanged code differ only there). Script:
  normalise those fields, compare bytes. Hebrew: dagesh, shin/sin dots,
  hataf vowels checked by eye at 400 dpi; longest "a / b" present cell
  (מְדַבְּרִים / מְדַבְּרוֹת) fits one line.
- Book rendered: TowerOfLLM-Hebrew 5548712 `first 100 hebrew words.pdf`
  (172 pages, 2.5 MB), pushed to origin/main at the owner's request
  (2026-12-11), ahead of the hub PR. Re-render and push again if the template
  changes in review.
- Known limitation (accepted in context): a Hebrew sentence quoted in an
  explanation with an internal comma shows its halves left to right
  (`relative.mi_she`, `politeness.bevakasha`); fixing needs data markup.
- Typst lays out word-index rows for Hebrew right to left (number left, form
  flush right): left as is, it reads naturally.

## Peer review (2026-12-11)

- Branch rebased onto main a73fced (only coga state had moved; clean), then
  `/code-review main...hebrew-rtl-book` (default effort) **returned** on head
  501e364 / base a73fced. Reviewer: Claude Opus 5.5 in this peer-review
  session, same model family as the implementer, so not independent.
- 4 findings, all latent for book 1 (checked against the data: no geresh
  forms or translit apostrophes in entries 1-100; the 13 geresh forms are ranks
  652-4748):
  1. Fixed: smart_quotes curled `'`/`"` in Hebrew words; now ׳/״ between
     Hebrew-script characters.
  3. Fixed by 1: ׳/״ are script Hebrew, so the template's phrase regex keeps
     the word one box.
  4. Fixed: translit apostrophes are always ’ (`ha-'ír`, `'od`).
  2. Accepted by the owner as a limitation (recorded in course/book-pdf): the
     RTL phrase box can't wrap; the longest quoted phrase in book 1 is 6 words.
     The suggested per-word box would reverse word order.
- Fixes ae56d51 + context note ba6f5aa were self-reviewed only (not covered
  by the tool review). Verified: 317 tests OK; de and fr models identical to a
  main build; de/fr PDFs identical to main and he PDF identical to the pushed
  TowerOfLLM-Hebrew 5548712 once dates and /ID are stripped. No re-render needed.
- PDF output is a surface tests can't reach: the owner viewed the rendered
  Hebrew PDF this session and approved it ("the pdf looks great").

## PR

```yaml
title: Render right-to-left course books (Hebrew 1-100)
author: claude
author_evidence: Implement and peer-review sessions ran as Claude Opus 5.5 (claude-opus-5-5) under coga launch.
head: ba6f5aa02161377950ccc6d5e28ed02e631de619
base: a73fcede204e5dc34f759ff5f9655fe7ae5ce358
depth: deep
rationale: Shared template change affecting every book; LTR byte-identity was verified, but the RTL layout is new, checked by eye and by the owner, and the only code review is a same-model review.
implementation: DIRECTION hook drives an RTL mode in book.typ (mirrored pairs and verb tables, bidi isolation of RTL phrases in English text, translit line, Hebrew fallback fonts); infinitive label fix; geresh/gershayim and translit apostrophes typeset correctly.
deviations: Also prints translit (owner decision 2026-12-11, not in the ticket text).
limitations: Hebrew sentences quoted with an internal comma inside English explanations show their halves left to right; an RTL phrase quoted in English can't wrap (fine for book 1, longest 6 words). The course-repo PDF (TowerOfLLM-Hebrew 5548712) was pushed before this PR; the review fixes leave it byte-identical apart from dates and ids.
files:
  coga/contexts/course/book-pdf/SKILL.md: Record the owner's RTL layout decisions, fonts, the measured Hebrew build, and the review-time geresh and phrase-box decisions.
  docs/format.md: List the vendored Hebrew fonts.
  fonts/NotoSansHebrew-Regular.ttf: Hebrew fallback for sans labels and index initials.
  fonts/NotoSansHebrew-SemiBold.ttf: Hebrew fallback for semibold sans labels.
  fonts/NotoSerifHebrew-Bold.ttf: Hebrew fallback, bold weight.
  fonts/NotoSerifHebrew-Medium.ttf: Hebrew fallback, medium weight.
  fonts/NotoSerifHebrew-Regular.ttf: Hebrew fallback for target text.
  fonts/NotoSerifHebrew-SemiBold.ttf: Hebrew fallback for headwords and verb forms.
  fonts/OFL-NotoSansHebrew.txt: License for the vendored Noto Sans Hebrew.
  fonts/OFL-NotoSerifHebrew.txt: License for the vendored Noto Serif Hebrew.
  tools/book.typ: RTL layout mode, bidi isolation, translit, infinitive label, niqqud-free index initials.
  tools/pdf.py: Read DIRECTION; add language.dir and entry translit to the model only when set; geresh/gershayim between Hebrew letters; translit apostrophes as U+2019.
  tools/test_pdf.py: Cover the dir/translit keys, LTR model unchanged, bad DIRECTION, RTL compile, geresh and translit apostrophes.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 501e364
  base: a73fcede204e5dc34f759ff5f9655fe7ae5ce358
  detail: Claude Opus 5.5 via /code-review at default effort (tool returned); same model family as the implementer, so not independent. 4 findings, all latent for book 1; 1, 3, 4 fixed in ae56d51, 2 accepted by the owner as a recorded limitation. ae56d51 and ba6f5aa (docs only) postdate the tool review and were self-checked.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: ae56d518d8038a49e9c00e1a9b1a1e1b103b19e7
    base: a73fcede204e5dc34f759ff5f9655fe7ae5ce358
    detail: Ran 317 tests, OK. ba6f5aa changes only the context file.
  - command: python -m tools.pdf german/french/hebrew --repo ../TowerOfLLM-<Lang> --out <scratch>, versus a main worktree build and the pushed Hebrew PDF; models compared without `built`, PDFs with dates and /ID stripped
    status: passed
    head: ae56d518d8038a49e9c00e1a9b1a1e1b103b19e7
    base: a73fcede204e5dc34f759ff5f9655fe7ae5ce358
    detail: de and fr models and PDFs identical to main; he PDF identical to TowerOfLLM-Hebrew 5548712.
  - command: python -m pytest
    status: not-run
    detail: The repo's suite is unittest-based (CLAUDE context); ran unittest discover instead.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`
Recorded: 2026-12-11T17:55:33+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`
Recorded: 2026-12-11T17:55:41+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`
Recorded: 2026-12-11T17:55:47+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.
