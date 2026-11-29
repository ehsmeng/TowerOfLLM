---
slug: generate-german-content-for-words-701-1000
title: Generate German content for words 701-1000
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
step: 3 (finalize)
---

## Description

Generate content for words 701–1,000 using the approach approved in the pilot (`tools/generate.py`, Opus 5.5 default). Output: entry JSON files `00701 …json` through `01000 …json` plus the matching grammar.json updates, every batch passing the sentence checker (`python -m tools.checker german --from 701 --to 1000` → 0 problems).

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- Part 3 of 3 of words 101–1,000 (split 2026-11-28 from generate-german-content-for-remaining-words).
- Batch in order (each batch depends on the vocabulary of all earlier ones). Run the checker per batch and fail loud on violations.
- Same per-entry rules as the pilot: ≤10 sentences per meaning, ≤20 per entry, and 3 `examples[]` per newly introduced grammar concept.
- The generator calls the Anthropic API with the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly (never `ANTHROPIC_API_KEY`). Pilot cost on Opus 5.5: $4.47 per 100 words; expect more per 100 as the known vocabulary grows. The console prints a running cost, so report the total at the end.
- Resumability (decided 2026-11-28; a run may stop mid-step when credits or usage limits run out, then resume via `coga launch`):
  - Skip finished work: each batch first skips words whose entry JSON already exists and passes the checker, so a rerun only redoes missing or failing entries.
  - Note progress on the blackboard: after each batch passes the checker, record it (e.g. "batch 301–400 done, checker clean").
  - Commit after each batch, so an interruption loses at most one batch.
- Last content ticket: finish with the whole range 1–1,000 passing the checker.
- Depends on: generate-german-content-for-words-401-700.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Plan (build, 2026-11-29)

- Same pipeline as 401-700: `tools/generate.py` unchanged (Opus 5.5, effort high), batches of 10 in order.
- Driver `cache/run-701-1000.sh` (gitignored; copy of the 401-700 driver with range/ticket changed): per batch generate -> checker 1..hi -> line here -> commit `Content: german entries lo-hi`. Resume: rerun it (finished batches skipped; optional arg = start lo).
- Commits per batch per the ticket's resumability rule (overrides the build step's "don't commit yet", as in earlier tickets).
- Projection: ~$17-20 (401-700 averaged $0.57/10 words).

## Full run 701-1000 (effort high)

- batch 701-710 done, checker clean, $0.53, 0 item(s) dropped
- batch 711-720 done, checker clean, $0.85, 0 item(s) dropped
- batch 721-730 done, checker clean, $0.62, 0 item(s) dropped
- batch 731-740 done, checker clean, $0.52, 0 item(s) dropped
- batch 741-750 done, checker clean, $0.59, 0 item(s) dropped
- batch 751-760 done, checker clean, $0.63, 0 item(s) dropped
- batch 761-770 done, checker clean, $0.58, 0 item(s) dropped
- batch 771-780 done, checker clean, $0.55, 0 item(s) dropped
- batch 781-790 done, checker clean, $0.60, 0 item(s) dropped
- batch 791-800 done, checker clean, $0.58, 0 item(s) dropped
- batch 801-810 done, checker clean, $0.43, 0 item(s) dropped
- batch 811-820 done, checker clean, $0.43, 0 item(s) dropped
- batch 821-830 done, checker clean, $0.43, 0 item(s) dropped
- batch 831-840 done, checker clean, $0.61, 0 item(s) dropped
- batch 841-850 done, checker clean, $0.51, 0 item(s) dropped
- batch 851-860 done, checker clean, $0.44, 0 item(s) dropped
- batch 861-870 done, checker clean, $0.68, 0 item(s) dropped
- batch 871-880 done, checker clean, $0.68, 0 item(s) dropped
- batch 881-890 done, checker clean, $0.54, 0 item(s) dropped
- batch 891-900 done, checker clean, $0.57, 0 item(s) dropped
- batch 901-910 done, checker clean, $0.47, 0 item(s) dropped
- batch 911-920 done, checker clean, $0.54, 0 item(s) dropped
- batch 921-930 done, checker clean, $0.61, 0 item(s) dropped
- batch 931-940 done, checker clean, $0.50, 0 item(s) dropped
- batch 941-950 done, checker clean, $0.55, 0 item(s) dropped
- batch 951-960 done, checker clean, $0.54, 0 item(s) dropped
- batch 961-970 done, checker clean, $0.48, 0 item(s) dropped
- batch 971-980 done, checker clean, $0.41, 0 item(s) dropped
- batch 981-990 done, checker clean, $0.46, 0 item(s) dropped
- batch 991-1000 done, checker clean, $0.41, 0 item(s) dropped

## Result (build step done 2026-11-29)

- **All 30 batches done, 0 dropped.** `python -m tools.checker german --from 701 --to 1000` -> 0 problems; **1..1000 -> 0 problems** (last content ticket's goal met).
- **Total cost $16.34** (Opus 5.5, effort high; $0.41-0.85/batch, avg $0.54/10 words, slightly below 401-700). Logs: `cache/generate/run-<lo>-<hi>.out`, driver output `cache/generate/run-701-1000-driver.out`, driver `cache/run-701-1000.sh` (gitignored).
- 300 entries, 3,073 sentences, 0 empty meanings. grammar.json: 136 new concepts (540 total). New thin concepts (<3 examples): `expression.gesundheit_sneeze`, `expression.um_jeden_preis` (on top of 11 pre-existing thin ones, incl. pilot concepts and `expression.nur_bahnhof`).
- Reviewer: 5 errors + 67 warnings over the 30 batches; 56 sentence `review` comments in 701-1000. No new REVIEW notes in grammar.json (only the known "Hab ich doch gesagt!" one).
- Commits: one per batch (`Content: german entries lo-hi`), last `64dcbdc`. No generator changes.

## For the human to judge

1. Spot-read a few entries, e.g. `german/json/entries/00750 lernt.json`, `00850 Gesundheit.json`, `00900 kamen.json`, `01000 Vereinigten.json`.
2. Confirm the same deferral as before: reviewer flags, the 2 new thin concepts and any thin entries go to `review-pass-over-german-words-1-1000`.

## Usage

{"agent":"claude","cache_creation_input_tokens":89564,"cache_read_input_tokens":4517115,"cli":"claude","input_tokens":220,"model":"claude-opus-5-5","output_tokens":16960,"provider":"anthropic","schema":1,"session_id":"e0ceebee-dafa-400e-865a-f71925ee71f5","slug":"generate-german-content-for-words-701-1000","step":"build","title":"Generate German content for words 701-1000","ts":"2026-11-29T06:49:40.133079Z","usage_status":"ok"}
