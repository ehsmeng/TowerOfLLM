"""Tests for the pure helpers in tools/audio.py.  Run: python -m unittest tools.test_audio"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.audio import (kind, main, prefix_words, speech_end, drop_leaked_hooks, PATCH_NEW, PATCH_OLD, PATCHES, apply_patch, audio_path, duration_ok,
                         failure_counts, first_copy_words, headword_spellings, is_done, lines, load_names, match_ratio, norm,
                         order_of, parse_entries, parse_range, redo, partial_path, pending, pause_cut, review_list, spell_numbers, take_score,
                         PAUSE, TARGET_DBFS, headword_tail, load_homophones, load_spelling, number_words, recipe,
                         spell_symbols, LEGACY, peak_db, same_sounding, sound_tokens, spoken_text, tempo,
                         syllables, cut_into_headword, headword_and_more, load_spelling, EN_SPELLING,
                         strip_marks, WHISPER_MODEL, CARRIER, after_carrier,
                         sentence_tokens, sentence_starts, sentence_gap, runs_into_repeat,
                         glued_carrier, without_article, korean_yeyo, load_voice_lines, missing_voice_lines, voice_ref, TEMPO,
                         loud_span, too_short_headword, BAD_CUT, HEAD_MIN_SECONDS)

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "docs" / "example" / "german"   # small self-contained fixture (inputs + outputs)


class Naming(unittest.TestCase):
    def test_audio_path_keeps_entry_stem(self):
        self.assertEqual(audio_path(Path("x/00001 ich.json"), Path("german/audio")),
                         Path("german/audio/00001 ich.mp3"))
        self.assertEqual(audio_path(Path("00496 Film.json"), Path("a")), Path("a/00496 Film.mp3"))

    def test_order_of(self):
        self.assertEqual(order_of(Path("00157 glaube.json")), 157)
        with self.assertRaises(ValueError):
            order_of(Path("glaube.json"))

    def test_partial_is_hidden_sibling(self):
        self.assertEqual(partial_path(Path("a/00001 ich.mp3")), Path("a/.00001 ich.mp3.partial"))

    def test_parse_range(self):
        self.assertEqual(parse_range("1-100"), (1, 100))
        self.assertEqual(parse_range("7"), (7, 7))
        self.assertEqual(parse_range(None)[0], 1)
        with self.assertRaises(ValueError):
            parse_range("9-3")


class SkipExisting(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.entries, self.audio = self.tmp / "entries", self.tmp / "audio"
        self.entries.mkdir(), self.audio.mkdir()
        for name in ("00001 ich", "00002 bin", "00003 du", "00101 wir"):
            (self.entries / f"{name}.json").write_text("{}")

    def test_done_requires_final_nonempty_file(self):
        f = self.audio / "00001 ich.mp3"
        self.assertFalse(is_done(f))
        f.write_bytes(b"")
        self.assertFalse(is_done(f))
        f.write_bytes(b"ID3")
        self.assertTrue(is_done(f))

    def test_pending_skips_done_and_ignores_partials(self):
        (self.audio / "00001 ich.mp3").write_bytes(b"ID3")
        partial_path(self.audio / "00002 bin.mp3").write_bytes(b"half")
        self.assertEqual([e.stem for e in pending(self.entries, self.audio, 1, 100)],
                         ["00002 bin", "00003 du"])
        self.assertEqual([e.stem for e in pending(self.entries, self.audio)],
                         ["00002 bin", "00003 du", "00101 wir"])

    def test_entries_and_redo(self):
        for n in ("00001 ich", "00003 du", "00101 wir"):
            (self.audio / f"{n}.mp3").write_bytes(b"ID3")
        only = parse_entries("3, 101")
        self.assertEqual(only, {3, 101})
        self.assertEqual(pending(self.entries, self.audio, only=only), [])
        gone = redo(self.entries, self.audio, only)
        self.assertEqual(sorted(f.stem for f in gone), ["00003 du", "00101 wir"])
        self.assertTrue(is_done(self.audio / "00001 ich.mp3"))
        self.assertEqual([e.stem for e in pending(self.entries, self.audio, only=only)],
                         ["00003 du", "00101 wir"])
        self.assertIsNone(parse_entries(None))


class LineAssembly(unittest.TestCase):
    def test_word_then_de_en_pairs_across_meanings(self):
        entry = {"form": "an", "meanings": [
            {"sentences": [{"text": "Mach das Licht an.", "en": "Turn the light on."}]},
            {"sentences": [{"text": "Ich denke an dich.", "en": "I'm thinking of you."},
                           {"text": "An der Wand.", "en": "On the wall."}]}]}
        self.assertEqual(lines(entry), [
            ("de", "an"),
            ("de", "Mach das Licht an."), ("en", "Turn the light on."),
            ("de", "Ich denke an dich."), ("en", "I'm thinking of you."),
            ("de", "An der Wand."), ("en", "On the wall.")])

    def test_real_entry(self):
        d = json.loads((EXAMPLE / "json/entries/00001 ich.json").read_text(encoding="utf-8"))
        got = lines(d)
        self.assertEqual(got[0], ("de", "ich"))
        self.assertEqual(len(got), 1 + 2 * sum(len(m["sentences"]) for m in d["meanings"]))

    def test_other_language_code(self):
        got = lines({"form": "je", "meanings": [{"sentences": [{"text": "Je suis là.", "en": "I'm here."}]}]}, "fr")
        self.assertEqual(got, [("fr", "je"), ("fr", "Je suis là."), ("en", "I'm here.")])
        self.assertEqual([kind(l, k == 0) for k, (l, _) in enumerate(got)], ["head", "target", "en"])


class Status(unittest.TestCase):
    def test_status_reads_repo_outputs(self):
        import contextlib, io
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(out):
            self.assertEqual(main(["status", str(EXAMPLE), "--repo", str(EXAMPLE), "--log-dir", d]), 0)
        self.assertIn(f"0/3 mp3s present in {EXAMPLE / 'audio'}", out.getvalue())


class ShortLines(unittest.TestCase):
    def test_headword_spellings(self):
        self.assertEqual(headword_spellings("er"), ["Das Wort: er.", "er, er.", "Er."])
        self.assertEqual(headword_spellings("Film"), ["Das Wort: Film.", "Film, Film.", "Film."])

    def test_failure_counts(self):
        f = Path(tempfile.mkdtemp()) / "failed.jsonl"
        self.assertEqual(failure_counts(f), {})
        f.write_text('{"word": "00005 er", "line": "er"}\n{"word": "00005 er"}\n{"word": "00007 es"}\n')
        self.assertEqual(failure_counts(f), {"00005 er": 2, "00007 es": 1})

    def test_one_word_duration_is_relaxed(self):
        self.assertTrue(duration_ok("du", 0.15, 4.0))        # short span, long non-speech total
        self.assertFalse(duration_ok("du", 0.05, 1.0))
        self.assertFalse(duration_ok("Ich glaube nicht.", 0.15, 1.0))
        self.assertFalse(duration_ok("Ich glaube nicht.", 1.2, 14.2))  # mostly padding
        self.assertTrue(duration_ok("Ich glaube nicht.", 1.2, 2.0))


class Repeats(unittest.TestCase):
    def words(self, heard):
        return [norm(w) for w in heard.split()]

    def test_whole_line_repeated(self):
        self.assertEqual(first_copy_words(norm("I'm here."), self.words("I'm here. I'm here.")), 2)
        self.assertEqual(first_copy_words(norm("Glaube"), self.words("Glaube! Glaube! Glaube!")), 1)

    def test_partial_repeats_from_the_pilot(self):
        w = self.words
        self.assertEqual(first_copy_words(norm("Marcus and Anne have it."), w("Marcus and Anne have it. Have it.")), 5)
        self.assertEqual(first_copy_words(norm("Yeah, okay."), w("Yeah, okay. Okay.")), 2)
        self.assertEqual(first_copy_words(norm("Wie sind die?"), w("Wie sind die? Wie sind...")), 3)
        self.assertEqual(first_copy_words(norm("Nein, nein, nein!"), w("Nein, nein, nein, nein.")), 3)
        self.assertEqual(first_copy_words(norm("I'm here."), w("I'm here. I'm")), 2)

    def test_not_a_clean_repeat(self):
        t = norm("I'm here.")
        self.assertIsNone(first_copy_words(t, self.words("I'm here.")))  # single copy: normal path
        self.assertIsNone(first_copy_words(t, self.words("I'm here. I'm here. I'm problem-y.")))
        self.assertIsNone(first_copy_words(t, self.words("I'm there. I'm there.")))
        # junk the owner heard in pilot v1 still fails
        self.assertIsNone(first_copy_words(norm("Ich bin nicht Anna."), self.words("Ich bin nicht Anna, Schüle.")))
        self.assertIsNone(first_copy_words(norm("It's not him."), self.words("It's not him. Wild.")))
        self.assertIsNone(first_copy_words(norm("Wie sind die?"), self.words("Wie sind die? Beerst...")))

    def test_first_copy_must_end_on_a_word_boundary(self):
        self.assertIsNone(first_copy_words(norm("ja"), [["ja", "ja"]]))


class NameMatch(unittest.TestCase):
    names = {"leanna", "anna"}

    def r(self, target, heard):
        return match_ratio(norm(target), norm(heard), self.names)

    def test_name_spelling_variants_pass(self):
        for heard in ("Sie ist Leana.", "Sie ist Liana.", "Sie ist Lianna."):
            self.assertEqual(self.r("Sie ist Leanna.", heard), 1.0, heard)

    def test_other_words_still_exact(self):
        self.assertLess(self.r("Sie ist Leanna.", "Sie isst Leanna."), 0.85)
        self.assertLess(self.r("Sie ist Leanna.", "Sie ist Lerner, sie ist Lern."), 0.85)
        self.assertLess(match_ratio(norm("Er."), norm("Ja."), self.names), 0.85)

    def test_possessive_names(self):
        names = {"stefan", "leanna", "ziri"}
        self.assertEqual(match_ratio(norm("Is that Stefan's?"), norm("Is that Stephans?"), names), 1.0)
        self.assertEqual(match_ratio(norm("Where's Leanna's?"), norm("Where's Lena's?"), names), 1.0)
        self.assertLess(match_ratio(norm("That's Ziri's."), norm("That's zeroes."), names), 1.0)  # too far off

    def test_ordinary_words_are_not_rewritten_into_names(self):
        names = {"karl", "thomas"}
        self.assertEqual(match_ratio(norm("Is that Karl? – No, that's Thomas."),
                                     norm("Is that Carl? No, that's Thomas."), names), 1.0)

    def test_real_names_file(self):
        names = load_names(REPO / "german/names.txt")
        self.assertIn("leanna", names)
        self.assertNotIn("#", "".join(names))


class CarrierCut(unittest.TestCase):
    sr = 1000

    def test_cuts_just_before_the_word_after_the_pause(self):
        # 0.0-0.3 "Wort" (loud), 0.3-0.5 pause, 0.5-0.8 headword
        wav = [0.5] * 300 + [0.001] * 200 + [0.5] * 300
        cut = pause_cut(wav, self.sr, 0.2, 0.8)
        self.assertTrue(0.44 <= cut <= 0.5, cut)

    def test_skips_the_short_t_closure(self):
        # "t" closure 0.25-0.3, burst 0.3-0.35, pause 0.35-0.55, headword 0.55-0.85
        wav = [0.5] * 250 + [0.001] * 50 + [0.4] * 50 + [0.001] * 200 + [0.5] * 300
        cut = pause_cut(wav, self.sr, 0.2, 0.85)
        self.assertTrue(0.45 <= cut <= 0.55, cut)

    def test_no_pause_or_short_window_returns_lo(self):
        self.assertEqual(pause_cut([0.0] * 100, self.sr, 0.05, 0.055), 0.05)
        self.assertEqual(pause_cut([0.5] * 1000, self.sr, 0.2, 0.8), 0.2)


class Fallback(unittest.TestCase):
    def best(self, spoken, takes):
        """takes: (heard text, ok_dur) -> index of the take take_score prefers."""
        scores = [take_score(spoken, norm(h), ok) for h, ok in takes]
        return scores.index(max(scores))

    def test_homophone_beats_wrong_word(self):
        self.assertEqual(self.best("Das Wort: man.", [("Das Wort, Mann, passt.", True), ("Das Wort Mann.", True)]), 1)
        self.assertEqual(self.best("dass, dass.", [("Das? Da?", True), ("Das, das", True)]), 1)

    def test_lost_onset_beats_junk(self):
        takes = [("Ist du es, Johann? Kern?", True), ("Ist du es, Johann?", True), ("Ist 2S Johann?", True)]
        self.assertEqual(self.best("Bist du es, Johann?", takes), 1)
        self.assertEqual(self.best("Dir auch!", [("Ja auch. Au.", True), ("Ihr auch.", True)]), 1)

    def test_score_is_plain_json(self):
        class NumpyLikeBool:  # duration_ok returns numpy.bool_ on Whisper's float timestamps
            def __bool__(self):
                return True
        score = take_score("Ich bin hier.", norm("Ich bin hir."), NumpyLikeBool())
        self.assertEqual(json.loads(json.dumps(score)), [True, True, score[2], True])

    def test_plausible_duration_first(self):
        self.assertEqual(self.best("Ich bin hier.", [("Ich bin hier.", False), ("Ich bin hir.", True)]), 1)


class Numbers(unittest.TestCase):
    def check(self, text, heard, lang):
        t = norm(text)
        return match_ratio(t, spell_numbers(norm(heard), lang, t))

    def test_digits_match_number_words(self):
        self.assertEqual(self.check("Ich bin um drei Uhr hier.", "Ich bin um 3 Uhr hier.", "de"), 1.0)
        self.assertEqual(self.check("Wir sind um zwei Uhr da.", "Wir sind um 2 Uhr da.", "de"), 1.0)
        self.assertEqual(self.check("Er ist einundzwanzig.", "Er ist 21.", "de"), 1.0)
        self.assertEqual(self.check("I'm twenty-one.", "I'm 21.", "en"), 1.0)
        self.assertEqual(self.check("Es ist ein Uhr.", "Es ist 1 Uhr.", "de"), 1.0)
        self.assertEqual(self.check("Ich habe zwölf.", "Ich habe 12.", "de"), 1.0)

    def test_wrong_number_still_fails(self):
        self.assertLess(self.check("Ich bin um drei Uhr hier.", "Ich bin um 2 Uhr hier.", "de"), 1.0)

    def test_uncovered_numbers_stay_digits(self):
        self.assertEqual(spell_numbers(["123", "uhr"], "de", ["x"]), ["123", "uhr"])


class ReviewList(unittest.TestCase):
    def test_lists_unreviewed_fallback_words_with_mp3(self):
        tmp = Path(tempfile.mkdtemp())
        logs, audio = tmp / "logs", tmp / "audio"
        logs.mkdir(), audio.mkdir()
        for w in ("00046 dass", "00084 bei"):
            (audio / f"{w}.mp3").write_bytes(b"ID3")
        recs = [{"word": "00046 dass", "lang": "de", "line": "dass", "heard": "das Wort das", "try": 1, "line_no": 0},
                {"word": "00084 bei", "lang": "de", "line": "bei", "heard": "Das Wort Bye", "try": 1, "line_no": 0},
                {"word": "00090 weg", "lang": "de", "line": "weg", "heard": "Weck", "try": 2, "line_no": 0}]
        (logs / "review.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
        (logs / "reviewed.txt").write_text("00046 dass\n")
        (logs / "failed.jsonl").write_text(json.dumps({"word": "00091 x", "error": "OSError: boom"}) + "\n")
        md = review_list(logs, audio)
        self.assertIn("00084 bei.mp3", md)
        self.assertNotIn("00046 dass", md)   # owner already heard it
        self.assertNotIn("00090 weg", md)    # no mp3 (yet)
        self.assertIn("00091 x: OSError: boom", md)


class Patch(unittest.TestCase):
    def test_patch_applies_once_and_is_idempotent(self):
        src = f"x\n        {PATCH_OLD}\ny\n"
        out = apply_patch(src)
        self.assertIn(PATCH_NEW, out)
        self.assertIsNone(apply_patch(out))

    def test_unknown_source_fails_loudly(self):
        with self.assertRaises(RuntimeError):
            apply_patch("something else")


class Spanish(unittest.TestCase):
    """Spanish (2026-12-15): carrier, numbers, dialogue dashes, syllables, homophones, spelling."""
    HUB = REPO / "spanish"

    def heard(self, text, target):
        return spell_numbers(norm(spell_symbols(text, "es")), "es", norm(target))

    def test_recipe(self):
        self.assertEqual(headword_spellings("él", "es"), ["La palabra: él.", "él, él.", "Él."])
        self.assertEqual((tempo("es", 250), tempo("es", 251)), (0.9, 1.0))
        self.assertEqual(WHISPER_MODEL["es"], "large-v3-turbo")
        for table in (TARGET_DBFS, PAUSE):
            self.assertEqual(table["es"], table["de"])
        self.assertTrue(voice_ref("es").exists())

    def test_number_words(self):
        for n, words in [(0, ["cero"]), (1, ["uno", "una", "un"]), (10, ["diez"]), (16, ["dieciséis"]),
                         (21, ["veintiuno", "veintiuna", "veintiún"]), (31, ["treintayuno", "treintayuna", "treintayun"]),
                         (100, ["cien"]), (101, ["cientouno", "cientouna", "cientoun"]),
                         (200, ["doscientos", "doscientas"]), (500, ["quinientos", "quinientas"]),
                         (1000, ["mil"]), (2026, ["dosmilveintiséis"]), (21000, ["veintiúnmil"]), (10**6, [])]:
            self.assertEqual(number_words(n, "es"), words, n)

    def test_digits_match_number_words(self):
        for text, heard in [("Son las cinco y diez.", "Son las 5 y 10."), ("¿Es a la una?", "¿Es a la 1:00?"),
                            ("Tengo un libro.", "Tengo 1 libro."), ("Son treinta y uno.", "Son 31."),
                            ("Hay treinta mil personas.", "Hay 30.000 personas."),
                            ("Son diez euros.", "Son 10 €."), ("Es un dólar.", "Es $1.")]:
            self.assertEqual(match_ratio(norm(text), self.heard(heard, text)), 1.0, heard)
        self.assertLess(match_ratio(norm("Tengo dos."), self.heard("Tengo 3.", "Tengo dos.")), 1.0)
        self.assertEqual(spell_symbols("1:00", "fr"), "1:00")

    def test_carrier_article_need_not_be_heard(self):
        full = norm("La palabra: de.")
        self.assertEqual(without_article(full, ["palabra", "de"], "es"), ["palabra", "de"])
        self.assertEqual(without_article(full, ["la", "palabra", "de"], "es"), full)
        self.assertEqual(without_article(full, ["de"], "es"), full)  # the carrier itself must be heard
        self.assertEqual(without_article(norm("Le mot : de."), ["mot", "de"], "fr"), ["le", "mot", "de"])
        self.assertEqual(after_carrier(["palabra", "la"], "es"), ["la"])
        self.assertEqual(after_carrier(["la", "palabra", "la"], "es"), ["la"])
        self.assertEqual(after_carrier(["המילה", "זה"], "he"), ["זה"])

    def test_dialogue_dashes(self):
        self.assertEqual(norm("—¿Está Nuria? —No."), ["está", "nuria", "no"])
        self.assertEqual(sentence_tokens("—¿Está Nuria? —No."), [2, 1])
        self.assertEqual(sentence_tokens("—¿Cómo estás? —Muy bien, ¿y tú?"), [2, 4])
        self.assertEqual(sentence_tokens("—No es de aquí. —¡Que sí!"), [4, 2])

    def test_syllables(self):
        for word, n in [("este", 2), ("hace", 2), ("día", 2), ("aquí", 2), ("años", 2), ("todavía", 4), ("ciudad", 2),
                        ("ahora", 3), ("bien", 1), ("muy", 1), ("quién", 1), ("y", 1), ("él", 1), ("fue", 1)]:
            self.assertEqual(syllables(word, "es"), n, word)
        self.assertEqual(syllables("toute"), 1)  # the French rule is unchanged
        self.assertIsNotNone(cut_into_headword("este", 0.9, (0.0, 1.0), "es"))
        self.assertIsNone(cut_into_headword("bien", 0.9, (0.0, 1.0), "es"))

    def test_homophones_and_spelling(self):
        h = load_homophones(self.HUB / "homophones.txt")
        self.assertTrue(same_sounding("Él ha ido.", "El a ido.", h))
        self.assertFalse(same_sounding("Está aquí.", "Esta aquí.", h))  # stress
        self.assertFalse(same_sounding("Otra vez.", "Otra ves.", h))    # s and z differ in Spain
        respell = load_spelling(self.HUB / "spelling.txt")
        self.assertEqual(respell["sólo"], "solo")
        self.assertTrue(same_sounding("—¿Está Zach? —Sí.", "¿Está sac? Sí.", h, respell))


if __name__ == "__main__":
    unittest.main()


class TokenPatch(unittest.TestCase):
    def test_out_of_range_tokens_are_dropped(self):
        (name, old, new), = [p for p in PATCHES if p[0] == "mtl_tts.py"]
        src = f"x\n{old}            wav, _ = self.s3gen.inference(\n"
        out = apply_patch(src, old, new, name)
        self.assertIn("speech_tokens[speech_tokens < 6561]", out)
        self.assertIsNone(apply_patch(out, old, new, name))
        with self.assertRaises(RuntimeError):
            apply_patch("something else", old, new, name)

    def test_installed_chatterbox_matches(self):
        root = REPO / ".venv/lib/python3.11/site-packages/chatterbox"
        if not root.exists():
            self.skipTest("no audio venv")
        for name, old, new in PATCHES:
            src = (root / name).read_text(encoding="utf-8")
            self.assertTrue(new in src or src.count(old) == 1, name)


class HookLeak(unittest.TestCase):
    def test_only_chatterbox_spy_hooks_are_removed(self):
        def output_capturing_hook(*a): pass   # transformers' own: must stay
        def attention_forward_hook(*a): pass  # Chatterbox's spy: leaked every generate()

        class Mod:
            def __init__(self, hooks):
                self._forward_hooks = dict(enumerate(hooks))
        a = Mod([output_capturing_hook, attention_forward_hook, attention_forward_hook])
        b = Mod([attention_forward_hook])
        self.assertEqual(drop_leaked_hooks([a, b]), 3)
        self.assertEqual(list(a._forward_hooks.values()), [output_capturing_hook])
        self.assertEqual(b._forward_hooks, {})
        self.assertEqual(drop_leaked_hooks([a, b]), 0)


class JunkTail(unittest.TestCase):
    def toks(self, s):
        return [norm(w) for w in s.split()]

    def test_full_line_then_junk_gives_the_line_length(self):
        t = norm("She comes from Vienna.")
        self.assertEqual(prefix_words(t, self.toks("She comes from Vienna. A, A, A, A. How a...")), 4)
        self.assertEqual(prefix_words(norm("Who's doing that?"), self.toks("Who's doing that? You come ba")), 3)

    def test_no_cut_without_the_full_line_first(self):
        t = norm("She comes from Vienna.")
        self.assertIsNone(prefix_words(t, self.toks("She comes from Vienna.")))        # nothing extra
        self.assertIsNone(prefix_words(t, self.toks("He comes from Vienna. A, A.")))  # wrong word
        self.assertIsNone(prefix_words(t, self.toks("She comes from")))

    def test_names_tolerated_in_the_line(self):
        t = norm("Leanna is here.")
        self.assertEqual(prefix_words(t, self.toks("Leana is here. Is"), {"leanna"}), 3)


class Spacing(unittest.TestCase):
    def r(self, target, heard):
        return match_ratio(norm(target), norm(heard))

    def test_spacing_and_compounds_pass(self):
        self.assertEqual(self.r("All right, let's go.", "Alright, let's go."), 1.0)
        self.assertEqual(self.r("Bis Morgenabend!", "Bis Morgen Abend!"), 1.0)
        self.assertEqual(self.r("Wieviel Uhr ist es?", "Wie viel Uhr ist es?"), 1.0)
        self.assertEqual(self.r("OK, I'll do it.", "Okay, I'll do it."), 1.0)

    def test_other_differences_still_fail(self):
        self.assertLess(self.r("Bis Morgenabend!", "Bis morgen Abende!"), 1.0)
        self.assertLess(self.r("All right.", "All write."), 1.0)


class SpeechEnd(unittest.TestCase):
    sr = 1000

    def clip(self, loud_s, quiet_s):  # a 1.0-amplitude tone, then a faint 1e-4 tail
        return [1.0 if i % 2 else -1.0 for i in range(int(loud_s * self.sr))] + [1e-4] * int(quiet_s * self.sr)

    def test_runs_on_while_still_sounding(self):
        e = speech_end(self.clip(1.2, 1.0), self.sr, 1.0, 1.6)
        self.assertAlmostEqual(e, 1.4, places=2)  # sound stops at 1.2, plus 200 ms after

    def test_stops_before_a_new_sound(self):
        x = self.clip(1.2, 0.1) + self.clip(0.3, 0.5)  # quiet 1.2-1.3, a click/breath from 1.3
        self.assertAlmostEqual(speech_end(x, self.sr, 1.0, 1.6), 1.3, places=2)

    def test_cut_in_silence_unchanged(self):
        self.assertEqual(speech_end(self.clip(1.0, 1.0), self.sr, 1.2, 1.6), 1.2)

    def test_never_past_limit(self):
        self.assertEqual(speech_end(self.clip(2.0, 0.5), self.sr, 1.0, 1.4), 1.4)


class JunkAfterSpellingVariant(unittest.TestCase):
    """Owner-reported tails that stayed in the mp3 because the line was heard with
    different spacing/spelling, so the junk cut didn't recognise it."""

    def toks(self, heard):
        return [norm(w) for w in heard.split()]

    def test_junk_cut_finds_line_with_other_spacing(self):
        cases = [("I can't walk any more.", "I can't walk anymore. Then...", 4),
                 ("Wir haben das zusammen gemacht.", "Wir haben das zusammengemacht, UK.", 4),
                 ("For four dollars you can buy a coffee here.", "For four dollars you can buy a coffee here, but", 9)]
        for line, heard, words in cases:
            self.assertEqual(prefix_words(norm(line), self.toks(heard)), words, heard)

    def test_repeat_cut_with_other_spacing(self):
        self.assertEqual(first_copy_words(norm("I can't go on any more."), self.toks("I can't go on anymore, anymore.")), 5)
        self.assertEqual(first_copy_words(norm("You can believe that, all right."),
                                          self.toks("You can believe that, alright? Alright!")), 5)

    def test_repeat_cut_still_rejects_junk(self):
        self.assertIsNone(first_copy_words(norm("I can't walk any more."), self.toks("I can't walk anymore. Then...")))


class French(unittest.TestCase):
    """French cases: carrier phrase, numbers, ligatures, homophone and spelling tables."""
    HUB = REPO / "french"

    def heard(self, text, target, lang="fr"):
        return spell_numbers(norm(spell_symbols(text, lang)), lang, norm(target))

    def test_carrier_is_per_language(self):
        self.assertEqual(headword_spellings("il", "fr"), ["Le mot : il.", "il, il.", "Il."])
        self.assertEqual(headword_spellings("er", "de"), headword_spellings("er"))
        self.assertEqual(headword_spellings("ik", "nl"), ["ik, ik.", "Ik."])  # no carrier known

    def test_levels_and_pauses_are_per_language(self):
        for table in (TARGET_DBFS, PAUSE):
            self.assertEqual(set(recipe(table, "fr")), {"head", "target", "en"})
            self.assertIs(recipe(table, "xx"), table["de"])
        self.assertEqual(TARGET_DBFS["de"], {"head": -14.0, "target": -17.0, "en": -20.0})
        self.assertEqual(PAUSE["de"], {"head": 1.5, "target": 0.5, "en": 0.9})

    def test_number_words(self):
        want = {0: "zéro", 2: "deux", 17: "dixsept", 20: "vingt", 21: "vingtetun", 22: "vingtdeux",
                70: "soixantedix", 71: "soixanteetonze", 77: "soixantedixsept", 80: "quatrevingts",
                81: "quatrevingtun", 90: "quatrevingtdix", 91: "quatrevingtonze", 99: "quatrevingtdixneuf",
                100: "cent", 120: "centvingt", 200: "deuxcents", 201: "deuxcentun", 1000: "mille",
                2000: "deuxmille", 30000: "trentemille", 80000: "quatrevingtmille", 200000: "deuxcentmille"}
        for n, w in want.items():
            self.assertEqual(number_words(n, "fr")[0], w, n)
        self.assertEqual(number_words(1, "fr"), ["un", "une"])
        self.assertEqual(number_words(21, "fr"), ["vingtetun", "vingtetune"])
        self.assertEqual(number_words(10**6, "fr"), [])

    def test_digits_match_french_number_words(self):
        for text, heard in [("Ma fille a vingt-et-un ans.", "Ma fille a 21 ans."),
                            ("Il a trente-mille livres.", "Il a 30 000 livres."),
                            ("Il a trente-mille livres.", "Il a 30.000 livres."),
                            ("J'ai un rendez-vous à trois heures.", "J'ai un rendez-vous à 3h."),
                            ("Il est une heure.", "Il est 1h."),
                            ("Ça coute dix dollars.", "Ça coute 10 $."),
                            ("Ça coute dix dollars.", "Ça coute $10."),
                            ("Un homme et une femme.", "1 homme et 1 femme."),
                            ("C'est le premier jour.", "C'est le 1er jour.")]:
            self.assertEqual(match_ratio(norm(text), self.heard(heard, text)), 1.0, heard)
        self.assertLess(match_ratio(norm("Il a deux chats."), self.heard("Il a 3 chats.", "Il a deux chats.")), 1.0)
        self.assertEqual(self.heard("3 hommes", "trois hommes"), ["trois", "hommes"])

    def test_english_and_german_symbols_unchanged(self):
        self.assertEqual(spell_symbols("It costs $4 and $1.", "en"), "It costs 4 dollars and 1 dollar.")
        self.assertEqual(spell_symbols("um 3h, 30 000", "de"), "um 3h, 30 000")

    def test_ligatures_elisions_and_hyphens(self):
        self.assertEqual(norm("Mon cœur, ma sœur."), norm("Mon coeur, ma soeur."))
        self.assertEqual(norm("Aujourd'hui, quelqu’un."), ["aujourdhui", "quelquun"])
        for text, heard in [("Il vit aux États-Unis.", "Il vit aux États Unis."),
                            ("C'est peut-être vrai.", "C'est peut être vrai."),
                            ("Elle va à l'école.", "Elle va à l' école.")]:
            self.assertEqual(match_ratio(norm(text), norm(heard)), 1.0, heard)

    def test_homophone_table(self):
        h = load_homophones(self.HUB / "homophones.txt")
        for word, other in [("il", "ils"), ("ils", "il"), ("elle", "elles"), ("est", "et"), ("es", "est"),
                            ("ce", "se"), ("a", "à"), ("ou", "où"), ("la", "là"), ("cœur", "cœurs")]:
            self.assertIn("".join(norm(other)), h["".join(norm(word))], (word, other))
        self.assertNotIn("le", h["il"])
        self.assertNotIn("il", h["il"])
        self.assertEqual(load_homophones(self.HUB / "missing.txt"), {})
        entries = REPO.parent / "TowerOfLLM-French" / "json" / "entries"
        if entries.is_dir():  # every group must hold a headword, else the line is dead
            heads = {"".join(norm(p.stem.split(" ", 1)[1])) for p in entries.glob("*.json")}
            for raw in (self.HUB / "homophones.txt").read_text(encoding="utf-8").splitlines():
                group = {"".join(norm(w)) for w in raw.split("#", 1)[0].split()}
                self.assertTrue(not group or group & heads, raw)

    def test_spelling_table(self):
        sp = load_spelling(self.HUB / "spelling.txt")
        self.assertEqual((sp["connaît"], sp["dîner"], sp["plaît"]), ("connait", "diner", "plait"))
        self.assertEqual(load_spelling(self.HUB / "missing.txt"), {})
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.txt"
            f.write_text("# c\nArrière-Goût arrière-gout  # 3\nbad line here\n", encoding="utf-8")
            self.assertEqual(load_spelling(f), {"arrièregoût": "arrièregout"})

    def test_headword_tail(self):
        self.assertEqual(headword_tail(["il"], [["le"], ["mot"], ["il"]]), 1)
        self.assertEqual(headword_tail(["aprèsmidi"], [["le"], ["mot"], ["après"], ["midi"]]), 2)
        self.assertEqual(headword_tail(["quelquun"], [["le"], ["mot"], ["quelqu"], ["un"]]), 2)
        self.assertEqual(headword_tail(["il"], [["le"], ["mot"], ["elle"]]), 0)
        self.assertEqual(headword_tail(["il"], []), 0)


class ReviewRound(unittest.TestCase):
    """Fixes from the French trial review (2026-12-07)."""

    def test_parentheses_are_not_spoken(self):
        for text, want in [("Are you (plural) with him?", "Are you with him?"),
                           ("Is that you, Christine? (formal)", "Is that you, Christine?"),
                           ("(formal) Is Sandra with you (all)?", "Is Sandra with you?"),
                           ("Tu es avec lui ?", "Tu es avec lui ?"),
                           ("(formal)", "(formal)")]:
            self.assertEqual(spoken_text(text), want)
        entry = {"form": "vous", "meanings": [{"sentences": [{"text": "Vous êtes ici ?", "en": "Are you (formal) here?"}]}]}
        self.assertEqual(lines(entry, "fr")[2], ("en", "Are you here?"))
        self.assertIn("de", LEGACY)
        self.assertEqual(lines(entry, "de")[2], ("en", "Are you (formal) here?"))  # German recipe unchanged

    def test_tempo_only_for_the_first_french_book(self):
        self.assertEqual((tempo("fr", 1), tempo("fr", 1000), tempo("fr", 1001)), (0.9, 0.9, 1.0))
        self.assertEqual(tempo("de", 1), 1.0)

    def test_sentence_homophones(self):
        h = load_homophones(REPO / "french" / "homophones.txt")
        sp = load_spelling(REPO / "french" / "spelling.txt")
        ok = [("Je suis avec elles.", "Je suis avec elle."), ("Es-tu avec lui ?", "Et tu avec lui ?"),
              ("Es-tu avec nous ?", "est-tu avec nous ?"), ("Avec elles ? Pas moi !", "Avec elle, pas moi."),
              ("Il connait la ville.", "Il connaît la ville."), ("C'est peut-être vrai.", "C'est peut être vrai.")]
        for text, heard in ok:
            self.assertTrue(same_sounding(text, heard, h, sp), heard)
        self.assertTrue(same_sounding("Dan est avec elles.", "Don est avec elle.", h, sp, {"dan"}))
        for text, heard in [("Je suis avec elles.", "Je suis avec lui."), ("Je suis avec elles.", "Je suis avec elle. Oui."),
                            ("Dan est avec elles.", "Don est avec elle."), ("Il est ici.", "Elle est ici.")]:
            self.assertFalse(same_sounding(text, heard, h, sp), heard)
        self.assertFalse(same_sounding("Je suis ici.", "Je suis ici.", {}) is False)
        self.assertEqual(sound_tokens("Es-tu là, aujourd'hui ?"), ["es", "tu", "là", "aujourd", "hui"])

    def wave(self, parts, sr=1000):
        out = []
        for secs, amp in parts:
            out += [amp if i % 2 else -amp for i in range(int(secs * sr))]
        return out, sr

    def test_inner_pause_ignores_trailing_silence(self):
        # carrier 0.5 s, pause 0.15 s, headword 0.3 s, then 0.6 s of silence (longest quiet run)
        w, sr = self.wave([(0.5, 0.5), (0.15, 0.0), (0.3, 0.5), (0.6, 0.0)])
        self.assertGreater(pause_cut(w, sr, 0.4, 1.55), 0.9)  # old rule: lands after the word
        cut = pause_cut(w, sr, 0.4, 1.55, inner=True, min_run=0.06)
        self.assertTrue(0.55 <= cut <= 0.66, cut)
        # a dip inside the headword comes later and is not taken, even if it is longer
        w, sr = self.wave([(0.5, 0.5), (0.1, 0.0), (0.2, 0.5), (0.2, 0.0), (0.2, 0.5), (0.3, 0.0)])
        cut = pause_cut(w, sr, 0.2, 1.5, inner=True, min_run=0.06)
        self.assertTrue(0.5 <= cut <= 0.61, cut)

    def test_inner_pause_needs_a_real_pause(self):
        w, sr = self.wave([(0.5, 0.5), (0.02, 0.0), (0.3, 0.5), (0.6, 0.0)])
        self.assertIsNone(pause_cut(w, sr, 0.4, 1.4, inner=True, min_run=0.06))
        self.assertIsNone(pause_cut(w, sr, 0.4, 0.405, inner=True))

    def test_peak_db_tells_noise_from_speech(self):
        w, sr = self.wave([(0.5, 0.5), (0.5, 0.01)])
        self.assertGreater(peak_db(w, sr, 0, 1.0) - peak_db(w, sr, 0.55, 1.0), 20)
        self.assertEqual(peak_db(w, sr, 2.0, 3.0), -120.0)


class HeadwordCut(unittest.TestCase):
    """Second French review: "plutôt" cut to "tôt", "appelle" kept with a sound after it."""

    def test_syllables(self):
        self.assertEqual([syllables(w) for w in ["toute", "eau", "haut", "pays", "peux"]], [1] * 5)
        self.assertEqual([syllables(w) for w in ["plutôt", "gâteau", "partir", "autour", "étaient"]], [2] * 5)
        self.assertEqual(syllables("après-midi"), 4)

    def test_cut_inside_a_longer_headword(self):
        # Whisper spans and cuts measured on the first run's takes (seconds, cut = carrier pause)
        self.assertAlmostEqual(cut_into_headword("plutôt", 0.83, (0.52, 0.90)), 0.82, places=2)
        self.assertIsNotNone(cut_into_headword("gâteau", 0.96, (0.50, 1.22)))
        self.assertIsNone(cut_into_headword("autour", 0.75, (0.50, 1.00)))   # 0.50: fine
        self.assertIsNone(cut_into_headword("toute", 0.83, (0.52, 0.98)))    # one syllable: not judged

    def test_headword_and_more(self):
        self.assertTrue(headword_and_more(["appelle"], ["appelle", "ou"]))
        self.assertTrue(headword_and_more(["importe"], ["importe", "importe"]))
        self.assertFalse(headword_and_more(["était"], ["et", "tes"]))        # Whisper splitting a clean word
        self.assertFalse(headword_and_more(["réalité"], ["en", "réalité"]))
        self.assertFalse(headword_and_more(["après", "midi"], ["après", "midi"]))


class ShortHeadword(unittest.TestCase):
    """German re-record: "ist" and "dein" were cut to 0.07 and 0.05 s and shipped."""
    SR, LOUD = 1000, 0.01

    def clip(self, before: int, sound: int, after: int) -> list[float]:
        return [0.0] * before + [0.3, -0.3] * (sound // 2) + [0.001] * after

    def test_loud_span(self):
        self.assertEqual(loud_span(self.clip(40, 100, 60), self.LOUD), (40, 140))
        self.assertEqual(loud_span([0.0, -0.5, 0.0], self.LOUD), (1, 2))
        self.assertIsNone(loud_span([0.0] * 10, self.LOUD))
        self.assertIsNone(loud_span([], self.LOUD))

    def test_too_short(self):
        # the silence around the sound does not count: these clips were 0.22-0.29 s long
        self.assertAlmostEqual(too_short_headword(self.clip(40, 70, 180), self.SR, self.LOUD), 0.07)
        self.assertAlmostEqual(too_short_headword(self.clip(89, 50, 81), self.SR, self.LOUD), 0.05)
        self.assertEqual(too_short_headword([0.0] * 300, self.SR, self.LOUD), 0.0)

    def test_short_words_pass(self):
        self.assertIsNone(too_short_headword(self.clip(40, 184, 60), self.SR, self.LOUD))  # Korean 자
        self.assertIsNone(too_short_headword(self.clip(0, int(HEAD_MIN_SECONDS * self.SR), 0), self.SR, self.LOUD))

    def test_ranks_as_a_bad_cut(self):
        self.assertTrue(any(f in "Das Wort ist [cut clip sounds only 0.07 s]" for f in BAD_CUT))


class ThirdReview(unittest.TestCase):
    """Third French review: fallback takes with junk tails or "mot" kept; British spelling."""

    def best(self, spoken, takes, respell={}):
        """takes: (heard text, flagged) -> index of the take take_score prefers."""
        scores = [take_score(spoken, [respell.get(t, t) for t in norm(h)], True, flagged=f, respell=respell)
                  for h, f in takes]
        return scores.index(max(scores))

    def test_junk_tail_does_not_win_on_word_count(self):
        takes = [("Le premier train partout.", False), ("Le premier train partout. Hum...", False)]
        self.assertEqual(self.best("Le premier train part tôt.", takes), 0)

    def test_flagged_cut_is_a_last_resort(self):
        takes = [("Le mot fut. [keep 'fut.'] [no pause before the headword]", True), ("Le mot fût", False)]
        self.assertEqual(self.best("Le mot : fut.", takes), 1)

    def test_british_spelling(self):
        self.assertEqual(EN_SPELLING["colour"], "color")
        self.assertEqual(EN_SPELLING["café"], "cafe")
        self.assertNotIn("story", EN_SPELLING)   # storey is another word
        self.assertNotIn("mum", EN_SPELLING)     # sounds different from mom
        t = [EN_SPELLING.get(x, x) for x in norm("What colour is the café?")]
        h = [EN_SPELLING.get(x, x) for x in norm("What color is the cafe?")]
        self.assertEqual(match_ratio(t, h), 1.0)
        h = [EN_SPELLING.get(x, x) for x in norm("What colour is the café?")]   # either spelling heard
        self.assertEqual(match_ratio(t, h), 1.0)

    def test_british_spelling_file_is_clean(self):
        pairs = load_spelling(REPO / "tools" / "en_spelling.txt")
        self.assertGreater(len(pairs), 50)
        self.assertFalse(set(pairs) & set(pairs.values()))  # no chains: one hop maps to the US form

    def test_digit_homophone_of_headword(self):
        # Whisper writes "Le mot 7" for "Le mot : cet." ("sept" sounds like "cet")
        homophones = load_homophones(REPO / "french" / "homophones.txt")
        heard = spell_numbers(norm("Le mot 7"), "fr", norm("Le mot : cet."))
        self.assertEqual([("cet" if t in homophones["cet"] else t) for t in heard], ["le", "mot", "cet"])
        self.assertIn("cest", homophones["sais"])  # "Le mot c'est" for "sais"


class SentencePause(unittest.TestCase):
    """Two sentences in one line get a fixed silence between them (owner, 2026-12-12)."""

    def test_sentence_tokens(self):
        for text, n in [("יֵשׁ? כֵּן, יֵשׁ.", [1, 2]), ("Ist sie hier? – Ja.", [3, 1]),
                        ("C'est Yanni ? — Je suis Yanni.", [2, 3]), ("Wir? Nein!", [1, 1]),
                        ("Wer ist das? Ich? Nein.", [3, 1, 1]), ("Ich bin hier.", [3]),
                        ("Quoi ? dit-il.", [2]), ("Ja, gern!", [2]), ("", [])]:
            self.assertEqual(sentence_tokens(text), n, text)

    def starts(self, text, *heard):
        return sentence_starts(sentence_tokens(text), norm(text), [norm(w) for w in heard])

    def test_starts_follow_letters_not_words(self):
        self.assertEqual(self.starts("יֵשׁ? כֵּן, יֵשׁ.", "יש,", "כן,", "יש"), [1])
        # Whisper joined and split words: "דנימית וריה" for "דָּנִי מִטְּבֶרְיָה", "יש לי דו" for "יֵשׁ לְעִידּוֹ"
        self.assertEqual(self.starts("דָּנִי מִטְּבֶרְיָה? כֵּן.", "דנימית", "וריה", "כן"), [2])
        self.assertEqual(self.starts("יֵשׁ לְעִידּוֹ? כֵּן, יֵשׁ.", "יש", "לי", "דו,", "כן", "יש."), [3])
        self.assertEqual(self.starts("Wer ist das? Ich? Nein.", "Wer", "ist", "das?", "Ich?", "Nein."), [3, 4])
        self.assertEqual(self.starts("יֵשׁ? כֵּן.", "ישכן"), [])  # one Whisper word: no break to find

    def test_gap_is_the_longest_quiet_run_between_sound(self):
        # 0.05 s closure inside a word, the pause 0.5-0.7, then silence after the speech
        wav = [0.5] * 200 + [0.001] * 50 + [0.5] * 250 + [0.001] * 200 + [0.5] * 300 + [0.001] * 400
        a, b, found = sentence_gap(wav, 1000, 0.0, 1.4, peak_db(wav, 1000, 0.0, 1.4))
        self.assertTrue(found)
        self.assertAlmostEqual(a, 0.5, delta=0.02)
        self.assertAlmostEqual(b, 0.7, delta=0.02)

    def test_sentences_run_together(self):
        wav = [0.5] * 500 + [0.1] * 40 + [0.5] * 460  # only a dip
        a, b, found = sentence_gap(wav, 1000, 0.2, 0.9, peak_db(wav, 1000, 0.0, 1.0))
        self.assertFalse(found)
        self.assertEqual(a, b)
        self.assertTrue(0.49 <= a <= 0.55, a)
        self.assertEqual(sentence_gap([], 1000, 0.2, 0.1, -20.0), (0.0, 0.0, False))


class RepeatCut(unittest.TestCase):
    """A doubled headword take whose copies run together (00043 "הָיִיתִי", 2026-12-12)."""

    def test_clip_must_die_away_before_the_repeat(self):
        clean = [0.5] * 400 + [0.005] * 200 + [0.5] * 400
        self.assertFalse(runs_into_repeat(clean, 1000, -0.08, 0.55))
        self.assertTrue(runs_into_repeat(clean, 1000, -0.08, 0.65))  # cut after the second onset
        closure = [0.5] * 200 + [0.001] * 60 + [0.4] * 740  # the only quiet is inside the word
        self.assertTrue(runs_into_repeat(closure, 1000, -0.08, 0.7))


class Hebrew(unittest.TestCase):
    """Hebrew (2026-12-11): pointed course text, unpointed Whisper output."""
    HUB = REPO / "hebrew"

    def test_niqqud_and_maqaf_vanish(self):
        self.assertEqual(norm("הַמִּילָּה: סֵפֶר."), ["המילה", "ספר"])
        self.assertEqual(norm("עַל־יַד"), ["עליד"])
        self.assertEqual(sound_tokens("עַל־יַד הַבַּיִת"), ["על", "יד", "הבית"])
        t, h = norm("הוּא גָּר עַל־יַד הַיָּם."), norm("הוא גר על יד הים")
        self.assertEqual(match_ratio(t, h), 1.0)  # spacing doesn't count
        self.assertLess(match_ratio(norm("סֵפֶר"), norm("ספל")), 1.0)

    def test_carrier_tempo_and_whisper(self):
        self.assertEqual(headword_spellings("טוֹב", "he")[0], "הַמִּילָּה: טוֹב.")
        self.assertEqual(norm(CARRIER["he"]), ["המילה"])  # course (plene) spelling, as Whisper writes it
        self.assertEqual((tempo("he", 250), tempo("he", 251)), (0.9, 1.0))
        self.assertEqual(WHISPER_MODEL.get("he"), "large-v3-turbo")
        self.assertNotIn("fr", WHISPER_MODEL)
        self.assertNotIn("de", WHISPER_MODEL)
        self.assertNotIn("he", LEGACY)

    def test_syllables_count_vowel_points(self):
        for word, n in [("אֲנִי", 2), ("טוֹב", 1), ("הוּא", 1), ("בְּ", 1), ("שֶׁלִּי", 2),
                        ("יְרוּשָׁלַיִם", 4), ("כׇּל", 1), ("לֹא", 1), ("זֶה", 1)]:
            self.assertEqual(syllables(word), n, word)
        # a vav with dagesh and a vowel is a consonant + that vowel, in either mark order
        self.assertEqual(syllables("צִוָּה"), 2)
        self.assertEqual(syllables("צִו\u05bc\u05b8ה"), 2)
        self.assertEqual((syllables("plutôt"), syllables("il")), (2, 1))  # French unchanged

    def test_duration_counts_letters_not_niqqud(self):
        self.assertEqual(strip_marks("הַמִּילָּה"), "המילה")
        self.assertEqual(strip_marks("café"), "café")
        # 4 letters: at most 4 * 0.25 + 1 = 2 s, though the pointed word is 8 characters
        self.assertTrue(duration_ok("טוֹבָה", 1.9, 1.9))
        self.assertFalse(duration_ok("אֲנִי", 2.0, 2.0))

    def test_spelling_table_maps_defective_to_plene(self):
        sp = load_spelling(self.HUB / "spelling.txt")
        self.assertEqual((sp["מאד"], sp["היתה"], sp["אתך"]), ("מאוד", "הייתה", "איתך"))
        self.assertFalse(set(sp) & set(sp.values()))  # one hop, no chains
        self.assertTrue(all(k != v for k, v in sp.items()))

    def test_inner_pause_must_follow_sound(self):
        # one-word carrier: the window starts at the take's start, 0.0-0.08 is silence before
        # "הַמִּילָּה" (0.08-0.5), the pause 0.5-0.7, the headword 0.7-1.0
        wav = [0.001] * 80 + [0.5] * 420 + [0.001] * 200 + [0.5] * 300
        cut = pause_cut(wav, 1000, 0.0, 1.0, inner=True, min_run=0.06)
        self.assertTrue(0.64 <= cut <= 0.7, cut)
        self.assertIsNone(pause_cut([0.001] * 80 + [0.5] * 920, 1000, 0.0, 1.0, inner=True, min_run=0.06))

    def test_names_behind_a_prefix(self):
        names = load_names(self.HUB / "names.txt")
        self.assertTrue({"עכו", "בעכו", "מעכו", "ולעידו", "dani", "eilat"} <= names)
        self.assertEqual(match_ratio(norm("אֲנִי בְּעַכּוֹ."), norm("אני בעקו"), names), 1.0)
        self.assertEqual(match_ratio(norm("Was Dani in Akko?"), norm("Was Donnie in Akko?"), names), 1.0)
        self.assertLess(match_ratio(norm("אֲנִי בְּעַכּוֹ."), norm("אני בבית"), names), 1.0)
        self.assertNotIn("בטוב", names)

    def test_fallback_ranks_the_headword_not_the_carrier(self):
        self.assertEqual(after_carrier(["המילה", "מילה"], "he"), ["מילה"])
        self.assertEqual(after_carrier(["המילה"], "he"), [])
        self.assertEqual(after_carrier(["מילה", "הם"], "he"), ["מילה", "הם"])
        wrong = take_score("הַ", after_carrier(norm("המילה תודה"), "he"), True)
        near = take_score("הַ, הַ.", norm("אה, אה."), True)
        self.assertGreater(near, wrong)

    def test_homophones(self):
        h = load_homophones(self.HUB / "homophones.txt")
        self.assertEqual(h["אתה"], {"עתה"})


class Korean(unittest.TestCase):
    """Korean (2026-12-13): carrier, numbers, a carrier heard glued to a particle, names with
    particles, homophones, and the second (female) voice."""
    HUB = REPO / "korean"

    def heard(self, text, target):
        return spell_numbers(norm(spell_symbols(text, "ko")), "ko", norm(target))

    def test_recipe(self):
        self.assertEqual(headword_spellings("가", "ko"), ["단어: 가.", "가, 가.", "가."])
        self.assertEqual(WHISPER_MODEL["ko"], "large-v3-turbo")
        self.assertEqual((tempo("ko", 250), tempo("ko", 251)), (0.9, 1.0))
        for table in (TARGET_DBFS, PAUSE):
            self.assertEqual(table["ko"], table["de"])
        self.assertEqual(TEMPO["fr"], (1000, 0.9))  # others unchanged
        self.assertTrue(voice_ref("ko").exists())
        self.assertEqual(voice_ref("ko", "female").name, "ref_ko_female.wav")
        self.assertTrue(voice_ref("ko", "female").exists())
        self.assertEqual(voice_ref("de").name, "ref_de.wav")

    def test_number_words(self):
        self.assertEqual(number_words(4, "ko"), ["넷", "네", "넉", "너", "사"])
        self.assertEqual(number_words(1, "ko"), ["하나", "한", "일"])
        self.assertEqual(number_words(20, "ko"), ["스물", "스무", "이십"])
        self.assertEqual(number_words(21, "ko"), ["스물하나", "스물한", "이십일"])
        self.assertEqual(number_words(10, "ko"), ["열", "십"])
        self.assertEqual(number_words(100, "ko"), ["백"])
        self.assertEqual(number_words(1200, "ko"), ["천이백"])
        self.assertEqual(number_words(10000, "ko"), ["만"])
        self.assertEqual(number_words(25000, "ko"), ["이만오천"])
        self.assertEqual(number_words(0, "ko"), ["영", "공"])

    def test_digits_match_korean_number_words(self):
        for text, heard in [("네 시에 봐요.", "4시에 봐요."),
                            ("사람이 한 만 명 있어요.", "사람이 1만 명 있어요."),
                            ("사람이 한 만 명 있어요.", "사람이 한만 명 있어요."),
                            ("한 시간 있어요.", "1시간 있어요."),
                            ("사람이 만 명 있어요.", "사람이 10,000명 있어요.")]:
            self.assertEqual(match_ratio(norm(text), self.heard(heard, text)), 1.0, heard)
        self.assertLess(match_ratio(norm("네 시에 봐요."), self.heard("3시에 봐요.", "네 시에 봐요.")), 1.0)
        self.assertEqual(spell_symbols("4시", "ko"), "4 시")
        self.assertEqual(spell_symbols("4시", "fr"), "4시")

    def test_spacing_does_not_count_but_syllables_do(self):
        self.assertEqual(match_ratio(norm("안에 사람이 있어요."), norm("안에사람이 있어요")), 1.0)
        self.assertLess(match_ratio(norm("내가 한 말이야."), norm("내가 한 마리야.")), 1.0)

    def test_syllables(self):
        self.assertEqual(syllables("있어요"), 3)
        self.assertEqual(syllables("가"), 1)
        self.assertIsNone(cut_into_headword("가", 0.9, (0.0, 1.0)))
        self.assertIsNotNone(cut_into_headword("있어요", 0.9, (0.0, 1.0)))

    def test_carrier_glued_to_the_headword(self):
        carrier = norm(CARRIER["ko"])
        self.assertEqual(carrier, ["단어"])
        self.assertTrue(glued_carrier(carrier, ["가"], [["단어가"]]))
        self.assertTrue(glued_carrier(carrier, ["있어요"], [["단어있어요"]]))
        self.assertFalse(glued_carrier(carrier, ["가"], [["단어는"]]))
        self.assertFalse(glued_carrier(carrier, ["가"], [["단어"]]))
        self.assertFalse(glued_carrier(carrier, ["가"], [["관어가"]]))
        self.assertFalse(glued_carrier(carrier, ["가"], []))
        self.assertEqual(headword_tail(["가"], [["단어"], ["가"]]), 1)  # the usual case

    def test_names_with_particles(self):
        names = load_names(self.HUB / "names.txt")
        self.assertTrue({"민수", "민수가", "서울에서", "minsu", "hyunwoo", "hyeonu", "seoul"} <= names)
        self.assertEqual(match_ratio(norm("저는 민수 아내예요."), norm("저는 민소 아내예요."), names), 1.0)
        self.assertEqual(match_ratio(norm("민수가 있어."), norm("민소가 있어."), names), 1.0)
        self.assertEqual(match_ratio(norm("Is Jisu here?"), norm("Is Jiisu here?"), names), 1.0)
        self.assertLess(match_ratio(norm("민수가 있어."), norm("민수가 없어."), names), 1.0)
        self.assertLess(match_ratio(norm("민수가 있어."), norm("미나가 있어."), names), 1.0)  # another cast name
        self.assertLess(match_ratio(norm("유나 있어?"), norm("미나 있어?"), names), 1.0)

    def test_yeyo_after_a_vowel(self):
        target = norm("저는 여기예요.")
        self.assertEqual(korean_yeyo("여기에요", target), "여기예요")
        self.assertEqual(korean_yeyo("여기예요", norm("집이 여기에요.")), "여기에요")
        self.assertEqual(korean_yeyo("사람에요", norm("사람예요")), "사람에요")  # after a consonant: no
        self.assertEqual(korean_yeyo("거기에요", target), "거기에요")  # not in the line

    def test_split_name_joins_before_the_name_tolerance(self):
        names = load_names(self.HUB / "names.txt")
        self.assertEqual(match_ratio(norm("Hyunwoo, stay here."), norm("Hyun Woo stay here."), names), 1.0)
        self.assertLess(match_ratio(norm("Hyunwoo, stay here."), norm("Hyun Woo stay there."), names), 1.0)

    def test_homophones(self):
        h = load_homophones(self.HUB / "homophones.txt")
        self.assertEqual(h["내가"], {"네가"})
        self.assertTrue(same_sounding("네가 한 거야?", "내가 한 거야?", h))
        self.assertFalse(same_sounding("네가 한 거야?", "내가 안 거야?", h))

    def test_female_voice_lines(self):
        tmp = Path(tempfile.mkdtemp())
        entries = tmp / "entries"
        entries.mkdir()
        entry = {"form": "오빠", "meanings": [{"sentences": [
            {"text": "오빠, 어디 있어?", "en": "Oppa, where are you?"},
            {"text": "민수 어디 있어?", "en": "Where is Minsu?"}]}]}
        (entries / "00001 오빠.json").write_text(json.dumps(entry, ensure_ascii=False), encoding="utf-8")
        listed = tmp / "female.txt"
        listed.write_text("# comment\n오빠, 어디 있어?\n\n언니, 나 여기 있어요.  # gone\n", encoding="utf-8")
        voice = load_voice_lines(listed)
        self.assertEqual(voice, {"오빠, 어디 있어?", "언니, 나 여기 있어요."})
        self.assertEqual(missing_voice_lines(voice, entries, "ko"), ["언니, 나 여기 있어요."])
        self.assertEqual(load_voice_lines(tmp / "none.txt"), set())
        self.assertEqual(load_voice_lines(self.HUB / "female.txt"), set())  # 1-100 has none
