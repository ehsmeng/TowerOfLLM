---
title: Write the Hebrew content-generation context
status: in_progress
owner: ehsmeng
workflow:
  name: direct/body
  steps:
  - name: execute
    skills:
    - direct/body
    assignee: agent
agent: claude
step: 1 (execute)
---

## Description

Follow-up from hebrew/generate-hebrew-content-for-entries-1-100, whose
workflow had no retro step. Write the missing `hebrew/content-generation`
context, the Hebrew counterpart of `french/content-generation`, so a later
agent running `tools.generate` / `tools.repair` on Hebrew (entries 101+, the
verb appendix, regenerations) knows the Hebrew-specific loop, checks, style,
limits and cost without digging through closed tickets. This is a
documentation-only change: no code, no tests, no course content.

Done when:
- `coga/contexts/hebrew/content-generation/SKILL.md` exists with frontmatter
  `name: hebrew/content-generation` and a one-sentence `description:`, and
  covers the topics under "What the context must cover" in Context, in the
  terse-bullet style of `french/content-generation` and `hebrew/word-list`.
- Every code name it cites (`review_texts`, `niqqud_diffs`, `check_ready`,
  `lang_ready`, `lang_review`, `fill_translit`, `backfill_translit`,
  `check_translit`, `PREFIX_VOWELS`, `_fits_next`, `split_clitics`,
  `bind_words`, ...) is checked against current `hebrew/wordlist.py`,
  `tools/generate.py` and `tools/repair.py`. The source notes predate later
  changes, so the code wins over these notes.
- It does not restate what `hebrew/word-list` already owns (cast, places,
  names.txt, the b+ prefix rule's letter table, nakdan model pins). It links
  to `hebrew/word-list` for those facts.
- `coga/context.md` lists `hebrew/content-generation` in the focused-contexts
  line (the one naming `french/content-generation`).
- Shipped on a branch as one PR against main. Don't commit to main directly.
  The owner reviews and merges it; run `coga mark done` once the PR is
  merged.

## Context

### Sources (cited, not attached)

- Main source: the blackboard of
  `coga/tasks/hebrew/generate-hebrew-content-for-entries-1-100.md`,
  sections `## Plan`, `## Handoff (implement, 2026-12-10)`, `## Peer review`
  and the `## PR` receipt (its `limitations:` line). The key facts are copied
  below. Read the original for detail.
- Later decisions: the `## Owner decisions` and `## Report` sections of
  `coga/tasks/hebrew/owner-review-and-push-hebrew-1-100-course-content.md`.
- Model for shape and tone: `coga/contexts/french/content-generation/SKILL.md`
  (ref `french/content-generation`). Read it for layout. Don't attach it.
- Neighbour to link to and not duplicate:
  `coga/contexts/hebrew/word-list/SKILL.md` (ref `hebrew/word-list`). It
  already holds the cast/places decisions, "Course cast", the b+ prefix rule
  and its exemptions, and the "Known gaps" about cast pointing.

### The "open owner decisions" in the original title are mostly closed

When this ticket was written, the cast and the prefix rule were still open.
Since then:
- The owner reviewed and pushed 1-100 (course repo pushed, HEAD 6301f06 at
  the time).
- hebrew/switch-to-the-israeli-cast moved the cast and places to Israeli
  names, by substitution. It also applied the entry 60 fix.
- hebrew/prefix-vowel-next-letter-rule (b+) shipped. All are done.

The 15 nakdan disagreements were kept as written (owner). Record these as
decisions with dates, not as open items. List as open only what is still
open when you write the context: e.g. the verb appendix
(hebrew/hebrew-verb-appendix, draft), and book and audio for 1-100 (drafts).
Check `coga status` for the current state.

### What the context must cover

- Hooks: Hebrew plugs into the shared tools through optional hooks in
  `hebrew/wordlist.py`. German and French have none of them, so their
  behaviour is unchanged.
  - `bind_words`: called by `Vocabulary.for_language`. It keeps module-level
    state, so one word list per process.
  - `check_text`, `normalize_text`, `review_texts`, `check_ready`,
    `PROMPT`, `TRANSLIT`.
  - On the tools side: `tools.generate` `lang_ready`, `lang_review`,
    `fill_translit`, `backfill_translit`.
- Matching key: NFC, cantillation and meteg removed, qamats qatan counted as
  qamats.
- Niqqud review loop:
  - `review_texts` runs the nakdan over new output, after the reviewer, and
    writes disagreements (`niqqud_diffs`) to `review` as flags, not
    violations, so a wrong nakdan can be overruled.
  - `repair flags` resolves them. A fix must itself pass the language check;
    the report key is `re-flagged`. Run `flags` again until no flags are
    left (1-100 needed two passes).
  - The nakdan is often wrong on unpointed-ambiguous text (רוֹצֶה/רוֹצָה after
    אֲנִי, אַתְּ/אֶת, לְךָ/לֵךְ). On 1-100 the repair model rejected those flags
    and fixed 2 real errors (בְּרַכֶּבֶת -> בָּרַכֶּבֶת, כְּעֵת).
  - `review_texts` runs only on new output. The numbers differ by source:
    - The repair flags pass rejected 15.
    - A later rerun of `niqqud_diffs` over all 1,129 texts (917 sentences +
      212 grammar examples) gave 20 flags at implement time and 15 flagged
      texts in the owner-review brief. That brief counted after names were
      skipped and grammar examples that repeat sentences were dropped.
    - The owner kept all 15 as written.
    Verify against the two source blackboards and state each number with
    what it counts.
- Cast names are skipped in the nakdan comparison: foreign names had no
  standard pointing (24 of 26 pilot flags were names). Comparing the prefix
  before a name was tried and dropped (owner): its 5 new flags were all
  nakdan errors (לָטוֹנִי, מְמָּארִי, לַסְמִי). A word spelled like a cast name
  (דָּן) passes as the name. For the cast itself, link to `hebrew/word-list`.
- `check_ready`, via `lang_ready`: checked in generate (`run`,
  `run_fill_ahead`) and in repair `main` before any API call, so a missing
  nakdan stops the run before credit is spent. It needs
  `cache/nakdan-venv` even when every text is already in the nakdan cache.
- Translit:
  - One per headword (`Entry.translit`). It is filled by a separate small
    call per batch (`fill_translit`), not added to the generation schema, so
    the German and French request schemas stay identical.
    `backfill_translit` fills kept entries that lack one, without
    regeneration.
  - Style (owner): modern Israeli; kh for ח/כ, ts for צ; ' only for a
    glottal stop between vowels; prefixes hyphenated (ha-, be-); stress
    marked with an acute accent (aní, éfo, ha-yóm).
  - `check_translit` enforces the syllable and stress rules: each vowel
    letter counts as a syllable, except an unaccented i-diphthong (beit,
    kdei); rúakh is two syllables.
- Prefix split (`split_clitics`, via `bind_words`): lexicon first. A whole
  known form wins; otherwise peel ו ה ב ל מ כ ש / כש … and point the stem.
  - `PREFIX_VOWELS` limits each prefix letter to vowels it can take.
  - The b+ next-letter rule (`_fits_next`) now rejects legal-but-wrong
    vowels (הָבַּיִת, בִּבַּיִת). For the rule and its exemptions, link to
    `hebrew/word-list`.
  - Don't repeat the בָּשָׂר example from the source ticket's `limitations:`
    line and peer-review finding 1. It was never a real limit: בָּשָׂר is a
    word-list form (#673), so the lexicon-first split always kept it whole.
    The owner-review ticket and hebrew/prefix-vowel-next-letter-rule correct
    this. Don't write "b+ fixed בָּשָׂר". The real remaining exposure is a
    wrong vowel on a known stem, or a word outside the list. Confirm it
    against `_fits_next` / `PREFIX_VOWELS`.
- Whole forms such as כָּזֶה (#291), כַּיּוֹם (#3853) and כְּכׇל (#2601) are
  word-list forms of their own, never כְּ + stem. Sentences using them before
  their rank are dropped: 11 in entry 60 on 1-100. A gloss must not teach
  the split ("כָּזֶה = כְּ + זֶה"). Entry 60 was fixed in
  hebrew/switch-to-the-israeli-cast. Everyday "like" is כְּמוֹ (#118).
- Cost for 1-100 (run of 2026-12-10; date it in the context, prices drift):
  about $10.9 including repair, about $1.1 per 10 words.
  - generate: pilot 1-10 $0.65, 11-100 $7.69.
  - repair: grain $0.42 (nothing to apply), flags $0.94 (fix 29, drop 2,
    reject 15), audit $0.75 (8 additions), flags again $0.05, notes $0.39.
  - Result: 100 entries, 917 sentences (25 ahead), 73 concepts.
  Show the cost as a table or bullets like the French "Cost" section.
- Course-repo practice for Hebrew: commit locally, and push only after the
  owner has reviewed (1-100 followed this).

### Out of scope

- Editing `hebrew/word-list`. If you find it wrong, note it in the PR
  description and don't fix it here.
- Code changes, and re-running generation or repair.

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

branch: hebrew-content-generation-context
pr: https://github.com/ehsmeng/TowerOfLLM/pull/32

## Notes (execute, 2026-12-11)

- Wrote `coga/contexts/hebrew/content-generation/SKILL.md`; added the ref to
  the focused-contexts line in `coga/context.md`.
- Every cited code name checked against current `hebrew/wordlist.py`,
  `tools/generate.py`, `tools/repair.py` (all exist). `check_ready` path is
  `nakdan_python()`: `cache/nakdan-venv` or `HEBREW_NAKDAN_PYTHON`.
- Nakdan counts verified against the sources: the owner-review brief's 15 are
  15 flagged texts (13 distinct sentences + 2 grammar examples repeating
  them), not "after dropping repeated examples" as the ticket guessed. The
  20 is the brief's inference (15 + 5 prefix-before-name flags). Post-cast
  rerun: 21 over 1,127 texts.
- Model for 1-100 was Opus 5.5 (entry notes); effort is not in the logs, so
  the context omits it.
- Nothing wrong found in `hebrew/word-list`.
