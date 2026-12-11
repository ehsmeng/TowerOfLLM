---
title: Hebrew verb appendix
status: draft
owner: ehsmeng
contexts:
- hebrew/content-generation
- hebrew/word-list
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
Split from hebrew/generate-hebrew-content-for-entries-1-100 (owner, 2026-12-10).
Build `json/verbs.json` for the Hebrew course with `tools.verbs`, the same
appendix German and French already have, so the Hebrew book can print a verb
appendix. Hebrew needs language hooks the pipeline does not have yet: a
`VERBS` dict in `hebrew/wordlist.py` and a replacement for `simplemma`, which
has no Hebrew.

Done when: (1) the hub PR adds the Hebrew `VERBS` hook, the lemmatizer
replacement and unit tests, and the existing test suite still passes;
(2) German and French verb output is provably unchanged (same prompts and
request schemas, re-ranking and cross-checks from cached model output give
byte-identical `verbs.json`); (3) `python -m tools.verbs hebrew --repo
../TowerOfLLM-Hebrew` has produced the top 20 verbs (the `DEFAULT_TOP`), every
form and example fully pointed and passing the nakdan `review_texts` check
(or with each remaining flag listed for the owner), `tools.schema validate`
passes, and `verbs.json` is committed in TowerOfLLM-Hebrew but **not pushed**
until the owner has reviewed it.

### Owner decisions (2026-12-11)
- Top 20 verbs (the default; no special case for Hebrew).
- Tenses: past, present, future, imperative, plus the infinitive. Persons
  are gendered: אֲנִי, אַתָּה/אַתְּ, הוּא/הִיא, אֲנַחְנוּ, אַתֶּם/אַתֶּן,
  הֵם/הֵן (imperative: אַתָּה/אַתְּ/אַתֶּם/אַתֶּן).
- **Present tense uses full person rows**: repeat the four gender/number
  forms under every person (אֲנִי, אַתָּה and הוּא all show the masculine
  singular, etc.), so all finite tenses share one person list. אֲנִי and
  אֲנַחְנוּ are gender-neutral in past/future; in the present they have both
  genders, so pick and document one display rule (e.g. masculine, with a
  note).
- No transliteration of verb forms; no schema change.
- Binyan (not owner-decided): suggest recording it in each verb's `notes`
  rather than adding a schema field.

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

### Pipeline facts
- `tools.verbs` (see its module docstring) is language-neutral; everything
  language-specific comes from `VerbLang`, built from `VERBS` in
  `<lang>/wordlist.py`. Its fields: `kaikki_url`, `persons`,
  `finite_persons`, `imperative`, `imperative_persons`, `tenses`,
  `optional_tenses`, `prompts` (shares/gen/review/repair), plus optional
  hooks (`kaikki_cell`, `paradigm`, `expected_cells`, `cell_key`,
  `form_words`, `text_tokens`, `headword`, `keep_verb`, `entry_base`,
  `check_forms`, `check_example`, `normalize_text`, `notes`). Models:
  `german/wordlist.py` and `french/wordlist.py` `VERBS`.
- `VerbLang.code` doubles as kaikki lang_code and simplemma language;
  `tools.verbs.readings` calls a `lemmatize` callable. Add the Hebrew
  lemmatizer as a hook (e.g. kaikki form-of lookup with niqqud stripped via
  `strip_points`) without changing what German/French call.
- `participles` is optional in the schema; Hebrew can leave it empty (the
  present tense is the participle).
- kaikki Hebrew forms are often unpointed or tagged differently from
  German/French; check what the extract actually carries before writing
  `kaikki_cell`. Cache under `cache/kaikki/hebrew/` (gitignored).
- Pointing: reuse the existing hooks in `hebrew/wordlist.py`
  (`normalize_text`, `check_text`, `review_texts`, `niqqud_diffs`,
  `modernize`); the niqqud review loop and its known limits are in the
  attached `hebrew/content-generation`; nakdan setup and model pins in the
  attached `hebrew/word-list`.
- Words come from `../TowerOfLLM-Hebrew/json/words.json` and entries
  1-100; a top verb may sit beyond entry 100 (no entry), so the no-entry
  reading path must work for Hebrew.

### Out of scope
- Rendering the appendix in the RTL book PDF:
  hebrew/render-the-hebrew-1-100-book-pdf-right-to-left.
- Pushing the course repo before owner review.
- Shared API key, model and effort defaults are in `german/content-generation`
  (cited, not attached; read its setup section). LLM calls use
  `TOWER_ANTHROPIC_KEY`.


<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.
