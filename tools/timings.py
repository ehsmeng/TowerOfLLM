"""Per-line timings for the course mp3s: when each line of an entry's audio starts and ends.

An app highlights the line being spoken and plays one sentence on tap from these files.
One JSON file per mp3, in the course repo: json/timings/<NNNNN form>.json (same stem as
the mp3 and the entry), see `build_doc` for the format and `check_doc` for its rules.

New recordings get exact timings from tools/audio.py itself (method "generator"). This
module derives them for mp3s that already exist (method "silence"):

1. ffmpeg silencedetect finds the gaps (`silences`).
2. `align` picks the 1 + 2n gaps that end the lines (headword, then each target sentence
   and its English) by dynamic programming: as much gap length as possible, line lengths
   close to what their text predicts (RATES), the headword's gap early, the last gap at
   the end of the file. A target line with k sentences may hold up to k-1 more gaps (the
   SENTENCE_PAUSE audio.py puts between them since 2026-12-12). No solution, an
   implausible line length or a weak margin over the next best solution: nothing written.
3. Whisper hears each cut line on its own (`Verifier`, same model and matching as the
   audio run). A line that is not heard as its own text, and was not a fallback take in
   its audio run (--fallbacks: that run's review.jsonl files), holds the entry back.

Held-back entries go to <log dir>/review.jsonl and REVIEW.md, and `run` exits non-zero.

Usage (audio venv, which has Whisper; the pure parts import without torch):

    .venv/bin/python tools/timings.py run german --repo DIR [--range 1-250] [--entries 12,345]
        [--redo] [--push] [--device cuda --asr torch] [--log-dir D] [--fallbacks 'GLOB' ...]
    .venv/bin/python tools/timings.py check german --repo DIR       # hashes and structure only
    .venv/bin/python tools/timings.py rates german --repo DIR       # measure RATES from the data

Existing timings with a matching audio_sha256 are skipped; --redo rewrites them. Logs go
to DIR/../<name>-timings-logs/ unless --log-dir is given.
"""
from __future__ import annotations

import argparse
import difflib
import glob
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # run as a script from the audio venv: make `tools` importable
from tools import audio as A  # noqa: E402  (pure at import: torch only inside Engine)
from tools.repo import check_push, require_repo  # noqa: E402
from tools.schema import LanguagePaths, load_config  # noqa: E402

SCHEMA_VERSION = 1
NOISE_DB = -45.0          # silencedetect threshold; every language has the same TARGET_DBFS
MIN_SILENCE = 0.15        # shortest silence ffmpeg reports
CANDIDATE = 0.3           # shortest gap that may end a line
HEAD_MAX_START = 2.0      # the headword's gap starts before this
END_SLACK = 0.05          # the last gap ends this close to the end of the file
DUR_WEIGHT = 0.3          # cost per unit of |log(line length / expected)|
MIN_MARGIN = 0.15         # best minus next best solution (s of gap); below: not written
MIN_RATIO_LEN, MAX_RATIO_LEN = 1 / 3, 3.0   # plausible line length / expected
# Expected line length: (seconds, seconds per character) per kind, characters being the
# letters and digits of norm() (niqqud not counted), target lines at tempo 1.0. Fitted
# with `rates` (least squares over the files whose long gaps are unambiguous).
RATES = {
    "de": {"target": (0.165, 0.072), "en": (0.258, 0.0428)},   # 977/1000 files, 2026-12-19
    "fr": {"target": (0.194, 0.057), "en": (0.282, 0.0425)},   # 943/1000 files, 2026-12-19
    "he": {"target": (0.505, 0.0736), "en": (0.274, 0.0437)},  # 250/250 files, 2026-12-19
    "ko": {"target": (0.261, 0.1188), "en": (0.31, 0.0418)},   # 88/100 files, 2026-12-19
    "es": {"target": (0.183, 0.0596), "en": (0.256, 0.0447)},  # 231/250 files, 2026-12-19
}
DEFAULT_RATES = {"target": (0.25, 0.065), "en": (0.25, 0.05)}
SEGMENT_PAD = 0.1         # s of the gap kept on each side of a line Whisper hears
# Whisper on a cut clip mishears sounds the audio run accepted ("Er geht jetzt." heard "Wer
# geht jetzt?", German 1-250: 70 such lines). A misplaced boundary moves a whole stretch of
# speech between neighbouring lines instead, so a line passes as "near" when it is heard with
# at most NEAR_WORDS words more or fewer, characters at least NEAR_SIM alike, and no word of
# a neighbouring line that is not also in its own.
NEAR_SIM = 0.75
NEAR_WORDS = 1
BATCH = 50                # timings files per checkpoint


# ---------------------------------------------------------------- the format

@dataclass
class Line:
    kind: str                 # "head", "target" or "en"
    text: str                 # as spoken (audio.lines)
    lang: str
    sentence: int | None = None
    parts: int = 1            # sentences in a target line (audio.sentence_tokens)


def expected_lines(entry: dict, code: str) -> list[Line]:
    """The 1 + 2n lines of an entry's mp3, in playback order (audio.lines)."""
    out = []
    for k, (lang, text) in enumerate(A.lines(entry, code)):
        if k == 0:
            out.append(Line("head", text, lang))
        elif lang == code:
            out.append(Line("target", text, lang, (k - 1) // 2, max(1, len(A.sentence_tokens(text)))))
        else:
            out.append(Line("en", text, lang, (k - 1) // 2))
    return out


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def timings_dir(paths: LanguagePaths) -> Path:
    return paths.json_dir / "timings"


def timings_path(mp3: Path, tdir: Path) -> Path:
    """audio/00001 ich.mp3 -> json/timings/00001 ich.json"""
    return tdir / f"{mp3.stem}.json"


def build_doc(code: str, order: int, mp3_name: str, digest: str, duration: float, method: str,
              lines: list[Line], spans: list[tuple[float, float]]) -> dict:
    out = []
    for ln, (a, b) in zip(lines, spans):
        row = {"kind": ln.kind}
        if ln.sentence is not None:
            row["sentence"] = ln.sentence
        row.update(start=round(a, 3), end=round(b, 3))
        out.append(row)
    return {"schema_version": SCHEMA_VERSION, "language": code, "order": order,
            "audio": unicodedata.normalize("NFC", mp3_name), "audio_sha256": digest,
            "duration": round(duration, 3), "method": method, "lines": out}


def check_doc(doc: dict, lines: list[Line], digest: str | None = None,
              duration: float | None = None) -> list[str]:
    """Problems with a timings document against its entry's lines and its mp3's hash."""
    errs = []
    if doc.get("schema_version") != SCHEMA_VERSION:
        errs.append(f"schema_version {doc.get('schema_version')!r}")
    if doc.get("method") not in ("silence", "generator"):
        errs.append(f"method {doc.get('method')!r}")
    if digest is not None and doc.get("audio_sha256") != digest:
        errs.append("audio_sha256 does not match the mp3 (re-recorded? run timings again)")
    rows = doc.get("lines") or []
    if len(rows) != len(lines):
        errs.append(f"{len(rows)} lines, the entry has {len(lines)} (1 + 2n)")
        return errs
    dur = doc.get("duration", 0)
    if duration is not None and abs(dur - duration) > 0.01:
        errs.append(f"duration {dur} but the mp3 is {duration:.3f} s")
    prev = 0.0
    for i, (r, ln) in enumerate(zip(rows, lines)):
        if r.get("kind") != ln.kind or r.get("sentence") != ln.sentence:
            errs.append(f"line {i}: {r.get('kind')}/{r.get('sentence')}, expected {ln.kind}/{ln.sentence}")
        a, b = r.get("start"), r.get("end")
        if not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
            errs.append(f"line {i}: start/end missing")
            continue
        if a < prev or b <= a or b > dur + 1e-6:
            errs.append(f"line {i}: {a}-{b} not after {prev} and inside 0-{dur}")
        prev = b
    return errs


def dumps(doc: dict) -> str:
    """JSON with one line per object in "lines", so a diff shows which line moved."""
    head = {k: v for k, v in doc.items() if k != "lines"}
    body = json.dumps(head, ensure_ascii=False, indent=1)[:-2]
    rows = ",\n".join("  " + json.dumps(r, ensure_ascii=False) for r in doc["lines"])
    return f'{body},\n "lines": [\n{rows}\n ]\n}}\n'


def write_doc(doc: dict, path: Path) -> None:
    """Atomic write, UTF-8, NFC (the hidden .partial is never picked up by a checkpoint)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.partial")
    text = unicodedata.normalize("NFC", dumps(doc))
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


# ---------------------------------------------------------------- silences

def parse_silences(stderr: str) -> list[tuple[float, float]]:
    """(start, end) from ffmpeg silencedetect output. A silence running to the end of the
    stream has no silence_end before ffmpeg 7; then the caller closes it at the duration."""
    out, start = [], None
    for m in re.finditer(r"silence_(start|end): (-?[\d.]+)", stderr):
        t = max(0.0, float(m.group(2)))
        if m.group(1) == "start":
            start = t
        elif start is not None:
            out.append((start, t))
            start = None
    if start is not None:
        out.append((start, math.inf))
    return out


def duration_of(mp3: Path) -> float:
    """Decoded length in seconds (ffmpeg drops the encoder delay via the LAME header, so this
    and the silences are on the same timeline as the wav audio.py encoded)."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=duration", "-of", "default=nw=1:nk=1", str(mp3)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def silences(mp3: Path, noise_db: float = NOISE_DB, min_d: float = MIN_SILENCE) -> tuple[list, float]:
    """Silences of at least `min_d` s below `noise_db`, and the mp3's duration."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(mp3), "-af",
                        f"silencedetect=noise={noise_db}dB:d={min_d}", "-f", "null", "-"],
                       capture_output=True, text=True, check=True)
    dur = duration_of(mp3)
    return [(a, min(b, dur)) for a, b in parse_silences(r.stderr)], dur


# ---------------------------------------------------------------- alignment

def chars(text: str) -> int:
    return max(1, len("".join(A.norm(A.strip_marks(text)))))


def expected_seconds(ln: Line, rates: dict, slow: float) -> float:
    base, per = rates[ln.kind if ln.kind != "head" else "target"]
    s = base + chars(ln.text) * per
    return s / slow if ln.kind == "target" else s


@dataclass
class Alignment:
    spans: list[tuple[float, float]]       # (start, end) per line
    gaps: list[int]                        # chosen gap indices
    score: float
    margin: float                          # best minus best with any one chosen gap forbidden
    ratios: list[float] = field(default_factory=list)   # line length / expected (head: 1.0)
    inner: list[int] = field(default_factory=list)      # gaps absorbed per line (sentence pauses)


class AlignError(Exception):
    pass


def _speech(dur: float, absorbed: list[float], ln: Line) -> float:
    """A line's speech length: its sentence pauses (the k-1 longest absorbed gaps) taken out."""
    if ln.kind == "target" and ln.parts > 1 and absorbed:
        dur -= sum(sorted(absorbed, reverse=True)[:ln.parts - 1])
    return max(dur, 0.01)


def _solve(cands: list[tuple[float, float]], onset: float, duration: float, lines: list[Line],
           exp: list[float], banned: int | None = None) -> tuple[float, list[int]] | None:
    """Best choice of len(lines) gap indices; None if there is none."""
    L, G = len(lines), len(cands)
    neg = -math.inf
    best = [[neg] * G for _ in range(L)]
    back = [[-1] * G for _ in range(L)]
    for j, (a, b) in enumerate(cands):
        if j != banned and a <= HEAD_MAX_START and a - onset >= 0.05:
            best[0][j] = b - a
    for i in range(1, L):
        ln = lines[i]
        for j in range(i, G):
            if j == banned:
                continue
            a, b = cands[j]
            if i == L - 1 and b < duration - END_SLACK:
                continue
            for p in range(i - 1, j):
                if best[i - 1][p] == neg:
                    continue
                start = cands[p][1]
                absorbed = [y - x for x, y in cands[p + 1:j]]
                speech = _speech(a - start, absorbed, ln)
                s = best[i - 1][p] + (b - a) - DUR_WEIGHT * abs(math.log(speech / exp[i]))
                if s > best[i][j]:
                    best[i][j], back[i][j] = s, p
    j = max(range(G), key=lambda k: best[L - 1][k], default=None)
    if j is None or best[L - 1][j] == neg:
        return None
    path = [j]
    for i in range(L - 1, 0, -1):
        path.append(back[i][path[-1]])
    return best[L - 1][j], path[::-1]


def align(gaps: list[tuple[float, float]], duration: float, lines: list[Line], rates: dict,
          slow: float = 1.0) -> Alignment:
    """Line spans from the silences of one mp3. Raises AlignError when it would be a guess."""
    onset = 0.0
    if gaps and gaps[0][0] <= 0.01:  # the file starts quiet: the headword starts after it
        onset = gaps[0][1]
        gaps = gaps[1:]
    cands = [g for g in gaps if g[1] - g[0] >= CANDIDATE]
    exp = [expected_seconds(ln, rates, slow) for ln in lines]
    got = _solve(cands, onset, duration, lines, exp)
    if got is None:
        raise AlignError(f"no {len(lines)}-line solution in {len(cands)} gaps")
    score, path = got
    margin = math.inf
    for j in path:
        alt = _solve(cands, onset, duration, lines, exp, banned=j)
        if alt is not None:
            margin = min(margin, score - alt[0])
    spans, ratios, inner = [], [], []
    start = onset
    for i, j in enumerate(path):
        spans.append((start, cands[j][0]))
        prev = path[i - 1] if i else -1
        absorbed = [y - x for x, y in cands[prev + 1:j]] if i else []
        inner.append(len(absorbed))
        ratios.append(1.0 if i == 0 else _speech(cands[j][0] - start, absorbed, lines[i]) / exp[i])
        start = cands[j][1]
    al = Alignment(spans, path, score, margin, ratios, inner)
    bad = [i for i, r in enumerate(ratios) if not MIN_RATIO_LEN <= r <= MAX_RATIO_LEN]
    if bad:
        raise AlignError("implausible line length: " + ", ".join(
            f"line {i} {spans[i][1] - spans[i][0]:.2f}s ({ratios[i]:.2f}x expected)" for i in bad))
    if margin < MIN_MARGIN:
        raise AlignError(f"weak margin {margin:.3f} < {MIN_MARGIN}")
    return al


def obvious_spans(gaps: list[tuple[float, float]], duration: float, lines: list[Line],
                  long_gap: float = 0.45) -> list[tuple[float, float]] | None:
    """Spans when the gaps of at least `long_gap` s are exactly one per line: the files
    `rates` measures from, whatever the rates are."""
    onset = gaps[0][1] if gaps and gaps[0][0] <= 0.01 else 0.0
    long = [g for g in gaps if g[1] - g[0] >= long_gap and g[0] > 0.01]
    if len(long) != len(lines) or long[-1][1] < duration - END_SLACK or long[0][0] > HEAD_MAX_START:
        return None
    starts = [onset] + [g[1] for g in long[:-1]]
    return [(a, g[0]) for a, g in zip(starts, long)]


def measure_rates(samples: list[tuple[str, int, float]]) -> dict:
    """(seconds, seconds per character) per kind, least squares over (kind, chars, seconds at
    tempo 1.0)."""
    out = {}
    for k in ("target", "en"):
        pts = [(c, s) for kind, c, s in samples if kind == k]
        if len(pts) >= 2 and len({c for c, _ in pts}) >= 2:
            fit = statistics.linear_regression([c for c, _ in pts], [s for _, s in pts])
            out[k] = (round(max(fit.intercept, 0.0), 3), round(fit.slope, 4))
    return out


# ---------------------------------------------------------------- generator (audio.py)

CROSS_CHECK = 0.1         # s a silence-derived boundary may differ from the generator's


def generator_spans(parts: list[tuple[int, int, int, int]], sr: int) -> list[tuple[float, float]]:
    """Line spans in seconds from audio.py's clips: (clip samples, first loud sample, last
    loud sample + 1, pause samples after it) per line, in order. ffmpeg's decoder drops
    libmp3lame's encoder delay (LAME header), so the mp3 has the wav's timeline."""
    out, pos = [], 0
    for n, a, b, pause in parts:
        out.append(((pos + a) / sr, (pos + b) / sr))
        pos += n + pause
    return out


def compare(spans: list[tuple[float, float]], other: list[tuple[float, float]]) -> float:
    """Largest difference between two span lists' boundaries, in seconds."""
    return max(abs(x - y) for s, o in zip(spans, other) for x, y in zip(s, o))


def write_generator(mp3: Path, final: Path, tdir: Path, entry: dict, code: str,
                    parts: list[tuple[int, int, int, int]], sr: int) -> str:
    """Write the generator timings of `mp3` (about to become `final`) and cross-check them
    with the silence alignment. Returns a note for the log ("" when they agree); the
    generator values are written either way."""
    lines = expected_lines(entry, code)
    spans = generator_spans(parts, sr)
    dur = duration_of(mp3)
    spans = [(max(0.0, a), min(b, dur)) for a, b in spans]
    doc = build_doc(code, entry["order"], final.name, sha256(mp3), dur, "generator", lines, spans)
    errs = check_doc(doc, lines, duration=dur)
    if errs:
        raise RuntimeError(f"generator timings for {final.name}: {errs}")
    write_doc(doc, timings_path(final, tdir))
    try:
        gaps, _ = silences(mp3)
        al = align(gaps, dur, lines, rates_for(code), A.tempo(code, entry["order"]))
    except AlignError as e:
        return f"silence cross-check found no alignment ({e})"
    off = compare(spans, al.spans)
    return f"silence cross-check differs by up to {off:.3f} s" if off > CROSS_CHECK else ""


# ---------------------------------------------------------------- Whisper

def load_fallbacks(patterns: list[str]) -> set[tuple[str, str]]:
    """(word stem, line text) of every fallback take in the given review.jsonl files."""
    out = set()
    for pat in patterns:
        files = sorted(glob.glob(os.path.expanduser(pat))) or ([pat] if Path(pat).exists() else [])
        if not files:
            raise SystemExit(f"--fallbacks {pat}: no such file")
        for f in files:
            for row in Path(f).read_text(encoding="utf-8").splitlines():
                if row.strip():
                    r = json.loads(row)
                    out.add((r["word"], r["line"]))
    return out


@dataclass
class Matcher:
    """The audio run's matching of heard text to a line (Engine.check, without the cut logic)."""
    code: str
    names: set = frozenset()
    homophones: dict = field(default_factory=dict)
    respell: dict = field(default_factory=dict)

    def tokens(self, ln: Line, heard: str) -> tuple[list[str], list[str]]:
        """(the line's tokens, the heard tokens) as audio.py compares them."""
        lang = ln.lang
        respell = self.respell if lang == self.code else A.EN_SPELLING if lang == "en" else {}
        target = [A.EN_SPELLING.get(t, t) for t in A.norm(ln.text)] if lang == "en" else A.norm(ln.text)
        toks = [respell.get(t, t) for t in A.norm(A.spell_symbols(heard, lang))]
        return target, A.spell_numbers(toks, lang, target)

    def verdict(self, ln: Line, heard: str, neighbours: list[Line] = ()) -> tuple[str, float]:
        """("exact" | "near" | "fail", character similarity) of a cut line as heard."""
        if self.ratio(ln, heard) >= A.MIN_RATIO:
            return "exact", 1.0
        target, toks = self.tokens(ln, heard)
        sim = difflib.SequenceMatcher(None, " ".join(target), " ".join(toks)).ratio()
        others = {t for n in neighbours for t in self.tokens(n, "")[0]} - set(target)
        if (abs(len(toks) - len(target)) <= NEAR_WORDS and sim >= NEAR_SIM
                and not others.intersection(toks)):
            return "near", sim
        return "fail", sim

    def ratio(self, ln: Line, heard: str) -> float:
        lang = ln.lang
        respell = self.respell if lang == self.code else A.EN_SPELLING if lang == "en" else {}
        target = [A.EN_SPELLING.get(t, t) for t in A.norm(ln.text)] if lang == "en" else A.norm(ln.text)
        head = "".join(A.norm(ln.text)) if ln.kind == "head" else None
        alts = self.homophones.get(head, ()) if head else ()
        toks = [respell.get(t, t) for t in A.norm(A.spell_symbols(heard, lang))]
        toks = A.spell_numbers(toks, lang, target)
        if lang == "ko":
            toks = [A.korean_yeyo(t, target) for t in toks]
        toks = [head if t in alts else t for t in toks]
        r = A.match_ratio(target, toks, self.names)
        if (r < 1.0 and lang == self.code and self.homophones
                and A.same_sounding(ln.text, heard, self.homophones, self.respell, self.names)):
            r = 1.0
        return r


class Verifier:
    """Whisper on the GPU (or CPU), loaded once; hears one cut line at a time."""

    def __init__(self, code: str, device: str, backend: str):
        self.code, self.backend = code, backend
        self.model_name = A.WHISPER_MODEL.get(code, "small")
        if backend == "torch":
            import whisper
            self.asr = whisper.load_model(self.model_name, device=device)
        else:
            from faster_whisper import WhisperModel
            self.asr = WhisperModel(self.model_name, device="cpu", compute_type="int8")

    def load(self, mp3: Path):
        import whisper  # both backends: whisper.load_audio is plain ffmpeg to 16 kHz float32
        return whisper.load_audio(str(mp3))

    def hear(self, audio, a: float, b: float, lang: str) -> str:
        import numpy as np
        sr = 16000
        clip = audio[int(a * sr):int(b * sr)]
        clip = np.concatenate([np.zeros(int(A.WHISPER_LEAD * sr), dtype=np.float32), clip])
        if self.backend == "torch":
            r = self.asr.transcribe(clip, language=lang, beam_size=5, fp16=False,
                                    condition_on_previous_text=False)
            return r["text"].strip()
        segs, _ = self.asr.transcribe(clip, language=lang, beam_size=5)
        return "".join(s.text for s in segs).strip()


def segment_bounds(spans: list[tuple[float, float]], duration: float) -> list[tuple[float, float]]:
    """Each line with up to SEGMENT_PAD of its gaps, never past the middle of a gap."""
    out = []
    for i, (a, b) in enumerate(spans):
        lo = a - SEGMENT_PAD if i == 0 else max(a - SEGMENT_PAD, (spans[i - 1][1] + a) / 2)
        hi = b + SEGMENT_PAD if i == len(spans) - 1 else min(b + SEGMENT_PAD, (b + spans[i + 1][0]) / 2)
        out.append((max(0.0, lo), min(duration, hi)))
    return out


# ---------------------------------------------------------------- commands

class Log(A.Log):
    pass


def entries_in(paths: LanguagePaths, lo: int, hi: int, only: set[int] | None) -> list[Path]:
    return [e for e in sorted(paths.entries_dir.glob("*.json"))
            if lo <= A.order_of(e) <= hi and (only is None or A.order_of(e) in only)]


def rates_for(code: str) -> dict:
    return RATES.get(code, DEFAULT_RATES)


def derive(entry: Path, mp3: Path, code: str, rates: dict) -> tuple[list[Line], Alignment, float]:
    """Lines and their alignment for one existing mp3 (AlignError if it would be a guess)."""
    lines = expected_lines(json.loads(entry.read_text(encoding="utf-8")), code)
    gaps, dur = silences(mp3)
    return lines, align(gaps, dur, lines, rates, A.tempo(code, A.order_of(entry))), dur


def run(args) -> int:
    paths, cfg, code = args.paths, args.cfg, args.cfg.code
    tdir = timings_dir(paths)
    log = Log(args.log_dir)
    if args.push:
        check_push(args.repo)
    lo, hi = A.parse_range(args.range)
    only = A.parse_entries(args.entries)
    rates = rates_for(code)
    fallbacks = load_fallbacks(args.fallbacks or [])
    todo = []
    for e in entries_in(paths, lo, hi, only):
        mp3 = A.audio_path(e, paths.audio_dir)
        if not mp3.exists():
            continue
        t = timings_path(mp3, tdir)
        if not args.redo and t.exists():
            try:
                if json.loads(t.read_text(encoding="utf-8")).get("audio_sha256") == sha256(mp3):
                    continue
            except ValueError:
                pass
        todo.append(e)
    log(f"TIMINGS start: {len(todo)} to do in {lo}-{hi if hi < 10**9 else 'end'}; rates {rates}; "
        f"{len(fallbacks)} known fallback lines; repo {args.repo}; push={args.push}")
    if not todo:
        return 0
    m = Matcher(code, A.load_names(paths.names), A.load_homophones(paths.homophones),
                A.load_spelling(paths.spelling))
    ver = Verifier(code, args.device, args.asr)
    log(f"whisper {ver.model_name} on {args.device} ({args.asr})")
    batch, held, unpushed = [], 0, False
    t_run = time.time()
    for e in todo:
        t0 = time.time()
        mp3 = A.audio_path(e, paths.audio_dir)
        try:
            lines, al, dur = derive(e, mp3, code, rates)
        except AlignError as err:
            held += 1
            log(f"WORD {e.stem} HELD alignment: {err}")
            log.record("review.jsonl", {"word": e.stem, "reason": "alignment", "detail": str(err)})
            log.record("progress.jsonl", {"word": e.stem, "status": "held", "reason": "alignment",
                                          "seconds": round(time.time() - t0, 1)})
            continue
        audio = ver.load(mp3)
        fails, expected, near = [], [], 0
        bounds = segment_bounds(al.spans, dur)
        for i, (ln, (a, b)) in enumerate(zip(lines, bounds)):
            h = ver.hear(audio, a, b, ln.lang)
            v, sim = m.verdict(ln, h, lines[max(0, i - 1):i] + lines[i + 1:i + 2])
            if ln.kind == "head" and v != "exact" and len(lines) > 1:
                # Whisper cannot judge a bare short word ("hat" heard "Hutt"): hear it with the
                # first sentence, across the 1.5 s pause no alignment can misplace.
                h = ver.hear(audio, a, bounds[1][1], ln.lang)
                joint = Line("target", f"{ln.text}. {lines[1].text}", ln.lang)
                v, sim = m.verdict(joint, h, lines[2:3])
            near += v == "near"
            if v == "fail":
                row = {"line": i, "kind": ln.kind, "text": ln.text, "heard": h, "sim": round(sim, 2),
                       "span": [round(x, 3) for x in al.spans[i]]}
                (expected if (e.stem, ln.text) in fallbacks else fails).append(row)
        secs = time.time() - t0
        rec = {"word": e.stem, "seconds": round(secs, 1), "lines": len(lines),
               "margin": round(al.margin, 3) if al.margin != math.inf else None,
               "inner": sum(al.inner[1:]), "near": near, "fallback_lines": len(expected)}
        if fails:
            held += 1
            log(f"WORD {e.stem} HELD whisper: " + "; ".join(
                f"line {f['line']} {f['text']!r} heard {f['heard']!r}" for f in fails))
            log.record("review.jsonl", {"word": e.stem, "reason": "whisper", "fails": fails,
                                        "expected": expected, "spans": al.spans})
            log.record("progress.jsonl", {**rec, "status": "held", "reason": "whisper"})
            continue
        doc = build_doc(code, A.order_of(e), mp3.name, sha256(mp3), dur, "silence", lines, al.spans)
        errs = check_doc(doc, lines, duration=dur)
        if errs:  # cannot happen after align(); never write a broken file
            raise RuntimeError(f"{e.stem}: {errs}")
        out = timings_path(mp3, tdir)
        write_doc(doc, out)
        log(f"WORD {e.stem} OK {secs:.1f}s margin {rec['margin']} inner {rec['inner']} near {near}"
            + (f", {len(expected)} known fallback line(s) as before" if expected else ""))
        log.record("progress.jsonl", {**rec, "status": "ok"})
        batch.append(out)
        if args.push and len(batch) >= args.batch:
            unpushed = not checkpoint(args.repo, paths, cfg.name.lower(), batch, log)
            batch = []
    if args.push and (batch or unpushed):
        checkpoint(args.repo, paths, cfg.name.lower(), batch, log)
    write_review(args.log_dir)
    log(f"TIMINGS end: {len(todo) - held} written, {held} held for review, {time.time() - t_run:.0f}s")
    return 1 if held else 0


def checkpoint(repo: Path, paths: LanguagePaths, name: str, files: list[Path], log) -> bool:
    return A.checkpoint(repo, [(timings_dir(paths), ".json")], name, files, log, title="Timings",
                        note="Derived by tools/timings.py from the silences, Whisper-checked.")


def write_review(log_dir: Path) -> None:
    """REVIEW.md: the held entries of this log dir (latest record per word)."""
    f = log_dir / "review.jsonl"
    if not f.exists():
        return
    rows = {}
    for row in f.read_text(encoding="utf-8").splitlines():
        if row.strip():
            r = json.loads(row)
            rows[r["word"]] = r
    out = ["# Timings held for review", ""]
    for w in sorted(rows):
        r = rows[w]
        if r["reason"] == "alignment":
            out.append(f"- **{w}**: alignment, {r['detail']}")
        else:
            out.append(f"- **{w}**: Whisper")
            for x in r["fails"]:
                out.append(f"  - line {x['line']} ({x['kind']}, {x['span'][0]:.2f}-{x['span'][1]:.2f} s) "
                           f"{x['text']!r} heard {x['heard']!r}")
    (log_dir / "REVIEW.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def check(args) -> int:
    paths, code = args.paths, args.cfg.code
    tdir = timings_dir(paths)
    lo, hi = A.parse_range(args.range)
    problems, ok, missing = [], 0, 0
    stems = set()
    for e in entries_in(paths, lo, hi, A.parse_entries(args.entries)):
        mp3 = A.audio_path(e, paths.audio_dir)
        if not mp3.exists():
            continue
        stems.add(mp3.stem)
        t = timings_path(mp3, tdir)
        if not t.exists():
            missing += 1
            continue
        lines = expected_lines(json.loads(e.read_text(encoding="utf-8")), code)
        errs = check_doc(json.loads(t.read_text(encoding="utf-8")), lines, sha256(mp3), duration_of(mp3))
        if errs:
            problems.append(f"{t.name}: " + "; ".join(errs))
        else:
            ok += 1
    if tdir.exists() and args.range is None and args.entries is None:
        problems += [f"{t.name}: no mp3" for t in sorted(tdir.glob("*.json")) if t.stem not in stems]
    print(f"{ok} timings OK, {missing} mp3s without timings, {len(problems)} problem(s)")
    for p in problems:
        print(f"  {p}")
    return 1 if problems else 0


def rates(args) -> int:
    """Measure seconds per character from the files whose long gaps are unambiguous."""
    paths, code = args.paths, args.cfg.code
    lo, hi = A.parse_range(args.range)
    samples, used, n = [], 0, 0
    for e in entries_in(paths, lo, hi, A.parse_entries(args.entries)):
        mp3 = A.audio_path(e, paths.audio_dir)
        if not mp3.exists():
            continue
        n += 1
        lines = expected_lines(json.loads(e.read_text(encoding="utf-8")), code)
        gaps, dur = silences(mp3)
        spans = obvious_spans(gaps, dur, lines)
        if spans is None:
            continue
        used += 1
        slow = A.tempo(code, A.order_of(e))
        for ln, (a, b) in zip(lines[1:], spans[1:]):
            if ln.kind == "en" or ln.parts == 1:
                samples.append((ln.kind, chars(ln.text), (b - a) * (slow if ln.kind == "target" else 1)))
    print(f"{used}/{n} files unambiguous; rates {measure_rates(samples)} (in RATES: {RATES.get(code)})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("run", "check", "rates"):
        s = sub.add_parser(name)
        s.add_argument("lang", type=Path, help="language input directory in this hub, e.g. german")
        s.add_argument("--repo", type=Path, required=True)
        s.add_argument("--range", help="learning-order range, e.g. 1-250")
        s.add_argument("--entries", help="only these learning orders, comma-separated")
        if name == "run":
            s.add_argument("--log-dir", type=Path)
            s.add_argument("--redo", action="store_true", help="rewrite existing timings")
            s.add_argument("--push", action="store_true", help=f"commit+push every --batch files")
            s.add_argument("--batch", type=int, default=BATCH)
            s.add_argument("--device", default=os.environ.get("DEVICE", "cpu"))
            s.add_argument("--asr", choices=["faster", "torch"], default="faster")
            s.add_argument("--fallbacks", action="append",
                           help="review.jsonl of the audio run(s), glob allowed; repeatable")
    args = p.parse_args(argv)
    args.repo = require_repo(args.repo, git_checkout=args.cmd == "run" and args.push)
    args.paths = LanguagePaths(args.lang.resolve(), args.repo)
    args.cfg = load_config(args.paths.root)
    if args.cmd == "check":
        return check(args)
    if args.cmd == "rates":
        return rates(args)
    if args.log_dir is None:
        args.log_dir = args.repo.parent / f"{args.repo.name}-timings-logs"
    A.ensure_utf8()
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
