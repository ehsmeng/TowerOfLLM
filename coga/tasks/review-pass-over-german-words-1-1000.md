---
slug: review-pass-over-german-words-1-1000
title: Review pass over German words 1-1000
status: draft
autonomy: interactive
owner: ehsmeng
human: ehsmeng
agent: claude
assignee: ehsmeng
contexts: []
skills: []
workflow: null
secrets: null
script: null
---

## Description

One quality pass over all 1,000 German entries (`german/json/entries/00001 …` through `01000 …`) plus `grammar.json`, once 401-700 and 701-1000 are done. Fix or drop flagged sentences, fill entries that are missing core meanings, and settle the grammar-concept questions below. End state: `python -m tools.checker german --from 1 --to 1000` -> 0 problems, and no sentence `review` comments left unresolved.

## Context

Project: German vocabulary course for English speakers (see the generate-german-content-* tickets for the full setup). Decided 2026-11-28 in the review of generate-german-content-for-words-101-400: do no per-part fixes; do one review pass over all 1,000 words at the end.

Questions to work through:

- **Reviewer comments** on sentences (59 in 101-400; more expected from the other parts). Some are wrong, e.g. 372 Dinge "Das sind zwei ganz andere Dinge" is idiomatic, so the pass must be allowed to reject a comment, not just apply every one. Decide whether resolved comments stay printed in the PDF (the verb-appendix ticket dropped its printed review).
- **Thin entries / missing meanings.** The reviewer checks one sentence at a time and misses meanings that are absent altogether. Example: 238 beim covers only "by the [place]" and lacks beim Essen (while doing) and beim Arzt (at someone's). Check small contraction/preposition entries (beim, zum, zur, im, am, ins, vom...) and any entry with few sentences.
- **Grammar concepts with <3 examples** (in 101-400: noun.gender, adjective.attributive, case.genitive, preposition.auf.language (1), expression.haette_gern, pronoun.welche.some, article.body_parts). These may be backfillable now that the vocabulary covers 1,000 words.
- **Concept grain:** ~6.5 new concepts per 10 words in 101-400. Too fine for the PDF?
- **Wrong-meaning placements** (e.g. 136 "Habt ihr heute etwas vor?" under haben; 211 "Das gehört sich nicht." under belong; 320 "meine Liebe" under the greeting adjective).
- **From 401-700** (review 2026-11-29): reviewer 3 errors + 59 warnings, 37 sentence `review` comments. One error is a wrong concept note in grammar.json (the dropped-"das" explanation for "Hab ich doch gesagt!"). Thin concept: `expression.nur_bahnhof` (<3 examples). 520 bleibt: "Es bleibt dabei" -> "That's settled, then" is loose (closer to "we're sticking with that").
- **From 701-1000** (review 2026-11-29): reviewer 5 errors + 67 warnings, 56 sentence `review` comments. No new REVIEW notes in grammar.json. New thin concepts: `expression.gesundheit_sneeze`, `expression.um_jeden_preis` (<3 examples).
- Keep the per-entry rules: <=10 sentences per meaning, <=20 per entry, known-words constraint (checker clean).

Depends on: generate-german-content-for-words-401-700, generate-german-content-for-words-701-1000. Workflow not chosen yet.

<!-- coga:blackboard -->


