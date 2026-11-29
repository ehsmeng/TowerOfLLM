# Chatterbox prototype (from select-tts-service, 2026-11-29)

Reference material for building `tools/audio.py`, not the finished tool.

- `verified.py` — generates one word's mp3 line by line with Chatterbox Multilingual,
  checks each line with Whisper (`small`), retries with calmer settings, trims to
  speech, normalises loudness. Env: `DEVICE` (cpu|cuda), `MAX_SENTENCES` (0 = all).
  Usage: `python verified.py "<repo>/german/json/entries/00157 glaube.json" <outdir>`
- `ref_de.wav` — 6 s German reference voice, made with Piper `de_DE-thorsten-high`:
  "Guten Morgen. Heute ist das Wetter schön, und wir gehen zusammen in die Stadt.
  Ich glaube, wir haben genug Zeit für einen Kaffee."

Environment used: Python 3.11 venv, `chatterbox-tts==0.1.7`, `torch==2.6.0` (CPU,
from https://download.pytorch.org/whl/cpu), `setuptools<81`, `faster-whisper`.
Patch required in `chatterbox/models/t3/inference/alignment_stream_analyzer.py`:

    alignment_repetition = self.complete and A.shape[1] > 5 and (A[self.completed_at:, :-5].max(dim=1).values.sum() > 5)
