---
title: Produce first 1000 german words PDF
status: done
owner: ehsmeng
agent: claude
contexts: []
skills: []
workflow:
  name: direct/body
  steps:
  - name: execute
    skills:
    - direct/body
    assignee: agent
secrets: null
---

## Description

Render the final `german/first 1000 german words.pdf` from the full data set with the approved generator. Output: the finished PDF.

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- File name follows the 1,000 target (originally "first 10k german words.pdf", then "first 5k german words.pdf"; renamed 2026-11-28 when the target dropped to 1,000).
- Check build time and file size at ~1,000+ pages.
- Depends on: review-pass-over-german-words-1-1000 (decided 2026-11-29: the PDF waits for the quality pass), which itself follows generate-german-content-for-words-701-1000.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Render (agent, 2026-11-29, via bootstrap/orient)

- Dependency met: review-pass-over-german-words-1-1000 is done; `german/json/entries` has all 1,000 entries.
- Command: `.venv/bin/python -m tools.pdf german` → `german/first 1000 german words.pdf`.
- Result: 1000 entries, 10,421 sentences, 496 concepts, **0 warnings**.
- **1,142 pages, 11.8 MB, built in 5.7 s wall-clock, 0.8 GB peak RAM.** Build time and size are fine at this scale.
- Spot-checked: title page, colophon (shows NOTE label, 496 grammar notes, build date), How-to-use, word pages (1 ich, 496 Film), verb appendix (sagen, denken: future tenses with example sentences), word index, grammar index (§ · word number).
- Note: the pilot PDF `german/first 1000 german words (pilot 1-100).pdf` is tracked in git; the full PDF is not yet.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: New context: course book PDF owner decisions and declined options
