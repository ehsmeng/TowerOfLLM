---
slug: review-pass-over-german-words-1-1000
title: Review pass over German words 1-1000
status: in_progress
autonomy: interactive
owner: ehsmeng
human: ehsmeng
agent: claude
assignee: claude
contexts: []
skills: []
workflow:
  name: build/agent-then-review
  steps:
  - name: build
    skills: []
    assignee: agent
  - name: review
    skills: []
    assignee: human
  - name: finalize
    skills: []
    assignee: agent
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
script: null
step: 1 (build)
---

## Description

One quality pass over all 1,000 German entries (`german/json/entries/00001 …` through `01000 …`) plus `grammar.json`, once 401-700 and 701-1000 are done. Fix or drop flagged sentences, fill entries that are missing core meanings, and settle the grammar-concept questions below. End state:
- `python -m tools.checker german --from 1 --to 1000` -> 0 problems. It already passes today, so it is a regression guard, not a measure of progress.
- 0 `review` keys (on sentences and on grammar examples) and 0 `REVIEW` flags in `notes` (entries and `grammar.json`) remain, except those listed on the blackboard under the comment policy's "keep it printed" step.
- Every concept in `grammar.json` has >=3 examples, or is listed on the blackboard with the reason it can't.

## Context

Project: German vocabulary course for English speakers (see the generate-german-content-* tickets for the full setup). Decided 2026-11-28 in the review of generate-german-content-for-words-101-400: do no per-part fixes; do one review pass over all 1,000 words at the end.

Questions to work through:

- **Reviewer comments, all of them.** Counted 2026-11-29 (recount at start):
  - 169 sentence `review` keys: 16 in 1-100, 59 in 101-400, 38 in 401-700, 56 in 701-1000.
  - 13 `review` keys on grammar examples in `grammar.json`.
  - `REVIEW` flags inside `notes` strings: 41 in `grammar.json`, 24 in entries.

  `tools/pdf.py` prints all three kinds, so the comment policy below applies to every one of them. Some are wrong, e.g. 372 Dinge "Das sind zwei ganz andere Dinge" is idiomatic, so the pass must be allowed to reject a comment, not just apply every one. **Comment policy (decided 2026-11-29): aim for no review comments in the PDF.** Handle each commented sentence in this order:
  1. **Resolve it.** If the comment's proposed fix (or another fix) is right, apply it and delete the comment.
  2. **Drop the sentence.** If it can't be fixed but the same meaning already has at least one sentence with no comment, delete the commented sentence.
  3. **Reject the comment.** If the comment is wrong (e.g. 372 Dinge), delete the comment and keep the sentence. Note the rejection on the blackboard.
  4. **Keep it printed** only when the comment is still relevant and none of the above applies. List every such case on the blackboard for the review step.

  After any drop (step 2), re-check that the affected concepts still have >=3 examples and that the word still has an example. If not, backfill a sentence or keep the commented one.
- **Thin entries / missing meanings.** The reviewer checks one sentence at a time and misses meanings that are absent altogether. Example: 238 beim covers only "by the [place]" and lacks beim Essen (while doing) and beim Arzt (at someone's). Check every small contraction/preposition entry (beim, zum, zur, im, am, ins, vom...). Treat any meaning with only 1 sentence as thin and check it. A missing meaning that the known words can't show yet at that rank goes in as an `ahead: true` sentence, or is listed on the blackboard.
- **Grammar concepts with <3 examples, all of them.** 13 as of 2026-11-29; recount from `grammar.json` rather than relying on the lists here. Named so far (in 101-400: noun.gender, adjective.attributive, case.genitive, preposition.auf.language (1), expression.haette_gern, pronoun.welche.some, article.body_parts). These may be backfillable now that the vocabulary covers 1,000 words.
- **Concept grain:** ~6.5 new concepts per 10 words in 101-400. Too fine for the PDF? **Decided 2026-11-29: propose only, no target given.** In the build step, count the concepts in `grammar.json` and write a merge plan on the blackboard (which concepts fold into which, and why). Don't merge anything in build. Apply only the merges the human approves at review, in finalize.
- **Wrong-meaning placements** (e.g. 136 "Habt ihr heute etwas vor?" under haben; 211 "Das gehört sich nicht." under belong; 320 "meine Liebe" under the greeting adjective).
- **From 401-700** (review 2026-11-29): reviewer 3 errors + 59 warnings, 37 sentence `review` comments. One error is a wrong concept note in grammar.json (the dropped-"das" explanation for "Hab ich doch gesagt!"). Thin concept: `expression.nur_bahnhof` (<3 examples). 520 bleibt: "Es bleibt dabei" -> "That's settled, then" is loose (closer to "we're sticking with that").
- **From 701-1000** (review 2026-11-29): reviewer 5 errors + 67 warnings, 56 sentence `review` comments. No new REVIEW notes in grammar.json. New thin concepts: `expression.gesundheit_sneeze`, `expression.um_jeden_preis` (<3 examples).
- Keep the per-entry rules: <=10 sentences per meaning, <=20 per entry, known-words constraint (checker clean).

Setup facts (so you don't need to read the sibling tickets):
- Data is in `german/json/`: one entry JSON per word (`entries/NNNNN …`) plus `grammar.json`. The schema is in `tools/schema.py`.
- **Known-words rule** (`tools/checker.py`): a sentence in the entry at order N may only use forms introduced at order <=N. The exception is `ahead: true` sentences, for meanings the known words can't show yet. Digits are not allowed. So a new sentence for an early entry, like beim Essen at 238, only works if every word in it is introduced by then. Check with the checker.
- **API use allowed** (decided 2026-11-29): write new or replacement sentences and backfills with the Anthropic API.
  - Pass the ticket secret `TOWER_ANTHROPIC_KEY` explicitly (never `ANTHROPIC_API_KEY`).
  - Use Opus 5.5, like `tools/generate.py`.
  - `tools/generate.py` regenerates whole entries and skips existing entries that pass the checker. For targeted fixes, a small script that reuses its client/prompt code is fine.
  - Report the total API cost on the blackboard.
- **Commits:** commit per range (1-100, 101-400, 401-700, 701-1000, then `grammar.json`), as the content tickets did, overriding the build step's "don't commit yet". The human reviews via the git log/diff.
- **Order:** do the concept-merge proposal last. It changes no data in build; merges happen in finalize after approval.
- `produce-first-1000-german-words-pdf` waits for this ticket (decided 2026-11-29).

Depends on: generate-german-content-for-words-401-700, generate-german-content-for-words-701-1000 (both done).

<!-- coga:blackboard -->


## Evaluator review

**Clarity**
- An agent could start from this. The four-step comment policy, the concept-merge plan that is proposed but not applied, and the per-entry rules are all specific. The worked examples (372, 238, 136, 211, 320, 520) help.
- The stated counts don't match the repo. The ticket lists 59 + 37 + 56 sentence `review` comments. The repo has **169**: 16 in 1-100 (part not mentioned at all), 59 in 101-400, 38 in 401-700, 56 in 701-1000. Fix the numbers or drop them, so the agent doesn't think the work is done at 152.
- The ticket covers sentence comments only, but the PDF prints more than that. `tools/pdf.py` also prints `review` on **grammar examples (13 in grammar.json)** and `REVIEW` flags inside `notes` strings (**41 in grammar.json, 24 in entries**). "Aim for no review comments in the PDF" can't be met unless the ticket says whether these are in scope. One of them, the "Hab ich doch gesagt!" error, is already named as one.
- The done check already passes. `python -m tools.checker german --from 1 --to 1000` gives 0 problems today, so it only guards against regressions and doesn't measure progress. A better measure is "0 `review` keys and 0 `REVIEW` flags left, except the ones listed on the blackboard."
- Thin concepts: 13 currently have fewer than 3 examples. The ticket names 10. Say "all concepts with <3 examples" rather than give a partial list.

**Workflow fit**
- build/agent-then-review fits. The concept-merge plan already depends on the human review gate. One catch: build says "don't commit yet", so up to 1,000 edited JSON files sit uncommitted through a human review. Consider committing per part, or saying explicitly that a large uncommitted diff is fine.

**Contexts**
- `contexts: []` is fine, but "see the generate-german-content-* tickets for the full setup" sends the agent off to read other tickets. Copy the few facts it actually needs into ## Context:
  - entry/grammar JSON schema (`tools/schema.py`)
  - what the known-words constraint means for edits, i.e. a new sentence may only use words up to that entry's rank
  - whether `tools/generate.py` / the API key may be used for backfill, or edits are by hand. `secrets: null` suggests by hand. Say so.

**Scope**
- This is big for one ticket. It bundles five kinds of work: about 200 comment decisions, a meaning-coverage audit, concept backfill, wrong-meaning moves, and a merge proposal over 540 concepts.
- Concept merging changes concept IDs, and examples elsewhere refer to them. That makes it the riskiest part, and it doesn't depend on the comment work. Consider splitting it into its own ticket, or at least running it last.
- The thin-entry audit is open-ended ("any entry with few sentences"). Give a threshold, e.g. fewer than N sentences, or meanings with only 1 sentence.

**Assumptions to question**
- Dropping a sentence (policy step 2) can take a grammar concept below 3 examples, or remove the only example of a word. The agent should re-check counts after drops.
- Moving or adding sentences in early entries must still use only words known at that rank. Adding beim Essen at 238 is only possible if Essen comes before 238.
- `produce-first-1000-german-words-pdf` depends only on 701-1000, not on this ticket. Decide whether the PDF should wait for this pass.
- Rejected comments are noted on the blackboard but disappear from the data. Should there be an audit trail in `notes`?
