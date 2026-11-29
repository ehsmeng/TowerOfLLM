---
slug: generate-german-content-for-words-401-700
title: Generate German content for words 401-700
status: done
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
---

## Description

Generate content for words 401–700 using the approach approved in the pilot (`tools/generate.py`, Opus 5.5 default). Output: entry JSON files `00401 …json` through `00700 …json` plus the matching grammar.json updates, every batch passing the sentence checker (`python -m tools.checker german --from 401 --to 700` → 0 problems).

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- Part 2 of 3 of words 101–1,000 (split 2026-11-28 from generate-german-content-for-remaining-words).
- Batch in order (each batch depends on the vocabulary of all earlier ones). Run the checker per batch and fail loud on violations.
- Same per-entry rules as the pilot: ≤10 sentences per meaning, ≤20 per entry, and 3 `examples[]` per newly introduced grammar concept.
- The generator calls the Anthropic API with the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly (never `ANTHROPIC_API_KEY`). Pilot cost on Opus 5.5: $4.47 per 100 words; expect more per 100 as the known vocabulary grows. The console prints a running cost, so report the total at the end.
- Resumability (decided 2026-11-28; a run may stop mid-step when credits or usage limits run out, then resume via `coga launch`):
  - Skip finished work: each batch first skips words whose entry JSON already exists and passes the checker, so a rerun only redoes missing or failing entries.
  - Note progress on the blackboard: after each batch passes the checker, record it (e.g. "batch 301–400 done, checker clean").
  - Commit after each batch, so an interruption loses at most one batch.
- Depends on: generate-german-content-for-words-101-400.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Plan (build, 2026-11-28)

- Same pipeline as 101-400: `tools/generate.py` unchanged (Opus 5.5, effort high), batches of 10 in order.
- Driver `cache/run-401-700.sh` (gitignored; copy of the 101-400 driver with range/ticket changed): per batch generate -> checker 1..hi -> line here -> commit `Content: german entries lo-hi`. Resume: rerun it (finished batches are skipped; optional arg = start lo).
- Projection: 101-400 averaged $0.57/10 words -> ~$17-20 for 401-700.

## Full run 401-700 (effort high)

- batch 401-410 done, checker clean, $0.46, 0 item(s) dropped
- batch 411-420 done, checker clean, $0.58, 0 item(s) dropped
- batch 421-430 done, checker clean, $0.65, 0 item(s) dropped
- batch 431-440 done, checker clean, $0.58, 0 item(s) dropped
- batch 441-450 done, checker clean, $0.67, 0 item(s) dropped
- batch 451-460 done, checker clean, $0.54, 0 item(s) dropped
- batch 461-470 done, checker clean, $0.45, 0 item(s) dropped
- batch 471-480 done, checker clean, $0.45, 0 item(s) dropped
- batch 481-490 done, checker clean, $0.62, 0 item(s) dropped
- batch 491-500 done, checker clean, $0.57, 0 item(s) dropped
- batch 501-510 done, checker clean, $0.74, 0 item(s) dropped
- batch 511-520 done, checker clean, $0.61, 0 item(s) dropped
- batch 521-530 done, checker clean, $0.57, 0 item(s) dropped
- batch 531-540 done, checker clean, $0.61, 0 item(s) dropped
- batch 541-550 done, checker clean, $0.42, 0 item(s) dropped
- batch 551-560 done, checker clean, $0.56, 0 item(s) dropped
- batch 561-570 done, checker clean, $0.48, 0 item(s) dropped
- batch 571-580 done, checker clean, $0.63, 0 item(s) dropped
- batch 581-590 done, checker clean, $0.57, 0 item(s) dropped
- batch 591-600 done, checker clean, $0.57, 0 item(s) dropped
- batch 601-610 done, checker clean, $0.45, 0 item(s) dropped
- batch 611-620 done, checker clean, $0.47, 0 item(s) dropped
- batch 621-630 done, checker clean, $0.59, 0 item(s) dropped
- batch 631-640 done, checker clean, $0.64, 0 item(s) dropped
- batch 641-650 done, checker clean, $0.65, 0 item(s) dropped
- batch 651-660 done, checker clean, $0.52, 0 item(s) dropped
- batch 661-670 done, checker clean, $0.67, 0 item(s) dropped
- batch 671-680 done, checker clean, $0.70, 0 item(s) dropped
- batch 681-690 done, checker clean, $0.58, 0 item(s) dropped
- batch 691-700 done, checker clean, $0.40, 0 item(s) dropped

## Result (build step done 2026-11-28)

- **All 30 batches done, 0 dropped.** `python -m tools.checker german --from 401 --to 700` -> 0 problems (also 0 for 1..700).
- **Total cost $17.00** (Opus 5.5, effort high; $0.40-0.74/batch, avg $0.57/10 words, flat vs 101-400). Logs: `cache/generate/run-<lo>-<hi>.out`, driver output `cache/generate/run-401-700-driver.out`, driver `cache/run-401-700.sh` (gitignored).
- 300 entries, 3,180 sentences, 0 empty meanings. 140 new grammar concepts (404 total), 139 with 3 examples; only `expression.nur_bahnhof` is thin.
- Reviewer: 3 errors + 59 warnings over the 30 batches; 37 sentence `review` comments in 401-700. One error is a concept note in grammar.json (dropped-"das" explanation for "Hab ich doch gesagt!" is wrong); the others sit in sentence review fields. All deferred to `review-pass-over-german-words-1-1000` per the 101-400 decision (no fixes in these tickets).
- Commits: one per batch (`Content: german entries lo-hi`), last `4e1e0d5`. No generator changes.

## For the human to judge

1. Spot-read a few entries, e.g. `german/json/entries/00450 guten.json`, `00520 bleibt.json`, `00610 Schlüssel.json`, `00680 frei.json`.
2. Confirm the same deferral as 101-400: reviewer flags (incl. the grammar.json "REVIEW error" note), the thin concept and any thin entries go to the 1-1000 review pass.

## Usage

{"agent":"claude","cache_creation_input_tokens":85041,"cache_read_input_tokens":1297642,"cli":"claude","input_tokens":56,"model":"claude-opus-5-5","output_tokens":9817,"provider":"anthropic","schema":1,"session_id":"c80aab83-67fe-40d8-aac0-a0ca02ef39e1","slug":"generate-german-content-for-words-401-700","step":"build","title":"Generate German content for words 401-700","ts":"2026-11-28T18:46:33.950388Z","usage_status":"ok"}

{"agent":"claude","cache_creation_input_tokens":51485,"cache_read_input_tokens":335910,"cli":"claude","input_tokens":16,"model":"claude-opus-5-5","output_tokens":4552,"provider":"anthropic","schema":1,"session_id":"fbe5202d-7c25-4a0e-8c51-1b247831a77c","slug":"generate-german-content-for-words-401-700","step":"finalize","title":"Generate German content for words 401-700","ts":"2026-11-29T05:27:56.526836Z","usage_status":"ok"}
## Review decision (human, 2026-11-29)

- Spot-read 520 bleibt: good (natural sentences, catches the ihr/imperative-plural reading). Minor: "Es bleibt dabei" → "That's settled, then" is loose (more "we're sticking with that"); note for the review pass.
- Same deferral as 101-400: reviewer flags (incl. the wrong grammar.json note for "Hab ich doch gesagt!"), the thin concept expression.nur_bahnhof and any thin entries go to review-pass-over-german-words-1-1000. No fixes here.
- Finalize: no content changes; just wrap up and coga mark done.

## Finalize (2026-11-29)

- No content changes, per the review decision. Checker re-run: 0 problems for 401..700.
- Deferrals (reviewer flags, the grammar.json "Hab ich doch gesagt!" note, expression.nur_bahnhof, the 520 "Es bleibt dabei" translation) recorded in the Context of review-pass-over-german-words-1-1000.
