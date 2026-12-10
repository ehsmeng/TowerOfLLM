"""Tests for the optional tools/frequency.py hooks (SHORT_WORDS, SHARED, SCRIPT,
TOKEN_RE, preprocess), the French hooks in french/wordlist.py (elision,
inversion, numbers, 1990 spelling) and the Hebrew hooks in hebrew/wordlist.py
(niqqud from nakdan output, prefixes, names); the nakdan itself is not run."""

from __future__ import annotations

import re
import types
import unicodedata
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
