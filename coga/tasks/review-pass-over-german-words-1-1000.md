---
title: Review pass over German words 1-1000
status: done
owner: ehsmeng
agent: claude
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
    assignee: owner
  - name: finalize
    skills: []
    assignee: agent
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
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

## Build (2026-11-29) — done, committed

**End state:** checker 0 problems (1..1000), schema 0 errors. 0 `review` keys and 0 `REVIEW` flags left (entries and grammar.json): nothing kept printed. All 540 concepts have 3 examples. Per-entry limits respected. Commits: 8f3fb80 (1-100), d949574 (101-400), 8f3a606 (401-700), ce765bf (701-1000), ac15a4d (grammar.json).

**API cost: $14.49** (Opus 5.5): pilot $0.92, comments $6.11 + redo $0.29, audit $5.14, concepts $2.03.

**How:** `cache/review-pass/review_pass.py` (gitignored, reuses `tools.generate.Generator`). Per entry/concept, the model returns decisions + the revised object. The code checks: known-words (checker `Vocabulary`), `validate_entry`, every grammar_notes id kept exactly once in its entry, no empty meaning, decisions cover every comment. On failure it retries up to 2x. Full decision logs: `cache/review-pass/decisions-*.jsonl`.

**Recount at start:** 169 sentence review (16/59/38/56), 13 grammar-example review, 40 REVIEW in grammar.json (not 41), 24 in entries, 13 thin concepts.

**Entry comments (193):** 166 resolve, 22 drop, 8 reject, 0 keep (after agent audit):
- The 3 model "keeps" (51, 199, 410) asked for concepts that already exist earlier (du_dich_dir@52, possessive.standalone@31, brauchen.nicht_zu@330) -> rejected.
- 8 "resolves" only added unprinted notes (19, 76, 170, 190, 351, 440, 580, 934) -> redone: 4 drop, 3 real fix, 1 reject.
- Spot-checked ~25 resolves + all collateral diffs (6 entries; all comment-driven, plus 2 harmless name swaps).
- Rejected (comment wrong): 24 so (morph for an uninflected word), 51 dir, 199 meiner, 410 brauche (concepts already exist), 372 Dinge (idiomatic), 421 beide (note belongs on pronoun use), 700 Recht (note on the right sentence), 707 verstanden (sich_verstehen@692 exists), 190 seiner (gloss/morph already say it).
- Drops (meaning keeps other sentences): 19, 31, 50, 78, 114 (x2), 136, 170, 181, 238, 243, 287, 311, 440, 593, 655, 759, 775, 914, 934, 946, 990.
- By hand: 520 "Es bleibt dabei" -> "We're sticking with that." 211/320 already in the right meanings.

**Grammar (53 comments, 13 thin):** all 53 resolved (incl. the "Hab ich doch gesagt" error: the dropped word is "das", not "ich"). All 13 thin concepts backfilled to 3. By hand: gesundheit_sneeze example 3 was "health" -> "Gesundheit! Bist du krank?".

**Thin-entry audit (100 entries: ADP/contractions + every meaning with <=1 sentence):** 93 changed, +193 net sentences, 31 new meanings (e.g. 238 beim: "beim Vater" (at someone's) + "beim Essen" (ahead); 63 im: seasons; 40 in: time; 41 mit: means; 572 außer wenn/dass). Many early ones are `ahead: true` (ahead total now 163).

**For the human to judge:**
1. noun.gender@106 examples all use *die Zeit*: it's the only noun known by 106. adjective.attributive@174 has only "lange Zeit" variants (only inflected adjective by 174). case.dative.masc_neut@61 shows only pronoun "dem" (no nouns by 61). Better fix: move these concepts' intro to a later sentence (finalize, if wanted).
2. The audit added many `ahead` sentences in entries 1-100 (e.g. 6 sie "Ich mag sie."). OK, or prefer fewer?
3. Rejects leave no trace in the data (only here + the JSONL). Fine?

**Concept-merge proposal (nothing merged; 540 concepts, ~5.4 per 10 words):**
- *Tier A, recommended: same word, same first_entry.* No explanation moves earlier, and one intro note is removed. 22 merges:
  - verb.heissen.name+mean; halten_von+fuer; liegen.position+liegen_an; stehen.written+suits; es_geht.wellbeing+es_geht_um; modal.soll+soll_hearsay; haben.konjunktiv2+conditional.past.haette
  - adverb.dabei+dabei.concessive; dafuer.compensation+expression.dafuer_sein
  - expression.recht_haben+recht_sein; leid_tun+es_leid_sein; egal_sein+egal_no_matter; was_ist_los+los_sein; haette_gern+gern_haben
  - question.welcher+pronoun.welche.some; preposition.ohne+infinitive.ohne_zu; statt+infinitive.statt_zu; waehrend+conjunction.waehrend
  - adjective.lang_vs_lange+time.duration_lang; expression.danke_bitte+verb.danken.dative; verb.sich_entschuldigen+expression.entschuldigen_sie; noun.herz_herzen+expression.am_herzen_liegen
  - Result: 540 -> 518.
- *Not recommended (same entry, different things):* answer.doch / particle.doch.modal; denn.question / denn.because; werden.become / future.werden; damit conj. / da_compound; zwar_aber / und_zwar.
- *Tier B, not recommended: families across entries* (kein+keinen 42/172, jemand+accusative, niemand+dative, ein_endings.er+es, noun.suffix.*, noun.plural.*, comparative+umlaut). A merged concept is explained at its earliest entry, before the later forms are taught, and its examples are limited to that early vocabulary.
- *Tier C, needs a decision on the rule:* roughly 100-150 concepts are single-word or idiom glosses that repeat the entry gloss (adverb.bereits, adjective.froh, verb.suchen, expression.hunger_haben, expression.kein_thema...). Options: demote them (delete the concept; the gloss carries it) or keep. If approved, finalize classifies them one by one (API, ~$3).

## Review decisions (human, 2026-11-29)

1. Concepts with narrow early examples (noun.gender@106, adjective.attributive@174, case.dative.masc_neut@61): leave them as they are. Don't move their first_entry.
2. Ahead sentences added in entries 1-100: OK, keep them.
3. Rejected comments leave no trace in the data: OK.
4. Concept merges:
   - Tier A: approved. Apply all 22 merges (540 -> 518). Merge the explanations and keep >=3 examples that cover both senses. Update every reference to a removed id (`related`, entries' concept refs).
   - Tier B: rejected. Don't merge.
   - Tier C: delete only the concepts that add nothing beyond the entry's gloss. Keep any concept that teaches a pattern, a contrast with English, or a usage note (e.g. keep expression.hunger_haben: "have hunger" not "be hungry", like Angst/Lust haben). Classify one by one (API, ~$3). List the deleted ids on the blackboard. Fix references to them.
   - Finalize must leave the checker clean (1-1000).

## Finalize (2026-11-29)

**End state:** 540 -> 518 (Tier A) -> 496 concepts (Tier C). Checker 0 problems (1..1000), schema 0 errors, unit tests OK, PDF builds (1000 entries, 10421 sentences, 496 concepts, 0 warnings). Every concept still has 3 examples. 0 review keys / REVIEW flags.

**API cost: $3.62** (merges $1.69, classify $1.93). Build + finalize total $18.11. Script: `cache/review-pass/finalize.py` (merge / classify / delete). Logs: `decisions-merge-*.jsonl`, `decisions-classify-*.jsonl`.

**Tier A (22 merges, all applied):** the first id is kept, the second absorbed (list in `finalize.py` MERGES). The model wrote one title, explanation and 3 examples covering both senses (known words checked). The absorbed id was removed from grammar.json and from the intro sentence's grammar_notes. `related` refs were redirected to the kept id (deduped, no self-refs). I read all 22 merged explanations: OK.

**Tier C (Opus classified 496 concepts one by one, "if in doubt, keep"):** 474 keep, 22 deleted. That's far fewer than the build estimate of 100-150: the model kept every concept with a contrast, case/construction or register note (e.g. adverb.bereits vs schon, verb.suchen with no "for", adjective.froh vs glücklich, expression.kein_thema register). Deleted ids (the intro sentence's grammar_notes and `related` refs were removed too):
pronoun.man.generic@44, verb.da_sein@54, preposition.nach@69, preposition.ueber.about@90, verb.meinen@177, adverb.einfach.just@191, preposition.ab.time@194, conjunction.damit@207, negation.gar_nicht@242, particle.wohl.probably@269, expression.auf_dem_land@290, particle.genau.agreement@390, adverb.eigentlich@411, verb.stimmen@531, expression.auf_dem_spiel_stehen@540, expression.das_bringt_nichts@616, expression.auf_jeden_fall@620, expression.und_zwar@640, adverb.voll@843, expression.in_ordnung@855, adverb.herum@868, expression.bescheid@965.
Borderline, because the gloss carries a grammar rule (case or verb-final) that now has no concept box: pronoun.man.generic, preposition.nach, preposition.ueber.about, conjunction.damit. Easy to restore from git if wanted.

## Usage

{"agent":"claude","cache_creation_input_tokens":379506,"cache_read_input_tokens":19109917,"cli":"claude","input_tokens":332,"model":"claude-opus-5-5","output_tokens":148224,"provider":"anthropic","schema":1,"session_id":"88e66b30-33d8-4326-99f2-4f91b3c7bc78","slug":"review-pass-over-german-words-1-1000","step":"build","title":"Review pass over German words 1-1000","ts":"2026-11-29T07:36:04.028625Z","usage_status":"ok"}

{"agent":"claude","cache_creation_input_tokens":124796,"cache_read_input_tokens":2999340,"cli":"claude","input_tokens":80,"model":"claude-opus-5-5","output_tokens":26447,"provider":"anthropic","schema":1,"session_id":"29ccb47d-4930-4d0a-97d0-4a689890832d","slug":"review-pass-over-german-words-1-1000","step":"finalize","title":"Review pass over German words 1-1000","ts":"2026-11-29T07:51:43.832220Z","usage_status":"ok"}

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: New context: German content-generation policy, costs and reviewer limits
