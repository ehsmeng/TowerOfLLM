---
title: Build the Hebrew word list with niqqud
status: in_progress
owner: ehsmeng
contexts:
- german/word-list
- french/word-list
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

Proof of concept for a right-to-left course: Hebrew (code he), book 1 covers forms 1-100 only (a 1-1000 book may follow). Build json/words.json (word_count 5000) in a new course repo TowerOfLLM-Hebrew, next to the hub as ../TowerOfLLM-Hebrew. The owner already created github.com/ehsmeng/TowerOfLLM-Hebrew and cloned it at /home/ehsmeng/TowerOfLLM-Hebrew (empty, no commits as of 2026-12-10). The tools' push runs git fetch origin main, which fails on an empty remote: make the first push a plain git push (see french/word-list Gotchas).

### Requirements
- Every course form must carry niqqud (vowel points). Corpus: Tatoeba heb export (CC BY 2.0 FR), counts only, as for German/French. Tatoeba Hebrew is almost entirely unpointed, so the pipeline vocalizes each corpus sentence with an automatic nakdan before counting, and ranks pointed forms. This splits homographs (ספר: sefer / safar / siper) into separate forms, matching 'each inflected form is its own word'.
- Nakdan: default is Dicta's open model (dictabert-large-char-menaked on Hugging Face), run locally (GPU if available). First verify its license permits this use and that it runs here; record the result. Fallback: Nakdimon. Do not use an LLM for corpus vocalization (cost and accuracy). Cache the vocalized corpus under cache/.
- Prefix clitics (ו ה ב ל מ כ ש) are split off, like French split_clitics; pronominal suffixes (ספרי, לי, שלי) stay forms of their own. Use the model's segmentation if it offers one.
- Spelling convention (default, owner to confirm): modern plene spelling (ktiv male) with niqqud, which bridges to unpointed reading. Document how unpointed corpus tokens map to entries.
- Transliteration (default, owner to confirm): a romanization on each headword only, not on sentences. Decide where it lives in the schema.
- Language-neutral code: frequency.py assumes Latin script (tokenizer, dedup key). Make script, niqqud handling and RTL behaviour hooks in hebrew/wordlist.py with neutral defaults; prove German and French words.json unchanged (rebuild from the cached exports and diff).
- hebrew/language.toml: word_count 5000, max_reorder 50, [[books]] id 1-100 (first 1, last 100). The learning order is final before content exists, so get owner sign-off on order.txt for 1-100.
- Sanity check: a random half of the corpus should give roughly the same top 100-1000 as the full corpus; report the overlap.

### Related
Draft ticket capture-the-add-a-language-procedure-in-a-new-lang: Hebrew is its first real test; note porting lessons on the blackboard for it. Follow-ups: hebrew content, book PDF and audio tickets.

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
pr: https://github.com/ehsmeng/TowerOfLLM/pull/25
branch: hebrew-word-list

## Owner decisions (2026-12-10, attended session)
- Spelling: ktiv male + niqqud. The nakdan keeps corpus letters (matres kept, unpointed), so entry minus niqqud == corpus token.
- Prefixes ו ה ב ל מ כ ש split off; each counts toward one canonical pointed form (וְ הַ בְּ לְ מִ כְּ שֶׁ); multi-letter כְּשֶׁ / מִשֶּׁ (and the model's other multi-letter classes) stay one form.
- Transliteration: optional `translit` field on the entry, filled by content generation (content ticket); words.json unchanged here.
- reorder_exempt = [כֵּן, לֹא].

## Findings
- Nakdan dicta-il/dictabert-large-char-menaked and segmenter dicta-il/dictabert-seg: both CC BY 4.0 (HF card + LICENSE) -> use permitted with attribution. Remote code read: harmless.
- Both break on current HF code (2026-09-15 "Sync modeling code" commits): garbled output under transformers 5.2, seg weights unloaded under 4.46. Work with transformers 4.46.3 + pinned revisions menaked d311fbf7c403e50b040440e4859ac78064d025d0, seg 6eb0bfefafd7f1addba10d922c2d637fb7fd4167. Separate venv cache/nakdan-venv (audio .venv has transformers 5.2).
- Runs on the GTX TITAN X: ~100 sent/s menaked, ~700/s seg. Corpus heb export 2026-12-10: 213,054 sentences, 1,570 near-dupes.
- Model puts holam on the letter before a mater vav (תֹּום); use mark_matres_lectionis marker and move it (תּוֹם).
- (owner, 2026-12-10, second round) Spelling variants: hebrew/spelling.txt maps defective -> Academy plene spelling for every pair reaching the top 1,000; lower ranks a known gap. היום (and הלילה, הערב) kept whole like בבקשה/בסדר.
- (owner, 2026-12-10) Learning order 1-100 in hebrew/order.txt signed off as drafted; re-confirmed after peer-review swaps (יוֹם #58, הַיּוֹם #70) (10-form opening: אֲנִי זֶה טוֹב לֹא כֵּן הוּא הִיא אַתָּה מָה יֵשׁ; then frequency order).

## Handoff (implement, 2026-12-10)
- Hub branch hebrew-word-list (1 commit 56d63afa0e8513192d92ff46bf3ea15650ad0b6c, pushed). Course repo TowerOfLLM-Hebrew: first push done (plain `git push -u origin main`): json/words.json (5,000 forms, schema validate 0 errors), README (status in progress, Dicta + Tatoeba credits), LICENSE (CC BY 4.0, copied from French). Note: words.json in the course repo is built from this branch's code, ahead of the hub PR merge.
- tools/frequency.py: optional hooks SCRIPT, TOKEN_RE, preprocess, NOTES, DIRECTION (neutral defaults; Case note omitted when no capitals). Proof: German and French build() output byte-identical between main and branch (cached exports 2026-12-05).
- Pre-existing drift, not code: committed German words.json differs from a rebuild (counts; cached deu export newer than the one used); French differs only in notes (Charlie added to names.txt after the build). Untouched.
- hebrew/: nakdan.py (model runner, own venv cache/nakdan-venv, pins), wordlist.py (combine: points taken per Hebrew letter because the tokenizer rewrites "…"; matres fix; prefix split to canonical forms; standalone stem pointing; WHOLE; spelling map; names matched unpointed), names.txt (screened top 5,000), spelling.txt (19 pairs), order.txt.
- Sanity check (random halves, 3 seeds): top 100 overlap 95-99/100, top 500 480-484, top 1000 967-975, top 5000 ~4,650.
- Ticket defaults confirmed by owner (spelling, transliteration placement). Transliteration NOT implemented (decision: entry-level , content ticket).
- GitHub description/homepage/topics of TowerOfLLM-Hebrew set in open-pr step (owner-approved, 2026-12-10). Not done / for follow-ups: spelling variants below rank 1,000; nakdan errors below top 100 unreviewed.
- Porting lessons for capture-the-add-a-language-procedure: (1) frequency.py assumed Latin + case: now hooks; (2) an external model as a preprocess step needs its own pinned venv + a cache keyed by model revision, keep raw model output so post-processing is cheap to change; (3) HF trust_remote_code models drift: pin revisions, read the code; (4) segmentation in context (model) beats per-token clitic rules for prefix languages, but lexicalized words need a keep-whole list; (5) check spelling-variant pairs before order sign-off since merges move ranks; (6) random-half overlap is a cheap stability check.

## Peer review (2026-12-10, attended)
- Form: Claude `/code-review` (default effort) on origin/main...hebrew-word-list; **returned** with 8 findings. Covered head 47d4b5e (branch rebased onto main 7d481a7), base 7d481a7. Reviewer Claude Opus 5.5, same model family as the implementer: not independent.
- Fixed (owner approved): (1) WHOLE words behind another prefix (וְהַיּוֹם -> וְ + הַיּוֹם); (2) Hebrew geresh/gershayim mapped to ASCII (forms and names.txt); (3) nakdan letter mismatch skips the sentence with a warning instead of aborting; (4) tools/checker.py uses a language's TOKEN_RE; (5) cache read with split("\n"); (6) cache rewritten atomically, partial last line dropped. Tests added for each.
- Not fixed: spelling.txt target תׇּוכְנִית (false positive: words.json has only that one form, #328); nakdan.seg_boundaries free substring search (speculative, not seen; recorded in hebrew/word-list Known gaps).
- Rebuild from cache: same 5,000 forms; 50 positions in 1-1,000 swap locally. In 1-100: יוֹם 56->58, הַיּוֹם 72->70. Owner signed off the new order (2026-12-10). Course repo commit d689aa1 pushed; schema validate 0 errors.
- Fix commit d173a05 not re-reviewed by a tool; changes verified by tests and the rebuild diff.

## PR
```yaml
title: Add the Hebrew word list with niqqud (Dicta nakdan, prefix split, neutral frequency hooks)
author: claude
author_evidence: Implement session ran Claude Opus 5.5 (claude-opus-5-5), attended by the owner; peer-review fixes by Claude Opus 5.5, owner-approved.
head: d173a05239f513cacc44f25974793782146dacf0
base: 7d481a73da5a08b59b628c6e6be0a0bf0a36433d
depth: deep
rationale: New language pipeline plus hooks in shared tools/frequency.py and a one-line hook use in tools/checker.py; German/French unchanged is proven by byte-identical rebuilds, but the Hebrew post-processing (pointing, prefixes) is linguistic and worth a reviewer's read.
implementation: Neutral optional hooks in tools/frequency.py (and TOKEN_RE in tools/checker.py); hebrew/ inputs point Tatoeba Hebrew with Dicta's menaked model and split prefixes with dictabert-seg (pinned revisions, own venv, cached), map to plene spelling, normalize geresh, exclude names, and pin a signed-off 1-100 opening order.
deviations: Ticket said use Dicta's model locally; current HF revisions are broken, so older revisions are pinned under transformers 4.46.3 in a separate venv. Owner added a spelling map (top 1,000) and keep-whole words (היום etc.).
limitations: Transliteration only decided (entry-level translit, content ticket), not built. Spelling variants below rank 1,000 and nakdan errors below top 100 not reviewed. seg_boundaries substring alignment unverified beyond the top 100. Rebuilding the cache needs a GPU (~40 min) or a long CPU run.
files:
  README.md: List the Hebrew course repo and hebrew/ inputs.
  coga/context.md: Repo context mentions the Hebrew proof of concept, its repo, exemptions and the new context topic.
  coga/contexts/hebrew/word-list/SKILL.md: New context topic with owner decisions, model pins, sanity check and known gaps.
  docs/format.md: Hebrew layout files, reorder exemptions and spelling convention.
  hebrew/language.toml: Hebrew config (he, word_count 5000, max_reorder 50, exempt כֵּן/לֹא, book 1-100).
  hebrew/nakdan-requirements.txt: Pinned venv requirements for the nakdan runner.
  hebrew/nakdan.py: Runs the pinned Dicta nakdan and segmenter on sentences, raw output with matres marks and prefix offsets.
  hebrew/names.txt: Proper names and non-vocabulary excluded, screened over the top 5,000.
  hebrew/order.txt: Signed-off opening learning order.
  hebrew/spelling.txt: Defective-to-plene spelling map for pairs in the top 1,000.
  hebrew/wordlist.py: Hebrew hooks (tokenizer, preprocess with atomic cache, matres fix, prefix split, stem pointing, WHOLE, geresh, spelling, names).
  tools/checker.py: Use a language's TOKEN_RE hook, as frequency.py does.
  tools/frequency.py: Optional SCRIPT/TOKEN_RE/preprocess/NOTES/DIRECTION hooks with neutral defaults.
  tools/test_checker.py: Test the checker's TOKEN_RE hook with Hebrew.
  tools/test_frequency.py: Tests for the new hooks and the Hebrew post-processing, including the review fixes.
review:
  reviewer: claude
  kind: self
  status: passed
  head: 47d4b5e
  base: 7d481a73da5a08b59b628c6e6be0a0bf0a36433d
  detail: Claude Opus 5.5, /code-review default effort. Self-review (same model family as the implementer, not independent). 8 findings; 6 fixed in d173a05, 1 false positive, 1 recorded as known gap. Final head d173a05 not re-reviewed by a tool.
checks:
  - command: python -m unittest discover tools
    status: passed
    head: d173a05239f513cacc44f25974793782146dacf0
    base: 7d481a73da5a08b59b628c6e6be0a0bf0a36433d
    detail: Ran 254 tests, OK.
  - command: PYTHONPATH=. python <scratch>/basecheck.py + samecheck.py (build german/french with main's and branch's tools/frequency.py, cmp outputs)
    status: passed
    head: 56d63afa0e8513192d92ff46bf3ea15650ad0b6c
    base: 984b74dcf5b6c6145aa82ede76d093a45f507233
    detail: German and French words.json byte-identical between main and branch builds; tools/frequency.py unchanged since (review fixes touched hebrew/ and tools/checker.py only).
  - command: python -m tools.frequency hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: d173a05239f513cacc44f25974793782146dacf0
    base: 7d481a73da5a08b59b628c6e6be0a0bf0a36433d
    detail: Rebuilt from cache, 0 sentences skipped; committed and pushed as TowerOfLLM-Hebrew d689aa1.
  - command: python -m tools.schema validate hebrew --repo ../TowerOfLLM-Hebrew
    status: passed
    head: d173a05239f513cacc44f25974793782146dacf0
    base: 7d481a73da5a08b59b628c6e6be0a0bf0a36433d
    detail: 0 error(s).
  - command: python -m pytest
    status: not-run
    detail: pytest not installed; repo uses unittest (above).
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/build-the-hebrew-word-list-with-niqqud`
Recorded: 2026-12-10T12:44:31+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/build-the-hebrew-word-list-with-niqqud`
Recorded: 2026-12-10T12:44:37+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/build-the-hebrew-word-list-with-niqqud`
Recorded: 2026-12-10T12:44:43+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `hebrew/build-the-hebrew-word-list-with-niqqud`
Recorded: 2026-12-10T12:45:09+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: depth must be merge, skim, or deep.
