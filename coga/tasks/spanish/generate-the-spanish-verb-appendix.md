---
title: Generate the Spanish verb appendix
status: in_progress
owner: ehsmeng
contexts:
- spanish/content-generation
- french/content-generation
- course/new-language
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

Build the Spanish verb appendix for book 1: conjugation tables with one example
sentence per form, in `../TowerOfLLM-Spanish/json/verbs.json`. This is stage 4 of
`course/new-language`. It needs a `VERBS` hook dict in `spanish/wordlist.py`
(there is none yet) and then a paid run of `tools.verbs`.

Done means: the owner has settled the decisions below and read the pilot and the
result; `verbs.json` holds the chosen verbs; `tools.schema validate` passes; every
kaikki mismatch and open reviewer flag is fixed or listed for the owner; the
course repo is pushed; `spanish/content-generation` and `coga/context.md` are
updated; and the hub PR is merged.

Not in this ticket: the book PDF and audio (stages 5-6).

### Order of work

1. Bring the decisions below to the owner, each with a proposal.
2. Download the kaikki Spanish extract once (the error message of `tools.verbs`
   prints the command) and write the `VERBS` hooks, with tests in
   `tools/test_spanish.py`. Model them on `french/wordlist.py`.
3. Run `--rank-only` and show the owner the ranking. It makes a small paid call
   for the shares of ambiguous forms (French: $0.34).
4. Pilot: 2 verbs, one of them irregular. The owner reads them before the rest
   is paid for.
5. Generate the remaining verbs, read `cache/verbs/spanish/report.md`, and list
   the mismatches, open flags and cost for the owner.
6. Keep course repo commits local until the owner approves, then push.
7. Update `spanish/content-generation` (decisions, hooks, cost, known gaps) and
   the status and test count in `coga/context.md`.

Record the cost of each run on the blackboard.

### Decisions for the owner, before any paid run

- **Tenses.** Proposed, 8: presente, pretérito perfecto, pretérito indefinido,
  imperfecto, futuro, condicional, presente de subjuntivo, imperativo. Left out:
  pluscuamperfecto, futuro and condicional perfecto, imperfecto de subjuntivo and
  the other compound subjunctives. French has 10 tenses, German 9.
- **Number of verbs.** Proposed: top 10 (`--top 10`). Book 1 teaches forms of only
  18 verbs, counting parecer and parecerse as one, so the default of 20 would
  include verbs the book never uses. German and French have 20.
- **Persons.** Proposed six rows: yo, tú, él/ella/usted, nosotros/nosotras,
  vosotros/vosotras, ellos/ellas/ustedes. Imperative: tú, usted, nosotros,
  vosotros, ustedes, affirmative only.
- **Form column.** Proposed: the bare form without pronoun (hablo, he hablado),
  also in the subjunctive (no "que").
- **Labels.** Proposed: the Spanish name with English in brackets, as in French,
  e.g. "Pretérito indefinido (simple past)".
- **Non-finite forms.** Proposed: gerundio and participio above the table.

## Context

### Cost estimate

About $0.20 per verb with 8 tenses, so roughly $2 for 10 verbs or $4 for 20, plus
the ranking. It is scaled from French (20 verbs, 10 tenses, $4.58 without the
ranking); Spanish has not been measured. Writing the tables was 60% of the French
output tokens, so the number of tenses and verbs decides the cost. Since
2026-12-11 repairs and most retries return only the changed cells, which French
did not have.

### Known pitfalls

- Shared forms need care in the ranking: fue (ser, ir), sé (saber, ser), como
  (comer, and the far more common "as/like"), hay/ha (haber). See
  `entry_kaikki_readings` in `VerbLang`.
- `haber` is mostly an auxiliary, and its impersonal `hay` is not a person row.
  `gustar` is mostly used in the third person. Ask the owner if either table
  looks odd; `verb_hint` and `tense_label` allow per-verb exceptions.
- kaikki may list voseo and clitic-attached forms (hablá, háblame); the hooks must
  not accept them as vosotros or tú cells. Check the real data first.
- `tools/book.typ` prints participle kinds as "<kind> participle", with a special
  case for the infinitive, so a kind named "gerund" would print as "gerund
  participle". Settle the key names with that in mind.
- `VERBS` does not fall back to the module hooks: pass `normalize_text`,
  `review_texts` and `check_ready` (hunspell) in the dict.
- Examples are exempt from the known-words rule, but the cast, register, past
  tense and typography decisions in `spanish/content-generation` still apply.
- If something under `tools/` must change, give it a neutral default and run the
  proof in `course/new-language`.

### Constraints

- The word list and learning order are final. Do not change `words.json` or
  `spanish/order.txt`, and do not run `tools.frequency spanish`.
- LLM calls use `TOWER_ANTHROPIC_KEY`. Output is cached under
  `cache/verbs/spanish/`, so an interrupted run resumes.

### Cited, not attached

- Earlier runs: `hebrew/hebrew-verb-appendix` (hooks) and
  `hebrew/generate-the-hebrew-verb-appendix` (paid run and review).
- `python -m tools.verbs` docstring: the pipeline, caching and options.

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
pr: https://github.com/ehsmeng/TowerOfLLM/pull/56
branch: spanish-verb-appendix

## Owner decisions (2026-12-15)

- 20 verbs (not the proposed 10: the top 10 are all irregular).
- The 8 proposed tenses; nothing added.
- Layout as proposed: six person rows; imperative tú, usted, nosotros, vosotros,
  ustedes, affirmative only; bare forms, no "que"; Spanish label with English in
  brackets; gerund and past participle above the table. tools/book.typ gets a
  one-line change so it prints "gerund", not "gerund participle".
- Exceptions: haber present él = "ha / hay", perfecto and indefinido only the él
  row (ha habido, hubo), no imperative. poder, gustar: no imperative. gustar
  keeps six persons ("¿Te gusto?", "Me gustas").
- Ranking approved; deber has no imperative either. Pilot: haber + hablar, read
  and approved.
- After reading the result: estar tú imperative is "está / estate" ("Estate
  quieto, Pablo, por favor."); saber has no tú imperative; "you all (formal)"
  for ustedes throughout. Then approved the push of the course repo.

## Findings

- kaikki extract downloaded to cache/kaikki/spanish (1.1 GB). Voseo is tagged
  vos-form / with-vos, attached pronouns combined-form. Reflexive sub-tables
  (me voy, vete) follow the reflexive infinitive inside the same record. There
  is no compound perfect: build it from haber's present + participle.
- kaikki has junk homograph verbs (her: he/has/ha; seer; hechar; podrir);
  verb_keep leaves them out of the index.
- A stage 5 note: APPENDIX_VERBS = 20 in tools/pdf.py already fits.

## Result (implement step, 2026-12-15)

- `verbs.json` with 20 verbs (909 forms, one example each) is pushed to
  TowerOfLLM-Spanish main (79a9b2a). Validate: 0 errors; kaikki: 0 mismatches.
- Cost: ranking $0.39, pilot $0.34, other 18 verbs $3.36, re-rank
  after the code review $0.02; total $4.11.
- Reviewer: one flag stayed open (estar tú imperative), settled by the owner.
  The agent read every sentence. The last edits (estar, saber, 13 translations)
  were by hand, also in cache/verbs/spanish/, and no reviewer saw them.
- Hub branch pushed: hooks, 8 tests, book.typ label, contexts. Owner still has
  to merge the PR; no PR yet.
- Nothing left open for a follow-up here; PDF and audio are stages 5-6.

## Peer review

Written in the open-pr step from the peer-review session's transcript, because
that session bumped without leaving a note.

- Form: `/code-review main...spanish-verb-appendix`, run by Claude (Opus 5.5) in a
  forked context, on f3c2180. It returned 2026-12-15 17:48 UTC with three
  findings, all "important", all fixed in 4ab687f:
  1. dame and dale were not counted for dar. Fixed; the owner chose "Re-rank and
     push", so dar is now #13 (8,001), before deber and hablar. The 20 verbs, the
     forms and the examples did not change (course repo 79a9b2a).
  2. The example check for "ha / hay" and "está / estate" accepted the wrong word;
     it now requires hay and estate.
  3. The repair prompt lacked the cast, places and translation rules; added.
- The fixes (4ab687f) and the context update (36064eb) had no second tool review.
  Tests, validate, checker and the proof script passed on 36064eb.

## PR

```yaml
title: Spanish verb appendix hooks for 20 verbs in eight tenses
author: claude
author_evidence: Implement and peer-review sessions both ran Claude Opus 5.5 in Claude Code.
head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
depth: deep
rationale: The code review was by the same model as the author and ran before the two last commits (its fixes and a context update). The owner has read and approved the generated tables.
implementation: Adds the VERBS hook dict to spanish/wordlist.py (kaikki paradigm, perfect built from haber, per-verb exceptions, form and example checks, prompts) and prints "gerund" without "participle" in the book. verbs.json itself is already pushed to TowerOfLLM-Spanish.
deviations: 20 verbs instead of the proposed 10 (owner). deber, poder, gustar and haber have no imperative, saber no tú imperative, and estar shows "está / estate" (owner). After the review dar moved up to 13th in the published verbs.json (owner).
limitations: Thirteen translations and two cells were edited by hand after the model review of the content. The fixes for the code review findings had no second review.
files:
  coga/context.md: Status of the Spanish course and the test count.
  coga/contexts/spanish/content-generation/SKILL.md: Owner decisions, kaikki traps and cost of the appendix.
  spanish/wordlist.py: The VERBS hooks and prompts.
  tools/book.typ: Label the gerund as "gerund", not "gerund participle".
  tools/test_spanish.py: Tests for the verb hooks.
review:
  reviewer: claude
  kind: self
  status: passed
  head: f3c218021809f32e1f904e8bcde569594e956ab1
  base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
  detail: /code-review returned three important findings (dar undercounted, a two-form example check too loose, repair prompt missing cast and translation rules). All three were fixed afterwards in 4ab687f, which was not reviewed again.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
    base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
    detail: 454 tests, OK (1 skipped in an export of the branch without cache/).
  - command: .venv-tools/bin/python -m tools.schema validate spanish --repo ../TowerOfLLM-Spanish
    status: passed
    head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
    base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
    detail: 0 errors.
  - command: .venv-tools/bin/python -m tools.checker spanish --repo ../TowerOfLLM-Spanish
    status: passed
    head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
    base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
    detail: 0 problems.
  - command: PYTHONPATH=. python dump.py OUT COURSES_DIR german french hebrew
    status: passed
    head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
    base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
    detail: The proof script of course/new-language, run in the peer-review session; output for main and the branch is identical.
  - command: python -m tools.pdf LANG --repo COURSE --to 3 --out x.pdf
    status: passed
    head: 36064ebd66a0c46b6e3c2795156bcc538e658d3a
    base: a1afb0ae007173bc7a88b2801f4bc6731c0bb626
    detail: Run in the peer-review session for German, French and Hebrew with main and the branch; all 256 pages (90, 92, 74) are identical.
```
