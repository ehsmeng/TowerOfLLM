"""Tests for the Spanish content hooks in spanish/wordlist.py (check_text,
normalize_text, review_texts, PROMPT, the cast, VERBS) and for how tools.checker,
tools.generate and tools.verbs use them. The word-list hooks are tested in test_frequency.py.
The hunspell test is skipped on a host without hunspell's es_ES dictionary.
No API calls.  Run: python -m unittest tools.test_spanish"""

from __future__ import annotations

import unittest
from pathlib import Path

from tools.checker import Vocabulary
from tools.frequency import load_language_module
from tools.generate import prompts_for
from tools.schema import WordList, WordListItem, load_config
from tools.verbs import (GenExample, GenForm, GenTense, check_verb, crosscheck, load_verb_lang,
                         patch_fields, uses_form)

REPO = Path(__file__).resolve().parent.parent
ES = load_language_module(REPO / "spanish")
VL = load_verb_lang(REPO / "spanish")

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


def kk(form, *tags):
    return {"form": form, "tags": list(tags)}


_P6 = [("first-person", "singular"), ("second-person", "singular"), ("third-person", "singular"),
       ("first-person", "plural"), ("second-person", "plural"), ("third-person", "plural")]


def table(tags, forms):
    return [kk(f, *tags, *p) for f, p in zip(forms.split(), _P6)]


# kaikki rows as the extract has them (2026-12): the verb's table, then the reflexive one.
IR = ([kk("no-table-tags", "table-tags"), kk("ir", "infinitive"), kk("yendo", "gerund"),
       kk("ido", "masculine", "participle", "past", "singular"),
       kk("ida", "feminine", "participle", "past", "singular")]
      + table(["indicative", "present"], "voy vas va vamos vais van")
      + [kk("vás", "indicative", "present", "second-person", "singular", "vos-form")]
      + table(["indicative", "preterite"], "fui fuiste fue fuimos fuisteis fueron")
      + table(["indicative", "imperfect"], "iba ibas iba íbamos ibais iban")
      + table(["indicative", "future"], "iré irás irá iremos iréis irán")
      + table(["indicative", "conditional"], "iría irías iría iríamos iríais irían")
      + table(["subjunctive", "present"], "vaya vayas vaya vayamos vayáis vayan")
      + table(["subjunctive", "imperfect"], "fuera fueras fuera fuéramos fuerais fueran")
      + table(["subjunctive", "future"], "fuere fueres fuere fuéremos fuereis fueren")
      + [kk("ve", "imperative", "informal", "second-person", "singular"),
         kk("andá", "imperative", "informal", "second-person", "singular", "vos-form"),
         kk("vaya", "formal", "imperative", "second-person-semantically", "singular", "third-person"),
         kk("vamos", "first-person", "imperative", "plural"),
         kk("id", "imperative", "plural", "second-person"),
         kk("vayan", "formal", "imperative", "plural", "second-person-semantically", "third-person"),
         kk("vayas", "imperative", "negative", "second-person", "singular"),
         kk("irse", "infinitive"), kk("yéndose", "gerund"),
         kk("me voy", "first-person", "indicative", "present", "singular"),
         kk("vete", "imperative", "informal", "second-person", "singular"),
         kk("irte", "combined-form", "infinitive", "object-second-person", "object-singular"),
         kk("idle", "combined-form", "error-unrecognized-form", "imperative", "second-person", "singular"),
         kk("idx", "error-unrecognized-form", "indicative", "present"),
         kk("-", "combined-form", "imperative", "second-person", "singular")])
HABER = ([kk("haber", "infinitive"), kk("habido", "participle", "past")]
         + table(["indicative", "present"], "he has ha hemos habéis han")
         + [kk("hay", "indicative", "present", "singular", "third-person")]
         + table(["indicative", "preterite"], "hube hubiste hubo hubimos hubisteis hubieron")
         + [kk("habed", "imperative", "plural", "second-person")])
INDEX = {w: VL.make_paradigm(w, f) for w, f in (("ir", IR), ("haber", HABER))}


def ir_verb():
    cells = VL.expected(INDEX["ir"], INDEX)
    tenses = [GenTense(tense=t, forms=[GenForm(person=p, form=cells[t][p][0]) for p in VL.persons_of(t)],
                       examples=[GenExample(person=p, text=f"Hoy {cells[t][p][0]} a casa.", en="e")
                                 for p in VL.persons_of(t)])
              for t in VL.tense_ids]
    return VL.model(base="ir", translation="to go", gerund="yendo", past_participle="ido", tenses=tenses)


class Verbs(unittest.TestCase):
    def test_paradigm(self):
        p = INDEX["ir"]
        self.assertEqual(set(p["table"]), set(VL.tense_ids) - {"preterito_perfecto"})
        self.assertEqual(p["table"]["presente"]["yo"], ["voy"])          # not "me voy"
        self.assertEqual(p["table"]["presente"]["tú"], ["vas"])          # not voseo
        self.assertEqual(p["table"]["subjuntivo_presente"]["yo"], ["vaya"])
        self.assertEqual(p["table"]["imperativo"], {
            "tú": ["ve"], "usted": ["vaya"], "nosotros/nosotras": ["vamos"],
            "vosotros/vosotras": ["id"], "ustedes": ["vayan"]})
        self.assertEqual(p["participles"], {"gerund": ["yendo"], "past": ["ido"]})
        self.assertLessEqual({"vete", "irte", "idle", "ida", "fuera", "irse"}, set(p["forms"]))
        self.assertFalse({"vás", "andá", "fuere", "idx", "me voy", "-"} & set(p["forms"]))

    def test_perfect_is_built_from_haber(self):
        cells = VL.expected(INDEX["ir"], INDEX)["preterito_perfecto"]
        self.assertEqual([cells[p] for p in VL.finite_persons],
                         [["he ido"], ["has ido"], ["ha ido"], ["hemos ido"], ["habéis ido"], ["han ido"]])

    def test_exceptions(self):
        cells = VL.expected(INDEX["haber"], INDEX)
        self.assertEqual(cells["presente"]["él/ella/usted"], ["ha / hay"])
        self.assertEqual(cells["preterito_perfecto"], {"él/ella/usted": ["ha habido"]})
        self.assertEqual(cells["preterito_indefinido"], {"él/ella/usted": ["hubo"]})
        self.assertNotIn("imperativo", cells)
        self.assertTrue(uses_form("Hay pan en casa.", "ha / hay", "haber", "habido", VL))
        self.assertFalse(uses_form("Ella ha comido.", "ha / hay", "haber", "habido", VL))
        for verb in ("haber", "poder", "deber", "gustar"):
            self.assertIn("Leave out the imperativo", VL.verb_hint(verb))
        self.assertEqual(VL.verb_hint("ir"), "")

    def test_exceptions_in_the_imperative(self):
        def imperative(verb, form):
            p = VL.make_paradigm(verb, [kk(form, "imperative", "informal", "second-person", "singular"),
                                        kk("x", "imperative", "plural", "second-person")])
            return p["table"]["imperativo"], p["absent"]
        self.assertEqual(imperative("estar", "está"),
                         ({"tú": ["está / estate"], "vosotros/vosotras": ["x"]}, {}))
        self.assertEqual(imperative("saber", "sabe"), ({"vosotros/vosotras": ["x"]}, {"imperativo": ["tú"]}))
        self.assertTrue(uses_form("Estate quieto, Pablo.", "está / estate", "estar", "estado", VL))
        self.assertFalse(uses_form("Está quieto, Pablo.", "está / estate", "estar", "estado", VL))

    def test_keep_and_entry_base(self):
        p = INDEX["ir"]
        self.assertTrue(VL.keep_verb({"word": "ir", "senses": [{"tags": []}]}, p))
        self.assertTrue(VL.keep_verb({"word": "ir", "senses": [{"tags": ["obsolete"]}, {}]}, p))
        for rec in ({"word": "quejarse"}, {"word": "her", "senses": [{"tags": ["alt-of", "archaic"]}]},
                    {"word": "hechar", "senses": [{"alt_of": [{"word": "echar"}]}]}):
            self.assertFalse(VL.keep_verb(rec, p), rec)
        self.assertFalse(VL.keep_verb({"word": "ir"}, {**p, "table": {}}))
        self.assertEqual([VL.entry_base(b) for b in ("parecerse", "irse", "reírse", "ser", "coser")],
                         ["parecer", "ir", "reír", "ser", "coser"])

    def test_good_verb(self):
        g = ir_verb()
        self.assertEqual(check_verb(g, "ir", VL, INDEX["ir"]), [])
        self.assertEqual(crosscheck(g, INDEX["ir"], VL, INDEX), ([], 49, 0))
        self.assertEqual(patch_fields(VL.model), ["translation", "gerund", "past_participle"])

    def test_bad_cells_and_examples(self):
        g = ir_verb()
        g.gerund = "iendo"
        g.tenses[0].forms[0].form = "me voy"
        g.tenses[2].forms[2].form = "fué"
        errs = "\n".join(check_verb(g, "ir", VL, INDEX["ir"]))
        self.assertIn("presente.yo: write the bare form, without 'me'", errs)
        self.assertIn("'fué' is old spelling (write 'fue')", errs)
        self.assertIn("participle.gerund: 'iendo'", "\n".join(crosscheck(g, INDEX["ir"], VL, INDEX)[0]))
        for bad in ["Voy a las 3.", "Voy a el cine.", "Vas tú?", "Sólo voy yo."]:
            self.assertEqual(len(VL.check_example(bad, "voy", "presente")), 1, bad)
        self.assertEqual(VL.check_example("Solo voy al cine.", "voy", "presente"), [])
        self.assertFalse(uses_form("Vete a casa.", "ve", "ir", "ido", VL))

    def test_prompts(self):
        for key in ("gen", "repair"):
            self.assertIn(", ".join(ES.PEOPLE), VL.prompts[key])
            self.assertIn(ES.PLACES, VL.prompts[key])
            self.assertNotIn("PEOPLE", VL.prompts[key])
            self.assertNotIn("PLACES", VL.prompts[key])
        for t in VL.tense_ids:
            self.assertIn(t, VL.prompts["gen"])


if __name__ == "__main__":
    unittest.main()
