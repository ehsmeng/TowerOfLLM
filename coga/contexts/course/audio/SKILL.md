---
name: course/audio
description: Why the course audio uses Chatterbox Multilingual, the licence rule any TTS must meet, the rejected candidates and fallback notes, and the non-negotiables of the audio recipe.
---

# Course audio (TTS)

Usage and the recipe itself: the module docstring and constants of
`tools/audio.py`, with the pinned environment in `tools/audio-requirements.txt`.
It runs as `tools/audio.py run german --repo <TowerOfLLM-German checkout>`:
entries are read from and mp3s written to the course repo (`audio/`), with
checkpoint commits and pushes there (`--push`); names come from the hub's
`german/names.txt`, the language code from `german/language.toml`, and the
target voice from `tools/ref_<code>.wav`. Another language needs its own
reference clip, and `number_words` only knows German and English.
Each mp3 holds the word, then each sentence in the target language followed
by its English translation (owner choice: the fullest of the three options).

## Licence rule (owner, 2026-11-26)

Course content is CC BY 4.0, so a TTS service is usable only if its terms
let us republish the generated audio under that licence. Check the terms
before cost: cost never decided anything (even the full format, ~565k
characters for 1,000 words, was under ~$100 on every paid service checked).

## Decision (owner, 2026-11-29)

- Chatterbox Multilingual (Resemble AI, MIT including weights): free, local,
  no account or key. Its output carries Resemble's always-on, inaudible Perth
  watermark.
- Ruled out: Apple `say`. Secondary sources say the macOS licence limits
  system voices to personal, non-commercial use (official text not read).
- Fallback if Chatterbox fails: paid services. Licence notes from the 2026-11-29
  research, a starting point only: OpenAI and ElevenLabs (paid plans) give the
  customer the output; Google's "Generated Output is Customer Data" clause may
  not cover TTS; Azure's ownership terms were not read. OpenAI and Azure ask
  for disclosure that the voice is synthetic.
- German reference voice `tools/ref_de.wav` (`ref_<code>.wav` per language) was made with Piper
  `de_DE-thorsten-high`. That model was fine-tuned from the US "lessac" voice,
  whose licence may restrict commercial use. Fine as a prompt-only reference;
  recheck before using Piper itself to produce course audio.

## Non-negotiables

- Every line is transcribed by Whisper and retried until it matches; never
  ship an unchecked take. Trials produced hallucinated speech, doubled lines,
  invented English tails, padding-only takes caught only by the duration
  check, and once profanity. A word with a line that never passes gets no mp3.
- Throughput from the trials: ~37 s per line on 8 CPU cores, ~13 s on a
  4 GB GPU; the course is ~22,000 lines, so a full run takes days and must be
  detached and resumable. The owner chose CPU on a separate machine.
- Measured in the German pilot (pilot v3, 2026-11-30, 8-core CPU, exact
  Whisper match): 44 words (34 written, 10 failed) took 13.6 h, about 19 min
  per word with failures included. Written words averaged 17.8 lines, 1.54
  attempts per line and ~44 s per attempt. Failed words cost the most,
  since they use up every retry. At that rate 1,000 words take roughly
  two weeks, so plan the full run in weeks, not days.
