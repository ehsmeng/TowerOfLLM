---
title: Build the Korean word list
status: in_progress
owner: ehsmeng
contexts:
- german/word-list
- french/word-list
- hebrew/word-list
- course/repos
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
agent: claude
---

## Description

Build the Korean word list (code ko): json/words.json with 5,000 ranked forms, the same size as French and German, in a new course repo TowerOfLLM-Korean next to the hub. Book 1 covers forms 1-100 only, but the course is expected to grow, so nothing may be built for 100 words only. Start after hebrew/record-hebrew-audio-for-entries-1-100 is done.

Done means: words.json has 5,000 forms and passes `tools.schema validate`; the owner signed off the learning order of 1-100; German, French and Hebrew are unchanged, shown by the checks in `course/new-language` § "Proving the other courses did not change" (no diff in the published lists or learning order, tests pass, any difference the comparison script reports is intended and named in the PR, such as the new `register` field in the schemas; finished lists are never rebuilt, not even in memory); a korean/word-list context records the decisions; hub PR merged.

### Owner decisions (2026-12-12)

- Particles (은/는, 이/가, 을/를, 에 ...) are split off and are entries of their own, like the Hebrew prefixes. Verb and adjective forms stay whole (있어요, 갔어요), each its own entry.
- Both casual and polite Korean are taught. Each example sentence is marked casual or polite, and the examples include both kinds, mixed: each sentence is one or the other, and an entry has some of each where the known words allow (not the same sentence in both forms). This replaces the agent's first proposal (polite only), so the word list must not filter out casual forms.
- word_count 5000, book 1 = 1-100. Expect expansion.
- One romanization per headword (the existing `translit` field idea from Hebrew), not per sentence.

### Corpus

Tatoeba is too small: 15,979 Korean sentences, about 70,000 space-separated words (export of 2026-12-12; Hebrew had 213,067 sentences).

- Main source: OpenSubtitles v2024 Korean from OPUS, https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/mono/ko.txt.gz (10,784,093 lines, 225,086,092 tokens, about 565 MB by the OPUS API). The Hugging Face card (Helsinki-NLP/OpenSubtitles2024) is reported as ODC-BY, with the authors not claiming the subtitle text itself. Read the licence at the source, and opensubtitles.org's terms, before using it; only word counts are published, every course sentence is newly written.
- Contemporary: keep titles from about 2010 on. The mono file probably has no year; check whether the OPUS xml release has it in its paths (not verified). If there is no usable year, ask the owner.
- Known bias: many subtitles are translated from foreign films (foreign names, casual speech, crime/war vocabulary). Measure it: compare the top 1,000 with Tatoeba and with the National Institute of Korean Language learner list (5,965 graded words, published 2003, KOGL Type 1, https://www.korean.go.kr/front_eng/down/down_02V.do?etc_seq=70). The learner list is a cross-check, not the source: it is old and lists dictionary forms.

### Requirements

- Morphological analysis: Kiwi (kiwipiepy, Apache-2.0, 0.25.1 on PyPI) proposed for splitting particles from nouns. Check its output on a sample first. Pin the version, use its own venv if it conflicts, and cache raw output under cache/ so post-processing is cheap to change.
- Decide with the owner, with examples: particle pairs that depend on the preceding sound (은/는, 이/가, 을/를: one entry or two); contracted forms (난, 내가, 그건, 뭘); the copula (이에요/예요, 이야/야); compound verb endings and auxiliaries (하고 있어요, 할 수 있어요); dependent nouns (것, 수); counters and numbers; spacing variants.
- Register: propose how a form is known to be casual, polite or neutral (있어 / 있어요), so content generation can use it. Whether it belongs in words.json is a proposal for the owner.
- Sentence register in the JSON (owner, 2026-12-12): every Korean sentence says whether it is casual or polite. Add it here so it exists before content: proposed an optional `register` field on `Sentence` in tools/schema.py, value "casual" or "polite", omitted for languages that do not use it. The validator requires it on every sentence of a language that opts in (e.g. `registers = ["casual", "polite"]` in language.toml) and rejects other values. German, French and Hebrew JSON stays unchanged. Grammar examples in grammar.json need the same mark. Cover it in docs/format.md and tests.
- Hooks: follow `course/new-language`. New for Korean: tools/frequency.py currently reads a Tatoeba-style TSV (EXPORT_URL), so the new source needs a neutral hook. The corpus is about 50 times Hebrew's: watch memory and run time, and sampling is acceptable if the random-half overlap check shows the ranks are stable.
- Names and non-vocabulary go to korean/names.txt, screened over the top 5,000.

### For the later content, book and audio tickets

- The `register` field is filled by content generation. How the book shows it, and whether the audio says it, is open.
- The known-words rule counts 있어 and 있어요 as separate forms, so early entries may only have one register available. The mix is per entry where the known words allow; agree a target share with the owner.
- Chatterbox Multilingual supports ko. The owner picks the voice by ear, licence first (see course/audio).

### Course repo

The owner created github.com/ehsmeng/TowerOfLLM-Korean (public); it is cloned at /home/ehsmeng/TowerOfLLM-Korean on the host `super`, empty as of 2026-12-12. The first push is a plain git push (see french/word-list).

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/43
branch: korean-word-list

## Findings (2026-12-13)

- OPUS `v2024/raw/ko.zip` (1.7 GB) has the year in its paths (`raw/ko/<year>/<title>/<file>.xml`): 60,040 files, 48,016 from 2010 on (40,168 titles; some have 2-6 subtitle versions, so keep one per title). The mono file has no year. No original-language metadata, so translated and Korean-made titles can't be told apart.
- Licence: the Hugging Face card says ODC-BY (dataset gated), takedown policy, asks for citation (Tiedemann & Luo 2026); the OPUS v2018 page asks for a link to opensubtitles.org and citation of Lison & Tiedemann 2016. opensubtitles.org's own terms pages answer 403 to automated reads: NOT read; owner to look.
- Kiwi (kiwipiepy 0.25.1, model 0.25.0; now pinned in requirements.txt, the prototype venv is deleted) splits particles correctly on a sample and gives character offsets, so surface forms can be rebuilt. Quirk: sentence-final 먹을게 without punctuation is read as 먹을 + 것 + 이.

## Owner decisions (2026-12-13)

- Source stays OpenSubtitles (asked again after discussing that the film dialogue itself is copyrighted and ODC-BY covers only the collection): publish counts only, never commit subtitle text, delete the local copy (`cache/ko.zip`, `cache/korean/`) once the list is final (signed off). Credit OPUS and opensubtitles.org with links. The site's own terms were not read.
- What counts as one form (owner agreed to all nine, 2026-12-13): (1) sound-dependent particle pairs are two entries (은, 는); (2) copula split off the noun, one entry per form (이에요, 예요, 야); (3) contractions stay whole (난, 그건, 뭘, 게); (4) 내가, 제가, 네가, 누가 stay whole; (5) compound endings split at the standard spaces, also when typed without (할수있어요 = 할 + 수 + 있어요); (6) plural 들 split off; (7) dependent nouns, counters, number words are ordinary entries, digits not counted; (8) swear words kept; (9) optional `register` (casual/polite) on words.json items, from the verb ending, omitted when neutral or ambiguous.
- No deduplication of repeated lines: it drops everyday formulas (감사합니다, 여보세요).
- Learning order 1-100 signed off as proposed (2026-12-13): `korean/order.txt`, at most 50 places, no exemptions; greetings, thanks and 아뇨 stay outside book 1.
- After sign-off the owner approved the first push of TowerOfLLM-Korean and the deletion of the local subtitle data; both done 2026-12-13 (`cache/ko.zip`, `cache/korean/`, scratch copies).

## Measurements (2026-12-13, prototype)

- 31,990,170 lines / 154 M word tokens, one subtitle per title, 2010 on; full Kiwi run ~13 min on 32 threads, so no sampling.
- Random halves (3 seeds): top 100 overlap 99-100, top 500 498-499, top 1,000 991-992, top 5,000 4,891-4,896.
- Overlap with Tatoeba ko: 72/100, 332/500, 643/1,000. 977 of the top 1,000 are particles/copula forms or in the NIKL learner list; the rest are mostly names and swear words. Film words rank high (경찰 #193, 총 #313), home words low (김치, 가을, 교실 below 5,000).

## Handoff (implement, 2026-12-13)

- Done: TowerOfLLM-Korean `json/words.json` (5,000 forms, `tools.schema validate`: 0 errors) committed by `tools.frequency` (75aef85) plus README/LICENSE (19f111a), pushed to origin/main (first push, owner approved). First 100 equal the signed-off order; counts, ranks and registers equal the trial build form by form; max move 50.
- Hub branch `korean-word-list` pushed at 0aed5c8, rebased on origin/main 1c9706b (peer review rebased it again: 4a0c923 on 12b3412). No PR opened (a later step does that).
- Note for the PR: `coga create` for tools/halve-generate-costs-with-the-batches-api-and-cach (owner asked for it) triggered a "Sync coga state" commit (1c9706b) that published coga/context.md, coga/contexts/course/new-language and coga/contexts/korean/word-list to main before this branch. The owner chose to leave main as is (2026-12-13). Those edits are therefore not in the PR diff except the last context line; name them in the PR description.
- Known gaps for content generation are in the korean/word-list context (register not written by generate/repair, checker can't split Korean, translit).

## Peer review (2026-12-13)

- Self-review, not independent: Claude Opus 5.5 (same model as the implementer) ran `/code-review` at default effort. It **returned**, covering head 4a0c923 on base 12b3412. The branch was rebased on origin/main first; that brought in only coga/ state, so the code is identical to 0aed5c8.
- A first run was given `main` as its target by mistake and reviewed main's own code instead of the diff. It is discarded: its 5 findings (contrib release/add, checker renames, grammar first_entry) predate this branch. They are worth a separate look, but no ticket was created.
- The second run against `korean-word-list` returned 2 findings. Both are already known gaps in the korean/word-list context, left to the content ticket: (1) `validate_entry` in generate.py (lines 530 and 1038) is called without registers, so it would reject a Korean sentence that has a register; (2) generate, repair, contrib and verbs don't write `register`. Neither touches German, French or Hebrew. No must-fix, no code changed.
- Re-run on 4a0c923: unittest 352 OK; no diff in the order.txt files or the published words.json files; `tools.schema validate korean`: 0 errors. Branch pushed with --force-with-lease.

## PR

```yaml
title: Build the Korean word list
author: claude
author_evidence: Implement session ran on Claude Opus 5.5 (claude-opus-5-5), attended by the owner.
head: 4a0c923c893116ab5ea45a0acc2d3c3e700bdc76
base: 12b3412ffa54ab6427b04d11abdd1870562455aa
depth: deep
rationale: >-
  New language input plus shared tool and schema changes (frequency hooks, register field). The only
  review was a self-review by the same model as the implementer, so a human should read it in depth.
implementation: >-
  Adds korean/ (OpenSubtitles v2024 via OPUS, one subtitle per title from 2010 on; Kiwi 0.25.1 splitting
  with the owner's form rules; casual/polite register per form; names; learning order 1-100 signed off).
  tools.frequency gains neutral hooks read_corpus, DEDUPE and registers. The schema gains an optional
  kw-only `register` on Sentence, Example and WordListItem, required on every sentence and example when
  language.toml lists `registers` and rejected when it does not. The Korean words.json is already
  committed and pushed in TowerOfLLM-Korean.
deviations: >-
  coga/context.md, coga/contexts/course/new-language/SKILL.md and most of
  coga/contexts/korean/word-list/SKILL.md reached main early through a coga state sync (1c9706b) when a
  follow-up ticket was created; the owner chose to leave main as is, so they are not in this diff.
limitations: >-
  Content tools (generate, repair, contrib) do not yet write or pass `register`, the checker cannot split
  Korean, and translit is not built; all listed as known gaps in the korean/word-list context. The
  subtitle corpus is deleted, so the list cannot be rebuilt without downloading it again (a final list is
  never rebuilt).
files:
  README.md: List korean/ as an input and link the Korean course repo.
  coga/contexts/korean/word-list/SKILL.md: Record that the local subtitle copy was deleted after sign-off.
  docs/format.md: Document `register`, `registers` in language.toml and the korean/ layout.
  korean/corpus.py: Read and clean the OPUS Korean subtitle zip, one subtitle per title from 2010 on.
  korean/kiwi.py: Split lines into forms with Kiwi under the owner's rules, spelling fixes and register per form.
  korean/language.toml: Korean course config (5,000 forms, max_reorder 50, registers casual/polite, book 1-100).
  korean/names.txt: Names and name fragments excluded from the list.
  korean/order.txt: Signed-off learning-order pins for 1-100.
  korean/wordlist.py: Korean frequency hooks (corpus, no dedupe, Kiwi cache, registers, names).
  requirements.txt: Pin kiwipiepy 0.25.1 (Apache-2.0).
  tools/frequency.py: Add read_corpus, DEDUPE and registers hooks; write `register` on word items.
  tools/schema.py: Add optional `register` fields and `registers` config with validation.
  tools/test_frequency.py: Test the new hooks and the Korean splitting, spelling, register and corpus rules.
  tools/test_schema.py: Test register validation with and without opt-in.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 4a0c923c893116ab5ea45a0acc2d3c3e700bdc76
  base: 12b3412ffa54ab6427b04d11abdd1870562455aa
  detail: >-
    Two findings, both already listed as known gaps in the korean/word-list context and left to the
    content ticket: generate.py's validate_entry calls don't pass registers, and generate, repair,
    contrib and verbs don't write `register`. Neither affects German, French or Hebrew. No fixes applied.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: 4a0c923c893116ab5ea45a0acc2d3c3e700bdc76
    base: 12b3412ffa54ab6427b04d11abdd1870562455aa
    detail: Ran 352 tests, OK.
  - command: git diff origin/main -- german/order.txt french/order.txt hebrew/order.txt; for l in German French Hebrew; do git -C ../TowerOfLLM-$l diff --stat origin/main -- json/words.json; done
    status: passed
    head: 4a0c923c893116ab5ea45a0acc2d3c3e700bdc76
    base: 12b3412ffa54ab6427b04d11abdd1870562455aa
    detail: Both printed nothing; published German, French and Hebrew lists and orders unchanged.
  - command: "course/new-language dump.py, origin/main vs branch: diff -r -x kaikki $S/before $S/after"
    status: passed
    head: 0aed5c8dcf17d7fb1bc9b9f9dd81219a6338f3f8
    base: 1c9706b0bafad9432ccb05885b3ce967a19f3e2c
    detail: "Run before the rebase. The rebase onto 12b3412 brought in only coga/ state, and the code tree outside coga/ is identical at 4a0c923 (git diff 0aed5c8 4a0c923 -- . ':!coga' is empty). unchanged: German, French and Hebrew checker results, prompts, verb index, ranking, book model and request schemas identical (the request schemas do not include `register`)."
  - command: PYTHONPATH=. .venv-tools/bin/python -m tools.schema validate korean --repo ../TowerOfLLM-Korean
    status: passed
    head: 4a0c923c893116ab5ea45a0acc2d3c3e700bdc76
    base: 12b3412ffa54ab6427b04d11abdd1870562455aa
    detail: 0 error(s) on words.json (5,000 forms; 516 casual, 429 polite).
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/build-the-korean-word-list`
Recorded: 2026-12-13T08:28:28+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/build-the-korean-word-list`
Recorded: 2026-12-13T08:28:37+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/build-the-korean-word-list`
Recorded: 2026-12-13T08:28:42+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/build-the-korean-word-list`
Recorded: 2026-12-13T08:29:21+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: gh pr edit failed: GraphQL: Projects (classic) is being deprecated in favor of the new Projects experience, see: https://github.blog/changelog/2024-05-23-sunset-notice-projects-classic/. (repository.pullRequest.projectCards)

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/build-the-korean-word-list`
Recorded: 2026-12-13T08:29:33+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation conflict: human edits or malformed generated title/body; preserve edits outside the markers and reconcile preparation before rerunning.
