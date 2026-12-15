---
title: Generate Spanish content for entries 1-200
status: in_progress
owner: ehsmeng
contexts:
- spanish/word-list
- german/content-generation
- french/content-generation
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
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
agent: claude
---

## Description

Generate the Spanish course content for entries 1-200 (all of book 1):
example sentences and grammar notes, in `../TowerOfLLM-Spanish/json`. This is
stage 3 of `course/new-language`. Model the hooks on `french/wordlist.py`.

Done means: entries 1-200 pass `tools.checker` and `tools.schema validate`, no
review flags are left, the owner has read the pilot and the result, the course
repo is pushed, a `spanish/content-generation` context exists and is listed in
`coga/context.md`, and the hub PR is merged.

Not in this ticket: the verb appendix, the book PDF and audio (stages 4-6).

### Order of work

1. Bring the decisions below to the owner, each with a proposal.
2. Write the content hooks in `spanish/wordlist.py`, with tests.
3. Pilot: generate entries 1-10. The owner reads them before the rest is paid for.
4. Generate 11-200, then run `tools.repair` in order: `grain`, `flags` (until
   none are left), `audit`, `flags` again, `notes`.
5. Run the checker and the validator until both are clean. List for the owner
   the counts (entries, sentences, ahead sentences, concepts), any remaining
   hunspell flags, and a sample of entries worth reading.
6. Keep course repo commits local until the owner approves 1-200, then push.
7. Write `spanish/content-generation` (decisions, hooks, cost, known gaps) and
   update the Spanish status and test count in `coga/context.md`.

Record the cost of each pass on the blackboard.

### Decisions for the owner, before the pilot

- Cast and places: which `names.txt` people to use (`NOT_CAST` for the rest)
  and which cities. Avoid names that are also list words (Dan, Linda, Lucía,
  Marco, Julio): the checker passes them before the word is taught.
- Register: proposed `tú`/`vosotros` as the default, `usted`/`ustedes` for
  polite address, with the English showing which when it matters.
- Past tense: proposed Spain usage, the perfect for today and the recent past
  ("hoy he comido") and the preterite for finished time ("ayer comí").
- Object pronouns: whether to allow `le` for a male person ("le vi"), common in
  Spain and accepted by the RAE, or only `lo`. Proposed: teach `lo`.
- Subject pronouns: proposed to drop them where Spanish normally does, using
  them for contrast or when the entry is the pronoun itself.
- Typography: `¿` and `¡` always written, no space inside them, and which
  quotation marks, if any.

### Requirements for the hooks

- `STRICT_SPELLING = True`, so old accents (`sólo`, `éste`) are violations.
- `check_text`: missing opening `¿` or `¡`; uncontracted `a el` and `de el`
  (but `a él` and `de él` are correct); `y`/`o` before an i- or o- sound
  (`e`/`u`), with exceptions such as "y hielo".
- `normalize_text` for typography, and `PROMPT` for the rules in
  `spanish/word-list`: Spain vocabulary, RAE 2010 spelling, numbers as words.
- `review_texts` and `check_ready` with hunspell `es_ES`, as in
  `korean/wordlist.py`: a review flag, not a violation. Skip names.
- No production change under `tools/` is expected. If one is needed, give it a
  neutral default and run the proof in `course/new-language`.

### Constraints

- The word list and learning order are final. Do not change `words.json` or
  `spanish/order.txt`, and do not run `tools.frequency spanish`.
- `hola` and `gracias` are outside book 1, so only `ahead` sentences can use them.
- Avoid Nueva York, Buenos Aires, Gran Bretaña and Nueva Zelanda, which the
  checker rejects.

## Context

### Cost estimate

French cost about $0.48-0.58 per 10 words to generate (Opus 5.5, effort
high), so about $10-12 for 200 entries, plus the repair passes. For comparison,
Korean 1-100 cost about $8.2 in all, including repair. `tools.generate
--batch-api` halves the price but is slower; ask the owner which to use.

### Cited, not attached

- `course/new-language` (`coga/contexts/course/new-language/SKILL.md`): stage 3,
  the hook table, and the proof that other courses did not change.
- `korean/content-generation` (`coga/contexts/korean/content-generation/SKILL.md`)
  § Hunspell flag, and the hunspell section of `korean/wordlist.py`.
- Earlier run to mirror: `korean/generate-korean-content-for-entries-1-100`.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/55
branch: spanish-content-hooks

## Owner decisions (2026-12-15, all eight proposals approved)

1. Cast: Marcus, Zach, Sandra, Elsa, Erik, Nico, Norah, Charlie, Leanna (course cast);
   Ana, Pablo, Pedro, Carlos, María, Juan, Miguel, Marta, Elena, Luis, Laura, Jorge,
   Carmen, Antonio, Nuria. Every other person in names.txt is NOT_CAST.
2. Places: Madrid, Barcelona, Sevilla, Londres, París, Roma.
3. Register: tú/vosotros by default, usted/ustedes for polite address; the English shows
   which when it matters ("you (formal)").
4. Past: "hoy he comido", "ayer comí".
5. Only `lo` for a male person; the grammar note at `le` (#55) says "le vi" is also
   common and accepted in Spain.
6. Subject pronouns dropped where Spanish does, kept for contrast, clarity or the entry itself.
7. ¿ and ¡ always written, no space inside; avoid quotation marks, « » (no inner space) if needed.
8. Direct API calls, not --batch-api.

## Plan / progress

- Owner approved the 1-10 pilot only. Stop after it: the owner reads it before 11-200 is paid for.
- Course repo commits stay local (no --push) until the owner approves 1-200.
- Hooks and tools/test_spanish.py pushed on the branch (446 tests OK). No production change under tools/.
- Pilot 1-10 done 2026-12-15 (Opus 5.5 high, direct): $0.48, 60 sentences (3 ahead), 8 concepts,
  0 dropped, checker and validator clean. 5 reviewer warnings open (4 sentences/1 concept), left for
  `repair flags`/`notes`. Local commit in ../TowerOfLLM-Spanish, not pushed. WAITING: owner reads the pilot.
- Noted for `audit`: `en` (#9) lists "on" in its translation but has no "on" meaning; dialogue lines use
  the Spanish dash (—¿Está Nuria? —No.), owner to confirm.

Cost: pilot 1-10 $0.48
Generate 11-200 $11.88 | grain $0.43 | flags $0.85 | audit $0.84 | flags again $0 | notes $0.31 | total $14.79

## State after the full run (2026-12-15)

- Owner approved 11-200 and the dialogue dash. All passes done; checker and validator clean; no
  review flags, REVIEW notes or hunspell hits. 200 entries, 2,128 sentences (59 ahead), 239 concepts.
- Agent read all sentences and concepts; hand edits to él, al, del, mis, uno (committed locally).
- spanish/content-generation context, coga/context.md and README updated on the branch.
- Owner approved 1-200 on 2026-12-15; ../TowerOfLLM-Spanish pushed (main at 27b5eec).
- Hub branch rebased and pushed. No production change under tools/.

## Handoff for peer review

Review the hub branch: hooks in spanish/wordlist.py, tools/test_spanish.py, the new context.
The generated JSON lives in the course repo and is already pushed with the owner's approval.
Remaining for the ticket after review: PR and merge. Stages 4-6 (verbs, PDF, audio) are out of scope.

## Peer review

Claude `/code-review` (default effort), run twice in a fresh session; both runs RETURNED. Same agent
type as the implementer (Claude Opus 5.5), so this is self-review, not independent.

- Run 1, head 3410bf3, base af4b83c: 3 findings in `spanish/wordlist.py`, all fixed with tests in 48aaf22:
  an unclosed ¿/¡ followed by another one passed; misspelled parts of hyphenated words were not flagged;
  nested quotation marks were garbled by `normalize_text`.
- Run 2, head 48aaf22, base af4b83c: 1 finding. A wrongly capitalized common word in mid-sentence
  ("Pero ¿Qué es?") passes the checker. Not fixed in code: it is the shared checker's behaviour, as for
  French, and names such as El Escorial would need exceptions. Documented in `spanish/content-generation`
  (b404538, one sentence, the only change after run 2).
- The fixed hooks were run over all course texts of 1-200: no violations, no hunspell flags, nothing
  `normalize_text` would change, no mid-sentence capitals on common words. The course repo needs no change.

## PR

```yaml
title: Add Spanish content hooks and document entries 1-200
author: claude
author_evidence: Implement and peer-review sessions both ran in Claude Code (Claude Opus 5.5).
head: b404538c16a97bcfb122a5d764775531033879af
base: af4b83c4b6bb51a650c1a6a09d4961ce74468be3
depth: deep
rationale: The hooks decide what generated Spanish text the checker accepts, and the only code review was by the same agent type that wrote them.
implementation: Adds the Spanish content hooks (strict RAE 2010 spelling, inverted marks, al/del, y/e and o/u checks, typography, hunspell es_ES review flag, fixed cast, prompts) with tests, and documents the 1-200 run. Peer review fixed three edge cases in the marks, quotation and hunspell hooks.
deviations: None from the ticket. Five entries were edited by hand after the repair passes (in the course repo).
limitations: Leismo, a missing personal a, Latin American usage and a wrong capital in mid-sentence are left to the reviewer pass, not code. No native-speaker check of the content.
files:
  README.md: Spanish status line now says entries 1-200 are written.
  coga/context.md: Spanish status, test count and the new context in the list.
  coga/contexts/spanish/content-generation/SKILL.md: New context with decisions, hooks, cost and known gaps.
  spanish/wordlist.py: The content hooks, cast and prompts.
  tools/test_spanish.py: Tests for those hooks.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 48aaf22dd3eb5d4ad9f62193e5ed1aca9216a4bf
  base: af4b83c4b6bb51a650c1a6a09d4961ce74468be3
  detail: Second /code-review run returned with one finding, accepted as a documented gap. The head moved afterwards by one documentation sentence, which no review run covered.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: b404538c16a97bcfb122a5d764775531033879af
    base: af4b83c4b6bb51a650c1a6a09d4961ce74468be3
    detail: 446 tests, all OK.
  - command: .venv-tools/bin/python -m tools.checker spanish --repo ../TowerOfLLM-Spanish --from 1 --to 200
    status: passed
    head: b404538c16a97bcfb122a5d764775531033879af
    base: af4b83c4b6bb51a650c1a6a09d4961ce74468be3
    detail: 0 problems, course repo at 27b5eec.
  - command: .venv-tools/bin/python -m tools.schema validate spanish --repo ../TowerOfLLM-Spanish
    status: passed
    head: b404538c16a97bcfb122a5d764775531033879af
    base: af4b83c4b6bb51a650c1a6a09d4961ce74468be3
    detail: 0 errors, course repo at 27b5eec.
  - command: main-versus-branch dump from course/new-language
    status: not-run
    detail: Nothing under tools/ changed except a new test file, so other courses cannot change.
```
