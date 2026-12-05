# TowerOfLLM — project brief

Shared facts for every ticket in this repo. `coga launch` composes this file
into each task prompt as the repo context, so tickets should not paste their
own copy of the project paragraph; put only ticket-specific context in the
ticket.

## What this is

TowerOfLLM uses an LLM to build vocabulary courses for English speakers: a
frequency-ordered "n+1" book with example sentences and grammar notes, plus one
audio file per word entry. The first course is German (`german/`). Later
languages (e.g. `french/`) mirror the same layout and reuse the
language-neutral code in `tools/`; small language-specific hooks live next to
`<lang>/language.toml`.

- Licenses: code MIT (`LICENSE`); course content under each language
  directory (JSON, audio, PDFs) CC BY 4.0.
- Word frequencies come from Tatoeba German sentences (tatoeba.org,
  CC BY 2.0 FR). Only word counts are used; every course sentence is newly
  written.

## Course scope and core rules

- Each inflected form is its own word (`bin`, `bist`, `ist` are separate
  entries).
- `german/json/words.json` keeps `word_count` (5,000) ranked forms so the
  course can grow without rebuilding the list. Book 1 covers forms 1–1,000
  (`[[books]]` in `german/language.toml`, PDF
  `german/first 1000 german words.pdf`); a second book may follow.
- Learning order is frequency order, with each form moved at most
  `max_reorder` (50) positions; `reorder_exempt` (`ja`, `nein`) may move
  earlier without limit. Reorders live in `german/order.txt`. The learning
  order must be final before content and audio exist, because it drives the
  entry and audio filenames (`00001 ich.json`, `00001 ich.mp3`).
- Known-words rule: a sentence in entry N uses only forms 1..N, except
  sentences flagged `ahead: true`. `tools/checker.py` enforces it.

## Where things are

- `docs/format.md` — data format, repo layout, limits; `tools/schema.py` is
  the source of truth for field names.
- Tool usage is in each module's docstring: `tools.frequency`,
  `tools.generate`, `tools.verbs`, `tools.schema` (`validate`),
  `tools.checker`, `tools.pdf`, `tools/audio.py`.
- Tests: `python -m unittest discover tools`.
- Focused contexts to attach under a ticket's `contexts:` when relevant:
  `german/word-list`, `german/content-generation`, `course/book-pdf`,
  `course/audio`.

## Defaults for agents

- LLM calls use the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly;
  never read `ANTHROPIC_API_KEY`.
- Large, regenerable state (corpus downloads, kaikki extract, PDF models,
  generation logs) lives under the gitignored `cache/` directory.
