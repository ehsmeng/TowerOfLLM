---
title: Capture the add-a-language procedure in a new-language context
status: in_progress
owner: ehsmeng
workflow:
  name: docs/with-review
  steps:
  - name: implement
    skills: []
    assignee: agent
    requires: branch
  - name: peer-review
    skills: []
    assignee: other-agent
  - name: open-pr
    skills: []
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

Write a new context, `course/new-language`, that tells an agent how to add a
language to the course and how to prove the existing courses did not change,
and link it from `coga/context.md`. Today each porting ticket re-specifies
this; the only written version is `german/word-list` § "Porting to another
language", which covers the word list alone. French and Hebrew both repeated
the discovery, and the Korean draft (korean/build-the-korean-word-list)
restates the same rules, so this should land before Korean starts.

Done means: the context is merged and linked; an agent starting a language can
follow it from empty course repo to audio without reading old tickets; every
hook, command and path in it was checked against current code; and each
"unchanged" check in it was run once for German, French and Hebrew. This branch
changes no code, so those runs prove the commands: with current `main` as both
baseline and candidate they report no difference and leave the course repos
clean. Put the commands and results on the blackboard, or the reason a check
could not run.

### What the context covers

- The order of work: course repo, word list, content, verbs, book, audio; for
  each stage, the inputs to create, the tool, the gate before the next stage
  (e.g. the owner signs off the learning order before content exists), and a
  link to the topic that owns the detail.
- The rule: language behaviour goes in `<lang>/wordlist.py` hooks with neutral
  defaults, not in `if language == ...` branches in `tools/`. Audio is the
  exception today: say so and list its per-language settings (below).
- Which hooks exist, by stage: name, the tool that reads it, required or
  optional. Where a module docstring already explains a hook, point there.
- The checks that other languages are unchanged, with safe commands (below).
- What Hebrew added beyond French (non-Latin script, right to left, outside
  models, headword transliteration), as a guide to what a new script can need.

### Out of scope

- Any change under `tools/` or `<lang>/`, including new tests or pins. Record
  a gap in the context as a known gap instead.
- Korean decisions, and editing the Korean ticket.
- Repeating what another topic owns: link to it.

## Context

Docs only, in this hub; no course repo is changed. Origin: Dream 2026-12-10
knowledge scan.

### Owner decision: word lists and learning order are final (2026-12-13)

For every language, the published frequency list (`json/words.json`) never
changes, and neither does the learning order (the reorders in
`<lang>/order.txt`) unless the owner explicitly says so. Never regenerate,
reorder or commit either one as part of other work, this ticket included. A new
language's list becomes final when the owner signs it off. State this rule in
the new context, and bring the word-list contexts into line with it.

### Files to edit (read them first; not attached)

- `coga/contexts/course/new-language/SKILL.md`: new. Aim for about a page or
  two, as the other `course/*` topics link out for detail.
- `coga/contexts/german/word-list/SKILL.md` § "Porting to another language":
  move the general part to the new context and leave a one-line pointer. Keep
  the genitive-s exclusion rule findable. In § "Changing the list", state the
  owner decision above; today it describes rebuilding as routine.
- `coga/contexts/french/word-list/SKILL.md` and
  `coga/contexts/hebrew/word-list/SKILL.md`: state the same decision in a line,
  and fix any text that contradicts it.
- `coga/context.md`: add `course/new-language` to the focused-contexts list,
  and `course/repos`, which is missing from it.

### Topics to link to (cited, not attached)

All under `coga/contexts/`:

- `course/repos` § "New course repo checklist": standing up the repo.
- `course/book-pdf` § "Verifying a template change": the book-model check;
  § "Right-to-left books".
- `course/audio`, the "Porting" bullet: loudness and pauses are inherited from
  German until set by ear, symbol spelling is per language, and a spelling
  reform needs `<lang>/spelling.txt`. The owner picks the voice, licence first.
- `hebrew/content-generation` § "Hooks"; `french/content-generation` (intro and
  § "Verb appendix").
- `hebrew/word-list`: word-list decisions for a non-Latin script.

### Facts to start from (checked 2026-12-13; re-check against the code)

- `frequency.load_language_module` requires `EXPORT_URL`, `modernize`,
  `split_clitics`, `is_excluded`. `tools.verbs` also requires `VERBS`
  (`verbs.load_verb_lang`). The other module-level hooks are optional; find
  them by grepping `tools/` for both `getattr(lang` and `hasattr(lang`
  (`preprocess` uses the latter). The `tools/frequency.py` docstring documents
  the word-list hooks.
- The keys of `VERBS` are the fields of `verbs.VerbLang`, documented there;
  fields without a default are required (`key`, `name`, `code` are filled in).
- `tools/audio.py` does not load `wordlist.py`. Its per-language settings are
  tables keyed by language code (`TARGET_DBFS`, `PAUSE`, `TEMPO`, `CARRIER`,
  `WHISPER_MODEL`, `SCORE_WITHOUT_CARRIER`), French branches in the number and
  symbol spelling, and the voice file `tools/ref_<code>.wav`.
- Settings also live in `<lang>/language.toml`, and some languages have extra
  input files (`spelling.txt`, `homophones.txt`).

### The unchanged checks, and their traps

Compare `main` with the branch, using the same `cache/`; do not assume the
committed output is a valid baseline. The checks need this host's gitignored
`cache/` and the course checkouts.

- **Word list.** `python -m tools.frequency <lang> --repo ...` overwrites
  `json/words.json` in the course repo and commits it when it differs (on a
  validation error it leaves the file modified), so using it as a check commits
  the regression. `frequency.build(root)` returns the list without writing it;
  it downloads the export if `cache/` has none.
  The committed file is a baseline only when the export sha256 in its `notes`
  matches the cached export. French and Hebrew match; German does not
  (committed from `e16c57e6...`, cached `28dafacb...`), so German must be
  compared build against build.
  The check only compares in-memory builds; it never writes a list.
- **Verb prompts and schemas.** German and French are pinned by sha256 in
  `tools/test_verbs.py` (`GermanUnchanged`, `FrenchAndSchemasUnchanged`).
  Hebrew is not pinned: known gap.
- **Content prompts** (`generate.prompts_for`, and the `tools.repair`
  prompts). No hash pin in the tests: known gap. Render them on `main` and on
  the branch and diff.
- **Verb ranking.** `tools.verbs --rank-only` overwrites
  `cache/verbs/<lang>/ranking.json`: copy it first, then diff. It needs
  `TOWER_ANTHROPIC_KEY` set even when everything is cached, and makes paid
  calls for any share missing from `shares.json`. Set a dummy key so that a
  miss fails instead of billing. Do not pay for calls in this ticket; if the
  cache is incomplete, record that.
- **Book model.** Diff `cache/pdf/<code>-<book id>.json` before and after
  (identical except `built`). `python -m unittest discover tools` overwrites
  `cache/pdf/de-1-1000.json` with a test fixture (it looked like the fixture on
  2026-12-13), so rebuild the baseline first, and again after running tests. A
  full-book `tools.pdf` run commits the PDF in the course repo; pass `--out` to
  avoid that.
- **Audio.** No unchanged check exists: known gap, unless `course/audio`
  already describes one.
- Run from `.venv-tools`, not `.venv` (see the repo context).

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/42
branch: new-language-context

## Decisions (owner, 2026-12-13, in session)

- The word-list rebuild comparison is dropped from the procedure: finished
  lists are never rebuilt, not even in memory as a check. Instead: no git diff
  on `words.json` / `order.txt`, and the sentence checker over each course.
  This supersedes the "Word list" check in the ticket body.
- The comparison script goes into the context itself (no change under
  `tools/`). Accepted tradeoff: no test covers it, so it can go stale.

## Implement handoff (2026-12-13)

Branch pushed, no PR yet. New `course/new-language`; the final-list rule in
the three word-list contexts; `coga/context.md` links `course/new-language`
and `course/repos`. No change under `tools/` or `<lang>/`.

Checks run (commands and script are in the new context, run as extracted
from the page; `main` against the branch):

| Check | German | French | Hebrew |
|---|---|---|---|
| `words.json` diff vs origin/main, `order.txt` diff vs main | none | none | none |
| `checker.check_language` | 0 problems, same | 0, same | 0, same |
| Content, repair, contrib and verb prompts; request schemas | same | same | same |
| Fresh verb index and verb ranking (no paid calls; shares cache complete) | same | same | same |
| Book model | same | same | same |

- Course repos and `cache/` were unchanged afterwards (HEADs, status, file
  sizes and times compared).
- Negative control: one edit each in a scratch copy of `checker.py`,
  `repair.py`, `verbs.py` and `pdf.py` was reported as a difference.
- Hooks in the page's table were matched against every `getattr`/`hasattr` on
  the language module in `tools/`: none missing. `coga validate`: no issues.
- Not run: the unit tests (no code changed; they overwrite a cached book
  model) and any audio check (none exists: known gap in the page).
- Before the owner dropped it, the in-memory list rebuild was run once, in
  scratch only: base and checkout equal; German differs from the published
  list at 4,164 positions (newer export), French and Hebrew forms match.

For the owner: the Korean draft still asks for the dropped rebuild comparison
(its "Done means" line); not edited, out of scope here. `../TowerOfLLM-Hebrew`
is 18 commits behind origin; left as is.

## Peer review

2026-12-13, Claude Opus 5.5, fresh session. Same agent as the implementer, so
self-review, not independent. Verdict: accurate and in scope; two small fixes
applied in a6d401b (branch rebased on main, pushed):

- Audio known gap: said a re-record reproduces unchanged lines. Not true for
  two-sentence German and French lines recorded before `SENTENCE_PAUSE`
  (`course/audio`); now stated.
- Word-list diff compares with `origin/main`, so it misses an already pushed
  list; added to Known gaps, with the `git log` to look at.

Checked: hook table against every `getattr`/`hasattr` on the language module
(none missing), audio tables and code branches, CLI flags, `VerbLang` fields,
section links. Script re-extracted from the page and run at the final head:
unchanged for all three courses, checker 0 problems, `cache/` and course JSON
untouched. Negative control (a prompt word changed in scratch) was reported.

Left as nits: the check commands name the three current courses, so a finished
new language must be added by hand; Hebrew's `reorder_exempt` forms are not in
the stage 2 examples.

## PR

```yaml
title: Add a context for adding a language to the course
author: claude
author_evidence: Implement commit is co-authored by Claude Opus 5.5; see the implement handoff.
head: a6d401bbf028f12d47ab4da77bf3dbc5261b789c
base: 225a53bbf713f394a018aa975f08cdf46907912c
depth: skim
rationale: Docs only. Read the stage table and its owner gates, and the wording of the final-list rule in the word-list contexts.
implementation: New context course/new-language with the order of work, the hooks by stage, the audio settings and a script that compares the existing courses before and after a change. The word-list contexts now say that published lists and learning order are final.
deviations: The ticket's in-memory word-list rebuild comparison was dropped by the owner on 2026-12-13; the page uses git diffs and the sentence checker instead.
limitations: No test covers the script embedded in the page. Audio has no unchanged check. The Korean draft ticket still asks for the dropped rebuild comparison.
files:
  coga/context.md: Link course/new-language and course/repos in the focused-contexts list.
  coga/contexts/course/new-language/SKILL.md: The new procedure, hook table and comparison script.
  coga/contexts/french/word-list/SKILL.md: State that the list and learning order are final.
  coga/contexts/german/word-list/SKILL.md: State the final-list rule and point the porting section to the new context.
  coga/contexts/hebrew/word-list/SKILL.md: State that the list and learning order are final.
review:
  reviewer: claude
  kind: self
  status: passed
  head: a6d401bbf028f12d47ab4da77bf3dbc5261b789c
  base: 225a53bbf713f394a018aa975f08cdf46907912c
  detail: Claude Opus 5.5 in a separate session, same agent as the implementer, so not independent. Two small findings, both fixed in a6d401b; no open findings.
checks:
  - command: dump.py from course/new-language, origin/main against the branch, for german french hebrew
    status: passed
    head: a6d401bbf028f12d47ab4da77bf3dbc5261b789c
    base: 225a53bbf713f394a018aa975f08cdf46907912c
    detail: No difference in checker results (0 problems), prompts, schemas, verb index, verb ranking or book model; cache and course JSON untouched.
  - command: git diff on order.txt (hub) and json/words.json (course repos)
    status: passed
    head: a6d401bbf028f12d47ab4da77bf3dbc5261b789c
    base: 225a53bbf713f394a018aa975f08cdf46907912c
    detail: No difference for German, French and Hebrew.
  - command: coga validate
    status: passed
    head: a6d401bbf028f12d47ab4da77bf3dbc5261b789c
    base: 225a53bbf713f394a018aa975f08cdf46907912c
    detail: All good, 24 tasks checked.
  - command: .venv-tools/bin/python -m unittest discover tools
    status: not-run
    detail: No code or fixture changed, and the tests overwrite a cached book model.
```
