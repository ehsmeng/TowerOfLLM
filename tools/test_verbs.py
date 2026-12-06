"""Offline tests for tools/verbs.py (no API calls).  Run: python -m unittest tools.test_verbs"""

from __future__ import annotations

import unittest

from tools.schema import Entry, Meaning, Verbs, WordList, WordListItem, from_dict, to_dict
from tools.verbs import (OTHER, REPO, GenExample, GenForm, GenTense, GenVerb, GenRepair,
                         RepairAction, Repair, ReviewIssue, VerbReview, candidates, check_verb,
                         count_note, crosscheck, load_verb_lang, paradigm, rank, readings,
                         repair_verb, to_verb, uses_form)

DE = load_verb_lang(REPO / "german")
FINITE_PERSONS, PERSONS, kaikki_cell = DE.finite_persons, DE.persons, DE.kaikki_cell


def wl(*pairs):
    return WordList(1, "de", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=c)
                                   for i, (f, c) in enumerate(pairs, 1)])


SEIN = {"forms": ["bin", "ist", "sein", "war", "gewesen"], "table": {}, "participles": {}}
MEINEN = {"forms": ["meine", "meinen", "meint"], "table": {}, "participles": {}}
HABEN = {"forms": ["habe", "hat", "haben"], "table": {}, "participles": {}}
LEMMA = {"bin": "sein", "ist": "sein", "sein": "sein", "war": "sein", "gewesen": "sein",
         "seinen": "sein", "meine": "mein", "meint": "meinen", "hat": "haben", "habe": "haben"}


def lem(w):
    return LEMMA.get(w, w)


class Kaikki(unittest.TestCase):
    def test_cells(self):
        self.assertEqual(kaikki_cell({"first-person", "indicative", "present", "singular"}), ("praesens", "ich"))
        self.assertEqual(kaikki_cell({"indicative", "multiword-construction", "perfect", "plural",
                                      "third-person"}), ("perfekt", "sie/Sie"))
        self.assertEqual(kaikki_cell({"second-person", "singular", "subjunctive", "subjunctive-ii"}),
                         ("konjunktiv_ii", "du"))
        self.assertEqual(kaikki_cell({"imperative", "plural", "second-person"}), ("imperativ", "ihr"))
        # future subjunctive and infinitives are not table cells we use
        self.assertIsNone(kaikki_cell({"first-person", "future", "future-i", "multiword-construction",
                                       "singular", "subjunctive", "subjunctive-i"}))
        self.assertIsNone(kaikki_cell({"future", "future-i", "infinitive", "multiword-construction"}))

    def test_paradigm(self):
        p = paradigm([
            {"form": "irregular", "tags": ["table-tags"]},
            {"form": "haben", "tags": ["auxiliary"]},
            {"form": "getan", "tags": ["participle", "past"]},
            {"form": "tue", "tags": ["first-person", "indicative", "present", "singular"]},
            {"form": "habe getan", "tags": ["first-person", "indicative", "multiword-construction",
                                            "perfect", "singular"]},
        ], kaikki_cell)
        self.assertEqual(p["forms"], ["getan", "tue"])
        self.assertEqual(p["table"]["perfekt"]["ich"], ["habe getan"])
        self.assertEqual(p["participles"], {"past": ["getan"]})


class Ranking(unittest.TestCase):
    def setUp(self):
        self.words = wl(("bin", 100), ("meine", 50), ("hat", 40), ("sein", 30), ("seinen", 20),
                        ("gewesen", 10), ("meint", 5))
        meine = Entry(1, "de", 2, "meine", "mein", "my", [
            Meaning("my", "mein", "DET"), Meaning("(I) mean", "meinen", "VERB")])
        self.verbs = {"sein": SEIN, "meinen": MEINEN, "haben": HABEN}
        self.rs, self.dis = readings(self.words, {2: meine}, self.verbs, lem, {"sein", "meine"})

    def test_readings(self):
        r = self.rs
        self.assertFalse(r["bin"].ambiguous)
        self.assertTrue(r["meine"].ambiguous)          # entry has DET + VERB meanings
        self.assertEqual(r["meine"].verbs, {"meinen"})
        self.assertTrue(r["sein"].ambiguous)           # kaikki lists possessive "sein"
        self.assertNotIn("seinen", r)                  # lemma "sein" but not in its paradigm
        self.assertEqual(self.dis, ["meine: entry bases ['meinen'], simplemma 'mein'"])

    def test_candidates_bound(self):
        # lower: sein 110, haben 40, meinen 5; upper adds ambiguous forms
        self.assertEqual(candidates(self.rs, 1), ["sein"])
        self.assertEqual(set(candidates(self.rs, 2)), {"sein", "meinen", "haben"})

    def test_rank_with_shares(self):
        shares = {"meine": {"meinen": 0.04, OTHER: 0.96}, "sein": {"sein": 0.2, OTHER: 0.8}}
        top = rank(self.rs, shares, 3)
        self.assertEqual([t.base for t in top], ["sein", "haben", "meinen"])
        sein = top[0]
        self.assertEqual(sein.total, 100 + 10 + 6)
        self.assertEqual([(s.form, s.count, s.verb_share) for s in sein.splits], [("sein", 30, 0.2)])
        self.assertEqual(sein.splits[0].notes, "rest: non-verb 80%")
        self.assertEqual(top[2].total, 5 + 2)
        self.assertIn("split: sein 6 of 30", count_note(sein))

    def test_missing_share_not_counted(self):
        top = rank(self.rs, {}, 3)
        self.assertEqual(top[0].total, 110)


def tense(tid, forms, texts=None, persons=None):
    persons = persons or FINITE_PERSONS
    texts = texts or [f"x {f} x." for f in forms]
    return GenTense(tense=tid, forms=[GenForm(person=p, form=f) for p, f in zip(persons, forms)],
                    examples=[GenExample(person=p, text=t, en="e") for p, t in zip(persons, texts)])


def sein_verb(**over):
    six = lambda *f: list(f)
    ts = [
        tense("praesens", six("bin", "bist", "ist", "sind", "seid", "sind")),
        tense("praeteritum", six("war", "warst", "war", "waren", "wart", "waren")),
        tense("perfekt", six(*[a + " gewesen" for a in ("bin", "bist", "ist", "sind", "seid", "sind")])),
        tense("plusquamperfekt", six(*[a + " gewesen" for a in ("war", "warst", "war", "waren", "wart", "waren")])),
        tense("futur_i", six(*[a + " sein" for a in ("werde", "wirst", "wird", "werden", "werdet", "werden")])),
        tense("futur_ii", six(*[a + " gewesen sein" for a in ("werde", "wirst", "wird", "werden", "werdet", "werden")])),
        tense("konjunktiv_i", six("sei", "seist", "sei", "seien", "seiet", "seien")),
        tense("konjunktiv_ii", six("wäre", "wärst", "wäre", "wären", "wärt", "wären")),
        tense("imperativ", ["sei", "seid", "seien Sie"], persons=["du", "ihr", "Sie"]),
    ]
    d = dict(base="sein", translation="to be", present_participle="seiend",
             past_participle="gewesen", tenses=ts)
    d.update(over)
    return GenVerb(**d)


class Checks(unittest.TestCase):
    def test_uses_form(self):
        self.assertTrue(uses_form("Ich bin müde.", "bin", "sein", "gewesen", DE))
        self.assertTrue(uses_form("Wo bist du gewesen?", "bist gewesen", "sein", "gewesen", DE))
        self.assertTrue(uses_form("Ich fange morgen an.", "fange an", "anfangen", "angefangen", DE))
        self.assertTrue(uses_form("Ich habe nicht kommen können.", "habe gekonnt", "können", "gekonnt", DE))
        self.assertFalse(uses_form("Ich habe nicht gekonnt.", "habe gewollt", "wollen", "gewollt", DE))
        self.assertFalse(uses_form("Ich war müde.", "bin", "sein", "gewesen", DE))

    def test_good_verb(self):
        self.assertEqual(check_verb(sein_verb(), "sein", DE), [])

    def test_imperative_optional_others_not(self):
        v = sein_verb()
        v.tenses = v.tenses[:-1]
        self.assertEqual(check_verb(v, "sein", DE), [])
        v.tenses = v.tenses[1:]
        self.assertTrue(any("tenses must be" in e for e in check_verb(v, "sein", DE)))

    def test_bad_example_and_persons(self):
        v = sein_verb()
        v.tenses[0].examples[0].text = "Ich war müde."
        v.tenses[1].forms = v.tenses[1].forms[:5]
        errs = check_verb(v, "sein", DE)
        self.assertTrue(any("praesens.ich" in e and "does not use" in e for e in errs))
        self.assertTrue(any("praeteritum: missing persons" in e for e in errs))

    def test_crosscheck(self):
        p = {"table": {"praesens": {"ich": ["bin"], "du": ["bist"]},
                       "konjunktiv_i": {"sie/Sie": ["seien"]},
                       "konjunktiv_ii": {"du": ["wärst", "wärest"]}},
             "participles": {"past": ["gewesen"]}}
        p["table"]["imperativ"] = {"du": ["sei"], "ihr": ["seid"]}
        v = sein_verb()
        bad, checked, missing = crosscheck(v, p, DE)
        self.assertEqual(bad, [])
        self.assertEqual(checked, 8)                   # bin, bist, seien, wärst, sei, seid, seien Sie (derived), past
        # no kaikki imperative (modal verbs): omitting it is fine, nothing derived
        modal = sein_verb()
        modal.tenses = modal.tenses[:-1]
        no_imp = {"table": {k: c for k, c in p["table"].items() if k != "imperativ"}, "participles": {}}
        self.assertEqual(crosscheck(modal, no_imp, DE)[0], [])
        self.assertEqual(crosscheck(modal, p, DE)[0], ["tenses omitted but in kaikki: ['imperativ']"])
        # with a kaikki imperative, Sie may come from the present ("tun Sie") or Konjunktiv I
        tun = {"table": {"praesens": {"sie/Sie": ["tun"]}, "konjunktiv_i": {"sie/Sie": ["tuen"]},
                         "imperativ": {"du": ["tu"]}}, "participles": {}}
        self.assertEqual(DE.expected(tun)["imperativ"]["Sie"], ["tun Sie", "tuen Sie"])
        sep = {"table": {"praesens": {"sie/Sie": ["fangen an"]}, "imperativ": {"du": ["fang an"]}}}
        self.assertEqual(DE.expected(sep)["imperativ"]["Sie"], ["fangen Sie an"])
        v.tenses[0].forms[1].form = "bis"
        self.assertEqual(crosscheck(v, p, DE)[0], ["praesens.du: 'bis' vs kaikki ['bist']"])
        self.assertEqual(crosscheck(v, None, DE)[0], ["'sein' not in the kaikki index: nothing cross-checked"])


class Convert(unittest.TestCase):
    def test_to_verb_roundtrip(self):
        from tools.verbs import Ranked
        from tools.schema import CountSplit
        rk = Ranked("sein", 116, [("bin", 100)], [CountSplit("sein", 30, 0.2, "rest: non-verb 80%")])
        v = to_verb(sein_verb(), rk, "n", DE)
        self.assertTrue(all(e.review is None for t in v.tenses for e in t.examples.values()))
        self.assertEqual(v.tenses[-1].label, "Imperativ (command)")
        self.assertEqual(v.count_splits[0].form, "sein")
        data = Verbs(1, "de", [v], PERSONS)
        self.assertEqual(from_dict(Verbs, to_dict(data)), data)

    def test_pdf_prints_no_verb_review(self):
        from tools.pdf import verb_row
        from tools.verbs import Ranked
        v = to_verb(sein_verb(), Ranked("sein", 1, [], []), "n", DE)
        t = v.tenses[0]
        t.examples["ich"].review = "warning: stray"
        self.assertNotIn("review", verb_row("ich", t.forms["ich"], t, PERSONS)["example"])


ISSUE = ReviewIssue(tense="praesens", person="du", severity="error", comment="Wrong English.")


class FakeGen:
    """Answers repair/review calls from queues; records the labels."""
    def __init__(self, repairs, reviews):
        self.repairs, self.reviews, self.labels = list(repairs), list(reviews), []

    def call(self, system, user, schema, label):
        self.labels.append(label)
        return (self.repairs if schema is GenRepair else self.reviews).pop(0)


def fixed(v, text="Du bist da.", en="You are here."):
    v = v.model_copy(deep=True)
    ex = next(e for e in v.tenses[0].examples if e.person == "du")
    ex.text, ex.en = text, en
    return v


class RepairPass(unittest.TestCase):
    def act(self, a="fixed"):
        return [RepairAction(tense="praesens", person="du", action=a, reason="r")]

    def test_fix_then_clean(self):
        g = sein_verb()
        gen = FakeGen([GenRepair(verb=fixed(g), actions=self.act())], [VerbReview(issues=[])])
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual(r.open, [])
        self.assertEqual(r.verb.tenses[0].examples[1].en, "You are here.")
        self.assertEqual(gen.labels, ["repair sein r1", "review sein r1"])
        self.assertEqual(Repair.from_json(r.to_json()).verb, r.verb)

    def test_no_issues_no_calls(self):
        gen = FakeGen([], [])
        r = repair_verb(gen, sein_verb(), VerbReview(issues=[]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual((r.rounds, r.open, gen.labels), ([], [], []))

    def test_bad_repair_retried_then_rejected(self):
        g = sein_verb()
        bad = fixed(g, text="Du warst da.")          # no longer uses the form "bist"
        gen = FakeGen([GenRepair(verb=bad, actions=self.act())] * 2, [])
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual(r.verb, g)                  # original kept
        self.assertEqual(r.open, [ISSUE])
        self.assertTrue(r.rounds[0]["rejected"])

    def test_rounds_exhausted_leaves_open(self):
        g = sein_verb()
        gen = FakeGen([GenRepair(verb=fixed(g), actions=self.act())] * 2,
                      [VerbReview(issues=[ISSUE])] * 2)
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=0, lang=DE)
        self.assertEqual(len(r.rounds), 2)
        self.assertEqual(r.open, [ISSUE])



class GermanUnchanged(unittest.TestCase):
    def test_prompts_pinned(self):
        """German prompts are byte-identical to the German-only tools/verbs.py (2026-11-28)."""
        import hashlib
        want = {"shares": "1e80d888dc2fdc82", "gen": "bf8cfd8da325d114",
                "review": "d9d82dc76ca44f78", "repair": "a7c4cbaabf942b57"}
        got = {k: hashlib.sha256(v.encode()).hexdigest()[:16] for k, v in DE.prompts.items()}
        self.assertEqual(got, want)

    def test_tables(self):
        self.assertEqual(DE.tense_ids, ["praesens", "praeteritum", "perfekt", "plusquamperfekt",
                                        "futur_i", "futur_ii", "konjunktiv_i", "konjunktiv_ii",
                                        "imperativ"])
        self.assertEqual(DE.persons_of("imperativ"), ["du", "ihr", "Sie"])
        self.assertEqual(DE.optional_tenses, {"imperativ"})
        self.assertFalse(DE.entry_kaikki_readings)
        self.assertTrue(str(DE.index_path).endswith("cache/kaikki/german/verb-index.json"))


class NeutralSplit(unittest.TestCase):
    """Language-neutral reading options (VerbLang.entry_kaikki_readings, entry_base)."""
    def setUp(self):
        self.words = wl(("suis", 100), ("passe", 40), ("avoir", 30))
        self.entries = {
            1: Entry(1, "fr", 1, "suis", "être", "am", [Meaning("am", "être", "VERB")]),
            2: Entry(1, "fr", 2, "passe", "passer", "passes",
                     [Meaning("passes", "passer", "VERB"), Meaning("happens", "se passer", "VERB")]),
            3: Entry(1, "fr", 3, "avoir", "avoir", "to have", [Meaning("to have", "avoir", "VERB")]),
        }
        self.verbs = {"être": {"forms": ["suis"]}, "suivre": {"forms": ["suis"]},
                      "passer": {"forms": ["passe"]}, "avoir": {"forms": ["avoir"]}}

    def test_entry_only(self):
        rs, _ = readings(self.words, self.entries, self.verbs, lambda w: w, {"avoir"})
        self.assertFalse(rs["suis"].ambiguous)
        self.assertEqual(rs["passe"].verbs, {"passer", "se passer"})   # two bases -> ambiguous
        self.assertFalse(rs["avoir"].ambiguous)

    def test_entry_widened_by_kaikki(self):
        strip = lambda b: b.removeprefix("se ")
        rs, _ = readings(self.words, self.entries, self.verbs, lambda w: w, {"avoir"},
                         entry_kaikki=True, entry_base=strip)
        self.assertEqual((rs["suis"].verbs, rs["suis"].ambiguous), ({"être", "suivre"}, True))
        self.assertEqual((rs["passe"].verbs, rs["passe"].ambiguous), ({"passer"}, False))
        self.assertTrue(rs["avoir"].ambiguous)                       # kaikki: the noun "avoir"
        top = rank(rs, {"suis": {"être": 0.98, "suivre": 0.02, OTHER: 0.0},
                        "avoir": {"avoir": 0.9, OTHER: 0.1}}, 3)
        self.assertEqual([(t.base, t.total) for t in top], [("être", 98), ("passer", 40), ("avoir", 27)])
        self.assertEqual(top[0].splits[0].notes, "rest: 'suivre' 2%")


FR = load_verb_lang(REPO / "french")


def fr_tense(tid, forms, texts, persons=None):
    persons = persons or FR.finite_persons
    return GenTense(tense=tid, forms=[GenForm(person=p, form=f) for p, f in zip(persons, forms)],
                    examples=[GenExample(person=p, text=t, en="e") for p, t in zip(persons, texts)])


ALLER_P = {
    "forms": ["aller", "allé", "va"],
    "table": {"present": {"je": ["vais"], "tu": ["vas"], "il/elle/on": ["va"], "nous": ["allons"],
                          "vous": ["allez"], "ils/elles": ["vont"]},
              "subjonctif_present": {"je": ["aille"], "il/elle/on": ["aille"]},
              "imperatif": {"tu": ["va"], "nous": ["allons"], "vous": ["allez"]}},
    "participles": {"present": ["allant"], "past": ["allé"]},
    "aux": {"passe_compose": "être"},
}
ETRE_P = {"table": {"present": {"je": ["suis"], "tu": ["es"], "il/elle/on": ["est"], "nous": ["sommes"],
                                "vous": ["êtes"], "ils/elles": ["sont"]}}}
AVOIR_P = {"table": {"present": {"je": ["ai"], "tu": ["as"], "il/elle/on": ["a"], "nous": ["avons"],
                                 "vous": ["avez"], "ils/elles": ["ont"]}}}


class FrenchTables(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(FR.tense_ids, ["present", "imparfait", "passe_compose", "plus_que_parfait",
                                        "passe_simple", "futur_simple", "futur_anterieur",
                                        "conditionnel_present", "subjonctif_present", "imperatif"])
        self.assertTrue(all(t.isascii() and t.islower() for t in FR.tense_ids))
        self.assertEqual(FR.labels["passe_compose"], "Passé composé (perfect)")
        self.assertEqual(list(FR.persons), ["je", "tu", "il/elle/on", "nous", "vous", "ils/elles"])
        self.assertEqual(FR.persons["vous"], "you (formal or several)")
        self.assertEqual(FR.persons_of("imperatif"), ["tu", "nous", "vous"])

    def test_kaikki_paradigm(self):
        forms = [
            {"form": "fr-conj-auto", "tags": ["inflection-template"]},
            {"form": "falloir", "tags": ["infinitive"]},
            {"form": "fallu", "tags": ["participle", "past"]},
            {"form": "-", "tags": ["first-person", "indicative", "present", "singular"]},
            {"form": "faut", "tags": ["indicative", "present", "singular", "third-person"]},
            {"form": "fallut", "tags": ["historic", "indicative", "past", "singular", "third-person"]},
            {"form": "present indicative of avoir + past participle",
             "tags": ["indicative", "multiword-construction", "perfect", "present"]},
            {"form": "-", "tags": ["imperative", "second-person", "singular"]},
            {"form": "s'en falloir", "tags": ["infinitive"]},              # pronominal sub-table: skipped
            {"form": "s'en faut", "tags": ["indicative", "present", "singular", "third-person"]},
            {"form": "faloir", "tags": ["alternative"]},
        ]
        p = FR.make_paradigm("falloir", forms)
        self.assertEqual(p["table"], {"present": {"il/elle/on": ["faut"]},
                                      "passe_simple": {"il/elle/on": ["fallut"]}})
        self.assertEqual(p["aux"], {"passe_compose": ["avoir"]})
        both = FR.make_paradigm("passer", [
            {"form": "passer", "tags": ["infinitive"]},
            {"form": "passe", "tags": ["first-person", "indicative", "present", "singular"]},
            {"form": "present indicative of avoir", "tags": ["indicative", "multiword-construction", "perfect", "present"]},
            {"form": "être + past participle", "tags": ["indicative", "multiword-construction", "perfect", "present"]}])
        self.assertEqual(both["aux"], {"passe_compose": ["avoir", "être"]})
        self.assertEqual(p["absent"], {"present": ["je"], "imperatif": ["tu"]})
        self.assertIn("fallue", p["forms"])                          # agreed participles count
        self.assertNotIn("faloir", p["forms"])

    def test_keep_and_headword(self):
        rec = {"word": "connaître", "senses": [{"glosses": ["to know"]}]}
        self.assertTrue(FR.keep_verb(rec, {"table": {"present": {}}}))
        self.assertFalse(FR.keep_verb(rec, {"table": {}}))
        self.assertFalse(FR.keep_verb({"word": "estre", "senses": [{"alt_of": [{"word": "être"}]}]},
                                      {"table": {"present": {}}}))
        self.assertFalse(FR.keep_verb({"word": "s'en faire", "senses": []}, {"table": {"present": {}}}))
        self.assertEqual(FR.headword("connaître"), "connaitre")
        self.assertEqual(FR.entry_base("se passer"), "passer")
        self.assertEqual(FR.entry_base("s'appeler"), "appeler")

    def test_cell_presentation(self):
        from importlib import import_module  # noqa: F401
        fr = FR.check_forms.__globals__
        cell, key = fr["verb_cell"], FR.cell_key
        for tense, person, bare, shown in [
                ("present", "je", "ai", "j'ai"), ("present", "je", "suis", "suis"),
                ("present", "je", "hais", "hais"),                      # h aspiré
                ("plus_que_parfait", "je", "étais allé(e)", "j'étais allé(e)"),
                ("subjonctif_present", "je", "sois", "que je sois"),
                ("subjonctif_present", "je", "aie", "que j'aie"),
                ("subjonctif_present", "il/elle/on", "soit", "qu'il soit"),
                ("subjonctif_present", "ils/elles", "aient", "qu'ils aient"),
                ("subjonctif_present", "nous", "soyons", "que nous soyons")]:
            self.assertEqual(cell(tense, person, bare), shown)
            self.assertEqual(key(tense, person, shown), bare)

    def test_expected_compound_cells(self):
        verbs = {"être": ETRE_P, "avoir": AVOIR_P}
        exp = FR.expected(ALLER_P, verbs)
        self.assertEqual(exp["passe_compose"]["je"], ["suis allé(e)"])
        self.assertEqual(exp["passe_compose"]["nous"], ["sommes allé(e)s"])
        self.assertEqual(exp["passe_compose"]["vous"], ["êtes allé(e)(s)"])
        p = {"table": {"present": {"il/elle/on": ["connaît"]},
                       "passe_simple": {"nous": ["connûmes"]}},
             "participles": {"past": ["connu"]}, "aux": {"passe_compose": "avoir"}}
        exp = FR.expected(p, verbs)
        self.assertEqual(exp["present"]["il/elle/on"], ["connaît", "connait"])   # 1990 accepted
        self.assertEqual(exp["passe_simple"]["nous"], ["connûmes"])              # traditional only
        self.assertEqual(exp["passe_compose"]["ils/elles"], ["ont connu"])
        p["aux"] = {"passe_compose": ["avoir", "être"]}                         # passer-type verb
        self.assertEqual(FR.expected(p, verbs)["passe_compose"]["je"], ["ai connu", "suis connu(e)"])

    def test_uses_form_and_examples(self):
        self.assertTrue(uses_form("Elle est allée à Paris.", "est allé(e)", "aller", "allé", FR))
        self.assertTrue(uses_form("Nous sommes allés au cinéma.", "sommes allé(e)s", "aller", "allé", FR))
        self.assertTrue(uses_form("J'ai faim.", "j'ai", "avoir", "eu", FR))
        self.assertTrue(uses_form("Est-elle partie ?", "est parti(e)", "partir", "parti", FR))
        self.assertTrue(uses_form("Je veux qu'elle soit là.", "qu'il soit", "être", "été", FR))
        self.assertFalse(uses_form("Je veux qu'elle vienne.", "qu'il soit", "être", "été", FR))
        self.assertFalse(uses_form("Ils ont pouvoir.", "ont pu", "pouvoir", "pu", FR))   # no Ersatzinfinitiv
        chk = FR.check_example
        self.assertEqual(chk("Il a vingt-et-un ans.", "a", "present"), [])
        self.assertTrue(any("digits" in e for e in chk("Il a 21 ans.", "a", "present")))
        self.assertTrue(any("elision" in e for e in chk("Je ai faim.", "j'ai", "present")))
        self.assertTrue(any("l'on" in e for e in chk("Si l'on veut, on peut.", "peut", "present")))
        self.assertTrue(any("connait" in e for e in chk("Il connaît Paris.", "connait", "present")))
        self.assertEqual(chk("Nous fûmes heureux.", "fûmes", "passe_simple"), [])   # its own form
        self.assertEqual(FR.normalize_text("Tu viens?"), "Tu viens ?")

    def aller(self, **over):
        t = lambda tid, forms, persons=None: fr_tense(
            tid, forms, [f"x {f.replace('(e)', '').replace('(s)', '')} x." for f in forms], persons)
        six = ["vais", "vas", "va", "allons", "allez", "vont"]
        ts = [t("present", six), t("imparfait", ["j'allais", "allais", "allait", "allions", "alliez", "allaient"]),
              t("passe_compose", ["suis allé(e)", "es allé(e)", "est allé(e)", "sommes allé(e)s",
                                  "êtes allé(e)(s)", "sont allé(e)s"]),
              t("plus_que_parfait", ["j'étais allé(e)", "étais allé(e)", "était allé(e)",
                                     "étions allé(e)s", "étiez allé(e)(s)", "étaient allé(e)s"]),
              t("passe_simple", ["j'allai", "allas", "alla", "allâmes", "allâtes", "allèrent"]),
              t("futur_simple", ["j'irai", "iras", "ira", "irons", "irez", "iront"]),
              t("futur_anterieur", ["serai allé(e)", "seras allé(e)", "sera allé(e)", "serons allé(e)s",
                                    "serez allé(e)(s)", "seront allé(e)s"]),
              t("conditionnel_present", ["j'irais", "irais", "irait", "irions", "iriez", "iraient"]),
              t("subjonctif_present", ["que j'aille", "que tu ailles", "qu'il aille", "que nous allions",
                                       "que vous alliez", "qu'ils aillent"]),
              t("imperatif", ["va", "allons", "allez"], ["tu", "nous", "vous"])]
        d = dict(base="aller", translation="to go", present_participle="allant",
                 past_participle="allé", tenses=ts)
        d.update(over)
        return GenVerb(**d)

    def test_check_verb_french(self):
        v = self.aller()
        self.assertEqual(check_verb(v, "aller", FR), [])
        v.tenses[0].forms[0].form = "je vais"                         # no pronoun in the column
        v.tenses[8].forms[0].form = "j'aille"                         # subjonctif needs que
        errs = check_verb(v, "aller", FR)
        self.assertTrue(any("present.je" in e and "'vais'" in e for e in errs))
        self.assertTrue(any("subjonctif_present.je" in e and "que j'aille" in e for e in errs))

    def test_crosscheck_french(self):
        verbs = {"être": ETRE_P, "avoir": AVOIR_P}
        v = self.aller()
        bad, checked, _ = crosscheck(v, ALLER_P, FR, verbs)
        self.assertEqual(bad, [])
        self.assertEqual(checked, 6 + 6 + 2 + 3 + 2)                  # present, p.c., subj je/il, imp, parts
        v.tenses[2].forms[0].form = "ai allé"
        self.assertEqual(crosscheck(v, ALLER_P, FR, verbs)[0],
                         ["passe_compose.je: 'ai allé' vs kaikki ['suis allé(e)']"])

    def test_impersonal(self):
        """falloir: only il/elle/on where kaikki marks the rest '-'; no imperative."""
        p = {"table": {t: {"il/elle/on": ["x"]} for t in FR.tense_ids[:-1]},
             "absent": {t: ["je", "tu", "nous", "vous", "ils/elles"] for t in FR.tense_ids[:-1]}}
        p["absent"]["imperatif"] = ["tu", "nous", "vous"]
        one = lambda tid, f: fr_tense(tid, [f], [f"Il {f.split()[-1]} partir."], ["il/elle/on"])
        ts = [one(t, "qu'il faille" if t == "subjonctif_present" else "faut") for t in FR.tense_ids[:-1]]
        v = GenVerb(base="falloir", translation="must", present_participle="fallant",
                    past_participle="fallu", tenses=ts)
        self.assertEqual(check_verb(v, "falloir", FR, p), [])
        self.assertTrue(any("missing persons" in e for e in check_verb(v, "falloir", FR, None)))
        ts[0].forms.insert(0, GenForm(person="je", form="faux"))
        ts[0].examples.insert(0, GenExample(person="je", text="Je faux.", en="e"))
        self.assertIn("present.je: 'faux' but kaikki has no such form", crosscheck(v, p, FR)[0])

    def test_to_verb_normalizes(self):
        from tools.verbs import Ranked
        v = self.aller()
        v.tenses[0].examples[0].text = "Je vais où?"
        out = to_verb(v, Ranked("aller", 1, [], []), "n", FR)
        self.assertEqual(out.tenses[0].examples["je"].text, "Je vais où ?")
        self.assertEqual(out.tenses[-1].label, "Impératif (command)")


if __name__ == "__main__":
    unittest.main()
