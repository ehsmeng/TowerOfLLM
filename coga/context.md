# TowerOfLLM — project brief

Shared facts for every ticket in this repo. `coga launch` composes this file
into each task prompt as the repo context, so tickets should not paste their
own copy of the project paragraph; put only ticket-specific context in the
ticket.

## What this is

TowerOfLLM uses an LLM to build vocabulary courses for English speakers: a
frequency-ordered "n+1" book with example sentences and grammar notes, plus one
audio file per word entry. There are two courses so far, German (the first)
and French, and a Hebrew proof of concept (book 1 = 250 words,
right to left, every form with niqqud), and Korean started (entries 1-250 generated;
book 1 = 250 words, casual and polite, PDF and audio published), and Spanish started (Spain Spanish; entries 1-250
generated, with a 20-verb appendix; book 1 = 250 words, PDF and audio published). Every language mirrors the same layout and reuses the
language-neutral code in `tools/`.

- Two kinds of repo. This hub (TowerOfLLM) holds `tools/`, `coga/`, and each
  language's inputs in `<lang>/` (`language.toml`, `order.txt`,
  `wordlist.py`, `names.txt`, plus per-language extras such as French's
  `spelling.txt` and `homophones.txt`). Each course's outputs (`json/`,
  `audio/`, book PDFs) live at the root of its own repo,
  `TowerOfLLM-<Language>` (github.com/ehsmeng/TowerOfLLM-German,
  github.com/ehsmeng/TowerOfLLM-French, github.com/ehsmeng/TowerOfLLM-Hebrew,
  github.com/ehsmeng/TowerOfLLM-Korean and github.com/ehsmeng/TowerOfLLM-Spanish,
  checked out next to the hub as `../TowerOfLLM-German`, `../TowerOfLLM-French`,
  `../TowerOfLLM-Hebrew`, `../TowerOfLLM-Korean` and `../TowerOfLLM-Spanish`). The hub no longer tracks outputs; its history
  still has the old copies.
- Every tool takes the hub input directory plus `--repo <course checkout>`
  (required), e.g. `python -m tools.checker german --repo ../TowerOfLLM-German`.
  Writers commit their outputs in the course repo and push with `--push`.
- Licenses: code MIT (`LICENSE`); course content (JSON, audio, PDFs in the
  course repos, and the language inputs) CC BY 4.0.
- Word frequencies come from Tatoeba sentences in the target language
  (tatoeba.org, CC BY 2.0 FR; `source` in each `language.toml`), for Korean from
  OpenSubtitles v2024 (`korean/word-list`). Only word counts are used; course sentences
  are written by an LLM, and some may coincide with existing ones (never claim otherwise).

## Course scope and core rules

- Each inflected form is its own word (`bin`, `bist`, `ist` are separate
  entries).
- `json/words.json` (course repo) keeps `word_count` (5,000) ranked forms so
  the course can grow without rebuilding the list. Every book
  (PDF) covers exactly 250 words, in every language (owner, 2026-12-22;
  `[[books]]` in `<lang>/language.toml`): German and French have four books
  (1–1,000, e.g. `first 250 german words.pdf`, `german words 251-500.pdf`),
  the others one so far.
- Learning order is frequency order, with each form moved at most
  `max_reorder` (50) positions; forms in `reorder_exempt` may move earlier
  without limit (German: `ja`, `nein`; French: none; Hebrew: `כֵּן`, `לֹא`; Spanish: `sí`). Reorders live in
  `<lang>/order.txt`. The learning
  order must be final before content and audio exist, because it drives the
  entry and audio filenames (`00001 ich.json`, `00001 ich.mp3`).
- Known-words rule: a sentence in entry N uses only forms 1..N, except
  sentences flagged `ahead: true`. `tools/checker.py` enforces it.

## Where things are

- `docs/format.md` — data format, repo layout, limits; `tools/schema.py` is
  the source of truth for field names.
- Tool usage is in each module's docstring: `tools.frequency`,
  `tools.generate`, `tools.repair` (review pass), `tools.verbs`,
  `tools.schema` (`validate`), `tools.checker`, `tools.contrib`
  (reader-contributed sentences), `tools.pdf`, `tools/audio.py`, `tools/timings.py` (line timings, `json/timings/`).
- Tests: `.venv-tools/bin/python -m unittest discover tools` (fixture
  `docs/example/german`; no course repo needed; 510 tests, all OK). They need
  their own venv built from `requirements.txt`, one-time:
  `uv venv -p 3.11 .venv-tools && uv pip install -p .venv-tools/bin/python -r requirements.txt`.
  Don't run them in `.venv`: that is the pinned audio venv
  (`tools/audio-requirements.txt`), which has no `anthropic`, so
  `test_contrib`, `test_generate` and `test_repair` fail to import there. That
  failure is the wrong environment, not a pre-existing bug.
- Focused contexts to attach under a ticket's `contexts:` when relevant:
  `german/word-list`, `french/word-list`, `hebrew/word-list`, `korean/word-list`, `spanish/word-list`, `german/content-generation`,
  `french/content-generation`, `hebrew/content-generation`, `korean/content-generation`, `spanish/content-generation`, `course/new-language`
  (adding a language; proving the others did not change), `course/repos`,
  `course/book-pdf`, `course/audio`.

## Defaults for agents

- LLM calls use the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly;
  never read `ANTHROPIC_API_KEY`.
- Large, regenerable state (corpus downloads, kaikki extract, PDF models,
  generation logs) lives under the gitignored `cache/` directory.
