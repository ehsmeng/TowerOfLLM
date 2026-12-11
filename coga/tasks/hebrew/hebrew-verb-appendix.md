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
(2) German and French verb output is provably unchanged: prompt and
request-schema hashes match those before the change, and a re-run from the
`cache/verbs/<lang>/` cache reproduces the committed `verbs.json` byte for
byte; (3) `python -m tools.verbs hebrew --repo
../TowerOfLLM-Hebrew` has produced the top 20 verbs (the `DEFAULT_TOP`), every
form and example fully pointed and passing the nakdan `review_texts` check
(or with each remaining flag listed for the owner), `tools.schema validate`
passes, and `verbs.json` is committed in TowerOfLLM-Hebrew but **not pushed**
until the owner has reviewed it.

### Owner decisions (2026-12-11)
- Top 20 verbs (the default; no special case for Hebrew).
- Tenses: past, present, future, imperative, plus the infinitive. Ten
  finite person rows, each gendered person on its own row: אֲנִי, אַתָּה,
  אַתְּ, הוּא, הִיא, אֲנַחְנוּ, אַתֶּם, אַתֶּן, הֵם, הֵן. Imperative: אַתָּה,
  אַתְּ, אַתֶּם, אַתֶּן.
- **Present tense uses full person rows**: repeat the four gender/number
  forms under every person (אֲנִי, אַתָּה and הוּא all show the masculine
  singular, etc.), so all finite tenses share one person list. אֲנִי and
  אֲנַחְנוּ are gender-neutral in past/future; in the present they have both
  genders, so pick and document one display rule (e.g. masculine, with a
  note).
- No transliteration of verb forms; no schema change.
- Binyan (not owner-decided): suggest recording it in each verb's `notes`
  (e.g. "binyan: pa'al") rather than adding a schema field.
- All four prompts (shares, gen, review, repair) need Hebrew versions.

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
- The lemmatizer is not a hook yet: `tools.verbs.ranking` hard-wires
  `simplemma_lemmatizer(lang.code)`, and `run` imports simplemma for the
  report header. Add a new optional `VerbLang` field (default: simplemma, so
  German/French are unchanged). simplemma with `he` does **not** error; it
  silently returns the word unchanged, so a missed hook fails silently.
  `words.json` forms are pointed, so strip points (`strip_points`) before
  any kaikki lookup.
- Participles are **not** optional in practice: `GenVerb` requires
  `present_participle` and `past_participle`, `to_verb` always writes both,
  and schema validation rejects empty values. Hebrew has no separate
  participles (the present tense is the participle), so handle this without
  changing the German/French request schema: for example, a per-language
  hook or a Hebrew-only GenVerb variant, with `to_verb` dropping empty
  values.
- The default tokenizer (`TOKEN_RE` in `tools.verbs`) splits pointed Hebrew
  at every niqqud mark. Hebrew must supply `text_tokens` and `form_words`,
  for example built on `form_key` / `strip_points` from `hebrew/wordlist.py`.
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
- Open question for the implementer: check whether the kaikki Hebrew extract
  carries pointed forms and usable tense/person/gender tags, especially for
  present-tense cells. Compare forms with points stripped if the extract is
  unpointed. This decides how much the cross-check is worth.

### Out of scope
- Rendering the appendix in the RTL book PDF:
  hebrew/render-the-hebrew-1-100-book-pdf-right-to-left.
- Pushing the course repo before owner review.
- Shared API key, model and effort defaults are in `german/content-generation`
  (cited, not attached; read its setup section). LLM calls use
  `TOWER_ANTHROPIC_KEY`.


<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Evaluator review

**Verdict:** close to launchable, but fix the wrong Context claim and add the
two missing code facts below before launch.

**Factual errors against the code**
- **Participles are not optional.** The schema field defaults to `{}`, but `GenVerb` (tools/verbs.py:431) requires `present_participle: str` and `past_participle: str`. `to_verb` always writes both, and `tools/schema.py:614` rejects empty values. "Hebrew can leave it empty" therefore needs a code change: drop empty values in `to_verb`, or make the fields optional or a hook. Making the `GenVerb` fields optional changes the request schema and breaks done-criterion (2) for German/French. The ticket should say which route to take.
- **The lemmatizer is not a hook today.** `ranking()` (verbs.py:759) hard-wires `simplemma_lemmatizer(lang.code)`, and `run()` imports simplemma for the report header. `VerbLang` has no lemmatize field, so "add as a hook" is right but means adding a new field. Also, simplemma with `lang='he'` does not raise an error; it returns the word unchanged (checked). A forgotten hook therefore fails silently.
- **Missing: the default tokenizer breaks pointed Hebrew.** `TOKEN_RE` splits at every niqqud mark: `'אֲנִי הוֹלֵךְ'` becomes `['א','נ','י','הו','ל','ך']`. Hebrew must supply `text_tokens` and `form_words`, probably built on `form_key`/`strip_points`. The ticket should say so.
- The field list leaves out `ersatz_infinitive`, `entry_kaikki_readings` and `nonverb_example`. All three have defaults, so this is minor. `--repo` exists (through `add_repo_args`) and `code = "he"`.

**Clarity**
- The description is clear and the done criteria are concrete. Criterion (2) needs a stated method, e.g. prompt and schema hashes plus a re-run from cache against the committed German/French `verbs.json`.
- The person list is ambiguous. "אַתָּה/אַתְּ" reads as one slashed row, but the present-tense rule ("אֲנִי, אַתָּה and הוּא all show the masculine singular") implies separate rows. State whether there are 6 or 10 finite rows.
- All four prompts (shares, gen, review, repair) need Hebrew versions. The German gen prompt lists participles, which ties back to the participle problem.

**Workflow fit**
- The paid generation run and the course-repo commit both happen inside implement, before peer-review. If the reviewer changes prompts or hooks, the run must be paid for again.
- Suggestion: implement with `--rank-only` and unit tests, then peer-review, then the paid run, then open-pr. Alternatively, split the run into a follow-up ticket.
- open-pr covers only the hub repo. The course-repo commit has no gate except the owner step; say so explicitly.
- There is no cost estimate or budget cap. Add one.

**Scope**
- Borderline. The natural split: (a) hub hooks, lemmatizer, participle handling and tests; (b) the paid generation run and the course commit.

**Contexts**
- `hebrew/content-generation` is relevant for the niqqud review loop and course-repo practice. Its translit, prefix-split and cost sections are not.
- From `hebrew/word-list`, only the "Nakdan and segmenter" section matters; the cast and corpus decisions do not. Consider citing it instead of attaching it, which saves about 2k tokens.
- `german/content-generation` is cited rather than attached, which is fine.

**Size**
- No layer is over 40% of the total. The largest is `workflow_skill` (13.3K, about 26%).
- `task_context` is 7.0K, but about 4K of that is the boilerplate field-guide comment, so the real content is about 3K.
- The two attached contexts together are 16.3K (about 32%) and are the main trim candidate (see Contexts).

**Assumptions to question**
- Does the kaikki Hebrew extract carry pointed forms and usable tense, person and gender tags, especially for present (participle) cells? This decides whether the cross-check means anything.
- Should the kaikki cross-check compare forms with points stripped?
- `words.json` forms are pointed, so the lemmatizer must strip points before any kaikki lookup.
- Where does the binyan go? The ticket suggests `notes`, so the agent needs a format for it.
