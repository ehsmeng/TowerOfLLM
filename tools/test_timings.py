"""Tests for tools/timings.py and the timings audio.py writes. Run: python -m unittest tools.test_timings

Needs ffmpeg (synthetic tones, encoded like audio.py does); no torch or Whisper.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools import audio as A
from tools import timings as T
from tools.schema import LanguagePaths

FIXTURE = Path(__file__).resolve().parent / "testdata" / "timings"   # one real German mp3
HAVE_FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")
SR = 24000


def entry(sentences: list[tuple[str, str]], form: str = "ja", order: int = 11) -> dict:
    return {"order": order, "form": form,
            "meanings": [{"sentences": [{"text": t, "en": e} for t, e in sentences]}]}


def tones(path: Path, segments: list[tuple[float, float]], total: float) -> None:
    """An mp3 (audio.FFMPEG_ENC) with a 440 Hz tone in each (start, end) and silence elsewhere."""
    on = "+".join(f"between(t,{a},{b})" for a, b in segments)
    wav = path.with_suffix(".wav")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"aevalsrc='({on})*0.3*sin(2*PI*440*t)':s={SR}:d={total}", str(wav)], check=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(wav), *A.FFMPEG_ENC, "-f", "mp3",
                    str(path)], check=True)
    wav.unlink()


def layout(e: dict, code: str = "de", inner: float = A.SENTENCE_PAUSE) -> tuple[list, float]:
    """Line spans as audio.py lays them out: lengths from the rates, PAUSE after each line,
    `inner` s between the sentences of a target line. Returns (spans, total)."""
    pause = A.recipe(A.PAUSE, code)
    t, spans, segments = 0.2, [], []
    for ln in T.expected_lines(e, code):
        n = T.expected_seconds(ln, T.rates_for(code), A.tempo(code, e["order"]))
        start = t
        if ln.parts > 1:
            share = n / ln.parts
            for _ in range(ln.parts):
                segments.append((t, t + share))
                t += share + inner
            t -= inner
        else:
            segments.append((t, t + n))
            t += n
        spans.append((start, t))
        t += pause[A.kind(ln.lang, ln.kind == "head")]
    return spans, segments, t


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class Silences(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)

    def derive(self, e: dict, code: str = "de"):
        spans, segments, total = layout(e, code)
        mp3 = self.dir / "x.mp3"
        tones(mp3, segments, total)
        lines = T.expected_lines(e, code)
        gaps, dur = T.silences(mp3)
        return spans, T.align(gaps, dur, lines, T.rates_for(code), A.tempo(code, e["order"])), lines

    def test_exact_boundaries(self):
        e = entry([("Ja, ich bin hier.", "Yes, I'm here."), ("Ja.", "Yes."),
                   ("Ist das gut? Ja, das ist gut.", "Is that good? Yes, that's good.")])
        spans, al, lines = self.derive(e)
        self.assertEqual(len(al.spans), 7)
        for (a, b), (x, y) in zip(spans, al.spans):
            self.assertAlmostEqual(a, x, delta=0.03)
            self.assertAlmostEqual(b, y, delta=0.03)
        self.assertEqual(al.inner, [0, 0, 0, 0, 0, 1, 0])   # the sentence pause stays inside its line

    def test_slowed_language(self):
        e = entry([("Oui, je suis là.", "Yes, I'm here."), ("Non.", "No.")], form="oui", order=5)
        spans, al, _ = self.derive(e, "fr")
        self.assertLess(T.compare(spans, al.spans), 0.03)

    def test_no_solution_is_an_error(self):
        e = entry([("Ja, ich bin hier.", "Yes, I'm here.")])
        mp3 = self.dir / "x.mp3"
        tones(mp3, [(0.2, 0.6), (2.1, 4.0)], 5.0)   # one gap short of 1 + 2n
        gaps, dur = T.silences(mp3)
        with self.assertRaises(T.AlignError):
            T.align(gaps, dur, T.expected_lines(e, "de"), T.rates_for("de"))

    def test_ambiguous_is_an_error(self):
        # Two equal gaps where one line ends: either choice is a guess.
        e = entry([("Das ist gut.", "That is good.")])
        lines = T.expected_lines(e, "de")
        gaps = [(0.5, 2.0), (2.9, 3.4), (3.9, 4.4), (5.3, 6.2)]
        with self.assertRaises(T.AlignError) as cm:
            T.align(gaps, 6.2, lines, T.rates_for("de"))
        self.assertIn("margin", str(cm.exception))

    def test_write_generator(self):
        e = entry([("Ja, ich bin hier.", "Yes, I'm here.")])
        spans, segments, total = layout(e)
        mp3 = self.dir / ".00011 ja.mp3.partial"
        tones(mp3, segments, total)
        parts, pos = [], 0
        for i, (a, b) in enumerate(spans):
            end = spans[i + 1][0] if i + 1 < len(spans) else total
            n = round((end - pos) * SR)
            parts.append((n, round((a - pos) * SR), round((b - pos) * SR), 0))
            pos += n / SR
        tdir = self.dir / "timings"
        note = T.write_generator(mp3, self.dir / "00011 ja.mp3", tdir, e, "de", parts, SR)
        self.assertEqual(note, "")
        doc = json.loads((tdir / "00011 ja.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["method"], "generator")
        self.assertEqual(doc["audio"], "00011 ja.mp3")
        self.assertEqual((doc["schema_version"], [r["text"] for r in doc["lines"]]),
                         (2, ["ja", "Ja, ich bin hier.", "Yes, I'm here."]))
        self.assertEqual(T.check_doc(doc, T.expected_lines(e, "de"), T.sha256(mp3), T.duration_of(mp3)), [])


class Format(unittest.TestCase):
    E = entry([("Ja.", "Yes."), ("Ja, gut.", "Yes, good.")])

    def doc(self):
        lines = T.expected_lines(self.E, "de")
        spans = [(0.0, 0.4), (1.9, 2.3), (2.8, 3.2), (4.1, 4.8), (5.3, 5.9)]
        return T.build_doc("de", 11, "00011 ja.mp3", "ab" * 32, 6.8, "silence", lines, spans), lines

    def test_shape(self):
        doc, lines = self.doc()
        self.assertEqual([(r["kind"], r.get("sentence")) for r in doc["lines"]],
                         [("head", None), ("target", 0), ("en", 0), ("target", 1), ("en", 1)])
        self.assertEqual(T.check_doc(doc, lines, "ab" * 32, 6.8), [])

    def test_hash_mismatch(self):
        doc, lines = self.doc()
        self.assertIn("audio_sha256", T.check_doc(doc, lines, "cd" * 32)[0])

    def test_wrong_line_count(self):
        doc, lines = self.doc()
        doc["lines"].pop()
        self.assertIn("1 + 2n", T.check_doc(doc, lines)[0])

    def test_overlap_and_outside(self):
        doc, lines = self.doc()
        doc["lines"][2]["start"] = 2.0
        doc["lines"][4]["end"] = 7.0
        errs = T.check_doc(doc, lines)
        self.assertEqual(len(errs), 2)

    def test_records_the_text(self):
        doc, _ = self.doc()
        self.assertEqual(doc["schema_version"], 2)
        self.assertEqual([r["text"] for r in doc["lines"]], ["ja", "Ja.", "Yes.", "Ja, gut.", "Yes, good."])

    def test_v1_is_an_error(self):
        doc, lines = self.doc()
        doc["schema_version"] = 1
        self.assertEqual(T.check_doc(doc, lines), ["schema_version 1"])

    def test_edited_entry(self):
        doc, _ = self.doc()
        for form, sentences, bad in [
                ("ja", [("Ja!", "Yes."), ("Ja, gut.", "Yes, good.")], ["line 1 (target)"]),
                ("ja", [("Ja.", "Yes."), ("Ja, gut.", "Yes, fine.")], ["line 4 (en)"]),
                ("Ja", [("Ja.", "Yes."), ("Ja, gut.", "Yes, good.")], ["line 0 (head)"]),
                ("ja", [("Ja, gut.", "Yes, good."), ("Ja.", "Yes.")],      # reordered
                 ["line 1 (target)", "line 2 (en)", "line 3 (target)", "line 4 (en)"])]:
            with self.subTest(bad=bad):
                errs = T.check_doc(doc, T.expected_lines(entry(sentences, form), "de"))
                self.assertEqual([e.split(":")[0] for e in errs], bad)

    def test_text_is_raw_not_spoken(self):
        e = entry([("Tu es là (toi) ?", "Are you (singular) here?")], form="tu")
        lines = T.expected_lines(e, "fr")
        self.assertEqual([l.text for l in lines], ["tu", "Tu es là ?", "Are you here?"])
        doc = T.build_doc("fr", 11, "00011 tu.mp3", "ab" * 32, 5.0, "generator", lines,
                          [(0.0, 0.4), (1.9, 2.3), (2.8, 3.2)])
        self.assertEqual([r["text"] for r in doc["lines"]],
                         ["tu", "Tu es là (toi) ?", "Are you (singular) here?"])
        self.assertEqual(T.check_doc(doc, lines), [])
        e["meanings"][0]["sentences"][0]["en"] = "Are you (informal) here?"   # only the unspoken remark
        errs = T.check_doc(doc, T.expected_lines(e, "fr"))
        self.assertEqual([x.split(":")[0] for x in errs], ["line 2 (en)"])

    def test_text_is_nfc(self):
        lines = T.expected_lines(entry([("Scho\u0308n.", "Nice.")]), "de")
        self.assertEqual(lines[1].raw, "Sch\u00f6n.")

    def test_sentences_count_across_meanings(self):
        e = {"order": 3, "form": "du", "meanings": [{"sentences": [{"text": "Du?", "en": "You?"}]},
                                                     {"sentences": [{"text": "Du! Komm.", "en": "You! Come."}]}]}
        lines = T.expected_lines(e, "de")
        self.assertEqual([(l.kind, l.sentence, l.parts) for l in lines],
                         [("head", None, 1), ("target", 0, 1), ("en", 0, 1), ("target", 1, 2), ("en", 1, 1)])

    def test_generator_spans(self):
        # clips of 1.0 s and 2.0 s (speech 0.1-0.9 and 0.2-1.5), 1.5 s of pause after the first
        parts = [(SR, SR // 10, SR * 9 // 10, SR * 3 // 2), (2 * SR, SR // 5, SR * 3 // 2, 0)]
        self.assertEqual(T.generator_spans(parts, SR), [(0.1, 0.9), (2.7, 4.0)])

    def test_dumps_round_trip(self):
        doc, _ = self.doc()
        self.assertEqual(json.loads(T.dumps(doc)), doc)

    def test_parse_silences(self):
        err = ("[silencedetect @ 0x1] silence_start: 0.39\n[silencedetect @ 0x1] silence_end: 1.93 | "
               "silence_duration: 1.54\n[silencedetect @ 0x1] silence_start: 2.83\n")
        self.assertEqual(T.parse_silences(err), [(0.39, 1.93), (2.83, float("inf"))])

    def test_rates_fit(self):
        samples = [("en", c, 0.25 + 0.05 * c) for c in (5, 10, 20, 40)]
        base, per = T.measure_rates(samples)["en"]
        self.assertAlmostEqual(base, 0.25, places=3)
        self.assertAlmostEqual(per, 0.05, places=4)


class ShortHeadword(unittest.TestCase):
    """`timings.py check` reports a headword cut to almost nothing ("ist" 0.071 s, 2026-12-24)."""

    def test_length(self):
        def doc(end):
            return {"lines": [{"start": 0.089, "end": end}]}
        self.assertIn("only 0.049 s", T.short_headword(doc(0.138))[0])
        self.assertEqual(T.short_headword(doc(0.209)), [])   # exactly the limit
        self.assertEqual(T.short_headword(doc(0.284)), [])   # "ob", 0.195 s

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_check_reports_it(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for sub in ("audio", "json/entries", "json/timings"):
            (tmp / sub).mkdir(parents=True)
        shutil.copy(FIXTURE / "00022 was.mp3", tmp / "audio")
        shutil.copy(FIXTURE / "00022 was.entry.json", tmp / "json/entries/00022 was.json")
        t = tmp / "json/timings/00022 was.json"
        shutil.copy(FIXTURE / "00022 was.json", t)
        args = SimpleNamespace(paths=LanguagePaths(tmp, tmp), cfg=SimpleNamespace(code="de"), range=None, entries=None)

        def check() -> tuple[int, str]:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                return T.check(args), out.getvalue()
        self.assertEqual(check()[0], 0)
        doc = json.loads(t.read_text(encoding="utf-8"))
        doc["lines"][0]["end"] = doc["lines"][0]["start"] + 0.071
        t.write_text(json.dumps(doc), encoding="utf-8")
        code, out = check()
        self.assertEqual(code, 1)
        self.assertIn("00022 was.json: the headword sounds for only 0.071 s", out)


class Matching(unittest.TestCase):
    def test_audio_rules(self):
        m = T.Matcher("de", names={"anne"})
        e = entry([("Was ist, Anne?", "What's up, Anne?")], form="was")
        head, tgt, en = T.expected_lines(e, "de")
        self.assertEqual(m.ratio(tgt, "Was ist, Ane?"), 1.0)     # names spelt freely
        self.assertEqual(m.ratio(en, "What's up, Anne?"), 1.0)
        self.assertLess(m.ratio(tgt, "Was ist, Anne? What's"), 1.0)  # a word of the next line


    def test_near_is_a_mishearing_not_a_shift(self):
        m = T.Matcher("de")
        e = entry([("Er geht jetzt.", "He is going now."), ("Gut.", "Good.")], form="geht")
        head, t0, e0, t1, e1 = T.expected_lines(e, "de")
        self.assertEqual(m.verdict(t0, "Er geht jetzt.")[0], "exact")
        self.assertEqual(m.verdict(t0, "Wer geht jetzt?", [head, e0])[0], "near")
        self.assertEqual(m.verdict(e0, "He is going.", [t0, t1])[0], "near")          # one word lost
        self.assertEqual(m.verdict(e0, "He is going now. Gut.", [t0, t1])[0], "fail")  # the next line in it
        self.assertEqual(m.verdict(t0, "Oui et moi.", [head, e0])[0], "fail")


class Fallbacks(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "review.jsonl"
            p.write_text(json.dumps({"word": "00032 bist", "line": "Bist du es, Johann?"}) + "\n", encoding="utf-8")
            self.assertEqual(T.load_fallbacks([str(Path(d) / "*.jsonl")]), {("00032 bist", "Bist du es, Johann?")})


class AudioWritesTimings(unittest.TestCase):
    def test_redo_deletes_mp3_and_timings(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "entries").mkdir()
            (d / "audio").mkdir()
            (d / "timings").mkdir()
            for o in (1, 2):
                (d / "entries" / f"0000{o} x.json").write_text("{}")
                (d / "audio" / f"0000{o} x.mp3").write_bytes(b"x")
                (d / "timings" / f"0000{o} x.json").write_text("{}")
            gone = A.redo(d / "entries", d / "audio", {2}, d / "timings")
            self.assertEqual(sorted(p.name for p in gone), ["00002 x.json", "00002 x.mp3"])
            self.assertTrue((d / "timings" / "00001 x.json").exists())

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_checkpoint_commits_both(self):
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d) / "repo"
            origin = Path(d) / "origin.git"
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
            subprocess.run(["git", "clone", "-q", str(origin), str(repo)], check=True, capture_output=True)
            for k, v in (("user.name", "t"), ("user.email", "t@t")):
                subprocess.run(["git", "-C", str(repo), "config", k, v], check=True)
            (repo / "audio").mkdir()
            (repo / "json" / "timings").mkdir(parents=True)
            (repo / "audio" / "00001 x.mp3").write_bytes(b"x")
            (repo / "json" / "timings" / "00001 x.json").write_text("{}")
            (repo / "json" / "timings" / ".00002 x.json.partial").write_text("{}")
            log = A.Log(Path(d) / "logs")
            log.run.close()
            log.run = open(Path(d) / "logs" / "run.log", "a")
            self.addCleanup(log.run.close)
            # origin is empty, so the push fails; the commit is what this test is about
            A.checkpoint(repo, [(repo / "audio", ".mp3"), (repo / "json" / "timings", ".json")],
                         "test", [], log)
            files = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True).stdout
            self.assertEqual(files.split("\n")[:2], ["audio/00001 x.mp3", "json/timings/00001 x.json"])


@unittest.skipUnless(HAVE_FFMPEG and (FIXTURE / "00022 was.mp3").exists(), "needs ffmpeg and the fixture")
class RealFixture(unittest.TestCase):
    """German 00022 was, as published: "Was? Er ist nicht hier?" has a pause inside its line."""

    def test_reproduces_the_published_timings(self):
        e = json.loads((FIXTURE / "00022 was.entry.json").read_text(encoding="utf-8"))
        want = json.loads((FIXTURE / "00022 was.json").read_text(encoding="utf-8"))
        mp3 = FIXTURE / "00022 was.mp3"
        lines = T.expected_lines(e, "de")
        self.assertEqual(T.check_doc(want, lines, T.sha256(mp3), T.duration_of(mp3)), [])
        gaps, dur = T.silences(mp3)
        al = T.align(gaps, dur, lines, T.rates_for("de"))
        self.assertLess(T.compare([(r["start"], r["end"]) for r in want["lines"]], al.spans), 0.002)


class Validator(unittest.TestCase):
    """schema validate: json/timings/ is optional, but once there it covers every mp3."""

    def setUp(self):
        from tools.schema import Entry, LanguagePaths, load_json
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.paths = LanguagePaths(self.tmp, self.tmp)
        (self.tmp / "audio").mkdir()
        shutil.copy(FIXTURE / "00022 was.mp3", self.tmp / "audio")
        self.entries = {22: load_json(Entry, FIXTURE / "00022 was.entry.json")}

    def errors(self) -> list[str]:
        from tools.schema import _validate_timings
        return _validate_timings(self.paths, self.entries, "de")

    def add_timings(self) -> Path:
        t = self.tmp / "json" / "timings" / "00022 was.json"
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(FIXTURE / "00022 was.json", t)
        return t

    def test_no_directory_is_fine(self):
        self.assertEqual(self.errors(), [])

    def test_published_fixture_passes(self):
        self.add_timings()
        self.assertEqual(self.errors(), [])

    def test_rerecorded_mp3(self):
        self.add_timings()
        with open(self.tmp / "audio" / "00022 was.mp3", "ab") as f:
            f.write(b"\0")
        self.assertIn("audio_sha256", " ".join(self.errors()))

    def test_edited_entry(self):
        self.add_timings()
        self.entries[22].meanings[0].sentences[1].text += " Ja?"
        errs = self.errors()
        self.assertEqual(len(errs), 1)
        self.assertIn("00022 was.json: line 3 (target): recorded as", errs[0])

    def test_mp3_without_timings_and_orphan(self):
        t = self.add_timings()
        shutil.copy(t, t.with_name("00023 sein.json"))
        shutil.copy(self.tmp / "audio" / "00022 was.mp3", self.tmp / "audio" / "00021 Sie.mp3")
        errs = " ".join(self.errors())
        self.assertIn("00021 Sie.json: missing", errs)
        self.assertIn("no mp3 00023 sein.mp3", errs)

    def test_wrong_line_count(self):
        t = self.add_timings()
        doc = json.loads(t.read_text(encoding="utf-8"))
        doc["lines"].pop()
        t.write_text(json.dumps(doc), encoding="utf-8")
        self.assertIn("1 + 2n", " ".join(self.errors()))


if __name__ == "__main__":
    unittest.main()
