"""Generate one word's format-C mp3 line by line, verifying each line with Whisper.

Usage: venv/bin/python verified.py <entry.json> <outdir>
Each line is retried through ATTEMPTS (calmer settings each time) until its
Whisper transcript matches the text closely and its duration is plausible.
"""
import difflib
import os
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import torch
import torchaudio
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
from faster_whisper import WhisperModel

entry, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
MAX_SENTENCES = int(os.environ.get("MAX_SENTENCES", "0")) or None  # 0 = all
DEVICE = os.environ.get("DEVICE", "cpu")
MIN_RATIO = 0.85
# (temperature, cfg_weight, exaggeration); calmer down the list, repeated with new seeds
ATTEMPTS = [(0.8, 0.5, 0.5), (0.6, 0.5, 0.4), (0.5, 0.4, 0.3), (0.4, 0.3, 0.3),
            (0.5, 0.4, 0.3), (0.4, 0.3, 0.3), (0.3, 0.3, 0.25), (0.3, 0.3, 0.25)]

T0 = time.time()
torch.set_num_threads(8)
tts = ChatterboxMultilingualTTS.from_pretrained(device=DEVICE)
asr = WhisperModel("small", device="cpu", compute_type="int8")
SR = tts.sr
# Per-language voices: German imitates a Thorsten (CC0 dataset) reference, English keeps the default.
VOICES = {"en": tts.conds}
tts.prepare_conditionals(str(Path(__file__).parent / "ref_de.wav"))
VOICES["de"] = tts.conds
TARGET_DBFS = -20.0
PAD, TAIL = 0.08, 0.25  # seconds kept before / after detected speech


def tidy(wav, start, end):
    """Cut to the detected speech span (drops noisy lead-in/tail), then normalise loudness."""
    a = max(0, int((start - PAD) * SR))
    b = min(wav.shape[-1], int((end + TAIL) * SR))
    wav = wav[..., a:b].clone()
    fade = min(int(0.02 * SR), wav.shape[-1] // 4)
    if fade:
        ramp = torch.linspace(0, 1, fade)
        wav[..., :fade] *= ramp
        wav[..., -fade:] *= ramp.flip(0)
    wav = wav.cpu()
    rms = wav.pow(2).mean().sqrt().clamp_min(1e-6)
    wav = wav * (10 ** (TARGET_DBFS / 20) / rms)
    peak = wav.abs().max()
    return wav / peak * 0.95 if peak > 0.95 else wav


def norm(s):
    return re.sub(r"[^\wäöüß ]+", "", s.lower()).split()


def check(wav, text, lang):
    tmp = out / "_check.wav"
    torchaudio.save(str(tmp), wav.cpu(), SR)
    segs, _ = asr.transcribe(str(tmp), language=lang, beam_size=5, word_timestamps=True)
    words = [w for s in segs for w in (s.words or [])]
    heard = "".join(w.word for w in words).strip()
    span = (words[0].start, words[-1].end) if words else (0.0, 0.0)
    target = norm(text)
    # Short lines often come out repeated ("Glaube! Glaube!"): keep the first take only.
    if words and len(target) == 1 and len(words) > 1 and all(norm(w.word) == target for w in words):
        heard, span = words[0].word.strip() + " [first of %d]" % len(words), (words[0].start, words[0].end)
    ratio = difflib.SequenceMatcher(None, target, norm(heard.split(" [first of")[0])).ratio()
    total = wav.shape[-1] / SR
    dur = span[1] - span[0]
    # plausible speech span (0.25 s per char + 1 s), and not mostly non-speech around it
    ok_dur = 0.2 <= dur <= len(text) * 0.25 + 1.0 and total - dur <= 2.5
    return ratio, heard, dur, ok_dur, span


def line(text, lang):
    for i, (temp, cfg, exa) in enumerate(ATTEMPTS, 1):
        torch.manual_seed(1000 + i)
        tts.conds = VOICES[lang]
        t = time.time()
        wav = tts.generate(text, language_id=lang, temperature=temp,
                           cfg_weight=cfg, exaggeration=exa)
        ratio, heard, dur, ok_dur, span = check(wav, text, lang)
        good = ratio >= MIN_RATIO and ok_dur
        print(f"  [{lang}] try {i} t={temp} cfg={cfg} ex={exa}: {ratio:.2f} {dur:.1f}s "
              f"{'OK' if good else 'RETRY'}  heard: {heard!r}  ({time.time() - t:.0f}s)",
              flush=True)
        if good:
            return tidy(wav, *span), i
    raise SystemExit(f"FAILED after {len(ATTEMPTS)} tries: {text!r}")


d = json.loads(entry.read_text())
parts = [("de", d["form"])]
for s in [s for m in d["meanings"] for s in m["sentences"]][:MAX_SENTENCES]:
    parts += [("de", s["text"]), ("en", s["en"])]

clips, tries = [], []
for lang, text in parts:
    print(f"{text}", flush=True)
    wav, n = line(text, lang)
    tries.append(n)
    clips += [wav.cpu(), torch.zeros(1, int(SR * (0.9 if lang == "en" else 0.5)))]

wav_path = out / f"{entry.stem}.wav"
torchaudio.save(str(wav_path), torch.cat(clips, dim=-1), SR)
mp3 = out / f"{entry.stem}.mp3"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav_path),
                "-codec:a", "libmp3lame", "-q:a", "4", str(mp3)], check=True)
wav_path.unlink()
(out / "_check.wav").unlink(missing_ok=True)
print(f"wrote {mp3}; tries per line: {tries}; {sum(tries)} attempts, "
      f"{time.time() - T0:.0f}s total on {DEVICE}")
