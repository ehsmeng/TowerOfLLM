"""Tests for the optional tools/frequency.py hooks (SHORT_WORDS, SHARED, SCRIPT,
TOKEN_RE, preprocess, read_corpus, DEDUPE, registers), the French hooks in french/wordlist.py (elision,
inversion, numbers, 1990 spelling) and the Hebrew hooks in hebrew/wordlist.py
(niqqud from nakdan output, prefixes, names), the Spanish hooks in spanish/wordlist.py
(spelling, capitals, exclusions) and the Korean hooks in korean/
(subtitle reading, forms and registers from Kiwi's morphemes); neither the
nakdan nor Kiwi is run."""

from __future__ import annotations

import re
import types
import unicodedata
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

from korean import corpus as ko_corpus, kiwi as ko_kiwi
from tools import frequency
from tools.frequency import count_forms, load_language_module, tokens

REPO = Path(__file__).resolve().parent.parent


def plain_lang(**extra) -> types.ModuleType:
    mod = types.ModuleType("fake_wordlist")
    mod.modernize = lambda t: t
    mod.split_clitics = lambda t: [t]
    mod.is_excluded = lambda f: False
    for k, v in extra.items():
        setattr(mod, k, v)
    return mod


class CoreHooks(unittest.TestCase):
    def test_one_letter_words_dropped_by_default(self):
        c = count_forms(["Il a un chat à la maison."], plain_lang())
        self.assertNotIn("a", c.forms)
        self.assertNotIn("à", c.forms)

    def test_short_words_kept(self):
        c = count_forms(["Il a un chat à la maison, y a-t-il x?"],
                        plain_lang(SHORT_WORDS={"a", "à", "y"}))
        self.assertEqual(c.forms["a"], 1)
        self.assertEqual(c.forms["à"], 1)
        self.assertEqual(c.forms["y"], 1)
        self.assertNotIn("x", c.forms)

    def test_one_letter_capital_is_case_ambiguous(self):
        c = count_forms(["À demain.", "Il va à Paris."], plain_lang(SHORT_WORDS={"à"}))
        self.assertEqual(c.forms["à"], 2)
        self.assertNotIn("À", c.forms)

    def test_shared_split_in_proportion(self):
        lang = plain_lang(split_clitics=lambda t: ["l'", t[2:]] if t.startswith("l'") else [t],
                          SHARED={"l'": ("le", "la")})
        texts = ["le chat dort", "le chien dort", "le bus part", "la vache dort",
                 "l'homme dort", "l'eau coule", "l'arbre pousse", "l'ami part"]
        c = count_forms(texts, lang)
        self.assertEqual(c.forms["le"], 3 + 3)   # 3 + 4 * 3/4
        self.assertEqual(c.forms["la"], 1 + 1)   # 1 + 4 * 1/4
        self.assertNotIn("l'", c.forms)
        self.assertEqual(c.shared, {"l'": {"le": 3, "la": 1}})

    def test_shared_equal_split_without_targets(self):
        lang = plain_lang(split_clitics=lambda t: ["l'", t[2:]] if t.startswith("l'") else [t],
                          SHARED={"l'": ("le", "la")})
        c = count_forms(["l'homme dort", "l'eau coule"], lang)
        self.assertEqual((c.forms["le"], c.forms["la"]), (1, 1))

    def test_script_and_tokenizer_hooks(self):
        greek = plain_lang(SCRIPT="GREEK")
        self.assertEqual(set(count_forms(["Το σπίτι and house."], greek).forms), {"το", "σπίτι"})
        self.assertEqual(set(count_forms(["Το σπίτι and house."], plain_lang()).forms), {"and", "house"})
        words = plain_lang(TOKEN_RE=re.compile(r"\w+(?:\.\w+)*"))
        self.assertIn("z.b", count_forms(["das ist z.b gut"], words).forms)

    def test_marks_are_not_letters(self):
        # a pointed one-letter form still counts as one letter
        lang = plain_lang(SCRIPT="HEBREW", TOKEN_RE=re.compile("[\u05d0-\u05ea][\u05b0-\u05bc]*"))
        self.assertEqual(count_forms(["\u05d5\u05b0"], lang).forms, {})


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


class HebrewHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.he = load_language_module(REPO / "hebrew")

    def test_matres_vowel_moves_onto_vav(self):
        m = self.he.MATRES
        self.assertEqual(self.he.combine("תום", f"תֹּו{m}ם", []), nfc("תּוֹם"))
        self.assertEqual(self.he.combine("קום", f"קֻו{m}ם", []), nfc("קוּם"))
        self.assertEqual(self.he.combine("סיפר", f"סִי{m}פֵּר", []), nfc("סִיפֵּר"))

    def test_combine_rejects_changed_letters(self):
        with self.assertRaises(ValueError):
            self.he.combine("ספר", "סֵפֶל", [])

    def test_prefixes_split_to_canonical_forms(self):
        text = "ובתולדות האמנות כשהלכתי"
        pointed = "וּבְתוֹלְדוֹת הָאׇמָּנוּת כְּשֶׁהָלַכְתִּי"
        toks = [t for t, _ in tokens(self.he.combine(text, pointed, [2, 10, 18]), self.he)]
        self.assertEqual(toks, [nfc(x) for x in
                                ["וְ", "בְּ", "תּוֹלְדוֹת", "הַ", "אׇמָּנוּת", "כְּשֶׁ", "הָלַכְתִּי"]])

    def test_stem_takes_standalone_pointing(self):
        sp = lambda t: self.he.split_clitics(nfc(t.replace("|", self.he.SEG)))
        self.assertEqual(sp("הַ|סֵּפֶר"), [nfc("הַ"), nfc("סֵפֶר")])          # dagesh forte dropped
        self.assertEqual(sp("בַּ|בַּיִת"), [nfc("בְּ"), nfc("בַּיִת")])        # begadkefat keeps it
        self.assertEqual(sp("בְּ|פִסּוּל"), [nfc("בְּ"), nfc("פִּסּוּל")])      # dagesh lene added
        self.assertEqual(sp("לִ|ילָדִים"), [nfc("לְ"), nfc("יְלָדִים")])        # bare yod gets shva
        self.assertEqual(sp("בַּ|יּוֹם"), [nfc("בְּ"), nfc("יוֹם")])          # ... unless the vav has the vowel
        self.assertEqual(sp("שֶׁ|לֹּא"), [nfc("שֶׁ"), nfc("לֹא")])

    def test_whole_words_not_split(self):
        tok = nfc("בְּ" + self.he.SEG + "בַקָּשָׁה")
        self.assertEqual(self.he.split_clitics(tok), [nfc("בְּבַקָּשָׁה")])

    def test_whole_words_include_today(self):
        tok = nfc("הַ" + self.he.SEG + "יּוֹם")
        self.assertEqual(self.he.split_clitics(tok), [nfc("הַיּוֹם")])

    def test_whole_words_behind_another_prefix(self):
        sp = lambda t: self.he.split_clitics(nfc(t.replace("|", self.he.SEG)))
        self.assertEqual(sp("וְהַ|יּוֹם"), [nfc("וְ"), nfc("הַיּוֹם")])
        self.assertEqual(sp("וּבְ|בַקָּשָׁה"), [nfc("וְ"), nfc("בְּבַקָּשָׁה")])
        self.assertEqual(sp("וְהַ|סֵּפֶר"), [nfc("וְ"), nfc("הַ"), nfc("סֵפֶר")])

    def test_hebrew_geresh_counts_as_ascii(self):
        self.assertEqual(self.he._combine_or_skip("צה״ל", "צַהַ״ל", []), nfc('צַהַ"ל'))
        self.assertTrue(self.he.is_excluded("ג׳ון"))       # names.txt has ג'ון

    def test_bad_nakdan_output_skips_the_sentence(self):
        import contextlib, io
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self.he._combine_or_skip("ספר", "סֵפֶל", []), "")

    def test_cache_lines(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "c.tsv"
            path.write_text("a\u2028b\tx\t1\nc\td\t\npartial\tli", encoding="utf-8")
            self.assertEqual(self.he._read_cache(path), {"a\u2028b": ("x", [1]), "c": ("d", [])})

    def test_spelling_map_to_plene(self):
        self.assertEqual(self.he.modernize(nfc("מְאֹד")), nfc("מְאוֹד"))
        self.assertEqual(self.he.modernize(nfc("מְאוֹד")), nfc("מְאוֹד"))
        for old, new in self.he.MODERN.items():
            self.assertNotIn(new, self.he.MODERN, f"{old} -> {new}")

    def test_geresh_and_gershayim_inside_tokens(self):
        toks = [t for t, _ in tokens('צַהַ"ל אָכַל צִ\'יפְּס-טוֹב', self.he)]
        self.assertEqual(toks, [nfc(x) for x in ['צַהַ"ל', "אָכַל", "צִ'יפְּס", "טוֹב"]])

    def test_names_match_every_pointing(self):
        self.assertTrue(self.he.is_excluded(nfc("תּוֹם")))
        self.assertTrue(self.he.is_excluded("תום"))
        self.assertFalse(self.he.is_excluded(nfc("סֵפֶר")))


class FrenchHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fr = load_language_module(REPO / "french")

    def split(self, tok: str) -> list[str]:
        return [self.fr.modernize(p) for p in self.fr.split_clitics(tok)]

    def test_elision_folds_to_full_form(self):
        cases = {
            "j'ai": ["je", "ai"], "J'ai": ["je", "ai"], "d'eau": ["de", "eau"],
            "n'est": ["ne", "est"], "qu'il": ["que", "il"], "c'est": ["ce", "est"],
            "m'aime": ["me", "aime"], "t'aime": ["te", "aime"], "s'appelle": ["se", "appelle"],
            "jusqu'à": ["jusque", "à"], "lorsqu'on": ["lorsque", "on"],
            "puisqu'elle": ["puisque", "elle"], "l'homme": ["l'", "homme"],
        }
        for tok, want in cases.items():
            self.assertEqual(self.split(tok), want, tok)

    def test_s_before_il_is_si(self):
        self.assertEqual(self.split("s'il"), ["si", "il"])
        self.assertEqual(self.split("S'ils"), ["si", "ils"])
        self.assertEqual(self.split("s'il-vous-plaît"), ["si", "il", "vous", "plait"])

    def test_euphonic_l_on_dropped(self):
        self.assertEqual(self.split("l'on"), ["on"])

    def test_inversion_and_imperative_split(self):
        cases = {
            "a-t-il": ["a", "il"], "est-ce": ["est", "ce"], "Qu'est-ce": ["que", "est", "ce"],
            "n'est-ce": ["ne", "est", "ce"], "donne-moi": ["donne", "moi"],
            "dis-le-moi": ["dis", "le", "moi"], "va-t'en": ["va", "te", "en"],
            "allons-y": ["allons", "y"], "connaît-il": ["connait", "il"],
        }
        for tok, want in cases.items():
            self.assertEqual(self.split(tok), want, tok)
        self.assertEqual(self.split("jour-là"), ["jour", "là"])
        self.assertEqual(self.split("fois-ci"), ["fois", "ci"])

    def test_lexical_words_stay_whole(self):
        for tok in ["aujourd'hui", "quelqu'un", "peut-être", "c'est-à-dire", "rendez-vous",
                    "celui-ci", "celle-là", "moi-même", "après-midi", "chef-d'œuvre"]:
            self.assertEqual(self.fr.split_clitics(tok), [tok], tok)

    def test_numbers_split(self):
        self.assertEqual(self.split("vingt-et-un"), ["vingt", "et", "un"])
        self.assertEqual(self.split("deux-cents"), ["deux", "cents"])
        self.assertEqual(self.split("Quatre-vingt-dix"), ["Quatre", "vingt", "dix"])
        self.assertEqual(self.fr.split_clitics("mille-pattes"), ["mille-pattes"])
        self.assertEqual(self.split("mille-pattes"), ["millepattes"])  # welded, not split

    def test_1990_spelling(self):
        cases = {"connaît": "connait", "Boîte": "Boite", "goût": "gout", "août": "aout",
                 "événement": "évènement", "céderai": "cèderai", "aiguë": "aigüe",
                 "week-end": "weekend", "oignon": "ognon", "ruisselle": "ruissèle",
                 "sûre": "sure", "coeur": "cœur", "porte-monnaie": "portemonnaie",
                 "pique-nique": "piquenique"}
        for old, new in cases.items():
            self.assertEqual(self.fr.modernize(old), new, old)
        for kept in ["sûr", "mûr", "dû", "crû", "jeûne", "fût", "eût", "fîmes", "plaît-il"]:
            self.assertEqual(self.fr.modernize(kept), kept, kept)

    def test_spelling_map_is_one_way(self):
        # no rectified form is itself rewritten again
        for old, new in self.fr.MODERN.items():
            self.assertNotIn(new, self.fr.MODERN, f"{old} -> {new}")

    def test_fold_lower_and_names(self):
        self.assertEqual(self.fr.modernize("Monsieur"), "monsieur")
        self.assertEqual(self.fr.modernize("Dieu"), "Dieu")
        self.assertTrue(self.fr.is_excluded("Tom"))
        self.assertFalse(self.fr.is_excluded("France"))


class SpanishHooks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.es = load_language_module(REPO / "spanish")

    def words(self, text: str) -> list[str]:
        return [t for t, _ in tokens(text, self.es)]

    def test_inverted_marks_quotes_and_accents(self):
        self.assertEqual(self.words("¿Está «él» aquí? ¡Sí, mañana!"),
                         ["Está", "él", "aquí", "Sí", "mañana"])
        self.assertEqual(self.words("Un pingüino u otro"), ["Un", "pingüino", "u", "otro"])

    def test_sentence_capital_folds_after_inverted_mark(self):
        c = count_forms(["¿Qué es?", "No sé qué es.", "Pero ¡qué día!"], self.es)
        self.assertEqual(c.forms["qué"], 3)
        self.assertNotIn("Qué", c.forms)

    def test_attached_pronouns_and_contractions_stay_whole(self):
        self.assertEqual(self.words("dámelo al decirte del hacerlo"),
                         ["dámelo", "al", "decirte", "del", "hacerlo"])

    def test_spelling(self):
        cases = {"sólo": "solo", "Éste": "Este", "aquéllas": "aquellas", "guión": "guion",
                 "ó": "o", "fué": "fue", "video": "vídeo", "navidad": "Navidad"}
        for old, new in cases.items():
            self.assertEqual(self.es.modernize(old), new, old)
        for kept in ["tú", "sí", "él", "está", "qué", "cómo", "aún", "mí", "té", "sé", "dé", "más"]:
            self.assertEqual(self.es.modernize(kept), kept, kept)

    def test_spelling_map_is_one_way(self):
        for old, new in self.es.MODERN.items():
            self.assertNotIn(new, self.es.MODERN, f"{old} -> {new}")

    def test_fold_lower_and_names(self):
        self.assertEqual(self.es.modernize("Estados"), "estados")
        self.assertEqual(self.es.modernize("Dios"), "Dios")
        for form in ["Tom", "vos", "computadora"]:
            self.assertTrue(self.es.is_excluded(form), form)
        for form in ["España", "vosotros", "ordenador", "carro"]:
            self.assertFalse(self.es.is_excluded(form), form)

    def test_name_parts_are_excluded_but_not_names(self):
        # names.txt is lowercased by the audio check, so a common word must not be in it.
        listed = {form.lower() for form in self.es.NAMES}
        for form in ["Nueva", "Nuevo", "Gran", "Buenos"]:
            self.assertTrue(self.es.is_excluded(form), form)
            self.assertFalse(self.es.is_excluded(form.lower()), form)
            self.assertNotIn(form.lower(), listed)


class BuildHooks(unittest.TestCase):
    """read_corpus, DEDUPE and registers, through frequency.build."""

    def build(self, **hooks):
        lang = plain_lang(EXPORT_URL="x", read_corpus=lambda p: iter(enumerate(["Ja gut", "Ja gut", "gut so"], 1)),
                          **hooks)
        with TemporaryDirectory() as d:
            root = Path(d)
            (root / "language.toml").write_text('code="xx"\nname="X"\nnative_name="X"\nword_count=3\n'
                                                'max_reorder=50\nsource="s"\nregisters=["casual"]\n')
            with mock.patch.object(frequency, "load_language_module", lambda r: lang), \
                 mock.patch.object(frequency, "fetch", lambda u, r: frequency.Download(root, "u", "h", "d")):
                return frequency.build(root)

    def test_dedupe_is_the_default(self):
        wl = self.build()
        self.assertEqual({w.form: w.count for w in wl.words}, {"gut": 2, "ja": 1, "so": 1})
        self.assertIn("1 near-duplicates dropped", wl.notes)
        self.assertTrue(all(w.register is None for w in wl.words))

    def test_repeats_kept_and_registers_set(self):
        wl = self.build(DEDUPE=False, registers=lambda counts: {"ja": "casual"} if counts["ja"] == 2 else {})
        self.assertEqual({w.form: (w.count, w.register) for w in wl.words},
                         {"gut": (3, None), "ja": (2, "casual"), "so": (1, None)})
        self.assertIn("3 lines counted, repeats included", wl.notes)


def morphs(spec: str) -> list[ko_kiwi.Morph]:
    """"form/TAG/start/len ..." as korean/kiwi.py caches it."""
    return ko_kiwi.read_line(f"1\tx\t{spec}")[2]


class KoreanHooks(unittest.TestCase):
    """The morphemes below are Kiwi 0.25.1's output for each line."""

    def forms(self, line: str, spec: str) -> str:
        return " ".join(u.form for u in ko_kiwi.units(line, morphs(spec)))

    def registers(self, line: str, spec: str) -> dict:
        return {u.form: r for u in ko_kiwi.units(line, morphs(spec)) if (r := ko_kiwi.register(u))}

    def test_contraction_whole_particle_split(self):
        self.assertEqual(self.forms("난 학교에 갔어요.", "나/NP/0/1 ᆫ/JX/0/1 학교/NNG/2/2 에/JKB/4/1 "
                                    "가/VV/6/1 었/EP/6/1 어요/EF/7/2 ./SF/9/1"), "난 학교 에 갔어요")

    def test_whole_pronouns_and_missing_spaces(self):
        self.assertEqual(self.forms("내가 할수있어요", "나/NP/0/1 가/JKS/1/1 하/VV/3/1 ᆯ/ETM/3/1 수/NNB/4/1 "
                                    "있/VA/5/1 어요/EF/6/2"), "내가 할 수 있어요")
        self.assertEqual(self.forms("누가 그랬어?", "누구/NP/0/1 가/JKS/1/1 그러/VV/3/2 었/EP/4/1 어/EF/5/1 ?/SF/6/1"),
                         "누가 그랬어")

    def test_copula_and_plural_split(self):
        self.assertEqual(self.forms("친구들이에요", "친구/NNG/0/2 들/XSN/2/1 이/VCP/3/1 에요/EF/4/2"), "친구 들 이에요")

    def test_noun_verb_stays_whole(self):
        self.assertEqual(self.forms("사랑해요", "사랑/NNG/0/2 하/XSV/2/1 어요/EF/2/2"), "사랑해요")

    def test_polite_particle_after_particle_is_split(self):
        self.assertEqual(self.forms("잠깐만요!", "잠깐/NNG/0/2 만/JX/2/1 요/EF/3/1 !/SF/4/1"), "잠깐 만 요")

    def test_spelling_fixed_by_tag(self):
        self.assertEqual(self.forms("내 꺼야", "나/NP/0/1 의/JKG/0/1 꺼/NNB/2/1 이/VCP/3/0 야/EF/3/1"), "내 거 야")
        self.assertEqual(self.forms("친구에요", "친구/NNG/0/2 이/VCP/2/0 에요/EF/2/2"), "친구 예요")
        self.assertEqual(self.forms("할께요", "하/VV/0/1 ᆯ께요/EF/0/3"), "할게요")

    def test_digits_and_punctuation_are_no_forms(self):
        self.assertEqual(self.forms("3시!", "3/SN/0/1 시/NNB/1/1 !/SF/2/1"), "시")

    def test_register_from_final_ending(self):
        self.assertEqual(self.registers("있어.", "있/VA/0/1 어/EF/1/1 ./SF/2/1"), {"있어": "casual"})
        self.assertEqual(self.registers("있어요", "있/VA/0/1 어요/EF/1/2"), {"있어요": "polite"})
        self.assertEqual(self.registers("감사합니다", "감사/NNG/0/2 하/XSA/2/1 ᆸ니다/EF/2/3"), {"감사합니다": "polite"})

    def test_connective_endings_have_no_register(self):
        self.assertEqual(self.registers("기다려 줘", "기다리/VV/0/3 어/EC/2/1 주/VX/4/1 어/EF/4/1"), {"줘": "casual"})
        self.assertEqual(self.registers("오니까", "오/VV/0/1 니까/EC/1/2"), {})

    def test_form_register_needs_a_clear_share(self):
        lang = load_language_module(REPO / "korean")
        lang._registers["casual"].update({"있어": 60, "저": 3, "해": 50})
        lang._registers["polite"].update({"저": 57, "있어요": 99, "해": 10})
        self.assertEqual(lang.registers({"있어": 100, "있어요": 100, "저": 200, "해": 100}),
                         {"있어": "casual", "있어요": "polite"})

    def test_subtitle_lines_cleaned(self):
        self.assertEqual(ko_corpus.clean('<time id="T1S" value="0" />\n- \u202a(웃음) 안녕 &amp; 잘 가\n'), "안녕 & 잘 가")
        self.assertEqual(ko_corpus.clean("자막 제작: 홍길동"), "")
        self.assertEqual(ko_corpus.clean("OK!"), "")

    def test_one_subtitle_per_recent_title(self):
        p = "OpenSubtitles/raw/ko/"
        self.assertEqual(ko_corpus.members([(p + "2009/1/a.xml", 9), (p + "2015/2/b.xml", 5), (p + "2015/2/c.xml", 7),
                                            (p + "2015/3/d.xml", 1), ("INFO", 3)]),
                         [p + "2015/2/c.xml", p + "2015/3/d.xml"])


if __name__ == "__main__":
    unittest.main()
