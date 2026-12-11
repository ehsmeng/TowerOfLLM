"""Offline tests for tools/verbs.py (no API calls).  Run: python -m unittest tools.test_verbs"""

from __future__ import annotations

import unicodedata
import unittest

from tools.schema import Entry, Meaning, Verbs, WordList, WordListItem, from_dict, to_dict
from tools.verbs import (OTHER, REPO, CellPatch, GenExample, GenForm, GenTense, GenVerb, GenRepair,
                         RepairAction, Repair, apply_patches, ReviewIssue, VerbReview, candidates, check_verb,
                         count_note, crosscheck, generate_verb, load_verb_lang, paradigm, rank,
                         Ranked, readings, repair_verb, review_verb, to_verb, uses_form)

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


ACT = [RepairAction(tense="praesens", person="du", action="fixed", reason="r")]


def fixed(text="Du bist da.", en="You are here.", tense="praesens", person="du", **cell):
    """A repair that patches one cell (default: the praesens du example)."""
    return GenRepair(patches=[CellPatch(tense=tense, person=person, text=text, en=en, **cell)],
                     fields=[], actions=ACT)


class RepairPass(unittest.TestCase):
    def test_fix_then_clean(self):
        g = sein_verb()
        gen = FakeGen([fixed()], [VerbReview(issues=[])])
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual(r.open, [])
        self.assertEqual(r.verb.tenses[0].examples[1].en, "You are here.")
        self.assertNotEqual(g.tenses[0].examples[1].en, "You are here.")   # g not mutated
        self.assertEqual(gen.labels, ["repair sein r1", "review sein r1"])
        self.assertEqual(r.rounds[0]["patches"],
                         [{"tense": "praesens", "person": "du", "text": "Du bist da.",
                           "en": "You are here."}])
        self.assertEqual(Repair.from_json(r.to_json()).verb, r.verb)

    def test_old_cache_without_patches_loads(self):
        """A repair cache file written before the patch format (2026-12) still loads."""
        import json
        g = sein_verb()
        old = json.dumps({"verb": g.model_dump(), "open": [],
                          "rounds": [{"issues": [ISSUE.model_dump()],
                                      "actions": [a.model_dump() for a in ACT], "rejected": []}]})
        r = Repair.from_json(old)
        self.assertEqual((r.verb, r.rounds[0]["actions"][0]["action"]), (g, "fixed"))

    def test_no_issues_no_calls(self):
        gen = FakeGen([], [])
        r = repair_verb(gen, sein_verb(), VerbReview(issues=[]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual((r.rounds, r.open, gen.labels), ([], [], []))

    def test_bad_repair_retried_then_rejected(self):
        g = sein_verb()
        before = g.model_copy(deep=True)
        bad = fixed(text="Du warst da.")             # no longer uses the form "bist"
        prompts = []
        gen = FakeGen([bad] * 2, [])
        call = gen.call
        gen.call = lambda system, user, schema, label: (prompts.append(user), call(system, user, schema, label))[1]
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=1, lang=DE)
        self.assertEqual(r.verb, before)             # original kept, not mutated
        self.assertEqual(g, before)
        self.assertEqual(r.open, [ISSUE])
        self.assertTrue(r.rounds[0]["rejected"])
        self.assertEqual(gen.labels, ["repair sein r1", "repair sein r1 retry 1"])
        self.assertNotIn("previous repair", prompts[0])
        self.assertIn('"text": "Du warst da."', prompts[1])     # the retry quotes the patches
        self.assertIn("does not use the form 'bist'", prompts[1])

    def test_retry_fixes_unknown_cell(self):
        """A patch for a tense or person the verb lacks is a check problem: retried, not raised."""
        g = sein_verb()
        gen = FakeGen([fixed(tense="praesens", person="Sie"), fixed()], [VerbReview(issues=[])])
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=1, retries=1, lang=DE)
        self.assertEqual(gen.labels, ["repair sein r1", "repair sein r1 retry 1", "review sein r1"])
        self.assertEqual((r.open, r.rounds[0]["rejected"]), ([], []))
        self.assertEqual(r.verb.tenses[0].examples[1].text, "Du bist da.")

    def test_rounds_exhausted_leaves_open(self):
        g = sein_verb()
        gen = FakeGen([fixed()] * 2, [VerbReview(issues=[ISSUE])] * 2)
        r = repair_verb(gen, g, VerbReview(issues=[ISSUE]), None, rounds=2, retries=0, lang=DE)
        self.assertEqual(len(r.rounds), 2)
        self.assertEqual(r.open, [ISSUE])



KAIKKI_DU = {"table": {"praesens": {"du": ["bist"]}}, "participles": {}}


def bis_verb(text="x bist x."):
    """sein with a wrong praesens du form 'bis' (kaikki: 'bist')."""
    g = sein_verb()
    g.tenses[0].forms[1].form = "bis"
    g.tenses[0].examples[1].text = text
    return g


class GenFake:
    """Answers generate calls (full tables) and patch retries (repairs) from queues."""
    def __init__(self, tables, repairs):
        self.tables, self.repairs, self.calls = list(tables), list(repairs), []

    def call(self, system, user, schema, label):
        self.calls.append((system, user, schema, label))
        return (self.repairs if schema is GenRepair else self.tables).pop(0)


def patch(**cell):
    return GenRepair(patches=[CellPatch(tense="praesens", person="du", **cell)], fields=[], actions=[])


class GenerateRetry(unittest.TestCase):
    """A failed generate check is retried as a repair (patches) unless the table's
    structure is wrong (2026-12-11)."""
    rk = Ranked("sein", 1, [], [])

    def test_patch_retry(self):
        gen = GenFake([bis_verb()], [patch(form="bist")])
        g, mismatch, _ = generate_verb(gen, self.rk, KAIKKI_DU, 2, DE)
        self.assertEqual((g, mismatch), (sein_verb(), []))
        self.assertEqual([c[3] for c in gen.calls], ["verb sein", "verb sein retry 1 patches"])
        system, user, schema, _ = gen.calls[1]
        self.assertEqual((system, schema), (DE.prompts["repair"], GenRepair))
        self.assertIn("praesens.du: 'bis' vs kaikki ['bist']", user)
        self.assertIn("does not use the form 'bis'", user)
        self.assertIn("hard check failure: fix it with a patch, never dismiss it", user)
        self.assertNotIn("previous repair", user)

    def test_structural_problem_gets_full_table(self):
        bad = bis_verb()
        bad.tenses[1].forms, bad.tenses[1].examples = bad.tenses[1].forms[:5], bad.tenses[1].examples[:5]
        gen = GenFake([bad, sein_verb()], [])
        g, mismatch, _ = generate_verb(gen, self.rk, KAIKKI_DU, 2, DE)
        self.assertEqual((g, mismatch), (sein_verb(), []))
        self.assertEqual([(c[0], c[2], c[3]) for c in gen.calls],
                         [(DE.prompts["gen"], GenVerb, "verb sein"),
                          (DE.prompts["gen"], GenVerb, "verb sein retry 1")])
        self.assertIn("missing persons", gen.calls[1][1])

    def test_failed_patch_retried_against_same_table(self):
        """A patch that still fails uses up a retry; the next one patches the original
        table again and quotes the rejected patches (an unknown cell is a check problem)."""
        gen = GenFake([bis_verb()], [patch(en="wrong fix"),
                                     GenRepair(patches=[CellPatch(tense="praesens", person="Sie", form="x")],
                                               fields=[], actions=[]),
                                     patch(form="bist")])
        g, mismatch, _ = generate_verb(gen, self.rk, KAIKKI_DU, 3, DE)
        self.assertEqual((g, mismatch), (sein_verb(), []))
        self.assertEqual([c[3] for c in gen.calls][1:],
                         [f"verb sein retry {n} patches" for n in (1, 2, 3)])
        for _, user, _, _ in gen.calls[2:]:
            self.assertIn('"form": "bis"', user)          # patches go against the first table
            self.assertIn("Your previous repair", user)
        self.assertIn('"en": "wrong fix"', gen.calls[2][1])
        self.assertIn("no cell for person 'Sie'", gen.calls[3][1])

    def test_last_patch_fails_keeps_table(self):
        """Out of retries: a patched table that breaks a check is dropped; the table it
        patched is kept with its mismatches, or raises if it fails a check itself."""
        gen = GenFake([bis_verb("x bis x.")], [patch(form="bist")])   # example no longer fits
        g, mismatch, _ = generate_verb(gen, self.rk, KAIKKI_DU, 1, DE)
        self.assertEqual(g, bis_verb("x bis x."))
        self.assertEqual(mismatch, ["praesens.du: 'bis' vs kaikki ['bist']"])
        gen = GenFake([bis_verb()], [patch(en="no fix")])
        with self.assertRaisesRegex(RuntimeError, "still failing after 1 retries"):
            generate_verb(gen, self.rk, KAIKKI_DU, 1, DE)

    def test_last_patch_fails_keeps_earlier_passing_patch(self):
        """Peer review (2026-12-11): when the table they patched fails a check itself, a
        failing last try falls back to the last patched table that passed the checks."""
        gen = GenFake([bis_verb()], [patch(text="x bis x."), patch(text="x y x.")])
        g, mismatch, _ = generate_verb(gen, self.rk, KAIKKI_DU, 2, DE)
        self.assertEqual(g, bis_verb("x bis x."))
        self.assertEqual(mismatch, ["praesens.du: 'bis' vs kaikki ['bist']"])

    def test_patchable(self):
        from tools.verbs import patchable
        g = sein_verb()
        self.assertTrue(patchable(g, ["praesens.du: 'bis' vs kaikki ['bist']",
                                      "imperativ.Sie: example 'x' does not use the form 'y'",
                                      "translation: too long", "participle.past: 'x' vs kaikki ['y']"]))
        for m in ["praeteritum: missing persons ['sie/Sie']", "base is 'x', expected 'sein'",
                  "tenses omitted but in kaikki: ['imperativ']", "imperativ.ich: 'x' vs kaikki ['y']",
                  "imperativ.du: 'sei' but kaikki has no such form",
                  "'sein' not in the kaikki index: nothing cross-checked"]:
            self.assertFalse(patchable(g, [m]), m)


class ApplyPatches(unittest.TestCase):
    def test_cell_and_field(self):
        from tools.verbs import repair_model
        g = sein_verb()
        FieldPatch = GenRepair.model_fields["fields"].annotation.__args__[0]
        out = GenRepair(patches=[CellPatch(tense="praeteritum", person="ich", form="war",
                                           en="I was ill.")],
                        fields=[FieldPatch(field="translation", value="to be; to exist")], actions=[])
        v, problems = apply_patches(g, out)
        self.assertEqual(problems, [])
        self.assertEqual(v.translation, "to be; to exist")
        self.assertEqual(v.tenses[1].examples[0].en, "I was ill.")
        self.assertEqual(v.tenses[1].examples[0].text, g.tenses[1].examples[0].text)  # left out: kept
        self.assertEqual(g.translation, "to be")                                       # a copy
        self.assertIs(repair_model(DE), GenRepair)

    def test_unknown_tense_and_person(self):
        g = sein_verb()
        out = GenRepair(patches=[CellPatch(tense="futur_iii", person="ich", text="x"),
                                 CellPatch(tense="imperativ", person="ich", text="x")],
                        fields=[], actions=[])
        v, problems = apply_patches(g, out)
        self.assertEqual(len(problems), 2)
        self.assertIn("no tense 'futur_iii'", problems[0])
        self.assertIn("no cell for person 'ich'", problems[1])
        self.assertEqual(v, g)

    def test_duplicate_patches(self):
        g = sein_verb()
        FieldPatch = GenRepair.model_fields["fields"].annotation.__args__[0]
        out = GenRepair(patches=[CellPatch(tense="praeteritum", person="ich", en="A"),
                                 CellPatch(tense="praeteritum", person="ich", en="B")],
                        fields=[FieldPatch(field="translation", value="x"),
                                FieldPatch(field="translation", value="y")], actions=[])
        v, problems = apply_patches(g, out)
        self.assertEqual(len(problems), 2)
        self.assertTrue(all("more than once" in m for m in problems))
        self.assertEqual(v.tenses[1].examples[0].en, "A")          # the first one, not silently the last
        self.assertEqual(v.translation, "x")

    def test_base_not_patchable(self):
        import pydantic
        from tools.verbs import patch_fields
        self.assertEqual(patch_fields(GenVerb), ["translation", "present_participle", "past_participle"])
        with self.assertRaises(pydantic.ValidationError):
            GenRepair.model_validate({"patches": [], "actions": [],
                                      "fields": [{"field": "base", "value": "haben"}]})

    def test_patch_that_breaks_checks(self):
        g = sein_verb()
        v, problems = apply_patches(g, fixed(form="bis"))   # form no longer in the example
        self.assertEqual(problems, [])
        self.assertTrue(any("does not use the form 'bis'" in m for m in check_verb(v, "sein", DE)))


class GermanUnchanged(unittest.TestCase):
    def test_prompts_pinned(self):
        """German prompts are byte-identical to the German-only tools/verbs.py (2026-11-28),
        except repair, deliberately changed on 2026-12-11 to ask for patches."""
        import hashlib
        want = {"shares": "1e80d888dc2fdc82", "gen": "bf8cfd8da325d114",
                "review": "d9d82dc76ca44f78",
                # 2026-12-11: repair deliberately changed to return patches, not the whole verb
                "repair": "402fda50cf07464d"}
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


class FrenchAndSchemasUnchanged(unittest.TestCase):
    """The Hebrew hooks (2026-12-11) leave the German and French requests as they were;
    the repair request alone changed deliberately (patches, 2026-12-11)."""
    def test_french_prompts_pinned(self):
        import hashlib
        want = {"shares": "3e42c3cbbf3ec94e", "gen": "a7466c6ea5aa2b38",
                "review": "10e3722e5da38076",
                # 2026-12-11: repair deliberately changed to return patches, not the whole verb
                "repair": "2bc0def84463b5cc"}
        got = {k: hashlib.sha256(v.encode()).hexdigest()[:16] for k, v in FR.prompts.items()}
        self.assertEqual(got, want)

    def test_request_schemas_pinned(self):
        import hashlib
        import json
        from tools.verbs import GenShares, repair_model
        want = {"GenShares": "fbbf39c213e358ef", "GenVerb": "652c33ed10756254",
                "VerbReview": "ad337c32fcd1f728",
                # 2026-12-11: GenRepair deliberately changed to cell/field patches (was 17dc070c138a113a)
                "GenRepair": "b561940363a9a4cf"}
        for lang in (DE, FR):
            got = {name: hashlib.sha256(json.dumps(cls.model_json_schema(), sort_keys=True)
                                        .encode()).hexdigest()[:16]
                   for name, cls in (("GenShares", GenShares), ("GenVerb", lang.model),
                                     ("VerbReview", VerbReview), ("GenRepair", repair_model(lang)))}
            self.assertEqual(got, want)
            self.assertIs(repair_model(lang), GenRepair)
            self.assertIsNone(lang.index_key)
            self.assertIsNone(lang.lemmatizer)
            self.assertFalse(lang.kaikki_only)


HE = load_verb_lang(REPO / "hebrew")
HE_PERSONS = ["אֲנִי", "אַתָּה", "אַתְּ", "הוּא", "הִיא", "אֲנַחְנוּ", "אַתֶּם", "אַתֶּן", "הֵם", "הֵן"]
HE_IMP = ["אַתָּה", "אַתְּ", "אַתֶּם", "אַתֶּן"]

# kaikki forms of דיבר as the extract spells them (defective pointing, formal -נָה).
_PAST = "דִּבַּרְתִּי דִּבַּרְתָּ דִּבַּרְתְּ דִּבֵּר דִּבְּרָה דִּבַּרְנוּ דִּבַּרְתֶּם דִּבַּרְתֶּן דִּבְּרוּ".split()
_FUT = "אֲדַבֵּר תְּדַבֵּר תְּדַבְּרִי יְדַבֵּר תְּדַבֵּר נְדַבֵּר תְּדַבְּרוּ תְּדַבֵּרְנָה יְדַבְּרוּ תְּדַבֵּרְנָה".split()
_TAGS = [["first-person", "singular", "masculine", "feminine"], ["second-person", "singular", "masculine"],
         ["second-person", "singular", "feminine"], ["third-person", "singular", "masculine"],
         ["third-person", "singular", "feminine"], ["first-person", "plural", "masculine", "feminine"],
         ["second-person", "plural", "masculine"], ["second-person", "plural", "feminine"],
         ["third-person", "plural", "masculine"], ["third-person", "plural", "feminine"]]
DIBER_FORMS = (
    [{"form": "דִּבֵּר", "tags": ["canonical"]}, {"form": "dibér", "tags": ["romanization"]},
     {"form": "לְדַבֵּר", "tags": ["error-unrecognized-form"]}]
    + [{"form": f, "tags": ["past"] + t} for f, t in zip(_PAST, _TAGS[:8] + [_TAGS[8] + ["feminine"]])]
    + [{"form": f, "tags": ["future"] + t} for f, t in zip(_FUT, _TAGS)]
    + [{"form": f, "tags": ["present"] + t} for f, t in (
        ("מְדַבֵּר", ["masculine", "singular"]), ("מְדַבֶּרֶת", ["feminine", "singular"]),
        ("מְדַבְּרִים", ["masculine", "plural"]), ("מְדַבְּרוֹת", ["feminine", "plural"]))]
    + [{"form": f, "tags": ["imperative"] + t} for f, t in (
        ("דַּבֵּר", ["masculine", "singular"]), ("דַּבְּרִי", ["feminine", "singular"]),
        ("דַּבְּרוּ", ["masculine", "plural"]), ("דַּבֵּרְנָה", ["feminine", "plural"]))]
    + [{"form": "אַל + Second person future tense", "tags": ["imperative", "negative"]},
       {"form": "דִּבּוּר", "tags": ["noun-from-verb"]}])

# The same verb as the course writes it (plene), modern feminine plural.
HE_TABLE = {
    "past": "דִּיבַּרְתִּי דִּיבַּרְתָּ דִּיבַּרְתְּ דִּיבֵּר דִּיבְּרָה דִּיבַּרְנוּ דִּיבַּרְתֶּם דִּיבַּרְתֶּן דִּיבְּרוּ דִּיבְּרוּ",
    "present": ["מְדַבֵּר / מְדַבֶּרֶת", "מְדַבֵּר", "מְדַבֶּרֶת", "מְדַבֵּר", "מְדַבֶּרֶת",
                "מְדַבְּרִים / מְדַבְּרוֹת", "מְדַבְּרִים", "מְדַבְּרוֹת", "מְדַבְּרִים", "מְדַבְּרוֹת"],
    "future": "אֲדַבֵּר תְּדַבֵּר תְּדַבְּרִי יְדַבֵּר תְּדַבֵּר נְדַבֵּר תְּדַבְּרוּ תְּדַבְּרוּ יְדַבְּרוּ יְדַבְּרוּ",
    "imperative": "דַּבֵּר דַּבְּרִי דַּבְּרוּ דַּבְּרוּ",
}


def he_verb(**over):
    from tools.verbs import GenExample, GenForm, GenTense
    tenses = []
    for tid, forms in HE_TABLE.items():
        forms = forms.split() if isinstance(forms, str) else forms
        persons = HE_IMP if tid == "imperative" else HE_PERSONS
        texts = [f"{p} {f.split(' / ')[-1]} עִם דָּנִי." for p, f in zip(persons, forms)]
        tenses.append(GenTense(tense=tid, forms=[GenForm(person=p, form=f) for p, f in zip(persons, forms)],
                               examples=[GenExample(person=p, text=t, en="e") for p, t in zip(persons, texts)]))
    d = {"base": "דִּיבֵּר", "translation": "to speak", "binyan": "pi'el", "infinitive": "לְדַבֵּר",
         "tenses": tenses}
    d.update(over)
    return HE.model(**d)


class HebrewTables(unittest.TestCase):
    def test_tables(self):
        self.assertEqual(HE.tense_ids, ["past", "present", "future", "imperative"])
        self.assertEqual(HE.finite_persons, HE_PERSONS)
        self.assertEqual(list(HE.persons), HE_PERSONS)
        self.assertEqual(HE.persons_of("imperative"), HE_IMP)
        self.assertEqual(set(HE.prompts), {"shares", "gen", "review", "repair"})
        self.assertTrue(all(HE.prompts[k] != DE.prompts[k] for k in HE.prompts))
        self.assertTrue(HE.kaikki_only)
        self.assertTrue(str(HE.index_path).endswith("cache/kaikki/hebrew/verb-index.json"))

    def test_verb_key(self):
        """Plene course spelling and kaikki's defective pointing share a key."""
        for plene, defective in (("דִּיבֵּר", "דִּבֵּר"), ("לִכְתּוֹב", "לִכְתֹּב"), ("הָיְיתָה", "הָיְתָה"),
                                 ("יָכוֹל", "יָכֹל"), ("קוּם", "קֻם"), ("הוֹווֹת", "הוֹוֺת")):
            self.assertEqual(HE.index_key(plene), HE.index_key(defective), plene)
        self.assertNotEqual(HE.index_key("רוֹצֶה"), HE.index_key("רוֹצָה"))   # pointing still counts
        self.assertNotEqual(HE.index_key("רָצָה"), HE.index_key("רִצָּה"))

    def test_index_ids_are_keys(self):
        """A verb page without a canonical form (an alt-of page) is indexed by its title's key,
        so lookups by key find it."""
        import json, tempfile
        from pathlib import Path
        from unittest import mock
        from tools.verbs import VerbLang, build_index
        alt = {"pos": "verb", "word": "תירגם", "lang_code": "he",
               "head_templates": [{"expansion": "תירגם • (tirgém) (pi'el construction)"}],
               "forms": [{"form": "tirgém", "tags": ["romanization"]}],
               "senses": [{"glosses": ["excessive spelling of תרגם."]}]}
        full = {"pos": "verb", "word": "דיבר", "lang_code": "he", "forms": DIBER_FORMS,
                "senses": [{"glosses": ["to speak"]}]}
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "k.jsonl"
            src.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in (alt, full)) + "\n",
                           encoding="utf-8")
            with mock.patch.object(VerbLang, "kaikki_path", Path(src)), \
                    mock.patch.object(VerbLang, "index_path", Path(d) / "idx.json"):
                verbs = build_index(HE)["verbs"]
        self.assertEqual(set(verbs), {HE.index_key("תירגם"), HE.index_key("דִּבֵּר")})
        self.assertTrue(all(HE.index_key(v) == v for v in verbs))

    def test_kaikki_paradigm(self):
        p = HE.make_paradigm("דיבר", DIBER_FORMS)
        self.assertEqual(p["headword"], HE.index_key("דִּבֵּר"))
        self.assertEqual(p["participles"], {"infinitive": ["לְדַבֵּר"]})
        self.assertEqual(p["table"]["past"]["הֵם"], ["דִּבְּרוּ"])           # 3pl tagged both genders
        self.assertEqual(p["table"]["past"]["הֵן"], ["דִּבְּרוּ"])
        self.assertEqual(p["table"]["present"]["fs"], ["מְדַבֶּרֶת"])
        self.assertEqual(p["table"]["imperative"]["אַתֶּן"], ["דַּבֵּרְנָה"])
        self.assertIn(HE.index_key("דִּיבַּרְתִּי"), p["forms"])
        self.assertNotIn(HE.index_key("דִּבּוּר"), p["forms"])              # verbal noun is not a form
        dash = HE.make_paradigm("יכול", [{"form": "-", "tags": ["imperative", "masculine", "singular"]}])
        self.assertEqual(dash["table"], {})

    def test_expected_cells(self):
        exp = HE.expected(HE.make_paradigm("דיבר", DIBER_FORMS))
        self.assertEqual(exp["present"]["אֲנִי"], ["מְדַבֵּר / מְדַבֶּרֶת"])
        self.assertEqual(exp["present"]["הוּא"], ["מְדַבֵּר"])
        self.assertEqual(exp["present"]["הֵן"], ["מְדַבְּרוֹת"])
        self.assertEqual(exp["future"]["אַתֶּן"], ["תְּדַבֵּרְנָה", "תְּדַבְּרוּ"])   # formal + modern
        self.assertEqual(exp["imperative"]["אַתֶּן"], ["דַּבֵּרְנָה", "דַּבְּרוּ"])
        haya = HE.make_paradigm("היה", [{"form": "הָיָה", "tags": ["canonical"]},
                                        {"form": "הוֹוֶה", "tags": ["present", "masculine", "singular"]}])
        self.assertEqual(HE.expected(haya)["present"]["הוּא"], ["הוֹוֶה"])   # literary present, printed

    def test_readings_by_key(self):
        """Forms match kaikki under the key, verbs come back in course spelling, and an
        entry 'verb' without a kaikki paradigm (יֵשׁ) is dropped."""
        from tools.verbs import course_names, drop_unindexed
        p = HE.make_paradigm("דיבר", DIBER_FORMS)
        verbs = {p["headword"]: p}
        words = WordList(1, "he", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=c)
                                        for i, (f, c) in enumerate(
                                            (("יֵשׁ", 90), ("מְדַבֵּר", 50), ("דִּיבֵּר", 20), ("לְדַבֵּר", 10)), 1)])
        entries = {1: Entry(1, "he", 1, "יֵשׁ", "יֵשׁ", "there is", [Meaning("there is", "יֵשׁ", "VERB")]),
                   3: Entry(1, "he", 3, "דִּיבֵּר", "דִּיבֵּר", "spoke", [Meaning("spoke", "דִּיבֵּר", "VERB")])}
        rs, _ = readings(words, entries, verbs, HE.lemmatizer(verbs), set(), False, HE.entry_base, HE.index_key)
        rs = course_names(rs, words, entries, HE.index_key)
        self.assertEqual(rs["מְדַבֵּר"].verbs, {"דִּיבֵּר"})
        self.assertFalse(rs["לְדַבֵּר"].ambiguous)
        dropped = drop_unindexed(rs, verbs, HE.lookup_key)
        self.assertEqual(dropped, {"יֵשׁ": 90})
        self.assertNotIn("יֵשׁ", rs)
        self.assertEqual([(r.base, r.total) for r in rank(rs, {}, 5)], [("דִּיבֵּר", 80)])

    def test_uses_form(self):
        self.assertTrue(uses_form("אֲנִי מְדַבֶּרֶת עִבְרִית.", "מְדַבֵּר / מְדַבֶּרֶת", "דִּיבֵּר", "", HE))
        self.assertTrue(uses_form("הוּא דִּיבֵּר אִיתִּי.", "דִּיבֵּר", "דִּיבֵּר", "", HE))
        self.assertFalse(uses_form("הוּא דִּבֵּר אִיתִּי.", "דִּיבֵּר", "דִּיבֵּר", "", HE))  # spelled as the table
        self.assertFalse(uses_form("וְדִיבֵּר אִיתִּי.", "דִּיבֵּר", "דִּיבֵּר", "", HE))     # no prefix on the form

    def test_check_verb(self):
        p = HE.make_paradigm("דיבר", DIBER_FORMS)
        self.assertEqual(check_verb(he_verb(), "דִּיבֵּר", HE, p), [])
        bad = he_verb(binyan="piel", infinitive="דַּבֵּר")
        bad.tenses[1].forms[0].form = "מְדַבֵּר"                           # אֲנִי needs both genders
        bad.tenses[0].forms[3].form = "דיבר"                                # unpointed
        errs = check_verb(bad, "דִּיבֵּר", HE, p)
        for want in ("binyan", "infinitive: 'דַּבֵּר' should start with ל", "present.אֲנִי: write both",
                     "past.הוּא: 'דיבר' has no niqqud"):
            self.assertTrue(any(want in e for e in errs), (want, errs))
        unpointed = he_verb()
        unpointed.tenses[0].examples[0].text = "אֲנִי דִּיבַּרְתִּי עם דָּנִי."
        self.assertTrue(any("no niqqud" in e for e in check_verb(unpointed, "דִּיבֵּר", HE, p)))

    def test_crosscheck_defective_vs_plene(self):
        p = HE.make_paradigm("דיבר", DIBER_FORMS)
        bad, checked, missing = crosscheck(he_verb(), p, HE)
        self.assertEqual((bad, missing), ([], 0))
        self.assertEqual(checked, 10 + 10 + 10 + 4 + 1)                   # + the infinitive
        g = he_verb(infinitive="לְדַבְּרָה")
        g.tenses[0].forms[3].form = "דִּיבְּרָה"
        bad, _, _ = crosscheck(g, p, HE)
        self.assertEqual(len(bad), 2)
        self.assertTrue(bad[0].startswith("past.הוּא: 'דִּיבְּרָה' vs kaikki ['דִּבֵּר']"))
        self.assertTrue(bad[1].startswith("participle.infinitive"))

    def test_to_verb(self):
        from tools.verbs import Ranked
        v = to_verb(he_verb(), Ranked("דִּיבֵּר", 80, [], []), "total_count 80", HE)
        self.assertEqual(v.participles, {"infinitive": "לְדַבֵּר"})
        self.assertEqual(v.notes, "binyan: pi'el | total_count 80")
        self.assertEqual(v.tenses[1].forms["אֲנִי"], "מְדַבֵּר / מְדַבֶּרֶת")

    def test_verb_exceptions(self):
        """רָצָה's biblical imperative: its own label and a prompt note; other verbs and
        German/French prompts are unchanged."""
        from tools.verbs import Ranked, hinted
        v = to_verb(he_verb(), Ranked("רָצָה", 80, [], []), "n", HE)
        labels = {t.tense: t.label for t in v.tenses}
        self.assertIn("biblical", labels["imperative"])
        self.assertEqual(labels["past"], HE.labels["past"])
        self.assertEqual(to_verb(he_verb(), Ranked("דִּיבֵּר", 80, [], []), "n", HE).tenses[-1].label,
                         HE.labels["imperative"])
        self.assertIn("Note for this verb: Keep the imperative", hinted("p", "רָצָה", HE))
        self.assertEqual(hinted("p", "דִּיבֵּר", HE), "p")
        self.assertIn("only in the 3rd person", hinted("p", "קָרָה", HE))
        self.assertEqual(hinted("p", "sein", DE), "p")
        self.assertEqual(hinted("p", "vouloir", FR), "p")

    def test_third_person_only(self):
        """קָרָה keeps only הוּא הִיא הֵם הֵן and no imperative: kaikki's other cells are dropped
        and marked absent, so the checks and the cross-check accept the short table."""
        from tools.verbs import check_verb, crosscheck, to_verb, Ranked
        forms = [{"form": "קָרָה", "tags": ["canonical"]}] + DIBER_FORMS[1:]   # דיבר's table under קָרָה
        p = HE.paradigm("קרה", forms)
        third = ["הוּא", "הִיא", "הֵם", "הֵן"]
        self.assertEqual(set(p["table"]), {"past", "present", "future"})
        self.assertEqual(sorted(p["table"]["past"]), sorted(third))
        self.assertEqual(p["absent"]["imperative"], HE_IMP)
        self.assertEqual(sorted(HE.expected(p, None)["present"]), sorted(third))
        v = he_verb(base="קָרָה")
        v.tenses = [t for t in v.tenses if t.tense != "imperative"]
        for t in v.tenses:
            t.forms = [f for f in t.forms if f.person in third]
            t.examples = [e for e in t.examples if e.person in third]
        self.assertEqual(check_verb(v, "קָרָה", HE, p), [])
        bad, checked, _ = crosscheck(v, p, HE, None)
        self.assertEqual((bad, checked), ([], 13))   # 12 cells + the infinitive
        self.assertTrue(crosscheck(he_verb(base="קָרָה"), p, HE, None)[0])   # 1st/2nd person: kaikki has none
        labels = [t.label for t in to_verb(v, Ranked("קָרָה", 1, [], []), "n", HE).tenses]
        self.assertTrue(all("3rd person only" in x for x in labels))
        self.assertIn("אֲשֶׁר קָרְךָ", labels[0])

    def test_kaikki_backslash_forms_and_normative_2fs(self):
        """kaikki cells written "unpointed \\ pointed" keep the pointed form; past אַתְּ of a verb
        ending in ע / ח also accepts the normative patach form (יָדַעַתְּ beside kaikki's יָדַעְתְּ)."""
        yakhol = HE.paradigm("יכול", [{"form": "יָכֹל", "tags": ["canonical"]},
                                      {"form": "יכולתי \\ יָכֹלְתִּי", "tags": ["past", "first-person", "singular", "masculine", "feminine"]}])
        self.assertEqual(yakhol["table"]["past"]["אֲנִי"], ["יָכֹלְתִּי"])
        self.assertIn(HE.index_key("יָכוֹלְתִּי"), yakhol["forms"])
        yada = HE.paradigm("ידע", [{"form": "יָדַע", "tags": ["canonical"]},
                                   {"form": "יָדַעְתְּ", "tags": ["past", "second-person", "singular", "feminine"]},
                                   {"form": "דִּבַּרְתְּ", "tags": ["past", "second-person", "singular", "feminine"]}])
        cell = HE.expected(yada, None)["past"]["אַתְּ"]
        self.assertIn("יָדַעַתְּ", [unicodedata.normalize("NFC", x) for x in cell])
        self.assertNotIn("דִּבַּרַתְּ", [unicodedata.normalize("NFC", x) for x in cell])   # not a guttural

    def test_request_schemas_build(self):
        """The Hebrew models are complete (the API client builds their JSON schema)."""
        from tools.verbs import repair_model
        props = HE.model.model_json_schema()["properties"]
        self.assertEqual(list(props), ["base", "translation", "binyan", "infinitive", "tenses"])
        self.assertEqual(list(repair_model(HE).model_json_schema()["properties"]),
                         ["patches", "fields", "actions"])

    def test_repair_model_and_text_review(self):
        """The repair request wraps the Hebrew model; the nakdan hook's comments become
        reviewer warnings that the repair pass acts on."""
        import dataclasses
        from tools.verbs import repair_model, text_issues
        rm = repair_model(HE)
        self.assertIsNot(rm, GenRepair)
        fp = rm.model_fields["fields"].annotation.__args__[0]
        self.assertEqual(fp.model_json_schema()["properties"]["field"]["enum"],
                         ["translation", "binyan", "infinitive"])
        self.assertIs(repair_model(HE), rm)
        fake = dataclasses.replace(HE, review_texts=lambda texts: [
            ["Niqqud: the nakdan points X."] if t.startswith("הוּא") else [] for t in texts])
        issues = text_issues(he_verb(), fake)
        self.assertEqual([(i.tense, i.person, i.severity) for i in issues],
                         [("past", "הוּא", "warning"), ("present", "הוּא", "warning"),
                          ("future", "הוּא", "warning")])
        gen = FakeGen([], [VerbReview(issues=[])])
        self.assertEqual(len(review_verb(gen, he_verb(), fake).issues), 3)

    def test_dismissed_text_comment_not_raised_again(self):
        """After a repair, the text check sees only rewritten sentences: a nakdan comment
        the repair dismissed (text unchanged) does not reopen the verb."""
        import dataclasses
        fake = dataclasses.replace(HE, review_texts=lambda texts: [
            ["Niqqud: the nakdan points X."] if t.startswith("הוּא") else [] for t in texts])
        g = he_verb()
        first = VerbReview(issues=text_issues_of(g, fake))
        out = GenRepair(patches=[], fields=[], actions=[
            RepairAction(tense=i.tense, person=i.person, action="dismissed", reason="nakdan wrong")
            for i in first.issues])
        from types import SimpleNamespace
        gen = SimpleNamespace(call=lambda system, user, schema, label: (
            out if label.startswith("repair") else VerbReview(issues=[])))
        r = repair_verb(gen, g, first, None, rounds=2, retries=0, lang=fake)
        self.assertEqual((len(r.rounds), r.open), (1, []))
        changed = g.model_copy(deep=True)
        changed.tenses[0].examples[3].text = "הוּא דִּיבֵּר עִם רוֹנִית."
        from tools.verbs import text_issues
        self.assertEqual([(i.tense, i.person) for i in text_issues(changed, fake, g)], [("past", "הוּא")])


def text_issues_of(g, lang):
    from tools.verbs import text_issues
    return text_issues(g, lang)
