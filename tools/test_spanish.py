"""Tests for the Spanish content hooks in spanish/wordlist.py (check_text,
normalize_text, review_texts, PROMPT, the cast) and for how tools.checker and
tools.generate use them. The word-list hooks are tested in test_frequency.py.
The hunspell test is skipped on a host without hunspell's es_ES dictionary.
No API calls.  Run: python -m unittest tools.test_spanish"""

from __future__ import annotations

import unittest
from pathlib import Path

from tools.checker import Vocabulary
from tools.frequency import load_language_module
from tools.generate import prompts_for
from tools.schema import WordList, WordListItem, load_config

REPO = Path(__file__).resolve().parent.parent
ES = load_language_module(REPO / "spanish")

FORMS = ["él", "está", "solo", "quiero", "este", "dan", "agua", "qué", "pero"]
WORDS = WordList(1, "es", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                                for i, f in enumerate(FORMS, 1)])
VOCAB = Vocabulary.for_language(WORDS, ES)


class CheckText(unittest.TestCase):
    def tokens(self, text):
        return [t for t, _ in ES.check_text(text)]

    def test_opening_and_closing_marks(self):
        for good in ["¿Está él?", "Sí, ¿y tú?", "¡No! ¿Qué es?", "¡¿Qué?!", "¡Sí!!", "¡¡Sí!!", "No está."]:
            self.assertEqual(ES.check_text(good), [], good)
        self.assertEqual(ES.check_text("Está él?"), [("?", "missing opening ¿")])
        self.assertEqual(ES.check_text("¿Qué es? Está aquí?"), [("?", "missing opening ¿")])
        self.assertEqual(ES.check_text("Qué día!"), [("!", "missing opening ¡")])
        self.assertEqual(ES.check_text("¿Está él."), [("¿", "missing closing ?")])
        self.assertEqual(ES.check_text("¿Está él. ¿Quién es?"), [("¿", "missing closing ?")])
        self.assertEqual(ES.check_text("¡No. ¡Sí!"), [("¡", "missing closing !")])

    def test_contractions(self):
        self.assertEqual(ES.check_text("Voy a el trabajo."), [("a el", "not contracted (write 'al')")])
        self.assertEqual(ES.check_text("Es de el padre."), [("de el", "not contracted (write 'del')")])
        for good in ["Es de él.", "Quiero a él.", "Voy al trabajo.", "Para el padre.", "Sale de El Escorial."]:
            self.assertEqual(ES.check_text(good), [], good)

    def test_y_and_o_before_the_same_sound(self):
        self.assertEqual(ES.check_text("Habla francés y inglés."), [("y inglés", "write 'e' before 'inglés'")])
        for bad in ["Padre y hijo.", "Uno o otro.", "Siete o ocho.", "Mujer o hombre.", "Él e Ana.", "Dos u tres."]:
            self.assertEqual(len(self.tokens(bad)), 1, bad)
        for good in ["Francés e inglés.", "Padre e hijo.", "Uno u otro.", "Agua y hielo.", "Tú y yo.",
                     "¿Y Inés?", "Dos o tres.", "Y hoy, nada."]:
            self.assertEqual(ES.check_text(good), [], good)


class Checker(unittest.TestCase):
    def test_old_accents_are_violations(self):
        self.assertEqual(VOCAB.check("Solo quiero este.", 9, "", ES), [])
        self.assertEqual([v.token for v in VOCAB.check("Sólo quiero éste.", 9, "", ES)], ["Sólo", "éste"])

    def test_check_text_is_wired_in(self):
        self.assertIn("missing opening ¿", [v.reason for v in VOCAB.check("Está él?", 9, "", ES)])


class NormalizeText(unittest.TestCase):
    def test_typography(self):
        cases = {"¿ Está él ?": "¿Está él?", "  Sí ,  está . ": "Sí, está.",
                 '"No", dijo.': "«No», dijo.", "“ No ”, dijo.": "«No», dijo.",
                 '“Dijo "no" ayer”': "«Dijo «no» ayer»", '"Dijo “no” ayer"': "«Dijo «no» ayer»",
                 '“No", dijo.': "«No», dijo.",
                 "« Sí »": "«Sí»", "está": "está", "¡No !": "¡No!"}
        for raw, want in cases.items():
            self.assertEqual(ES.normalize_text(raw), want, raw)
            self.assertEqual(ES.normalize_text(want), want, want)


class Cast(unittest.TestCase):
    def test_cast_is_in_names_and_suggested(self):
        for name in ES.PEOPLE:
            self.assertEqual(ES.NAMES[name], "person")
        for city in ES.CITIES:
            self.assertEqual(ES.NAMES[city], "place")
        p = prompts_for(load_config(REPO / "spanish"), ES, WORDS)
        self.assertEqual(set(p.people), set(ES.PEOPLE))
        self.assertIn(ES.PLACES, p.system)

    def test_names_that_are_course_words_stay_out(self):
        self.assertFalse({"Dan", "Linda", "Lucía", "Marco", "Julio"} & set(ES.PEOPLE))


@unittest.skipIf(ES.check_ready(), "hunspell es_ES not installed")
class Hunspell(unittest.TestCase):
    def test_flags_misspelling_and_skips_names(self):
        ok, bad, name = ES.review_texts(["¿Está él aquí?", "Mañana tengo trabjo.", "Norah y Sami están bien."])
        self.assertEqual((ok, name), ([], []))
        self.assertEqual(len(bad), 1)
        self.assertTrue(bad[0].startswith(ES.SPELLING_REVIEW + " trabjo"))
        self.assertEqual(len(ES.review_texts(["El trabjo-físico está."])[0]), 1)
        self.assertEqual(ES.review_texts(["Al-Sayib está bien."]), [[]])


if __name__ == "__main__":
    unittest.main()
