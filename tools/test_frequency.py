"""Tests for the optional tools/frequency.py hooks (SHORT_WORDS, SHARED) and the
French hooks in french/wordlist.py (elision, inversion, numbers, 1990 spelling)."""

from __future__ import annotations

import types
import unittest
from pathlib import Path

from tools.frequency import count_forms, load_language_module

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
