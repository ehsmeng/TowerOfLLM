---
title: Select TTS service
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

Pick the text-to-speech service for German audio. The human wants very high quality, will pay for it, and has a Mac available. Output: sample clips from each candidate, a cost estimate for the full run, and the human's choice.

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- Candidates: ElevenLabs, Azure Neural TTS, Google Cloud TTS, OpenAI TTS, and the Mac's built-in German voices (`say`).
- Done last by request ("Let's do TTS last"), but it only needs the pilot content, so it can run alongside the full generation.
- Open, settle here: what each mp3 contains (the word alone? word plus sentences? include the English?). This drives the cost estimate.
- Licensing criterion (decided 2026-11-26): course content is published under CC BY 4.0, so the service's terms must allow redistributing the generated audio under that license. Check each candidate's terms and record the result.
- Human makes the final choice and sets up the account/API key (stored in coga.local.toml secrets).
- Depends on: generate-german-content-for-words-1-100 (done; pilot reviewed and approved).

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Research (agent, 2026-11-29)

Workflow `direct/body` attached and ticket activated (human OK'd). This machine is Linux, with no TTS API keys and no Mac, so it can't make samples yet.

### Characters to synthesize (from german/json/entries, 1,000 words)
| Option | Content per mp3 | Characters |
|---|---|---|
| A | word only | 5.6k |
| B | word + German sentences (10,421) | 293k |
| C | B + English translations | 565k |

Even C costs under ~$100 with every candidate (ElevenLabs ≈ $0.165–0.20/1k chars → ~$93; Google Chirp 3 HD $30/M → ~$17). **Cost won't decide this; quality and licence will.**

### Licence (CC BY 4.0 republication)
- **OpenAI** (Services Agreement 4.1): customer "owns all Output"; OpenAI assigns its rights to the customer. TTS guide asks for disclosure that the voice is AI. Unread: Sharing & Publication Policy.
- **ElevenLabs** (ToS 4(c)(ii)): "you retain all rights in and to your Output"; paid plans = commercial use (Starter $6/mo and up); ElevenLabs also gets a licence to your Content. No disclosure requirement found. Unread: Prohibited Use Policy, EEA terms (human may be EU → EEA terms apply).
- **Google** (Service Terms §20): "Generated Output is Customer Data", no ownership claim, but only for "Generative AI Services"; whether TTS counts there is unconfirmed.
- **Azure**: transparency note asks to disclose synthetic voice; doesn't address ownership. Product Terms unread. Price per 1M chars not readable from the pricing page.
- **Apple `say`**: secondary sources (Apple forum, blog) say the macOS SLA limits system voices to personal, non-commercial use → **likely ruled out** for CC BY publication. Official SLA text not retrieved.

Plan: settle mp3 contents (A/B/C); human creates keys for the 2–3 survivors; agent writes a sample script (same 5 test items per service) into tools/; human listens and chooses.

## Decisions (human, 2026-11-29)
- mp3 contents: **C — word, then each German sentence followed by its English translation.**
- Apple `say`: licence reportedly forbids public/commercial redistribution → not for published audio.
- Try open source first: **Chatterbox Multilingual** (Resemble AI, MIT incl. weights, German supported), run on this Linux host. Paid services (ElevenLabs etc.) stay the fallback.

## Chatterbox Multilingual trial (agent, 2026-11-29)
- Setup: chatterbox-tts 0.1.7, Python 3.11 venv, CPU torch 2.6 (scratchpad, not in repo). Needed `setuptools<81` (perth watermarker imports pkg_resources) and a **patch for a crash on texts ≤5 tokens** (`alignment_stream_analyzer.py`: `A[...,:-5]` empty → guard `A.shape[1] > 5`). Production would need the same patch/pin.
- Output carries Resemble's inaudible Perth watermark (built in, always on).
- Samples (format C, 3 sentences each): `00001 ich.mp3` (9.5 s), `00157 glaube.mp3` (21.6 s), `00496 Film.mp3` (38.7 s).
- Warnings "forcing EOS token (token_repetition)" on 3 lines (incl. single words) → listen for clipped words.
- **Speed on CPU (8 cores): 13.4× real time.** 339 chars → 60 s speech. Full course (565k chars, ≈15–25 h of speech) ≈ **1–2 weeks of CPU**. GPU (Quadro M2200, 4 GB) untested.

## Verified regeneration of #157 glaube (agent, 2026-11-29)
Human heard garbage in the first sample (invented "That's… I…", doubled lines, background noise). Nothing records a mic: noise is model-generated.
New script (scratchpad `verified.py`): one line at a time → Whisper `small` transcript → accept only if word match ≥ 0.85 and duration plausible; otherwise retry with calmer settings (temperature 0.8 → 0.3, cfg 0.5 → 0.3, exaggeration 0.5 → 0.25).
- All 7 lines passed eventually; **tries per line [2, 1, 2, 2, 1, 5, 2]** → only 2/7 good on the first try.
- Failures caught: hallucinated speech ("Laube, Meist. Datas ist tragisch…"), doubled sentences ("Ich glaube schon, ich glaube schon"), English tails ("…and section to bars"), and a 14.2 s "Ich glaube nicht." that Whisper read correctly but was mostly padding/noise (caught by the duration check only).
- Lower temperature isn't reliably better (t=0.4 produced gibberish); retrying with a new seed matters as much.
- Cost: ~2.1 tries per line → full course on CPU ≈ **3–4 weeks**. Not practical without a GPU.

## v2 of #157 (agent, 2026-11-29)
Human on v1: content correct, but "space battle" noise between DE and EN, uneven volume (missed the quiet final line), German sounds like an American speaking German.
Changes: German voice = Chatterbox imitating a 6 s reference made with Piper `de_DE-thorsten-high` (dataset CC0; **but the Piper model was fine-tuned from the US "lessac" voice, whose licence may restrict commercial use** — fine as a prompt-only reference here, recheck if Piper itself is used); English keeps the default voice. Each clip trimmed to Whisper's word span (−0.08 s / +0.25 s, 20 ms fades), normalised to −20 dBFS RMS; pauses 0.5 s after DE, 0.9 s after EN.
Result: tries per line [5, 1, 2, 1, 1, 1, 2]; file 12.4 s (was 20.6 s); a full re-transcription reads every line correctly, with clean silence between lines. The single word kept coming out doubled ("Glaube, Glaube") until try 5. Some English lines are very fast (e.g. "I think he's at home." ≈ 0.9 s) → listen for clipping.

## Full word + GPU test (agent, 2026-11-29)
Human: both voices great, no more noise. Asked for a full example and a GPU test.
- Script now takes `MAX_SENTENCES` (0 = all) and `DEVICE`. Single-word lines that come out repeated ("Glaube! Glaube!") are accepted and cut to the first take via Whisper word timestamps.
- **CPU**, full #157 (23 lines): 34 attempts, 854 s (~25 s/attempt). File: scratchpad `out-full/00157 glaube.mp3`.
- **GPU** (Quadro M2200 works: torch 2.6.0+cu118 supports sm_52): 42 attempts, 310 s (~7 s/attempt, ~3.5× faster per attempt; Whisper still on CPU). File: `out-gpu/00157 glaube.mp3`.
- GPU took more retries (different random numbers per device): mostly English lines repeated or followed by invented speech, including **one take with profanity** ("…f*****g f*****g…") — caught by the check. The Whisper check is not optional.
- Full course estimate (≈21,800 lines): GPU ≈ 13 s/line → **~3–4 days**; CPU ≈ 37 s/line → ~9–10 days.
- An earlier GPU run died once with `UnicodeDecodeError` (ascii codec) that didn't reproduce; cause unknown, watch for it in a long run.

## Decision (human, 2026-11-29)
**Chatterbox Multilingual on CPU**, run on a separate machine (not this Linux host). Free; MIT licence incl. weights; no account or API key.
Recipe carried into generate-german-audio-files: German voice from a Thorsten reference clip, English default voice, Whisper check + retries per line, trim to speech, −20 dBFS, pauses 0.5 s / 0.9 s. On this 8-core host the full course is ~9–10 days of CPU; the other machine's speed decides the real figure.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: New context: course audio TTS choice and the CC BY licence rule
