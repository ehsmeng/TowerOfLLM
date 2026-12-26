"""Generate one mp3 per word entry with Chatterbox Multilingual, verified by Whisper.

Each mp3 holds the word, then each target-language sentence followed by its English
translation (text in parentheses is not spoken, see spoken_text). Every line is checked with Whisper (`small`;
per language in WHISPER_MODEL) and retried with calmer
settings until it matches. If no try matches, the take with the fewest errors is
used (see take_score) and the line is logged to review.jsonl for the owner to
listen to, with all its takes in rejected/<word>/. Existing mp3s are skipped.
With each mp3 it writes the line timings json/timings/<stem>.json (tools/timings.py
format, method "generator": exact, from the clip lengths) and commits them together.

Usage (run with the pinned venv, see tools/audio-requirements.txt):

    .venv/bin/python tools/audio.py run german --repo DIR [--range 1-100] [--push]
    .venv/bin/python tools/audio.py run german --repo DIR --entries 45,106 --redo
    .venv/bin/python tools/audio.py status german --repo DIR
    .venv/bin/python tools/audio.py check-push german --repo DIR

The positional argument is the language's input directory in this hub
(``german/``: language.toml for the code, names.txt, and optionally
homophones.txt and spelling.txt, see load_homophones / load_spelling).
`--entries 12,345` limits a run to those learning orders; with `--redo` their
existing mp3s are deleted first and recorded again (after their text changed,
e.g. a reader contribution, see tools/contrib.py), and their timings with them. Seeds are per line and
attempt, so unchanged lines come out the same. --redo deletes at the start of
every run: to resume an interrupted redo, run again without --redo. `--repo` is a checkout
of the language's output repo (``TowerOfLLM-German``) whose json/entries are
read and whose audio/ is written (a dedicated git worktree for long runs, so
checkpoint commits never touch a working checkout). The target-language voice
is tools/ref_<code>.wav (the lines listed in the hub's <lang>/female.txt, if any, use
tools/ref_<code>_female.wav); the carrier phrase, levels and pauses are per language
(CARRIER, TARGET_DBFS, PAUSE). Two sentences in one target-language line get
SENTENCE_PAUSE of silence between them. Logs go to DIR/../<name>-logs/ unless
--log-dir is given: run.log, progress.jsonl (one line per word), review.jsonl
(fallback lines), failed.jsonl (unexpected errors only).
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import locale
import os
import re
import subprocess
import sys
import time
import traceback
import unicodedata
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # run as a script from the audio venv: make `tools` importable
from tools.repo import check_push, git, require_repo  # noqa: E402  (stdlib only)
from tools.schema import LanguagePaths, load_config  # noqa: E402  (stdlib only)


def voice_ref(code: str, voice: str = "") -> Path:
    """Prompt-only voice reference for the target language: ref_de.wav (7.7 s, two
    Thorsten Müller recordings from Thorsten-Voice TV-44kHz-Full, subset TV-2022.10-Neutral, CC0;
    ids in README.md; owner 2026-12-22, replacing a Piper clip), ref_fr.wav (6 s Piper fr_FR-siwis-medium clip), ref_he.wav
    (8.9 s from Google FLEURS he_il train/8968800125961437474.wav, an anonymous female
    speaker, CC BY 4.0: credit "Google FLEURS"; silence trimmed, resampled to 24 kHz,
    peak-normalised; provisional until a consenting voice actor's clip, owner 2026-12-11).
    Korean (owner, 2026-12-13), both Google FLEURS ko_kr dev, CC BY 4.0, prepared the same
    way: ref_ko.wav (9.4 s, 14672125264380305625.wav, an anonymous male speaker) for every
    line, and ref_ko_female.wav (9.5 s, 13739283558221213629.wav, an anonymous female
    speaker; `voice="female"`) for the lines in korean/female.txt (see load_voice_lines).
    Spanish (owner, 2026-12-15): ref_es.wav (9.6 s, s010 + s008 + s007 + s003 of the Sharvard
    corpus, an unnamed female speaker from Spain, CC BY 3.0: credit Aubanel, García Lecumberri
    and Cooke 2014, doi 10.7488/ds/75), chosen because it keeps c/z apart from s."""
    return HERE / f"ref_{code}{'_' + voice if voice else ''}.wav"

# Exact word match (case/punctuation ignored, name spellings tolerated): at 0.85 one extra
# junk word on a short line still passed, and the trim keeps every heard word.
MIN_RATIO = 1.0
# (temperature, cfg_weight, exaggeration); calmer down the list, repeated with new seeds
ATTEMPTS = [(0.8, 0.5, 0.5), (0.6, 0.5, 0.4), (0.5, 0.4, 0.3), (0.4, 0.3, 0.3),
            (0.5, 0.4, 0.3), (0.4, 0.3, 0.3), (0.3, 0.3, 0.25), (0.3, 0.3, 0.25)]
# The headword alone is a very short prompt and often hallucinated ("Tschüss", "Bis bald"):
# it gets 4 extra tries and rotates its spelling across tries (see headword_spellings).
HEADWORD_ATTEMPTS = ATTEMPTS + [(0.6, 0.5, 0.4), (0.5, 0.4, 0.3), (0.4, 0.3, 0.3), (0.3, 0.3, 0.25)]
# RMS level per line kind: "target" = the course language, "en" = the translation.
# The lower German voice sounds quieter at equal RMS (owner, by ear), hence target > en.
# "head" = the headword: a single short word sounds quieter than a sentence at equal RMS
# (measured -16 dBFS in pilot v2, still heard as quiet), so it gets another +3 dB.
# Per course language, so another voice can be set by ear without touching German.
TARGET_DBFS = {
    "de": {"head": -14.0, "target": -17.0, "en": -20.0},
    "fr": {"head": -14.0, "target": -17.0, "en": -20.0},  # German values until judged by ear
    "he": {"head": -14.0, "target": -17.0, "en": -20.0},  # German values until judged by ear
    "ko": {"head": -14.0, "target": -17.0, "en": -20.0},  # German values until judged by ear
    "es": {"head": -14.0, "target": -17.0, "en": -20.0},  # German values, approved by the owner in the trial (2026-12-15)
}
PAD, TAIL = 0.08, 0.25            # seconds kept before / after Whisper's word span
END_RUN = 0.6                      # most the cut may run past TAIL while the line still sounds (incl. 0.2 s after)
PAUSE = {  # silence after each line, per course language
    "de": {"head": 1.5, "target": 0.5, "en": 0.9},
    "fr": {"head": 1.5, "target": 0.5, "en": 0.9},
    "he": {"head": 1.5, "target": 0.5, "en": 0.9},
    "ko": {"head": 1.5, "target": 0.5, "en": 0.9},
    "es": {"head": 1.5, "target": 0.5, "en": 0.9},
}
# Silence between two sentences of one target-language line ("יֵשׁ? כֵּן, יֵשׁ."), in the finished mp3
# (owner, 2026-12-12; every language, LEGACY too). Translations keep the model's own pauses.
SENTENCE_PAUSE = 0.5
SENTENCE_MIN_PAUSE = 0.06         # s of quiet a take must have there; else the sentences run together
SENTENCE_KEEP = 0.1               # most of the take's own quiet kept on each side of the added silence
FFMPEG_ENC = ["-codec:a", "libmp3lame", "-ac", "1", "-ar", "24000", "-b:a", "64k"]
# German was generated before the French review round (2026-12-07). Languages listed here
# keep that recipe so a rerun reproduces it: parentheses are spoken, and the later take
# checks are off (punctuation-only Whisper words, pause before the headword, headword clip
# loudness and a second hearing of the cut headword, a line still sounding at the end cut).
# HEAD_MIN_SECONDS applies to every language: it only rejects takes that are always wrong.
LEGACY = {"de"}
# Target-language lines slowed for beginners (owner, 2026-12-07): (last entry order, tempo).
# Entries after that order play at normal speed.
TEMPO = {"fr": (1000, 0.9), "he": (250, 0.9), "ko": (250, 0.9), "es": (250, 0.9)}
CARRIER_MIN_PAUSE = 0.06          # s of quiet that counts as the pause between carrier and headword
HEAD_MAX_DROP_DB = 20.0           # a cut headword quieter than the take's peak by more is noise, not the word
# A headword cut before its repeat must have died away at the cut. If the two copies run together,
# the cut keeps the start of the second ("הָיִיתִי" + "הָיִי", owner 2026-12-12), still near full level.
REPEAT_END_DROP_DB = 25.0         # dB below the clip's peak that the last REPEAT_END s must reach
REPEAT_END = 0.06
# Where the carrier cut may fall in Whisper's span of a headword of 2+ syllables (0 = its start,
# 1 = its end). Whisper starts the span early, in the pause, so a good cut sits near the middle,
# but a "t" closure inside the word also reads as a pause: "plutôt" cut at 0.82 kept only
# "tôt". Over the 418 such French headwords of the first run, 9 in 10 were cut by 0.42; the
# only ones past 0.53 were plutôt 0.82, gâteau 0.64 and partir 0.56 (next: autour 0.50, fine).
HEAD_MAX_CUT_POS = 0.53
# Shortest a cut headword may sound (s, measured as the timings are). In the German re-record the
# LEGACY cut took the silence after the word for the pause before it, and shipped 0.07 s of "ist"
# and 0.05 s of "dein" (2026-12-24). The shortest good headword of all courses is about 0.18 s.
HEAD_MIN_SECONDS = 0.12
BATCH = 10                        # new mp3s per checkpoint commit + push
MAX_CONSECUTIVE_ERRORS = 5        # unexpected exceptions in a row before giving up

# Chatterbox 0.1.7 crashes on texts of <= 5 tokens (empty slice); guard it.
PATCH_FILE = "models/t3/inference/alignment_stream_analyzer.py"
PATCH_OLD = "alignment_repetition = self.complete and (A[self.completed_at:, :-5].max(dim=1).values.sum() > 5)"
PATCH_NEW = ("alignment_repetition = self.complete and A.shape[1] > 5 and "
             "(A[self.completed_at:, :-5].max(dim=1).values.sum() > 5)")
# Chatterbox 0.1.7 multilingual generate() passes speech tokens >= 6561 (T3 has 8194, S3Gen's
# embedding 6561) on to S3Gen, which then fails with a CUDA device-side assert and leaves the
# process unusable (Korean trial, 2026-12-13, "준호야, 여기 있어."). The English tts.py drops them;
# do the same. Earlier audio is unchanged: a take holding such a token always crashed.
TOKEN_PATCH_FILE = "mtl_tts.py"
TOKEN_PATCH_OLD = "            speech_tokens = drop_invalid_tokens(speech_tokens)\n"
TOKEN_PATCH_NEW = TOKEN_PATCH_OLD + "            speech_tokens = speech_tokens[speech_tokens < 6561]\n"
PATCHES = [(PATCH_FILE, PATCH_OLD, PATCH_NEW), (TOKEN_PATCH_FILE, TOKEN_PATCH_OLD, TOKEN_PATCH_NEW)]


# ---------------------------------------------------------------- pure helpers

def order_of(entry: Path) -> int:
    """Learning order from an entry filename like '00001 ich.json'."""
    m = re.match(r"(\d{5}) ", entry.name)
    if not m:
        raise ValueError(f"entry name lacks a 5-digit order prefix: {entry.name!r}")
    return int(m.group(1))


def kind(lang: str, headword: bool = False) -> str:
    """Key into TARGET_DBFS[code] / PAUSE[code] for a line."""
    return "head" if headword else ("en" if lang == "en" else "target")


def recipe(table: dict, code: str) -> dict:
    """TARGET_DBFS or PAUSE for a course language; one without its own values gets German's."""
    return table.get(code, table["de"])


def audio_path(entry: Path, audio_dir: Path) -> Path:
    """json/entries/00001 ich.json -> audio/00001 ich.mp3"""
    order_of(entry)
    return audio_dir / f"{entry.stem}.mp3"


def partial_path(final: Path) -> Path:
    """Temp name an mp3 is written under before the atomic rename."""
    return final.with_name(f".{final.name}.partial")


def is_done(final: Path) -> bool:
    """An mp3 counts as done only once renamed into place and non-empty."""
    return final.is_file() and final.stat().st_size > 0


def spoken_text(text: str) -> str:
    """The line as it is spoken: parenthesised remarks ("Are you (plural) with him?",
    "... (formal)") help in print but confuse by ear, so they are left out. A line that
    is nothing but a remark stays as it is."""
    out = re.sub(r"\s*\([^()]*\)", "", text)
    out = re.sub(r"\s{2,}", " ", out).strip()
    return out if norm(out) else text


def tempo(code: str, order: int) -> float:
    """Playback tempo of the target-language lines of entry `order` (1.0 = as generated)."""
    last, factor = TEMPO.get(code, (0, 1.0))
    return factor if order <= last else 1.0


def lines(entry: dict, code: str = "de") -> list[tuple[str, str]]:
    """(lang, text) in playback order: word, then each target sentence + its EN."""
    say = (lambda t: t) if code in LEGACY else spoken_text
    out = [(code, entry["form"])]
    for meaning in entry["meanings"]:
        for s in meaning["sentences"]:
            out += [(code, say(s["text"])), ("en", say(s["en"]))]
    return out


# Headword said at the end of a short phrase, then cut to the last word; per language.
CARRIER = {"de": "Das Wort: ", "fr": "Le mot : ", "he": "הַמִּילָּה: ", "ko": "단어: ", "es": "La palabra: "}
# Languages whose carrier starts with an article that need not be heard. Whisper (or the model)
# often drops the soft first "La" of "La palabra: de.", and it is cut away anyway: 17 of 48
# trial takes failed over the carrier, nearly all for that reason alone (2026-12-15).
CARRIER_ARTICLE = {"es"}
# Languages whose carrier Whisper may write together with the headword as one word: Korean
# particles attach to the noun before them, so "단어: 가." is often heard as "단어가"
# ("the word" + subject particle). Such a take is cut at the pause inside that word.
GLUED_CARRIER = {"ko"}


def without_article(target: list[str], heard: list[str], lang: str) -> list[str]:
    """The carrier phrase to expect: without its article if what was heard starts at the
    carrier's second word ("Palabra de" for "La palabra: de."), see CARRIER_ARTICLE."""
    if lang in CARRIER_ARTICLE and len(target) > 2 and heard[:1] == target[1:2]:
        return target[1:]
    return target


def headword_spellings(form: str, code: str = "de") -> list[str]:
    """Texts to try for the headword line, cycled across attempts. A bare short word is
    often hallucinated by Chatterbox ("Tschüss") or misheard by Whisper ("er" -> "ja"), so
    the carrier phrase comes first: the whole phrase must be heard, then only its last word
    is kept. The doubled form is cut to its first take by the repeat handling."""
    cap = form[:1].upper() + form[1:]
    carrier = [f"{CARRIER[code]}{form}."] if code in CARRIER else []
    return carrier + [f"{form}, {form}.", f"{cap}."]


def failure_counts(path: Path) -> dict[str, int]:
    """Earlier failed.jsonl records per word, used to move a rerun onto fresh seeds."""
    counts: dict[str, int] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            if raw.strip():
                w = json.loads(raw)["word"]
                counts[w] = counts.get(w, 0) + 1
    return counts


def duration_ok(text: str, dur: float, total: float) -> bool:
    """Plausible speech span: 0.25 s per char + 1 s, and not mostly non-speech around it.
    One-word lines: Whisper puts one-syllable words at ~0.2 s, so allow 0.1 s, and skip the
    non-speech rule (the clip is trimmed to the word span anyway). Combining marks (Hebrew
    niqqud) are not characters here: "הַמִּילָּה" counts 6."""
    n = len(strip_marks(text))
    if len(norm(text)) == 1:
        return 0.1 <= dur <= n * 0.25 + 1.0
    return 0.2 <= dur <= n * 0.25 + 1.0 and total - dur <= 2.5


def strip_marks(s: str) -> str:
    """Text without combining marks (Hebrew niqqud and cantillation, decomposed accents)."""
    return "".join(c for c in s if not unicodedata.combining(c))


def pause_cut(samples, sr: int, lo: float, hi: float, frame: float = 0.02,
              hop: float = 0.01, drop_db: float = 35.0, lead: float = 0.04,
              inner: bool = False, min_run: float = 0.0) -> float | None:
    """Cut point (s) between the carrier's last word ("Wort", "mot") and the headword. Whisper's word start
    is far too early (it once marked "er" at 0.56 s against a real onset at 0.88 s), so a
    fixed offset lands inside "Wort". Instead: the longest run of frames `drop_db` below
    the window's peak is the pause (the "t" closure before the burst is shorter); cut
    `lead` before the run ends, i.e. just before the headword's onset.
    With `inner`, the first pause of at least `min_run` s that sound follows inside the
    window is taken instead: Whisper often ends the headword late, and then the longest quiet run
    is the silence after it (French trial: "elle", "tu" cut to trailing noise), and a
    carrier ending in a vowel ("mot") may run into the headword with no pause at all
    ("je" cut inside "mot"). The inner pause must also follow sound inside the window: with
    a one-word carrier ("הַמִּילָּה") the window starts at the take's start, and the silence
    before the carrier is not the pause (Hebrew trial 2026-12-11: every headword kept the
    carrier). Returns None if there is no such pause."""
    import math
    n, h = max(1, int(frame * sr)), max(1, int(hop * sr))
    a, b = max(0, int(lo * sr)), min(len(samples), int(hi * sr))
    if b - a < n:
        return None if inner else lo
    energy = [(i, 10 * math.log10(sum(x * x for x in samples[i:i + n]) / n + 1e-12))
              for i in range(a, b - n + 1, h)]
    quiet = max(db for _, db in energy) - drop_db
    best, run, sound = None, None, False  # (start, end) sample indices; sound heard yet
    for i, db in energy:
        if db <= quiet:
            run = (run[0] if run else i, i + n)
            if not inner and (best is None or run[1] - run[0] > best[1] - best[0]):
                best = run
        else:
            if inner and run and sound and run[1] - run[0] >= min_run * sr:
                best = run  # the first real pause: later ones are inside or after the headword
                break
            run, sound = None, True
    if best is None:
        return None if inner else lo
    return max(best[0], best[1] - int(lead * sr)) / sr


def peak_db(samples, sr: int, lo: float, hi: float, frame: float = 0.02) -> float:
    """Loudest `frame` (dB) between lo and hi seconds; -120 for an empty span."""
    import math
    n = max(1, int(frame * sr))
    a, b = max(0, int(lo * sr)), min(len(samples), int(hi * sr))
    return max((10 * math.log10(sum(x * x for x in samples[i:i + n]) / n + 1e-12)
                for i in range(a, max(a, b - n) + 1, n) if i + n <= len(samples)), default=-120.0)


def loud_span(samples, loud: float) -> tuple[int, int] | None:
    """(first, last + 1) index of the samples above the amplitude `loud`; None if there are none."""
    first = next((i for i, x in enumerate(samples) if abs(x) > loud), None)
    if first is None:
        return None
    return first, next(i for i in range(len(samples), first, -1) if abs(samples[i - 1]) > loud)


def too_short_headword(samples, sr: int, loud: float) -> float | None:
    """Seconds the finished headword clip sounds, if that is under HEAD_MIN_SECONDS; else None."""
    span = loud_span(samples, loud)
    secs = (span[1] - span[0]) / sr if span else 0.0
    return secs if secs < HEAD_MIN_SECONDS else None


def runs_into_repeat(samples, sr: int, start: float, end: float) -> bool:
    """Is the clip start-end (s), cut before a repeated headword, still loud at its end?"""
    end = min(end, len(samples) / sr)
    return (peak_db(samples, sr, max(start, end - REPEAT_END), end)
            > peak_db(samples, sr, start, end) - REPEAT_END_DROP_DB)


def sentence_tokens(text: str) -> list[int]:
    """Number of norm() tokens in each sentence of a line: "Ist sie hier? – Ja." -> [3, 1].
    A lower-case word after the mark goes on with the same sentence ("Quoi ? dit-il.")."""
    parts = re.split(r"(?<=[.!?…])[\"'”“»)]*\s+(?:[–—-]\s+)?", text)
    out: list[int] = []
    for part in parts:
        n = len(norm(part))
        if out and (n == 0 or part[:1].islower()):
            out[-1] += n
        elif n:
            out.append(n)
    return out


def sentence_starts(counts: list[int], target: list[str], word_tokens: list[list[str]]) -> list[int]:
    """Index of the Whisper word that starts each sentence after the first. Found by letters,
    not words, since Whisper splits and joins words freely ("דנימית וריה" for "דָּנִי מִטְּבֶרְיָה"),
    and scaled to the length heard, since names come out longer or shorter."""
    heard = [0]
    for toks in word_tokens:
        heard.append(heard[-1] + len(joined(toks)))
    total = len(joined(target))
    out, at = [], 0
    for n in counts[:-1]:
        at += n
        want = len(joined(target[:at])) * heard[-1] / max(total, 1)
        free = range(out[-1] + 1 if out else 1, len(word_tokens))
        if not free:
            break
        out.append(min(free, key=lambda i: abs(heard[i] - want)))
    return out


def sentence_gap(samples, sr: int, lo: float, hi: float, peak: float, frame: float = 0.02, hop: float = 0.01,
                 drop_db: float = 35.0) -> tuple[float, float, bool]:
    """The pause between two sentences inside the window lo..hi (s): (start, end, True) of
    the longest quiet run of at least SENTENCE_MIN_PAUSE with sound on both sides. Quiet is
    `drop_db` below `peak`, the whole line's (peak_db): measured against a soft window, a faint
    noise split one pause in two. If the sentences run together: (t, t, False) with t the quietest point."""
    import math
    n, h = max(1, int(frame * sr)), max(1, int(hop * sr))
    a, b = max(0, int(lo * sr)), min(len(samples), int(hi * sr))
    energy = [(i, 10 * math.log10(sum(x * x for x in samples[i:i + n]) / n + 1e-12))
              for i in range(a, b - n + 1, h)]
    if not energy:
        t = max(0.0, min(lo, len(samples) / sr))
        return t, t, False
    quiet = peak - drop_db
    best, run, sound = None, None, False
    for i, db in energy:
        if db <= quiet:
            run = (run[0] if run else i, i + n)
        else:
            if run and sound and (best is None or run[1] - run[0] > best[1] - best[0]):
                best = run
            run, sound = None, True
    if best and best[1] - best[0] >= SENTENCE_MIN_PAUSE * sr:
        return best[0] / sr, best[1] / sr, True
    t = (min(energy, key=lambda e: e[1])[0] + n // 2) / sr
    return t, t, False


def speech_end(samples, sr: int, start: float, limit: float, frame: float = 0.01,
               drop_db: float = 40.0, after: float = 0.2) -> float:
    """End of a line that is still sounding at `start` (s). Whisper often ends a soft final
    syllable early ("gegenüber" by ~0.3 s), so the usual tail can land mid-sound and the
    fade chops it off. Walk on until the sound is done (a 10 ms frame `drop_db` below the
    clip's peak), then keep `after` more of the dying-away tail, but stop before anything
    that gets loud again (a breath, a click, the start of junk) and never past `limit`.
    A cut that is already quiet stays where it is."""
    import math
    n = max(1, int(frame * sr))
    def db(i):
        return 10 * math.log10(sum(x * x for x in samples[i:i + n]) / n + 1e-12)
    peak = max((db(i) for i in range(0, len(samples) - n + 1, n)), default=-120.0)
    quiet = peak - drop_db
    i0 = i = int(start * sr)
    stop = min(len(samples), int(limit * sr))
    while i + n <= stop and db(i) > quiet:
        i += n
    if i == i0:
        return start
    end = min(i + int(after * sr), stop)
    j = i
    while j + n <= end:
        if db(j) > quiet:  # something starts again: stop before it
            end = j
            break
        j += n
    return max(start, end / sr)


def parse_range(spec: str | None) -> tuple[int, int]:
    if not spec:
        return 1, 10**9
    a, _, b = spec.partition("-")
    lo, hi = int(a), int(b or a)
    if lo > hi:
        raise ValueError(f"bad range {spec!r}")
    return lo, hi


def parse_entries(spec: str | None) -> set[int] | None:
    """--entries '12,345,1000' -> {12, 345, 1000}; None = no restriction."""
    if not spec:
        return None
    return {int(x) for x in spec.split(",") if x.strip()}


def pending(entries_dir: Path, audio_dir: Path, lo: int = 1, hi: int = 10**9,
            only: set[int] | None = None) -> list[Path]:
    """Entries in [lo, hi] (learning order; only those in `only` if given) without a
    finished mp3, in order."""
    todo = [e for e in sorted(entries_dir.glob("*.json")) if lo <= order_of(e) <= hi
            and (only is None or order_of(e) in only)]
    return [e for e in todo if not is_done(audio_path(e, audio_dir))]


def redo(entries_dir: Path, audio_dir: Path, only: set[int], timings_dir: Path | None = None) -> list[Path]:
    """--redo: delete the finished mp3s of the entries in `only`, and their timings, so
    this run records them again. Unchanged lines come out the same (seeds are per line and
    attempt); only edited or new lines differ. Returns the deleted files."""
    gone = []
    for e in sorted(entries_dir.glob("*.json")):
        if order_of(e) not in only:
            continue
        for f in [audio_path(e, audio_dir)] + ([timings_dir / f"{e.stem}.json"] if timings_dir else []):
            if f.exists():
                f.unlink()
                gone.append(f)
    return gone


def norm(s: str) -> list[str]:
    """Lowercase word tokens; punctuation, apostrophes and hyphens vanish ("l'école" ->
    "lécole", "peut-être" -> "peutêtre"). Ligatures are spelled out, since Whisper writes
    "coeur" as often as "cœur"."""
    s = s.lower().replace("œ", "oe").replace("æ", "ae")
    return re.sub(r"[^\wäöüß ]+", "", s).split()


_UNITS = {
    "de": ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
           "elf", "zwölf", "dreizehn", "vierzehn", "fünfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"],
    "en": ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
           "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"],
}
_TENS = {
    "de": ["", "", "zwanzig", "dreißig", "vierzig", "fünfzig", "sechzig", "siebzig", "achtzig", "neunzig"],
    "en": ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"],
}
_BIG = {"de": {100: "hundert", 1000: "tausend"}, "en": {100: "hundred", 1000: "thousand"}}
# Spoken forms of 1 other than "eins"/"one" that Whisper also writes as "1" ("um 1 Uhr").
_ONE = {"de": ["eins", "ein", "eine", "einen", "einem", "einer", "eines"], "en": ["one"]}


_FR_UNITS = ["zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze",
             "douze", "treize", "quatorze", "quinze", "seize", "dixsept", "dixhuit", "dixneuf"]
_FR_TENS = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def _fr_number(n: int) -> str:
    """French spelling of 1..999,999 with no spaces or hyphens ("vingtetun", "quatrevingts"),
    i.e. as joined() of the norm() tokens reads, in either spelling of the hyphens."""
    if n < 20:
        return _FR_UNITS[n]
    if n < 100:
        tens, unit = divmod(n, 10)
        if tens in (7, 9):  # soixante-dix, soixante-et-onze, quatre-vingt-dix, quatre-vingt-onze
            base, unit = ("soixante" if tens == 7 else "quatrevingt"), unit + 10
            return base + ("et" if tens == 7 and unit == 11 else "") + _FR_UNITS[unit]
        if tens == 8:  # quatre-vingts, quatre-vingt-un
            return "quatrevingt" + (_FR_UNITS[unit] if unit else "s")
        return _FR_TENS[tens] + ("et" if unit == 1 else "") + (_FR_UNITS[unit] if unit else "")
    if n < 1000:
        h, rest = divmod(n, 100)
        head = ("" if h == 1 else _FR_UNITS[h]) + "cent"
        return head + (_fr_number(rest) if rest else ("s" if h > 1 else ""))
    k, rest = divmod(n, 1000)
    head = "" if k == 1 else _fr_number(k)
    if head.endswith("s") and head[-5:] in ("cents", "ingts"):
        head = head[:-1]  # quatre-vingt mille, deux-cent mille
    return head + "mille" + (_fr_number(rest) if rest else "")


_KO_SINO = ["영", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]
# Native Korean 1-9 and tens: every spelling, the counting form first (하나), then the forms
# before a counter (한 시, 두 명, 세 개 / 석 달, 네 시 / 넉 달) and 스무 for 20 before a counter.
_KO_NATIVE = [[], ["하나", "한"], ["둘", "두"], ["셋", "세", "석", "서"], ["넷", "네", "넉", "너"],
              ["다섯"], ["여섯"], ["일곱"], ["여덟"], ["아홉"]]
_KO_NATIVE_TENS = [[""], ["열"], ["스물", "스무"], ["서른"], ["마흔"], ["쉰"], ["예순"], ["일흔"],
                   ["여든"], ["아흔"]]


def _ko_sino(n: int) -> str:
    """Sino-Korean spelling of 1..99,999,999, written together ("이십오", "백", "천이백", "만")."""
    out = ""
    if n >= 10000:
        big, n = divmod(n, 10000)
        out += ("" if big == 1 else _ko_sino(big)) + "만"
    for unit, word in ((1000, "천"), (100, "백"), (10, "십")):
        d, n = divmod(n, unit)
        if d:
            out += ("" if d == 1 else _KO_SINO[d]) + word
    return out + (_KO_SINO[n] if n else "")


def _ko_number(n: int) -> list[str]:
    """Korean spellings of n: native forms for 1-99 first (the course writes 네 시, 한 사람),
    then Sino-Korean (일, 이십오, 만); 0 is 영 or 공."""
    if n == 0:
        return ["영", "공"]
    out = []
    if n < 100:
        tens, unit = divmod(n, 10)
        if unit:
            out += [t + u for t in _KO_NATIVE_TENS[tens][:1] for u in _KO_NATIVE[unit]]
        else:
            out += _KO_NATIVE_TENS[tens]
    return out + [_ko_sino(n)] if n < 10**8 else out


_ES_UNITS = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once",
             "doce", "trece", "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte",
             "veintiuno", "veintidós", "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete",
             "veintiocho", "veintinueve"]
_ES_TENS = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
_ES_HUNDREDS = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos",
                "setecientos", "ochocientos", "novecientos"]


def _es_number(n: int) -> str:
    """Spanish spelling of 0..999,999, written together ("treintayuno", "doscientosdos", "milcien")."""
    if n < 30:
        return _ES_UNITS[n]
    if n < 100:
        return _ES_TENS[n // 10] + (f"y{_ES_UNITS[n % 10]}" if n % 10 else "")
    if n < 1000:
        rest = n % 100
        return "cien" if n == 100 else _ES_HUNDREDS[n // 100] + (_es_number(rest) if rest else "")
    k, rest = divmod(n, 1000)
    head = "" if k == 1 else _es_short(_es_number(k))
    return head + "mil" + (_es_number(rest) if rest else "")


def _es_short(w: str) -> str:
    """The form before a noun: "uno" -> "un", "veintiuno" -> "veintiún"."""
    return w[:-3] + ("ún" if w.endswith("veintiuno") else "un") if w.endswith("uno") else w


def _es_forms(n: int) -> list[str]:
    """_es_number with its other forms: un / una for a final uno, -cientas for -cientos."""
    w = _es_number(n)
    out = [w] + ([w[:-1] + "a", _es_short(w)] if w.endswith("uno") else [])
    return out + [re.sub(r"(cient|quinient)os", r"\1as", x) for x in out if re.search(r"(cient|quinient)os", x)]


def number_words(n: int, lang: str) -> list[str]:
    """Spellings of n as norm() tokens produce them; [] if not covered. German and English:
    0-99, 100, 1000. French: 0-999,999, written together ("vingtetun": match_ratio ignores
    spacing), with the feminine "une" as a second spelling of a final "un". Korean: native
    1-99 in every form (하나/한, 넷/네/넉) and Sino-Korean up to 99,999,999 (_ko_number).
    Spanish: 0-999,999 written together, with un/una and -cientas (_es_forms)."""
    if lang == "es":
        return _es_forms(n) if 0 <= n < 10**6 else []
    if lang == "ko":
        return _ko_number(n)
    if lang == "fr":
        if not 0 <= n < 10**6:
            return []
        w = _fr_number(n) if n else "zéro"
        return [w, w + "e"] if w.endswith("un") else [w]
    if lang not in _UNITS:
        return []
    if n == 1:
        return _ONE[lang]
    if n < 20:
        return [_UNITS[lang][n]]
    if n < 100:
        tens, unit = _TENS[lang][n // 10], n % 10
        if not unit:
            return [tens]
        u = "ein" if lang == "de" and unit == 1 else _UNITS[lang][unit]
        return [f"{u}und{tens}"] if lang == "de" else [f"{tens}{u}"]  # "twenty-one" -> twentyone
    return [_BIG[lang][n]] if n in _BIG[lang] else []


def spell_numbers(heard: list[str], lang: str, target: list[str]) -> list[str]:
    """Whisper writes number words as digits ("um drei Uhr" -> "um 3 Uhr"). Turn a digit
    token back into the spelling the target uses, else the first spelling; a wrong number
    ("2" for "drei") still mismatches. Uncovered numbers stay digits."""
    out = []
    for i, h in enumerate(heard):
        forms = number_words(int(h), lang) if h.isdigit() and h.isascii() else []
        if forms and i < len(target) and target[i] in forms:
            out.append(target[i])  # same place in the line: "un homme et une femme"
        else:
            out.append(next((f for f in forms if f in target), forms[0]) if forms else h)
    return out


def spell_symbols(s: str, lang: str) -> str:
    """Whisper's symbols and abbreviations back into words, before norm() drops them:
    "$4" -> "4 dollars"; in French also "4 $", "10 €", "3h" / "15h30" and "30 000";
    in Spanish "4 $", "10 €", "1:00" (the bare hour), "30.000" and "1º". In Korean
    a counter written onto a digit is split off ("4시" -> "4 시") so the digit is spelled out."""
    def unit(n: str, word: str) -> str:
        return f"{n} {word}" if int(n) == 1 else f"{n} {word}s"
    if lang == "es":
        s = re.sub(r"(?<=\d)[ \u00a0\u202f.,](?=\d{3}(?!\d))", "", s)  # 30.000, 30 000
        s = re.sub(r"\$ ?(\d+)|(\d+) ?\$", lambda m: f"{m[1] or m[2]} {'dólar' if int(m[1] or m[2]) == 1 else 'dólares'}", s)
        s = re.sub(r"(\d+) ?€", lambda m: unit(m[1], "euro"), s)
        s = re.sub(r"\b(\d{1,2})[:.]00\b", r"\1", s)  # "a la 1:00" = a la una
        s = re.sub(r"\b1\.?º", "primero", s)
        s = re.sub(r"\b1\.?ª", "primera", s)
        return s
    s = re.sub(r"\$(\d+)", lambda m: unit(m[1], "dollar"), s)
    if lang == "ko":  # "4시" -> "4 시", "1만" -> "1 만", "10,000" -> "10000"
        s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
        s = re.sub(r"(?<=\d)(?=[\uac00-\ud7a3])|(?<=[\uac00-\ud7a3])(?=\d)", " ", s)
    if lang == "fr":
        s = re.sub(r"(?<=\d)[ \u00a0\u202f.](?=\d{3}(?!\d))", "", s)  # 30 000, 30.000
        s = re.sub(r"(\d+) ?\$", lambda m: unit(m[1], "dollar"), s)
        s = re.sub(r"(\d+) ?€", lambda m: unit(m[1], "euro"), s)
        s = re.sub(r"\b(\d{1,2}) ?h ?(\d{2})?\b", lambda m: unit(m[1], "heure") + (f" {int(m[2])}" if m[2] and int(m[2]) else ""), s)
        s = re.sub(r"\b1 ?er\b", "premier", s)
        s = re.sub(r"\b1 ?(?:re|ère)\b", "première", s)
    return s


NAME_RATIO = 0.6  # character similarity at which a heard word counts as a target name
# Korean names are two syllables, so one changed syllable is half the name ("민소" for "민수"):
# compare letters (jamo) instead, more strictly, so another cast name ("미나가" for "민수가",
# 0.77) still fails.
HANGUL_NAME_RATIO = 0.8


def name_similarity(name: str, heard: str) -> float:
    """Spelling similarity of a heard word to a name: by character, or for a Hangul name by
    jamo (NFD splits each syllable block into its letters)."""
    if HANGUL.search(name):
        name, heard = unicodedata.normalize("NFD", name), unicodedata.normalize("NFD", heard)
    return difflib.SequenceMatcher(None, name, heard).ratio()


def is_name_variant(name: str, heard: str) -> bool:
    """A heard word close enough in spelling to `name` to count as it."""
    return name_similarity(name, heard) >= (HANGUL_NAME_RATIO if HANGUL.search(name) else NAME_RATIO)


# Hebrew writes its one-letter clitics onto the next word ("בְּעַכּוֹ" = in Akko): a name
# behind one stays a name for the spelling tolerance (Whisper: "בעקו", "מיטבריה").
HEBREW_PREFIXES = ["ו", "ה", "ב", "ל", "מ", "ש", "כ", "וב", "ול", "ומ", "וש", "וכ", "שב", "של", "שמ"]


# Korean particles and endings written onto a name ("민수가", "서울에서"): a name with one
# stays a name for the spelling tolerance (Whisper: "민소가" for "민수가").
KOREAN_SUFFIXES = ["", "가", "이", "는", "은", "도", "를", "을", "의", "야", "아", "랑", "이랑", "한테",
                   "에게", "하고", "와", "과", "만", "에", "에서", "로", "으로", "까지", "예요", "이에요",
                   "이야", "인", "요", "씨"]


def load_names(path: Path) -> set[str]:
    """Lowercased forms from names.txt in the hub's <lang>/ ('<form> <category>' lines, # comments).
    A Hebrew name also counts behind a prefix (HEBREW_PREFIXES), a Korean one with a
    particle (KOREAN_SUFFIXES)."""
    if not path.exists():
        return set()
    out = set()
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].split()
        if line:
            form = line[0].lower()
            if HEBREW.search(form):
                form = "".join(norm(form))  # unpointed, as Whisper writes it
                out.update(p + form for p in HEBREW_PREFIXES)
            elif HANGUL.search(form):
                out.update(form + p for p in KOREAN_SUFFIXES)
            out.add(form)
    return out


def load_homophones(path: Path) -> dict[str, set[str]]:
    """<lang>/homophones.txt in the hub: one group of same-sounding words per line (#
    comments). Returns norm() token -> every word it shares a group with. Whisper cannot
    tell these apart on a bare headword ("il" / "ils"), so there a heard homophone counts
    as the headword. On a target-language sentence line each heard word may likewise be a
    homophone of the word in its place (same_sounding, owner 2026-12-07). No file: no
    homophones."""
    out: dict[str, set[str]] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            group = {"".join(norm(w)) for w in raw.split("#", 1)[0].split()}
            for w in group:
                out.setdefault(w, set()).update(group - {w})
    return out


def load_voice_lines(path: Path) -> set[str]:
    """<lang>/female.txt in the hub: target-language sentences spoken with the second voice
    (voice_ref(code, "female")), one exact sentence text per line, as in the entry JSON (#
    comments). Korean (owner, 2026-12-13): lines only a woman would say use the female voice,
    every other line the default one. Lines are compared as spoken (spoken_text). No file:
    no such lines."""
    out = set()
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.split("#", 1)[0].strip()
            if line:
                out.add(spoken_text(line))
    return out


def missing_voice_lines(voice_lines: set[str], entries_dir: Path, code: str) -> list[str]:
    """Listed voice lines that no entry has (any more): the sentence was edited, so the
    list must be updated, or the line would quietly fall back to the default voice."""
    have = set()
    for e in entries_dir.glob("*.json"):
        have.update(t for lang, t in lines(json.loads(e.read_text(encoding="utf-8")), code) if lang == code)
    return sorted(voice_lines - have)


def load_spelling(path: Path) -> dict[str, str]:
    """<lang>/spelling.txt in the hub ('<other spelling> <course spelling>' lines, #
    comments), as norm() tokens. The French course uses the 1990 rectified spelling
    ("connait", "diner") and Whisper writes the traditional one ("connaît", "dîner"),
    so heard words are respelled before the comparison. No file: nothing is respelled."""
    out: dict[str, str] = {}
    if path.exists():
        for raw in path.read_text(encoding="utf-8").splitlines():
            pair = raw.split("#", 1)[0].split()
            if len(pair) == 2:
                out["".join(norm(pair[0]))] = "".join(norm(pair[1]))
    return out


# British -> American spelling for English lines (tools/en_spelling.txt): Whisper writes
# "color" for "colour" and "cafe" for "café", and the course English mixes both spellings,
# so the line and what Whisper heard are both mapped to one form before comparing.
EN_SPELLING = load_spelling(HERE / "en_spelling.txt")


def sound_tokens(s: str) -> list[str]:
    """Words of a line with hyphens and apostrophes as breaks ("Es-tu" -> es, tu), the
    Hebrew maqaf too ("עַל־יַד" -> על, יד)."""
    return [t for part in re.split(r"[-'’‑\u05be\s]+", s) for t in norm(part)]


def same_sounding(target: str, heard: str, homophones: dict, respell: dict = {},
                  names: set[str] = frozenset()) -> bool:
    """True if `heard` is the target line word for word, where a word may also be a
    homophone of the target word in its place ("Je suis avec elle." for "... elles.",
    "Est-tu" / "Et tu" for "Es-tu") or a near spelling of a name. Whisper picks among
    same-sounding spellings by guessing, so such a take is the line as spoken (owner,
    2026-12-07: sentence lines too, not only the headword)."""
    t = sound_tokens(target)
    h = [respell.get(x, x) for x in sound_tokens(heard)]
    if not t or len(t) != len(h):
        return False
    for a, b in zip(t, h):
        if a == b or b in homophones.get(a, ()):
            continue
        if not (a in names and is_name_variant(a, b)):
            return False
    return True


HEBREW = re.compile(r"[\u05d0-\u05ea]")
HANGUL = re.compile(r"[\uac00-\ud7a3]")  # Hangul syllable blocks: one block, one syllable
HEBREW_VOWELS = set(map(chr, range(0x05b1, 0x05bc))) | {"\u05c7"}  # hataf vowels .. qubuts, qamats qatan


def hebrew_syllables(s: str) -> int:
    """Vowels of pointed Hebrew: a letter carrying a vowel point (shva is not a vowel), or a
    vav whose only mark is a dagesh (shuruq "וּ"). Mark order inside a letter doesn't matter."""
    n, marks, letter = 0, set(), ""
    for c in s + " ":
        if unicodedata.combining(c):
            marks.add(c)
            continue
        n += bool(marks & HEBREW_VOWELS) or (letter == "ו" and marks == {"\u05bc"})
        letter, marks = c, set()
    return n


def syllables(s: str, lang: str = "") -> int:
    """Rough written-syllable count: vowel groups, a final mute -e(s) dropped ("toute" 1,
    "plutôt" 2, "gâteau" 2). Hebrew counts its vowel points instead ("אֲנִי" 2, "טוֹב" 1,
    "הוּא" 1), Korean its syllable blocks ("있어요" 3). Spanish (`lang` "es") says every vowel: "este"
    2, "día" 2, "bien" 1. Only used to tell one-syllable headwords from longer ones."""
    if lang == "es":
        return max(1, len(re.findall(r"[iuü]*[aeoáéóíú](?:[iuü](?![aeoáéóíú]))?|[iuü]+", "".join(norm(s)))))
    if HEBREW.search(s):
        return max(1, hebrew_syllables(s))
    if HANGUL.search(s):
        return max(1, len(HANGUL.findall(s)))
    n = 0
    for w in norm(s):
        w = re.sub(r"(?<=..)es?$", "", w)
        n += max(1, len(re.findall(r"[aeiouyàâäéèêëîïôöûùüœæ]+", w)))
    return n


def cut_into_headword(headword: str, cut: float, span: tuple[float, float], lang: str = "") -> float | None:
    """How far into Whisper's span of a 2+ syllable headword the carrier cut falls, when
    that is past HEAD_MAX_CUT_POS (the cut is inside the word); else None."""
    into = (cut - span[0]) / max(span[1] - span[0], 0.01)
    return into if syllables(headword, lang) >= 2 and into > HEAD_MAX_CUT_POS else None


def korean_yeyo(token: str, target: list[str]) -> str:
    """After a vowel, the polite copula -예요 and -에요 sound the same, and Whisper writes either
    ("저는 여기에요" for "여기예요"). A heard token not in the line becomes its other spelling
    if the line has that one."""
    if token in target or len(token) < 3 or not token.endswith(("에요", "예요")):
        return token
    before = token[-3]
    if not ("\uac00" <= before <= "\ud7a3" and (ord(before) - 0xAC00) % 28 == 0):
        return token  # after a consonant 이에요 is spelled out: no variant
    other = token[:-2] + ("예요" if token.endswith("에요") else "에요")
    return other if other in target else token


def glued_carrier(carrier: list[str], headword: list[str], word_tokens: list[list[str]]) -> bool:
    """The take is the carrier then the headword, with the headword written onto the
    carrier's last word as one Whisper word ("단어가" for "단어: 가."). `word_tokens` is each
    Whisper word as tokens, as in headword_tail."""
    if not word_tokens:
        return False
    last = joined(word_tokens[-1])
    rest = [t for toks in word_tokens[:-1] for t in toks]
    return (joined(rest) == joined(carrier[:-1]) and last == carrier[-1] + joined(headword)
            and bool(headword))


def headword_and_more(headword: list[str], alone: list[str]) -> bool:
    """The cut clip, heard alone, is the headword followed by more words."""
    return len(alone) > len(headword) and alone[:len(headword)] == headword


def headword_tail(headword: list[str], word_tokens: list[list[str]]) -> int:
    """How many trailing Whisper words make up the headword: usually 1, more if Whisper
    split it ("après midi" for "après-midi"); 0 if the take does not end in the headword.
    `word_tokens` is each Whisper word as tokens, homophones already mapped."""
    for n in range(1, min(3, len(word_tokens)) + 1):
        if joined([t for toks in word_tokens[-n:] for t in toks]) == joined(headword):
            return n
    return 0


SPELLING = {"alright": "allright", "okay": "ok"}


def joined(tokens: list[str]) -> str:
    return "".join(SPELLING.get(t, t) for t in tokens)


def match_ratio(target: list[str], heard: list[str], names: set[str] = frozenset()) -> float:
    """Word-level similarity of normalised token lists. Whisper spells names freely
    ('Leanna' -> 'Leana'), so a heard word that is close in spelling to a name in the
    target counts as that name; every other word must match exactly."""
    # possessives count too: norm("Stefan's") is "stefans" (heard as "Stephans")
    if heard and joined(heard) == joined(target):  # before names: "Hyun Woo" is "Hyunwoo" as heard
        return 1.0
    target_names = [w for w in target if w in names or (w.endswith("s") and w[:-1] in names)]
    fixed = []
    for h in heard:
        if h in target:  # an exact word of the line is never rewritten ("thats" vs "thomas")
            fixed.append(h)
            continue
        best = max(target_names, key=lambda n: name_similarity(n, h), default=None)
        if best and is_name_variant(best, h):
            h = best
        fixed.append(h)
    # Spacing and compounds don't count ("wie viel" = "wieviel", "zusammen arbeiten" =
    # "zusammenarbeiten"), nor a few spelling variants ("alright" = "all right", "okay" = "OK").
    if fixed and joined(fixed) == joined(target):
        return 1.0
    return difflib.SequenceMatcher(None, target, fixed).ratio()


# Notes check() adds when it knows a headword cut is bad: the clip keeps part of "Le mot",
# lost part of the word, or is not the word. Such a take is a last resort as a fallback
# (the owner heard "mot fut", "mot feu", "mo cet" from "[no pause before the headword]" takes).
BAD_CUT = ("[no pause before the headword]", "[cut clip is not speech]", "[cut clip alone heard as",
           "into the headword]", "[cut runs into the repeat]", "[cut clip sounds only")


# Languages where a carrier take is ranked by what was heard after the carrier only. Counting
# the carrier let "המילה מילה" (wrong word) beat a clean "מי" for the headword "מִ". Not for
# German and French, whose audio was made with the old ranking.
SCORE_WITHOUT_CARRIER = {"he", "ko", "es"}


def after_carrier(heard: list[str], lang: str) -> list[str]:
    """The heard tokens without the carrier phrase in front, if it was heard."""
    carrier = without_article(norm(CARRIER[lang]) + [""], heard, lang)[:-1]
    return heard[len(carrier):] if heard[:len(carrier)] == carrier else heard


def take_score(spoken: str, heard: list[str], ok_dur: bool, flagged: bool = False,
               respell: dict = {}) -> tuple:
    """Rank takes when none passes the check (higher is better): plausible duration
    first, then no known-bad cut (`flagged`), then character similarity, so a homophone
    ("Mann" for "man", "das" for "dass") or one lost sound ("Ist" for "Bist") is a near
    miss rather than a total miss, then as many heard words as spoken. Similarity comes
    before the word count: a junk tail can even out a count ("Le premier train partout.
    Hum..." has the 5 words of "... part tôt", the clean "partout" takes 4) but costs
    similarity. `respell` maps the line's tokens as check() maps what was heard."""
    target = [respell.get(t, t) for t in norm(spoken)]
    sim = difflib.SequenceMatcher(None, " ".join(target), " ".join(heard)).ratio()
    # plain Python types: ok_dur can be a numpy bool, and the score goes into review.jsonl
    return (bool(ok_dur), not flagged, round(float(sim), 4), len(heard) == len(target))


def line_prefix(target: list[str], flat: list[tuple[int, str]], same) -> int | None:
    """How many Whisper words the line spans when Whisper heard it first and then more:
    the shortest token prefix that `same(target, prefix)` accepts, ending on a Whisper word
    boundary, with at least one token after it. Token counts may differ ("anymore" for
    "any more"), so the prefix is searched rather than taken as len(target) tokens."""
    toks = [t for _, t in flat]
    for m in range(1, len(flat)):
        if same(target, toks[:m]):
            end = flat[m - 1][0] + 1
            return end if flat[m][0] >= end else None  # else the line ends inside a Whisper word
    return None


def first_copy_words(target: list[str], word_tokens: list[list[str]]) -> int | None:
    """If Whisper heard the target exactly, followed only by repeated pieces of it
    ("I'm here. I'm here.", "have it. Have it.", "Yeah, okay. Okay."), return how many
    Whisper words the first copy spans; else None. Every extra word must be a word of
    the line (or a run of them written together: "anymore" in "any more"), so junk
    ("Ich bin nicht Anna, Schüle.") still fails. Spacing doesn't count, as in match_ratio.
    `word_tokens` is norm() of each Whisper word, in order."""
    flat = [(i, t) for i, toks in enumerate(word_tokens) for t in toks]
    if not target:
        return None
    end = line_prefix(target, flat, lambda t, p: joined(p) == joined(t))
    if end is None:
        return None
    pieces = set(target) | {joined(target[i:j]) for i in range(len(target)) for j in range(i + 2, min(i + 4, len(target) + 1))}
    if any(SPELLING.get(t, t) not in pieces and t not in pieces for i, t in flat if i >= end):
        return None
    return end


def prefix_words(target: list[str], word_tokens: list[list[str]], names: set[str] = frozenset()) -> int | None:
    """If Whisper heard the whole target first and then more words of any kind ("She comes
    from Vienna. A, A, A, A."), return how many Whisper words the target spans; else None.
    Only for picking and cutting a fallback take: such a take never passes the check."""
    flat = [(i, t) for i, toks in enumerate(word_tokens) for t in toks]
    if not target:
        return None
    return line_prefix(target, flat, lambda t, p: match_ratio(t, p, names) >= 1.0)


def apply_patch(source: str, old: str = PATCH_OLD, new: str = PATCH_NEW, name: str = PATCH_FILE) -> str | None:
    """Return patched source, or None if already patched. Fail loudly otherwise."""
    if new in source:
        return None
    if source.count(old) != 1:
        raise RuntimeError(f"chatterbox {name} changed; patch no longer applies")
    return source.replace(old, new)


# ---------------------------------------------------------------- environment

def ensure_utf8() -> None:
    """Re-exec under UTF-8 mode if the locale isn't UTF-8 (trial hit an ascii UnicodeDecodeError)."""
    if sys.flags.utf8_mode or locale.getpreferredencoding(False).lower().replace("-", "") == "utf8":
        return
    env = dict(os.environ, PYTHONUTF8="1", LC_ALL="C.UTF-8", LANG="C.UTF-8")
    os.execve(sys.executable, [sys.executable, *sys.argv], env)


def ensure_chatterbox_patched() -> None:
    import importlib.util
    spec = importlib.util.find_spec("chatterbox")
    if spec is None or not spec.submodule_search_locations:
        raise RuntimeError("chatterbox-tts not installed in this interpreter")
    for name, old, new in PATCHES:
        f = Path(list(spec.submodule_search_locations)[0]) / name
        src = apply_patch(f.read_text(encoding="utf-8"), old, new, name)
        if src is not None:
            f.write_text(src, encoding="utf-8")
            print(f"patched {f}", flush=True)


class Log:
    def __init__(self, log_dir: Path):
        log_dir.mkdir(parents=True, exist_ok=True)
        self.dir = log_dir
        self.run = open(log_dir / "run.log", "a", encoding="utf-8", buffering=1)

    def __call__(self, msg: str) -> None:
        line = f"{dt.datetime.now():%Y-%m-%d %H:%M:%S} {msg}"
        print(line, flush=True)
        self.run.write(line + "\n")

    def record(self, name: str, obj: dict) -> None:
        with open(self.dir / name, "a", encoding="utf-8") as f:
            f.write(json.dumps({"time": f"{dt.datetime.now():%Y-%m-%dT%H:%M:%S}", **obj},
                               ensure_ascii=False, default=str) + "\n")  # a log line must never crash a run


# ---------------------------------------------------------------- git checkpoints

def untracked(repo: Path, folder: Path, suffix: str) -> list[Path]:
    """Finished (non-hidden) `suffix` files under `folder` that git doesn't track yet."""
    rel = str(folder.relative_to(repo))
    out = git(repo, "ls-files", "--others", "--exclude-standard", "-z", "--", rel).stdout
    return [repo / p for p in out.split("\0") if p.endswith(suffix) and not Path(p).name.startswith(".")]


def checkpoint(repo: Path, folders: list[tuple[Path, str]], name: str, files: list[Path], log: Log,
               title: str = "Audio",
               note: str = "Generated by tools/audio.py (Chatterbox Multilingual, Whisper-checked).") -> bool:
    """Commit `files` (if any), rebase onto origin/main, push HEAD:main. Never raises.
    `folders`: (folder, suffix) whose untracked finished files are committed too (an
    earlier, interrupted or unpushed run left them): the mp3s and their timings."""
    try:
        files = sorted(set(files).union(*(untracked(repo, d, sfx) for d, sfx in folders if d.exists())))
        if files:
            git(repo, "add", "--", *[str(f.relative_to(repo)) for f in files])
            stems = sorted({f.stem.split()[0] for f in files})
            git(repo, "commit", "-q", "-m", f"{title}: {name} {stems[0]}–{stems[-1]} ({len(files)} files)\n\n"
                f"{note}\n\n"
                "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>")
        git(repo, "fetch", "-q", "origin", "main")
        r = git(repo, "rebase", "-q", "origin/main", check=False)
        if r.returncode:
            git(repo, "rebase", "--abort", check=False)
            log(f"CHECKPOINT rebase failed, will retry: {r.stderr.strip()}")
            return False
        r = git(repo, "push", "-q", "origin", "HEAD:refs/heads/main", check=False)
        if r.returncode:
            log(f"CHECKPOINT push failed, will retry: {r.stderr.strip()}")
            return False
        log(f"CHECKPOINT pushed {len(files)} new file(s); HEAD {git(repo, 'rev-parse', '--short', 'HEAD').stdout.strip()}")
        return True
    except subprocess.CalledProcessError as e:
        log(f"CHECKPOINT git error, will retry: {e.cmd} -> {(e.stderr or '').strip()}")
        return False


# ---------------------------------------------------------------- synthesis

@dataclass
class Heard:
    word: str
    start: float
    end: float


LEAKED_HOOK = "attention_forward_hook"  # Chatterbox's AlignmentStreamAnalyzer spy


def drop_leaked_hooks(modules) -> int:
    """Remove Chatterbox's alignment-spy forward hooks; return how many.
    Chatterbox 0.1.7 leak: every generate() builds an AlignmentStreamAnalyzer that adds 3
    hooks to the T3 attention layers and never removes them, so after N tries each token
    runs 3N hooks (each a GPU->CPU copy). Overnight a try slowed from ~8 s to ~32 s.
    Other hooks stay: transformers adds one output-capturing hook per layer on first use."""
    n = 0
    for m in modules:
        for k in [k for k, h in m._forward_hooks.items()
                  if getattr(h, "__name__", "") == LEAKED_HOOK]:
            del m._forward_hooks[k]
            n += 1
    return n


# Whisper model per course language (English lines use the same model as their course).
# Hebrew: small misheard most voice-candidate lines; large-v3-turbo heard 3 of the 6 voice-D
# lines exactly against small's 2, at 1.7 s per check and ~5 GB on the GPU (2026-12-11).
# Korean: large-v3-turbo heard the voice tests better than small would need (2026-12-13).
# Spanish: in the first trial small wrote "esta" for a well-said "está" and "Estás André" for
# "Está Sandra"; of those 16 rejected takes turbo heard 10 cleanly, small none (2026-12-15).
WHISPER_MODEL = {"he": "large-v3-turbo", "ko": "large-v3-turbo", "es": "large-v3-turbo"}
WHISPER_LEAD = 0.3  # silence put before each take for Whisper, which tends to drop the first sound


@dataclass
class Engine:
    """Chatterbox + Whisper, loaded once per process."""
    device: str
    tmp_dir: Path
    log: Log
    names: set[str] = frozenset()
    code: str = "de"                # target language: Chatterbox language_id, Whisper language
    homophones: dict = None         # load_homophones(): a heard homophone counts as the word
    respell: dict = None            # load_spelling(): heard spelling -> course spelling
    female: set = frozenset()       # load_voice_lines(): target lines spoken with voice_ref(code, "female")
    asr_backend: str = "faster"  # "faster" (faster-whisper, CPU int8) or "torch" (openai-whisper, on --device)

    def __post_init__(self):
        import torch
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        self.torch = torch
        self.homophones = self.homophones or {}
        self.respell = self.respell or {}
        torch.set_num_threads(os.cpu_count() or 8)
        t = time.time()
        self.tts = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
        if self.asr_backend == "torch":
            # OpenAI's reference Whisper (plain torch): runs on GPUs that CTranslate2's wheels
            # no longer support (e.g. Maxwell sm_52), and its word timestamps are the code
            # faster-whisper ported. Small footprint: ~0.9 GB + <0.3 GB per check.
            import whisper
            self.asr = whisper.load_model(WHISPER_MODEL.get(self.code, "small"), device=self.device)
        else:
            from faster_whisper import WhisperModel
            self.asr = WhisperModel(WHISPER_MODEL.get(self.code, "small"), device="cpu", compute_type="int8")
        self.attn = [layer.self_attn for layer in self.tts.t3.tfmr.layers]
        self.sr = self.tts.sr
        self.voices = {"en": self.tts.conds}  # English keeps the default voice
        self.tts.prepare_conditionals(str(voice_ref(self.code)))
        self.voices[self.code] = self.tts.conds
        if self.female:
            self.tts.prepare_conditionals(str(voice_ref(self.code, "female")))
            self.voices["female"] = self.tts.conds
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.log(f"models loaded in {time.time() - t:.0f}s on {self.device}, asr {self.asr_backend} "
                 f"{WHISPER_MODEL.get(self.code, 'small')}")

    def tidy(self, wav, cut: tuple[float, float], level: str):
        """Cut to `cut` (seconds), fade, normalise to the language's TARGET_DBFS[level] RMS."""
        torch = self.torch
        a = max(0, int(cut[0] * self.sr))
        b = min(wav.shape[-1], int(cut[1] * self.sr))
        wav = wav[..., a:b].clone().cpu()
        fade = min(int(0.02 * self.sr), wav.shape[-1] // 4)
        if fade:
            ramp = torch.linspace(0, 1, fade)
            wav[..., :fade] *= ramp
            wav[..., -fade:] *= ramp.flip(0)
        rms = wav.pow(2).mean().sqrt().clamp_min(1e-6)
        wav = wav * (10 ** (recipe(TARGET_DBFS, self.code)[level] / 20) / rms)
        peak = wav.abs().max()
        return wav / peak * 0.95 if peak > 0.95 else wav

    def transcribe(self, path: Path, lang: str) -> list[tuple[str, float, float]]:
        """(word, start, end) in seconds, as heard by the chosen Whisper backend."""
        if self.asr_backend == "torch":
            r = self.asr.transcribe(str(path), language=lang, beam_size=5, word_timestamps=True,
                                    fp16=False)  # fp16 is slow/unsupported on Maxwell
            return [(w["word"], w["start"], w["end"]) for sg in r["segments"] for w in sg.get("words", [])]
        segs, _ = self.asr.transcribe(str(path), language=lang, beam_size=5, word_timestamps=True)
        return [(w.word, w.start, w.end) for s in segs for w in (s.words or [])]

    def check(self, wav, text: str, lang: str, keep_last: str | None = None,
              headword: str | None = None, doubled: bool = False):
        """Whisper-verify `text`. With keep_last (the carrier case), the whole phrase must
        match, and span/duration refer to its last word only, which must be `keep_last`.
        `headword` is set on the headword line: there a heard homophone counts as it.
        `doubled`: the take is the doubled headword try ("sais, sais."), always cut to one copy."""
        import torchaudio
        tmp = self.tmp_dir / "_check.wav"
        lead = self.torch.zeros(wav.shape[0], int(WHISPER_LEAD * self.sr))
        torchaudio.save(str(tmp), self.torch.cat([lead, wav.cpu()], dim=-1), self.sr)
        words = [Heard(w, max(0.0, a - WHISPER_LEAD), max(0.0, b - WHISPER_LEAD))
                 for w, a, b in self.transcribe(tmp, lang)]
        heard = "".join(w.word for w in words).strip()
        strict = self.code not in LEGACY
        if strict:  # a lone « or » is a "word" to Whisper, with timings that mislead the cuts
            words = [w for w in words if norm(w.word)]
        span = (words[0].start, words[-1].end) if words else (0.0, 0.0)
        respell = self.respell if lang == self.code else EN_SPELLING if lang == "en" else {}
        target = [EN_SPELLING.get(t, t) for t in norm(text)] if lang == "en" else norm(text)

        head = "".join(norm(headword)) if headword else None
        alts = self.homophones.get(head, ()) if head else ()

        def hn(s: str) -> list[str]:  # heard text as tokens, digits spelled out ("$4" -> four dollars)
            toks = [respell.get(t, t) for t in norm(spell_symbols(s, lang))]
            # digits first: "Le mot 7" is "sept", which sounds like the headword "cet"
            toks = spell_numbers(toks, lang, target)
            if lang == "ko":
                toks = [korean_yeyo(t, target) for t in toks]
            return [head if t in alts else t for t in toks]
        if keep_last is not None:
            target = without_article(target, hn(heard), lang)
        total = total_len = wav.shape[-1] / self.sr
        # Short lines often come out repeated, whole or in part ("I'm here. I'm here.",
        # "have it. Have it."): keep the first copy only, cut before the repeat starts.
        toks = [hn(w.word) for w in words]
        k = first_copy_words(target, toks)
        if strict and doubled and not k and len(words) >= 2 * max(len(target), 1):
            # The doubled try ("sais, sais.") heard as two words that aren't the headword
            # ("Si si"): still two copies, so cut after the first. Otherwise a fallback
            # take keeps both (the owner heard "sais sais", "étions étions").
            k = max(len(target), 1)
        # A junk tail after the full line: the take still fails, but if it ends up as the
        # fallback, cut the junk off (it used to stay in the mp3: "Who's doing that? You come ba").
        junk = None if k or keep_last is not None else prefix_words(target, toks, self.names)
        full_ratio = match_ratio(target, hn(heard), self.names)
        if junk:
            k = junk
        last = len(words) - 1
        end_cut = None
        if k:
            full = words[-1].end - words[0].start
            heard = "".join(w.word for w in words[:k]).strip()
            extra = "".join(w.word for w in words[k:]).strip()
            span = (words[0].start, words[k - 1].end)
            last = k - 1
            total -= full - (span[1] - span[0])  # the repeat isn't non-speech
            # Cut in the pause before the repeat, but never before Whisper's end of the
            # first copy nor later than the usual tail.
            p = pause_cut(wav[0].cpu().tolist(), self.sr, span[1] - 0.05, words[k].end)
            end_cut = min(max(p, span[1]), span[1] + TAIL)
        ratio = match_ratio(target, hn(heard), self.names)
        if (ratio < 1.0 and not junk and head is None and lang == self.code and self.homophones
                and same_sounding(text, heard, self.homophones, self.respell, self.names)):
            ratio = 1.0
            heard += " [homophones]"
        if junk:
            ratio = min(full_ratio, 0.99)  # never a pass: only the fallback uses this cut
            heard += f" [fallback cut before junk {extra!r}]"
        elif k:
            heard += f" [cut before repeat {extra!r}]"
        raw = [t for w in words[:k] for t in hn(w.word)] if junk else [t for w in words for t in hn(w.word)]
        first = last  # first Whisper word of the headword (it may be split: "après midi")
        glued = False  # the carrier and the headword heard as one Whisper word ("단어가")
        if keep_last is not None:
            n = headword_tail(norm(keep_last), [hn(w.word) for w in words[:last + 1]])
            if not n and lang in GLUED_CARRIER and words:
                glued = glued_carrier(norm(CARRIER[lang]), norm(keep_last),
                                      [hn(w.word) for w in words[:last + 1]])
                n = int(glued)
            first = last - max(n, 1) + 1
            if words:  # cut to the last word even on a mismatch, for the fallback take
                span = (words[first].start, words[last].end)
            if not n:
                ratio = 0.0
            else:
                heard += f" [keep {''.join(w.word for w in words[first:last + 1]).strip()!r}]"
        dur = span[1] - span[0]
        ok_dur = duration_ok(keep_last or text, dur, total)
        cut = (span[0] - PAD, end_cut if end_cut is not None else span[1] + TAIL)
        # Don't stop mid-sound: run on to where the line dies away, but never into a cut
        # repeat or junk tail, and at most END_RUN past the usual cut.
        limit = min(cut[1] + END_RUN, words[k].start if k else total_len)
        samples = wav[0].cpu().tolist()
        end = speech_end(samples, self.sr, cut[1], limit)
        if strict and end > cut[1] and end >= cut[1] + END_RUN - 0.02:
            # Sound goes on to the cap: a noise or junk tail Whisper folded into the last word.
            ok_dur = False
            heard += " [still sounding at the end cut]"
        cut = (cut[0], end)
        if keep_last is not None and words and (first > 0 or glued):
            # Cut in the quietest spot between the carrier's last word and the headword.
            lo = max(words[first - 1].start, words[first - 1].end - 0.1) if first else 0.0
            if strict:  # Whisper's end of the carrier is unreliable: search from its last word's start
                lo = words[first].start if glued else words[first - 1].start
            if not strict:
                cut = (pause_cut(samples, self.sr, lo, span[1]), cut[1])
            else:
                p = pause_cut(samples, self.sr, lo, span[1], inner=True, min_run=CARRIER_MIN_PAUSE)
                if p is None:
                    ratio, p = 0.0, lo
                    heard += " [no pause before the headword]"
                cut = (p, cut[1])
                into = None if glued else cut_into_headword(keep_last, p, span, lang)  # span holds the carrier too
                if glued:
                    heard += " [carrier and headword heard as one word]"
                if into is not None:
                    ratio = 0.0
                    heard += f" [cut {into:.0%} into the headword]"
                if peak_db(samples, self.sr, *cut) < peak_db(samples, self.sr, 0, total_len) - HEAD_MAX_DROP_DB:
                    ratio = 0.0
                    heard += " [cut clip is not speech]"
                elif ratio >= MIN_RATIO:
                    # Hear the cut clip on its own. Whisper is poor at bare short words ("L" for
                    # "elle", "Eh?" for "est"), so the word itself is not checked, but a clip
                    # that is not one word gives nothing or an invented sentence ("Sous-titres
                    # réalisés par la communauté d'Amara.org" for a cut after "vous").
                    clip = wav[..., max(0, int(cut[0] * self.sr)):int(cut[1] * self.sr)].cpu()
                    torchaudio.save(str(tmp), self.torch.cat([lead, clip], dim=-1), self.sr)
                    alone = "".join(w for w, _, _ in self.transcribe(tmp, lang)).strip()
                    carrier_word = norm(CARRIER[lang])[-1]
                    if not 1 <= len(norm(alone)) <= 2:
                        ratio = 0.0
                        heard += f" [cut clip alone heard as {alone!r}]"
                    elif (carrier_word in norm(alone)[:1] or (lang in GLUED_CARRIER and norm(alone)
                          and norm(alone)[0].startswith(carrier_word))) and joined(norm(keep_last)) != carrier_word:
                        # A one-word carrier plus the headword is 2 words too: "המילה זה".
                        ratio = 0.0
                        heard += f" [cut clip alone heard as {alone!r}: the carrier is still in it]"
                    elif headword_and_more(hn(keep_last), hn(alone)):
                        # The word and then more: a repeat or a sound after it that the
                        # end cut kept ("appelle ou", "importe importe").
                        ratio = 0.0
                        heard += f" [cut clip alone heard as {alone!r}: the headword and more]"
                    else:
                        heard += f" [alone {alone!r}]"  # logged: data for tuning these checks
        if strict and headword and k and not junk and runs_into_repeat(samples, self.sr, *cut):
            ratio = min(ratio, 0.99)  # try again; as a fallback it ranks below a clean cut
            heard += " [cut runs into the repeat]"
        if headword:  # every language, LEGACY too
            from tools import timings as T
            secs = too_short_headword(self.tidy(wav, cut, "head")[0].tolist(), self.sr, 10 ** (T.NOISE_DB / 20))
            if secs is not None:
                ratio = 0.0
                heard += f" [cut clip sounds only {secs:.2f} s]"
        gaps = []  # (start, end) of the quiet between the sentences of a target-language line
        counts = sentence_tokens(text) if lang == self.code and headword is None else []
        if len(counts) > 1 and words:
            said = words[:last + 1]
            for i in sentence_starts(counts, target, [hn(w.word) for w in said]):
                before, after = said[i - 1], said[i]
                g0, g1, pause = sentence_gap(samples, self.sr, max(cut[0], (before.start + before.end) / 2),
                                             min(cut[1], after.end), peak_db(samples, self.sr, *cut))
                gaps.append((g0, g1))
                if not pause:
                    ratio = min(ratio, 0.99)  # try again; a fallback is split at its quietest point
                    heard += " [no pause between the sentences]"
            if len(gaps) < len(counts) - 1:
                ratio = min(ratio, 0.99)
                heard += " [sentence break not found]"
        return ratio, heard, dur, ok_dur, cut, raw, gaps

    def line(self, text: str, lang: str, headword: bool = False, seed_base: int = 1000, voice: str = ""):
        """Generate `text` until Whisper confirms it, in `voice` (a key of self.voices; default:
        the line's language). Returns (wav, gaps, tries, review):
        gaps are the pauses between its sentences in seconds of wav (see spread); review is
        None, or describes the fallback take used when no try passed."""
        def in_clip(gaps, cut):
            return [(a - max(0.0, cut[0]), b - max(0.0, cut[0])) for a, b in gaps]
        attempts = HEADWORD_ATTEMPTS if headword else ATTEMPTS
        spellings = headword_spellings(text, lang) if headword else [text]
        takes = []
        for i, (temp, cfg, exa) in enumerate(attempts, 1):
            self.torch.manual_seed(seed_base + i)
            self.tts.conds = self.voices[voice or lang]
            spoken = spellings[(i - 1) % len(spellings)]
            t = time.time()
            try:
                wav = self.tts.generate(spoken, language_id=lang, temperature=temp,
                                        cfg_weight=cfg, exaggeration=exa)
            finally:
                drop_leaked_hooks(self.attn)
            carrier = headword and lang in CARRIER and spoken.startswith(CARRIER[lang])
            ratio, heard, dur, ok_dur, cut, raw, gaps = self.check(
                wav, spoken if carrier else text, lang, keep_last=text if carrier else None,
                headword=text if headword else None,
                doubled=headword and spoken == f"{text}, {text}.")
            good = ratio >= MIN_RATIO and ok_dur
            self.log(f"  [{lang}] try {i} {spoken!r} t={temp} cfg={cfg} ex={exa}: {ratio:.2f} {dur:.1f}s "
                     f"{'OK' if good else 'RETRY'} heard {heard!r} cut {cut[0]:.2f}-{cut[1]:.2f}"
                     f" ({time.time() - t:.0f}s)")
            level = kind(lang, headword)
            if good:
                return self.tidy(wav, cut, level), in_clip(gaps, cut), i, None
            said = spoken
            if carrier and lang in SCORE_WITHOUT_CARRIER:
                said, raw = text, after_carrier(raw, lang)
            score = take_score(said, raw, ok_dur, flagged=any(f in heard for f in BAD_CUT),
                               respell=EN_SPELLING if lang == "en" else {})
            takes.append((score, i, spoken, wav.cpu(), cut, heard, ratio, gaps))
        score, i, spoken, wav, cut, heard, ratio, gaps = max(takes, key=lambda t: (t[0], -t[1]))
        self.log(f"  [{lang}] FALLBACK no try passed; using try {i} {spoken!r} heard {heard!r} "
                 f"score {score} cut {cut[0]:.2f}-{cut[1]:.2f}")
        review = {"lang": lang, "line": text, "try": i, "spoken": spoken, "heard": heard,
                  "ratio": round(ratio, 2), "score": list(score), "takes": takes}
        return self.tidy(wav, cut, level), in_clip(gaps, cut), len(attempts), review

    def stretch(self, wav, factor: float):
        """Play `wav` at `factor` of its speed, pitch unchanged (ffmpeg atempo)."""
        import torchaudio
        src, dst = self.tmp_dir / "_tempo_in.wav", self.tmp_dir / "_tempo_out.wav"
        torchaudio.save(str(src), wav, self.sr)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-filter:a",
                        f"atempo={factor}", "-ar", str(self.sr), str(dst)], check=True)
        out, _ = torchaudio.load(str(dst))
        src.unlink(missing_ok=True)
        dst.unlink(missing_ok=True)
        return out

    def spread(self, wav, gaps: list[tuple[float, float]], factor: float):
        """`wav` at tempo `factor`, with SENTENCE_PAUSE of silence at each of `gaps`. Each
        sentence is stretched on its own, so the silence comes out exact at any tempo."""
        torch = self.torch
        pieces, start = [], 0
        for a, b in gaps:
            keep = min((b - a) / 2, SENTENCE_KEEP)
            pieces.append(wav[..., start:int((a + keep) * self.sr)])
            start = int((b - keep) * self.sr)
            pieces.append(torch.zeros(1, int((SENTENCE_PAUSE - 2 * keep / factor) * self.sr)))
        pieces.append(wav[..., start:])
        for i in range(0, len(pieces), 2):  # the sentences; the silences stay as they are
            p = self.stretch(pieces[i], factor) if factor != 1.0 else pieces[i].clone()
            fade = min(int(0.01 * self.sr), p.shape[-1] // 4)
            if fade and len(pieces) > 1:
                ramp = torch.linspace(0, 1, fade)
                if i:
                    p[..., :fade] *= ramp
                if i < len(pieces) - 1:
                    p[..., -fade:] *= ramp.flip(0)
            pieces[i] = p
        return torch.cat(pieces, dim=-1)

    def save_takes(self, word: str, lang: str, takes: list) -> Path:
        """Keep a fallback line's takes (uncut) for listening: model or Whisper?"""
        import torchaudio
        d = self.log.dir / "rejected" / word
        d.mkdir(parents=True, exist_ok=True)
        for _, i, spoken, wav, *_ in takes:
            safe = re.sub(r"[^\wäöüßÄÖÜ ,.!?'-]+", "", spoken)[:60]
            torchaudio.save(str(d / f"{lang} try{i:02d} {safe}.wav"), wav, self.sr)
        return d

    def release(self) -> str:
        """Hand cached-but-unused GPU memory back to the driver, so another job on the same
        GPU can use it; PyTorch otherwise keeps every freed block reserved for this process.
        Returns a note on memory before the release, for the log."""
        cuda = self.torch.cuda
        if not cuda.is_available() or not str(self.device).startswith("cuda"):
            return ""
        note = (f"GPU alloc {cuda.memory_allocated() / 2**30:.2f} GB, "
                f"reserved {cuda.memory_reserved() / 2**30:.2f} GB, peak {cuda.max_memory_allocated() / 2**30:.2f} GB")
        cuda.empty_cache()
        cuda.reset_peak_memory_stats()
        return note

    def word(self, entry: Path, final: Path, seed_base: int = 1000,
             timings_dir: Path | None = None) -> tuple[list[int], list[dict]]:
        """Synthesize one entry into `final` atomically, and its line timings into
        `timings_dir` (tools/timings.py format, method "generator") just before. Returns
        tries per line and the fallback lines to review (their takes saved under
        rejected/<word>/)."""
        import torchaudio
        from tools import timings as T
        torch = self.torch
        clips, tries, reviews, parts = [], [], [], []
        slow = tempo(self.code, order_of(entry))
        data = json.loads(entry.read_text(encoding="utf-8"))
        loud = 10 ** (T.NOISE_DB / 20)  # speech starts and ends where timings.py's silences do
        for k, (lang, text) in enumerate(lines(data, self.code)):
            self.log(f" {text}")
            voice = "female" if k and lang == self.code and text in self.female else ""
            if voice:
                self.log(f"  [{lang}] {voice} voice")
            wav, gaps, n, review = self.line(text, lang, headword=k == 0, seed_base=seed_base, voice=voice)
            tries.append(n)
            if review:
                review["takes_dir"] = str(self.save_takes(entry.stem, lang, review.pop("takes")))
                review["line_no"] = k
                reviews.append(review)
            if lang == self.code:
                wav = self.spread(wav, gaps, slow)
            pause = torch.zeros(1, int(self.sr * recipe(PAUSE, self.code)[kind(lang, k == 0)]))
            a, b = loud_span(wav[0].tolist(), loud) or (0, wav.shape[-1])
            parts.append((wav.shape[-1], a, b, pause.shape[-1]))
            clips += [wav, pause]
        wav_path = self.tmp_dir / "_word.wav"
        torchaudio.save(str(wav_path), torch.cat(clips, dim=-1), self.sr)
        part = partial_path(final)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav_path), *FFMPEG_ENC,
                        "-f", "mp3", str(part)], check=True)
        if timings_dir is not None:  # before the mp3: a crash in between leaves no mp3, so it is redone
            note = T.write_generator(part, final, timings_dir, data, self.code, parts, self.sr)
            if note:
                self.log(f" timings: {note}")
        os.replace(part, final)  # atomic: "skip existing" never sees a truncated file
        wav_path.unlink(missing_ok=True)
        return tries, reviews


# ---------------------------------------------------------------- commands

def run(args) -> int:
    repo, paths, cfg = args.repo, args.paths, args.cfg
    entries_dir, audio_dir = paths.entries_dir, paths.audio_dir
    tdir = paths.json_dir / "timings"  # timings.timings_dir: written with each mp3
    folders = [(audio_dir, ".mp3"), (tdir, ".json")]
    if not voice_ref(cfg.code).exists():
        raise SystemExit(f"no voice reference {voice_ref(cfg.code)} for language '{cfg.code}'")
    female = load_voice_lines(paths.root / "female.txt")
    if female:
        if not voice_ref(cfg.code, "female").exists():
            raise SystemExit(f"{paths.root / 'female.txt'} lists lines but {voice_ref(cfg.code, 'female')} is missing")
        gone = missing_voice_lines(female, entries_dir, cfg.code)
        if gone:
            raise SystemExit(f"{paths.root / 'female.txt'}: no entry has these lines (edited?): {gone}")
    audio_dir.mkdir(parents=True, exist_ok=True)
    log = Log(args.log_dir)
    if args.push:
        check_push(repo)
    for stale in audio_dir.glob(".*.partial"):
        stale.unlink()
    lo, hi = parse_range(args.range)
    only = parse_entries(args.entries)
    if args.redo:
        for f in redo(entries_dir, audio_dir, only, tdir):
            log(f"REDO deleted {f.name}")
    todo = pending(entries_dir, audio_dir, lo, hi, only)
    log(f"RUN start: {len(todo)} pending in {lo}-{hi if hi < 10**9 else 'end'}"
        + (f", entries {sorted(only)}" if only is not None else "")
        + f"; repo {repo}; push={args.push}")
    if not todo:
        if args.push:  # still commit/push anything left uncommitted
            checkpoint(repo, folders, cfg.name.lower(), [], log)
        return 0
    # Two jobs share one GPU: fragment less, so less memory sits reserved (see Engine.release).
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    ensure_chatterbox_patched()
    earlier = failure_counts(args.log_dir / "failed.jsonl")
    eng = Engine(args.device, args.log_dir / "tmp", log, load_names(paths.names),
                 code=cfg.code, asr_backend=args.asr,
                 homophones=load_homophones(paths.homophones), respell=load_spelling(paths.spelling),
                 female=female)
    log(f"language {cfg.code}: {len(eng.names)} names, {len(eng.homophones)} homophone forms, "
        f"{len(eng.respell)} respellings, {len(female)} female-voice lines")
    batch: list[Path] = []
    unpushed = False
    errors = done = flagged = 0
    t_run = time.time()
    for entry in todo:
        final = audio_path(entry, audio_dir)
        mem = eng.release()  # after the previous word, errors included
        log(f"WORD {entry.stem}" + (f" ({mem} before release)" if mem else ""))
        t = time.time()
        try:
            seed_base = 1000 + 100 * earlier.get(entry.stem, 0)  # a rerun samples fresh takes
            if seed_base != 1000:
                log(f"WORD {entry.stem} rerun after {earlier[entry.stem]} failure(s): seeds from {seed_base}")
            tries, reviews = eng.word(entry, final, seed_base, tdir)
        except Exception as e:  # keep a days-long run alive; stop if it's systematic
            errors += 1
            log(f"WORD {entry.stem} ERROR {type(e).__name__}: {e}\n{traceback.format_exc()}")
            log.record("failed.jsonl", {"word": entry.stem, "error": f"{type(e).__name__}: {e}"})
            if errors >= MAX_CONSECUTIVE_ERRORS:
                log(f"RUN abort: {errors} unexpected errors in a row")
                break
            continue
        errors = 0
        done += 1
        secs = time.time() - t
        state = "review" if reviews else "ok"
        log(f"WORD {entry.stem} {state.upper()} {secs:.0f}s, {len(tries)} lines, {sum(tries)} attempts {tries}"
            + (f"; {len(reviews)} fallback line(s) logged for review" if reviews else ""))
        log.record("progress.jsonl", {"word": entry.stem, "status": state, "seconds": round(secs),
                                      "lines": len(tries), "attempts": sum(tries), "tries": tries})
        for r in reviews:
            log.record("review.jsonl", {"word": entry.stem, **r})
        flagged += bool(reviews)
        try:
            write_review_list(args.log_dir, audio_dir)
        except Exception as e:  # bookkeeping must never stop the run
            log(f"REVIEW.md not written: {type(e).__name__}: {e}")
        batch += [final, tdir / f"{final.stem}.json"]
        if args.push and len(batch) >= args.batch:
            unpushed = not checkpoint(repo, folders, cfg.name.lower(), batch, log)  # a failed push retries at the next one
            batch = []
    if args.push and (batch or unpushed):
        checkpoint(repo, folders, cfg.name.lower(), batch, log)
    log(f"RUN end: {done} written ({flagged} with fallback lines to review), {time.time() - t_run:.0f}s")
    return 1 if errors >= MAX_CONSECUTIVE_ERRORS else 0


def review_list(log_dir: Path, audio_dir: Path) -> str:
    """Markdown list of mp3s to listen to: words with fallback lines (review.jsonl) that
    have an mp3, minus words named in reviewed.txt (one '<5-digit> <form>' per line, the
    owner's already-heard words), plus words with an unexpected error and no mp3."""
    def rows(name):
        f = log_dir / name
        return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []
    seen = log_dir / "reviewed.txt"
    heard = {l.strip() for l in seen.read_text(encoding="utf-8").splitlines()} if seen.exists() else set()
    by_word: dict[str, list[dict]] = {}
    for r in rows("review.jsonl"):
        if r["word"] not in heard and is_done(audio_dir / f"{r['word']}.mp3"):
            by_word.setdefault(r["word"], []).append(r)
    out = ["# Audio files to check by ear", "",
           f"Updated {dt.datetime.now():%Y-%m-%d %H:%M}. Each line below never passed the Whisper",
           "check; the take with the fewest errors was used. Its other takes are in the",
           "listed folder. Add a word to reviewed.txt to drop it from this list.", ""]
    for w in sorted(by_word):
        out.append(f"- `{audio_dir / (w + '.mp3')}`")
        for r in sorted(by_word[w], key=lambda r: r["line_no"]):
            out.append(f"  - line {r['line_no']} [{r['lang']}] {r['line']!r}: Whisper heard {r['heard']!r}")
        out.append(f"  - takes: `{by_word[w][-1].get('takes_dir', '')}`")
    errs = {r["word"]: r for r in rows("failed.jsonl") if "error" in r}
    errs = {w: r for w, r in errs.items() if not is_done(audio_dir / f"{w}.mp3")}
    if errs:
        out += ["", "## No mp3 (unexpected error, rerun retries them)", ""]
        out += [f"- {w}: {r['error']}" for w, r in sorted(errs.items())]
    if not by_word and not errs:
        out.append("Nothing to check.")
    return "\n".join(out) + "\n"


def write_review_list(log_dir: Path, audio_dir: Path) -> None:
    tmp = log_dir / ".REVIEW.md.tmp"
    tmp.write_text(review_list(log_dir, audio_dir), encoding="utf-8")
    os.replace(tmp, log_dir / "REVIEW.md")


def status(args) -> int:
    paths = args.paths
    entries = sorted(paths.entries_dir.glob("*.json"))
    lo, hi = parse_range(args.range)
    only = parse_entries(args.entries)
    entries = [e for e in entries if lo <= order_of(e) <= hi and (only is None or order_of(e) in only)]
    left = pending(paths.entries_dir, paths.audio_dir, lo, hi, only)
    print(f"{len(entries) - len(left)}/{len(entries)} mp3s present in {paths.audio_dir}")
    prog = args.log_dir / "progress.jsonl"
    if prog.exists():
        rows = [json.loads(l) for l in prog.read_text(encoding="utf-8").splitlines() if l]
        ok = [r for r in rows if r["status"] in ("ok", "review")]
        if ok:
            avg = sum(r["seconds"] for r in ok) / len(ok)
            print(f"{len(ok)} words this log, avg {avg:.0f}s/word; ~{avg * len(left) / 3600:.1f} h left")
    rev = args.log_dir / "review.jsonl"
    if rev.exists():
        rows = [json.loads(l) for l in rev.read_text(encoding="utf-8").splitlines() if l]
        present = {e.stem for e in entries} - {e.stem for e in left}
        rows = [r for r in rows if r["word"] in present]
        print(f"{len(rows)} fallback line(s) to review (no try passed Whisper):")
        for r in rows:
            print(f"  {r['word']} line {r['line_no']}: {r['line']!r} -> heard {r['heard']!r} (try {r['try']})")
    fails = args.log_dir / "failed.jsonl"
    if fails.exists():
        present = {e.stem for e in entries} - {e.stem for e in left}
        rows = [json.loads(l) for l in fails.read_text(encoding="utf-8").splitlines() if l]
        latest = {r["word"]: r for r in rows if r["word"] not in present}
        rows = [latest[w] for w in sorted(latest)]
        print(f"{len(rows)} word(s) with a logged failure and no mp3 (latest reason):")
        for r in rows:
            print(f"  {r['word']}: {r.get('line') or r.get('error')}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "status", "check-push"):
        s = sub.add_parser(name)
        s.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
        s.add_argument("--repo", type=Path, required=True,
                       help="checkout of the language's output repo, e.g. ../TowerOfLLM-German")
        s.add_argument("--log-dir", type=Path)
        s.add_argument("--range", help="learning-order range, e.g. 1-100")
        s.add_argument("--entries", help="only these learning orders, comma-separated, e.g. 12,345")
        if name == "run":
            s.add_argument("--redo", action="store_true",
                           help="delete the --entries mp3s first and record them again "
                                "(after their text changed)")
            s.add_argument("--push", action="store_true", help="commit+push every --batch new mp3s")
            s.add_argument("--batch", type=int, default=BATCH)
            s.add_argument("--device", default=os.environ.get("DEVICE", "cpu"))
            s.add_argument("--asr", choices=["faster", "torch"], default="faster",
                           help="Whisper backend: faster-whisper on CPU, or openai-whisper on --device")
    args = p.parse_args(argv)
    if getattr(args, "redo", False) and not args.entries:
        p.error("--redo needs --entries (it deletes those mp3s)")
    args.repo = require_repo(args.repo, git_checkout=args.cmd != "status")
    args.paths = LanguagePaths(args.lang.resolve(), args.repo)
    args.cfg = load_config(args.paths.root)
    if args.log_dir is None:
        args.log_dir = args.repo.parent / f"{args.repo.name}-logs"
    if args.cmd == "check-push":
        check_push(args.repo)
        return 0
    if args.cmd == "status":
        return status(args)
    ensure_utf8()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
