---
title: Generate German audio files
status: draft
owner: ehsmeng
agent: claude
contexts: []
skills: []
workflow: build/agent-then-review
secrets: null
---

## Description

Generate one audio file per word with the chosen TTS service, pilot first and then all words. Output: `german/audio/00001 ich.mp3` … for every entry.

Steps under `build/agent-then-review`: **build** sets up the venv, writes `tools/audio.py`, and generates the 100-word pilot (`00001`–`00100`), noting failures and timing per file on the blackboard. **review**: the owner listens to the pilot and approves it or writes feedback. **finalize** applies the feedback, then runs every remaining entry unattended, with checkpoint pushes. Done means every entry in `german/json/` has a matching mp3 in `german/audio/` and all of them are pushed, with any lines that failed for good listed on the blackboard.

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- Naming (decided): `german/audio/<5-digit zero-padded learning order> <form>.mp3` (same stem as the entry JSON), e.g. `german/audio/00001 ich.mp3`.
- Contents per the decision in select-tts-service. Make reruns idempotent and resumable (skip existing files) to control cost.
- TTS decided in select-tts-service (2026-11-29): **Chatterbox Multilingual, CPU, on this machine** — the repo checkout this ticket runs from *is* the separate CPU machine chosen in select-tts-service (x86_64, 8 cores, ~59 GB RAM; checked 2026-11-29). It has system Python 3.14, `uv` and `ffmpeg`, but no Python 3.11 and no cached Hugging Face weights yet, so setup must provision 3.11 (e.g. `uv python install 3.11` / `uv venv -p 3.11`) and download the model on first run. Read that ticket's blackboard for the trial findings; the prototype is in `prototype/` next to this ticket (`verified.py`, `ref_de.wav`, README with env + patch) — rebuild it as `tools/audio.py`.
- Setup (decided 2026-11-29): this machine is the only run host, so making the run reproducible on a fresh machine is **out of scope**. Still keep a pinned venv here (Python 3.11, chatterbox-tts 0.1.7, CPU torch 2.6, `setuptools<81`, faster-whisper), and have the tool apply the short-text patch to Chatterbox's `alignment_stream_analyzer.py` itself so a venv rebuild needs no hand steps. Use the committed `prototype/ref_de.wav` as the German reference clip. Model weights (a few GB) download on first run.
- Long unattended run (days): log each failed line and continue rather than stopping; skip files already written; one unexplained `UnicodeDecodeError` seen in the trial.
- mp3 format per word: the word, then each German sentence followed by its English (decided in select-tts-service).
- Depends on: produce-first-1000-german-words-pdf (TTS last, by request), select-tts-service.
- Checkpoint pushes (decided 2026-11-29): after every 25 new mp3 files, commit them and push to GitHub (plain git, no LFS). A failed push is logged and retried at the next checkpoint without stopping generation; the final partial batch is pushed at the end. Before the long run starts, verify the machine can push non-interactively (git author identity set, GitHub auth via SSH key or credential helper) and fail loudly if not.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.
