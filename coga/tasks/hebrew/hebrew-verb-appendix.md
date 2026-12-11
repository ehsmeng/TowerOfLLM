---
title: Hebrew verb appendix
status: in_progress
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
step: 3 (open-pr)
agent: claude
---

## Description
Split from hebrew/generate-hebrew-content-for-entries-1-100 (owner, 2026-12-10).
Make `tools.verbs` able to build `json/verbs.json` for the Hebrew course, the
same appendix German and French already have, so the Hebrew book can print a
verb appendix. Hebrew needs language hooks the pipeline does not have yet: a
`VERBS` dict in `hebrew/wordlist.py` and a replacement for `simplemma`, which
has no Hebrew.

Done when: (1) the hub PR adds the Hebrew `VERBS` hook, the lemmatizer
replacement, participle handling and unit tests, and the existing test suite
still passes; (2) German and French verb output is provably unchanged: prompt
and request-schema hashes match those before the change, and a re-run from the
`cache/verbs/<lang>/` cache reproduces the committed `verbs.json` byte for
byte; (3) a `--rank-only` run on Hebrew gives a plausible top 20, and a trial
generation of 1-2 verbs (`--only`) gives fully pointed forms and examples that
pass the nakdan `review_texts` check. Put the trial output and its API cost on
the blackboard; do not commit it to TowerOfLLM-Hebrew.

The full top-20 run and the course-repo commit are the sibling ticket
hebrew/generate-the-hebrew-verb-appendix (owner split, 2026-12-11), so that
the paid run happens only after peer review.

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
- The full top-20 run and any commit to TowerOfLLM-Hebrew: sibling ticket
  hebrew/generate-the-hebrew-verb-appendix.
- Shared API key, model and effort defaults are in `german/content-generation`
  (cited, not attached; read its setup section). LLM calls use
  `TOWER_ANTHROPIC_KEY`.


<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev
pr: https://github.com/ehsmeng/TowerOfLLM/pull/33
branch: hebrew-verb-appendix

## Handoff (implement, 2026-12-11)
Pushed `hebrew-verb-appendix` @ b7fb7d0 (one commit on origin/main fbbf515). No PR yet.

What changed:
- `tools/verbs.py`: new optional `VerbLang` hooks, all defaulting to the old behaviour:
  `lemmatizer` + `lemmatizer_name` (report/notes text), `index_key` (lookup and crosscheck
  comparison key; verbs renamed back to course spelling by `course_names`), `index_form`
  (non-verb words in `build_index`), paradigm `"headword"` (index id; kept by
  `merge_paradigm`), `gen_model` + `participles` + `verb_note` (with `repair_model`
  wrapping a non-default model), `kaikki_only` (+ `drop_unindexed`, "Not ranked" report
  section), `bind_words`, `review_texts` + `check_ready` (`text_issues`: comments become
  reviewer warnings, only on example sentences new or changed since the reviewed verb).
- `hebrew/wordlist.py`: `VERBS` + `verb_key`, `verb_paradigm`, `verb_cells`,
  `verb_expected_cells`, `verb_keep`, `verb_lemmatizer`, tokenizer hooks, `verb_check_forms`,
  `HebrewGenVerb` (base, translation, binyan, infinitive, tenses), four prompts, notes.
- `tools/test_verbs.py`: +14 tests (Hebrew tables, key, paradigm, expected cells, readings
  by key + drop, uses_form, check_verb, crosscheck haser/plene, to_verb, request schemas
  build, nakdan-comment handling) and pins of the French prompts and every German/French
  request schema.

Decisions (owner, 2026-12-11, in session):
- Infinitive in `participles` as {"infinitive": ...} (no schema change; PDF ticket labels it).
- Future אַתֶּן/הֵן and imperative אַתֶּן: modern masculine-plural form (תִּהְיוּ, הֱיוּ);
  the formal -נָה form only in the notes; the cross-check accepts both.
- Present אֲנִי / אֲנַחְנוּ: both genders in one cell, masculine first ("רוֹצֶה / רוֹצָה");
  checks treat "a / b" as alternatives for one word.
- יֵשׁ and צָרִיךְ (entry-tagged VERB, no kaikki verb paradigm) are not ranked
  (`kaikki_only`); listed in report.md under "Not ranked".
Decisions by the agent (owner may reverse):
- הָיָה has no present tense in the table (`_NO_PRESENT`; modern Hebrew has no present of
  "to be", kaikki's הוֹוֶה is literary); `present` is optional like `imperative`.
- `verb_keep`: index a kaikki verb page only with a conjugation table or a headword naming
  its binyan ("nif'al construction"). Without it, form pages (לדבר "To-infinitive of
  דיבר", יכלה, בוא) became rival "verbs" and took ~45% of every infinitive's count.
- Nakdan comments are raised only on new/changed sentences, as in `tools.repair`. The
  first trial re-raised dismissed flags each round: one wasted repair round per verb and
  9 bogus "open" flags.

Findings:
- kaikki Hebrew (cache/kaikki/hebrew/, 60 MB): pointed forms tagged tense/person/gender/
  number; infinitive tagged `error-unrecognized-form` (sometimes `infinitive`); defective
  pointing (דִּבֵּר) vs the course's plene (דִּיבֵּר); fem. plural future/imperative only
  formal -נָה; present without persons; "-" for a missing form; page titles unpointed and
  shared by homographs (רצה = רָצָה / רִצָּה), so verbs are indexed by the key of the
  pointed canonical form. 2,310 verbs indexed.
- `verb_key`: form_key, holam male / shuruk onto the previous letter, unpointed mid-word
  ו/י dropped. Trial: 0 kaikki mismatches over 25 + 35 cells (infinitive included).

Verification (criterion 2, German/French unchanged):
- Prompt + request-schema hashes (GenShares, GenVerb, VerbReview, GenRepair) identical to
  main for German and French (script cache/dev/hashes.py; now also pinned in tests).
- French: re-run from cache/verbs/french (date pinned 2026-12-06) reproduces the committed
  verbs.json byte for byte, on main and on the branch; report.md identical to main's.
- German: cache/verbs/german has only shares.json (no gen/review/repair), so a cache re-run
  of the tables is impossible without paid regeneration. Instead both main's and the
  branch's code ran from the same cache seeded with the committed tables: verbs.json and
  report.md byte-identical between main and branch. (Neither equals the committed file: German
  counts and entries changed after it was built, e.g. sein 248605 vs 249176.)
- Full suite: 294 tests OK (.venv-tools).

Criterion 3 (Hebrew; nothing committed to TowerOfLLM-Hebrew):
- `--rank-only` top 20: הָיָה 18603, יָכוֹל 8442, עָשָׂה 7422, רָצָה 7011, יָדַע 5565,
  הָלַךְ 4362, אָמַר 4333, אָהַב 4251, חָשַׁב 4061, בָּא 3978, רָאָה 3616, דִּיבֵּר 3029,
  נָתַן 2524, הִגִּיעַ 2445, אָכַל 1857, קָרָא 1729, יָצָא 1701, קָרָה 1551, לָמַד 1541,
  מָצָא 1538. Next: נִרְאָה 1522, קִיבֵּל 1474, נִיסָּה 1467, עָזַר 1452, הִתְחִיל 1451.
  Shares cached in cache/verbs/hebrew/shares.json.
- Trial (cache/dev/he_trial.py; output cache/dev/he-trial/verbs.json + report.json, not
  in the course repo): הָיָה and דִּיבֵּר. Checks pass, schema validation clean, 0 kaikki
  mismatches, 0 open review flags after one repair round each. The reviewer's real error
  (בְּשָׁבוּעַ הַבָּא -> בַּשָּׁבוּעַ הַבָּא) was fixed. 9 nakdan disagreements remain, each
  dismissed with a reason, all known nakdan-error classes: imperative הֱיֵה/הֲיִי/הֱיוּ read
  as past הָיָה/הָיוּ, אַתְּ-row דִּיבַּרְתְּ read as masculine, דַּבְּרִי read as the noun
  דִּבְרִי, definite בַּמְּסִיבָּה/בַּחוּפְשָׁה read as indefinite, טֶלֶפוֹן segol vs tsere.
- API cost: rank-only $0.19 + $0.01 + $0.01 (reruns after the index fixes); trial $0.79
  (first run, with the re-raise bug) + $0.28 (repairs rerun after the fix). Total ~$1.28.

Notes for the next steps / sibling hebrew/generate-the-hebrew-verb-appendix:
- The CLI's `--only` limits only `--force` regeneration; a plain run generates all top-N
  verbs and commits verbs.json. The trial therefore used cache/dev/he_trial.py.
- Base validation: a verb whose 3ms past is not a words.json form keeps its key spelling
  (e.g. הִגִּד) and would fail schema validation if it reached the top 20. Not the case now.
- The "simplemma ... disagreement" lines in the Hebrew report.md still say "simplemma" in
  each line (the heading uses the hook name); cosmetic.
- The PDF ticket must label `participles.infinitive` and render "a / b" present cells.

## Peer review (2026-12-11)
- Form: Claude `/code-review` skill (default effort, not ultra) on `main...hebrew-verb-appendix`
  after rebasing onto origin/main cff5a71 (log-only drift, no conflicts). Head reviewed:
  156cce1. The review **returned** with 3 findings; the session checked each one against the code
  and the kaikki extract:
  1. `tools/book.typ:343` prints "infinitive participle <form>" for the Hebrew
     `participles.infinitive`. Real, but rendering is out of scope: **deferred** to
     hebrew/render-the-hebrew-1-100-book-pdf-right-to-left (already in the handoff notes).
     German/French unaffected.
  2. `build_index` named a verb page without a canonical form by its unpointed title, so
     key lookups (`drop_unindexed`, `course_names`, `lookup_key`) could not find it. Real but
     harmless in today's data: 0 pages with a table lack a canonical form; only 2 of 2,310 ids
     (תירגם, תירגל: table-less "excessive spelling" pages). **Fixed** (owner asked) in 6db725f:
     fallback named by `lang.lookup_key(title)` (identity without `index_key`) + regression test
     `HebrewTables.test_index_ids_are_keys` (fails without the fix). Index rebuilt: 2,310 verbs,
     every id equals its key.
  3. "Present forms tagged participle are skipped by `_SKIP_TAGS`": **dismissed**. All 2,419
     present forms in the extract carry only present + gender/number tags, never `participle`.
- The fix commit 6db725f was not re-reviewed by the tool; this session reviewed it itself
  (self-review: Claude wrote the fix).
- Re-verified on 6db725f: 295 tests OK; German/French prompt + schema hashes identical to the
  baseline; French verbs.json reproduced byte for byte from cache; Hebrew `--rank-only`
  ranking identical (cached shares, no API); Hebrew trial re-run from cache with API calls
  blocked: identical verbs.json, 0 mismatches, 0 open flags. No paid calls this step.
- Surface check: no terminal/TTY surface in this diff (CLI report text only).

## Open-PR obligations (2026-12-11)
- Deferred finding 1 (book.typ infinitive label, "a / b" present cells) filed as a requirement on
  hebrew/render-the-hebrew-1-100-book-pdf-right-to-left.
- Full top-20 run and course-repo commit: hebrew/generate-the-hebrew-verb-appendix (draft).

## PR
```yaml
title: Add Hebrew verb appendix hooks to tools.verbs
author: claude
author_evidence: "Implement session ran as Claude Opus 5.5 (claude-opus-5-5) under coga launch; peer-review fix commit 6db725f by Claude Opus 5.5 in the peer-review session."
head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
depth: deep
rationale: "Large change to the shared verb pipeline (new hooks threaded through readings, index build, crosscheck, review and repair). German/French are unchanged by hash pins and byte-identical re-runs, but the Hebrew linguistic choices (verb_key, keep rule, no present for הָיָה) deserve a human reader. The tool review was by the same model family that implemented it (not independent), and it covered 156cce1, not the fix commit."
implementation: "Optional VerbLang hooks in tools/verbs.py (lemmatizer, index_key/index_form, paradigm headword, gen_model/participles/verb_note with repair_model, kaikki_only, bind_words, review_texts/check_ready); Hebrew VERBS in hebrew/wordlist.py with kaikki paradigm parsing, defective/plene comparison key, owner-decided table layout and four Hebrew prompts. Peer review: verb pages without a canonical form are indexed by their key."
deviations: "Agent decisions beyond the ticket, recorded on the blackboard for the owner — no present tense for הָיָה; verb_keep rule for kaikki form pages; nakdan comments only on new or changed sentences."
limitations: "German tables could not be re-run from cache (no gen/review/repair cache exists); German was verified main-vs-branch on a seeded cache instead (implement step, b7fb7d0 tree). Trial covered two verbs (הָיָה, דִּיבֵּר) only; the full top-20 run is the sibling ticket. tools/book.typ labels the Hebrew infinitive \"infinitive participle\"; deferred to the Hebrew PDF ticket."
files:
  tools/verbs.py: Optional language hooks with default-preserving behaviour; Hebrew needs them. Key-named fallback for verb pages without a canonical form.
  hebrew/wordlist.py: Hebrew VERBS hook dict, kaikki parsing, comparison key, checks, prompts.
  tools/test_verbs.py: Hebrew tests (incl. index ids are keys) and pins of German/French prompts and request schemas.
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: 156cce1ea3b5942b66398dd776c939a354c1fd21
  base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
  detail: /code-review skill (default effort) returned on 156cce1 (b7fb7d0 rebased on cff5a71). Same agent family as the implementer, not independent. 3 findings — 1 deferred (book.typ infinitive label, PDF ticket), 1 fixed in 6db725f (unkeyed fallback index id), 1 dismissed (present forms are not tagged participle). The fix commit 6db725f was self-reviewed in-session, not by the tool.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
    base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
    detail: Ran 295 tests, OK.
  - command: .venv-tools/bin/python cache/dev/hashes.py | diff - cache/dev/hashes-before.json
    status: passed
    head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
    base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
    detail: German and French prompt and request-schema SHA-256 identical to the main baseline.
  - command: .venv-tools/bin/python cache/dev/repro.py french ../TowerOfLLM-French 2026-12-06 claude-opus-5-5
    status: passed
    head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
    base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
    detail: French verbs.json reproduced byte for byte from cache/verbs/french (cached index; lookup_key is identity without index_key).
  - command: cache/dev/repro.py german on main-tree vs branch-tree with a seeded cache (cache/dev/seed_de.py)
    status: passed
    head: b7fb7d0c97d6819b2ee8d2e07f31885b6b015557
    base: fbbf51561725a451783e54caaa0892698dcff903
    detail: Historical (implement step). German verbs.json and report.md byte-identical between main and branch code. Not re-run on 6db725f; the only later code change is identity for German.
  - command: .venv-tools/bin/python -m tools.verbs hebrew --repo ../TowerOfLLM-Hebrew --rank-only
    status: passed
    head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
    base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
    detail: Index rebuilt with the fix; ranking.json identical to before (cached shares, no API calls).
  - command: cache/dev/he_trial.py הָיָה,דִּיבֵּר (wrapped so Generator.call aborts)
    status: passed
    head: 6db725fa1fa616e53c73b0f926919c8b9d68d68e
    base: cff5a7161c5e4f13174b0a2bf2c9a9f5742590fd
    detail: From the trial cache, no API calls; verbs.json identical, checks and schema pass, 0 kaikki mismatches, 0 open flags.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/hebrew-verb-appendix`
Recorded: 2026-12-11T08:24:18+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid YAML under ## PR: mapping values are not allowed here
      in "<unicode string>", line 8, column 376:
         ... four Hebrew prompts. Peer review: verb pages without a canonical ... 
                                             ^

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/hebrew-verb-appendix`
Recorded: 2026-12-11T08:24:35+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/hebrew-verb-appendix`
Recorded: 2026-12-11T08:24:43+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
