---
title: Generate Hebrew content for entries 1-100
status: in_progress
owner: ehsmeng
contexts:
- french/content-generation
- german/content-generation
- course/repos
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

Depends on hebrew/build-the-hebrew-word-list-with-niqqud (learning order signed off). Generate entries 1-100, grammar notes and verbs for the Hebrew proof of concept with tools.generate / tools.repair / tools.verbs, adding hooks in hebrew/wordlist.py where Hebrew needs them (PROMPT, normalize_text, check_text) and proving German/French prompts and outputs unchanged.

### Requirements
- Every Hebrew sentence and headword is fully pointed (niqqud), in the spelling convention the word-list ticket settled.
- Niqqud check: run the same local nakdan over every generated sentence; where the LLM's pointing and the nakdan's disagree, flag it for review (check_text or a repair-pass rule). Do not trust LLM niqqud unchecked.
- Known-words rule (tools.checker): match tokens after prefix-clitic splitting and niqqud normalization (strip cantillation, NFC, consistent mark order), so the rule works on pointed text.
- Headword transliteration: decided (owner, 2026-12-10) as an optional
  `translit` field on the entry, filled by this ticket (romanization on the
  headword only, not on sentences); add it to `tools/schema.py` and
  `docs/format.md`.
- Owner reviews the 1-100 output before the book and audio tickets start.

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

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/26
branch: hebrew-content

## Plan (owner-approved 2026-12-10)

- Checker: `bind_words` hook (called by `Vocabulary.for_language`) gives
  hebrew/wordlist.py the word-list forms; `split_clitics` splits an unmarked
  token lexicon-first (whole known form wins, else peel ו ה ב ל מ כ ש / כש …
  and point the stem with `_stem`). Matching key: NFC, no cantillation/meteg,
  qamats qatan = qamats.
- Niqqud check: optional `review_texts` hook (generate, after the reviewer;
  repair flags requires a fix to agree) runs the nakdan and writes
  disagreements to `review`; `repair flags` resolves them. Review flags, not
  violations, so a wrong nakdan can be overruled.
- `translit` on Entry, filled by a separate small call per batch for a
  language with a `TRANSLIT` prompt (changed from "in the generation schema":
  a separate call keeps the German/French request schema untouched). Style (owner): modern Israeli, kh for ח/כ,
  ts for צ, ' only for a glottal stop between vowels, prefixes hyphenated
  (ha-, be-), stress marked with an acute accent (aní, éfo, ha-yóm).
- Verbs: split to a follow-up ticket (owner).
- Course repo: commit locally, do not push until the owner has reviewed 1-100.

## Handoff (implement, 2026-12-10)

Hub code (branch `hebrew-content`, pushed; 2 commits on origin/main adc9fe2):
- `hebrew/wordlist.py`: `bind_words`, lexicon-first `split_clitics`,
  `form_key`, `modernize` to the word-list form or unpointed cast name,
  `normalize_text`, `check_text` (Latin letters, unpointed words),
  `review_texts` + `niqqud_diffs` (nakdan re-pointing; cast names skipped,
  since foreign names have no standard pointing: 24 of 26 pilot flags were
  names), `PROMPT`, `PLACES`, `NOT_CAST`, `TRANSLIT`, `check_translit`.
- `tools/checker.py`: `Vocabulary.for_language` calls the `bind_words` hook.
- `tools/schema.py` + `docs/format.md`: optional `Entry.translit` (kw_only,
  serialized after `form`).
- `tools/generate.py`: `lang_review` (optional `review_texts` hook -> `review`),
  `fill_translit` (+ `GenTranslit`), in `run` and `run_fill_ahead`.
- `tools/repair.py`: flags fixes, audit additions, notes examples and grain
  merges go through `lang_review`; report key `re-flagged`; docstring says
  to run `flags` again until none are left.
- Tests: 269 pass (`python -m unittest discover tools`; repo uses unittest,
  not pytest). New: test_checker `Hebrew`, test_generate `LangReview`,
  `Translit`, `test_hebrew_wording`, test_repair
  `test_fixes_go_through_the_language_check`.
- German/French unchanged: sha256 of every generate + repair system prompt
  (and cast) identical before/after (scratch script); checker on both full
  courses 0 problems.

Course content (../TowerOfLLM-Hebrew, LOCAL commits only, not pushed per
owner; HEAD 6301f06, 31 commits ahead of origin/main):
- generate 1-10 pilot $0.65, 11-100 $7.69; repair grain $0.42 (0 changes,
  nothing to apply), flags $0.94 (fix 29, drop 2, reject 15), audit $0.75
  (20 audited, 8 additions), flags again $0.05 (2 rejected), notes $0.39
  (fix 5). Total about $10.9.
- Result: 100 entries, 917 sentences (25 ahead), 73 concepts, translit on all
  100, 0 review comments, 0 REVIEW notes; checker and schema clean.
- Nakdan disagreements (15 after names skipped) were mostly the nakdan
  guessing on unpointed-ambiguous text (רוֹצֶה/רוֹצָה after אֲנִי, אַתְּ/אֶת,
  לְךָ/לֵךְ); the repair model rejected those and fixed 2 real errors
  (בְּרַכֶּבֶת -> בָּרַכֶּבֶת, כְּעֵת).
- 11 sentences of entry 60 (כְּ) were dropped for using כָּזֶה / כַּיּוֹם,
  which are forms of their own (#291, #3853), not כְּ + stem. Correct by the
  rules; entry 60 still has 4 meanings with sentences. Owner may want to read
  its glosses ("like this, such (כָּזֶה = כְּ + זֶה)").

Open items / follow-ups (filed at open-pr, 2026-12-10, owner-approved; the
merge of this PR does not discharge them):
- Draft `hebrew/owner-review-and-push-hebrew-1-100-course-content`: owner
  review of 1-100 before book and audio, push the course repo, and the owner
  decisions on Israeli cast names and the next-letter prefix rule (option b).
- Draft `hebrew/write-the-hebrew-content-generation-context`: the missing
  `hebrew/content-generation` context (see last bullet below).
- Owner review of 1-100 before book and audio, then push the course repo
  (`git -C ../TowerOfLLM-Hebrew push`).
- Verb appendix split out: draft `hebrew/hebrew-verb-appendix` (published).
- Cast is Western Tatoeba names (מַייק, קֵייט, אֶמִילִי); Israeli names would
  need names.txt entries, which also exclude forms in a word-list rebuild
  (e.g. שירה = poetry), so that is an owner decision, not done here.
- No `hebrew/content-generation` context exists yet; retro should write one
  from this handoff (niqqud review loop, names skipped, translit style,
  כָּזֶה-type whole forms, cost about $1.1 per 10 words incl. repair).


## Peer review (2026-12-10)

- Form: Claude Code `/code-review` (default effort) on branch `hebrew-content`
  vs main, head 258dee0, base adc9fe2. **Returned**: 5 findings, all
  "important". The reviewer was Claude (Opus 5.5), the same agent type as the
  implementer, so not independent of the implementation's model.
- Findings and outcomes (each discussed with the owner in session):
  1. Prefix split ignored the prefix vowel (בָּשָׂר -> בְּ + שָׂר). **Fixed, option
     (a)** (owner): `PREFIX_VOWELS` limits each prefix letter to vowels it can
     take. Limit: legitimate-but-wrong vowels still split (הָבַּיִת, בִּבַּיִת,
     בָּשָׂר: qamats/hiriq are real prefix vowels). Closing that needs the
     next-letter rule (dagesh/guttural after a hidden article), option (b),
     not done.
  2. check_translit counted rúakh as one syllable. **Fixed**: each vowel
     letter counts, except an unaccented i-diphthong (beit, kdei). The first
     try broke kdei/beit on the real 1-100; caught and fixed; all 100 existing
     translits pass.
  3. A missing nakdan crashed generate/repair after paid calls. **Fixed**:
     optional `check_ready` hook, called via `tools.generate.lang_ready` in
     generate (`run`, `run_fill_ahead`) and repair `main` before any API call.
  4. Cast names skip both checks (דן / verb דָּן). **Not fixable by pointing**:
     the name Dan is pointed דָּן too, and names.txt keeps name letters out of
     words.json (0 of 55 cast names collide with any of the 5,000 forms).
     Comparing the prefix before a name in the nakdan check was tried: 5 new
     flags on 1-100, all nakdan errors (לָטוֹנִי, מְמָּארִי, לַסְמִי) -> **dropped
     (owner)**. The new prefix-vowel rule covers impossible vowels before names.
  5. A dropped translit was never retried. **Fixed**: `backfill_translit` fills
     kept entries lacking translit (one small call, no regeneration) and
     checkpoints.
- Fix commit 4dd174a (rebased onto main 85c25c0) was self-reviewed by the
  same session, not re-run through /code-review.
- Checks on 4dd174a: 274 unittest OK; checker German, French full 0 problems;
  Hebrew 1-100 0 problems, schema 0 errors. German/French prompts not touched
  (new hooks are no-ops without check_ready/TRANSLIT). The nakdan check over
  the existing 1,129 Hebrew texts gives 20 flags, the ones the repair pass
  already rejected (רוֹצֶה/רוֹצָה etc.); review_texts only runs on new output.

## PR

```yaml
title: Hebrew content hooks - pointed-text checker, nakdan niqqud review, headword translit
author: claude
author_evidence: Implement and peer-review fix sessions ran as Claude Code (Opus 5.5).
head: 4dd174a074ffcda1f94d35b9a28184366b55c963
base: 85c25c0c70ec50aca8bcfaa4e12b60d58477dd6f
depth: deep
rationale: Changes shared tools (checker tokenization hook, generate and repair passes, Entry schema) used by every course; the review was by the same agent type, and its fixes were self-reviewed only.
implementation: Hebrew hooks in hebrew/wordlist.py (lexicon-first prefix split via bind_words with a per-letter prefix-vowel rule, niqqud matching key, normalize_text, check_text, review_texts nakdan comparison, check_ready, PROMPT, TRANSLIT, check_translit); optional bind_words call in Vocabulary.for_language; lang_ready, lang_review, fill_translit and backfill_translit in tools.generate; repair calls lang_ready and re-checks its rewrites; optional Entry.translit.
deviations: translit is filled by a separate small API call per batch instead of in the generation schema, so German/French request schemas stay identical. Cast names (and their prefixes) are skipped in the nakdan comparison. Verb appendix split to draft hebrew/hebrew-verb-appendix (owner).
limitations: The lexicon split prefers a whole known form (כָּזֶה is never כְּ + זֶה), and a prefix with a legal but wrong vowel still splits (הָבַּיִת, בָּשָׂר); a name's letters match any pointing, so a word spelled like a cast name (דָּן) passes as the name. Hebrew bind_words keeps module-level state (one word list per process). check_ready requires cache/nakdan-venv even when every text is already in the nakdan cache.
files:
  docs/format.md: Document Entry.translit and Hebrew pointed-text matching / nakdan review.
  hebrew/wordlist.py: Hebrew checker (prefix split + prefix vowels), normalize, niqqud review, check_ready, prompt and translit hooks.
  tools/checker.py: Call the optional bind_words hook in Vocabulary.for_language; docstring.
  tools/generate.py: lang_ready (check_ready hook), lang_review (review_texts hook), fill_translit and backfill_translit (TRANSLIT hook) in run and fill-ahead.
  tools/repair.py: lang_ready at start; send flags fixes, audit additions, notes and grain examples through lang_review.
  tools/schema.py: Optional Entry.translit field and its validation.
  tools/test_checker.py: Hebrew tokenization, prefix vowels, normalization, names, niqqud_diffs, translit syllable tests.
  tools/test_generate.py: Hebrew prompt wording, lang_ready, lang_review, fill_translit and backfill_translit tests.
  tools/test_repair.py: Flags fixes go through the language check.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 258dee069572613749285a5f7f9001d7d191c2ab
  base: adc9fe2f9634218c42382fd5b79ba1a9afea53a7
  detail: Claude Opus 5.5 via /code-review default effort, returned. Peer-step review by the same agent type as the implementer, so not independent. 5 important findings; 1, 2, 3, 5 fixed in 4dd174a, 4 partly not fixable and the attempted part dropped by the owner. The receipt covers the older head; the fix commit was self-reviewed only.
checks:
  - command: python -m unittest discover tools
    status: passed
    head: 4dd174a074ffcda1f94d35b9a28184366b55c963
    base: 85c25c0c70ec50aca8bcfaa4e12b60d58477dd6f
    detail: Ran 274 tests, OK (after rebase onto 85c25c0).
  - command: python -m tools.checker german --repo ../TowerOfLLM-German; python -m tools.checker french --repo ../TowerOfLLM-French
    status: passed
    head: 4dd174a074ffcda1f94d35b9a28184366b55c963
    base: 85c25c0c70ec50aca8bcfaa4e12b60d58477dd6f
    detail: 0 problems in both full courses.
  - command: python -m tools.checker hebrew --repo ../TowerOfLLM-Hebrew --from 1 --to 100; python -m tools.schema validate hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: 4dd174a074ffcda1f94d35b9a28184366b55c963
    base: 85c25c0c70ec50aca8bcfaa4e12b60d58477dd6f
    detail: 0 problems, 0 schema errors on the generated 1-100 (course repo HEAD 6301f06); all 100 translits pass the new check_translit.
  - command: sha256 of German/French generate + repair system prompts and cast, before vs after (scratch script)
    status: passed
    head: 258dee069572613749285a5f7f9001d7d191c2ab
    base: adc9fe2f9634218c42382fd5b79ba1a9afea53a7
    detail: Identical hashes at implement time; the review fixes do not touch prompt code.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/generate-hebrew-content-for-entries-1-100`
Recorded: 2026-12-10T15:28:02+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/generate-hebrew-content-for-entries-1-100`
Recorded: 2026-12-10T15:28:14+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.
