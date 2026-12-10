"""Offline tests for tools/repair.py (no API calls).  Run: python -m unittest tools.test_repair"""

from __future__ import annotations

import unittest

from tools.checker import Vocabulary
from tools.generate import GenExample
from tools.repair import (AUDITED, AuditAddition, AuditAnswer, AuditSentence, FlagAnswer,
                          FlagDecision, GrainAnswer, GrainDelete, GrainMerge, apply_additions,
                          apply_decisions, apply_grain, audit_targets, can_drop, check_additions,
                          check_decisions, check_grain, flagged_items, NoteAnswer, NoteDecision,
                          apply_note_decisions, check_note_decisions, note_flags, note_items,
                          notes_prompt, strip_flags)
from tools.schema import (Entry, Example, Grammar, GrammarConcept, Meaning, Sentence, WordList,
                          WordListItem)

FORMS = ["ich", "bin", "du", "ist", "er", "hier", "nicht", "da", "in"]
WORDS = WordList(1, "de", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                                for i, f in enumerate(FORMS, 1)])
VOCAB = Vocabulary(WORDS, {"Tom"})


def sent(text, review=None, notes=(), ahead=False):
    return Sentence(text=text, en="x", grammar_notes=list(notes), review=review, ahead=ahead)


def entry(order, *meanings, pos="PRON"):
    return Entry(schema_version=1, language="de", order=order, form=FORMS[order - 1],
                 base=FORMS[order - 1], translation="x",
                 meanings=[Meaning(gloss="x", base="x", pos=pos, sentences=list(ss))
                           for ss in meanings])


def concept(cid, first, *texts, review=None, related=()):
    return GrammarConcept(id=cid, title="t", explanation="e", first_entry=first,
                          related=list(related),
                          examples=[Example(text=t, en="x", review=review if i == 0 else None)
                                    for i, t in enumerate(texts)])


def dec(ref, action, text=None, en="y"):
    return FlagDecision(ref=ref, action=action, text=text, en=en if text else None, reason="r")


class Flags(unittest.TestCase):
    def setUp(self):
        self.entries = {
            4: entry(4, [sent("Er ist.", review="odd"), sent("Tom ist hier.")]),  # 'er'/'hier' > 4
            5: entry(5, [sent("Er ist.", review="bad", notes=["v.sein"])],
                     [sent("Er ist da.", review="meh", ahead=True)]),
        }
        self.concepts = {"v.sein": concept("v.sein", 5, "Er ist.", "Du bist.", review="hmm")}
        self.items = flagged_items(self.entries, list(self.concepts.values()), 1, 9)

    def test_collect(self):
        self.assertEqual([i.ref for i in self.items], ["S4.0.0", "S5.0.0", "S5.1.0", "Xv.sein.0"])

    def test_readers_sentences_are_not_repaired(self):
        e = entry(4, [sent("Tom ist hier.", review="odd")])
        e.meanings[0].sentences[0].contributor = "Anna"
        self.assertEqual(flagged_items({4: e}, [], 1, 9), [])
        e.meanings[0].sentences[0].contributor = None     # anonymous: the review stamp
        e.meanings[0].sentences[0].notes = "reviewed by m (tools/contrib.py, 2026-12-10)"
        self.assertEqual(flagged_items({4: e}, [], 1, 9), [])

    def test_drop_rules(self):
        it = {i.ref: i for i in self.items}
        self.assertTrue(can_drop(it["S4.0.0"], self.entries, set()))     # unflagged sibling
        self.assertFalse(can_drop(it["S5.0.0"], self.entries, set()))    # introduces a concept
        self.assertFalse(can_drop(it["S5.1.0"], self.entries, set()))    # last sentence
        self.assertFalse(can_drop(it["Xv.sein.0"], self.entries, set()))  # grammar example

    def check(self, *decisions):
        return check_decisions(FlagAnswer(decisions=list(decisions)), self.items, self.entries,
                               self.concepts, VOCAB, None)

    def test_fix_is_checked(self):
        good, bad = self.check(dec("S4.0.0", "fix", "Ich bin hier."),        # no 'ist'; 'hier' > 4
                               dec("S5.0.0", "fix", "Er ist.", en="x"),     # unchanged
                               dec("S5.1.0", "fix", "Er ist nicht da."),     # ahead: later ok
                               dec("Xv.sein.0", "fix", "Ich bin."))
        self.assertEqual(set(good), {"S5.1.0", "Xv.sein.0"})
        self.assertIn("does not use the form 'ist'", " ".join(bad["S4.0.0"]))
        self.assertIn("unchanged", " ".join(bad["S5.0.0"]))

    def test_translation_only_fix(self):
        good, bad = self.check(dec("S5.0.0", "fix", "Er ist.", en="He is."))
        self.assertIn("S5.0.0", good)

    def test_only_regular_sentence_may_go_ahead(self):
        self.entries[3] = entry(3, [sent("Du.", review="r")])
        self.items = flagged_items(self.entries, [], 3, 3)
        good, _ = self.check(dec("S3.0.0", "fix", "Du, ich bin da."))  # 'da' (8) > 3
        apply_decisions(good, self.items, self.entries, {}, VOCAB, None, "m")
        self.assertTrue(self.entries[3].meanings[0].sentences[0].ahead)
        # S4.0.0 has a regular sibling: later words stay forbidden
        self.items = flagged_items(self.entries, [], 4, 4)
        good, bad = self.check(dec("S4.0.0", "fix", "Er ist da."))
        self.assertIn("not known until", " ".join(bad["S4.0.0"]))

    def test_illegal_drop_and_missing(self):
        good, bad = self.check(dec("S5.0.0", "drop"), dec("S4.0.0", "reject"))
        self.assertEqual(set(good), {"S4.0.0"})
        self.assertIn("drop not allowed", bad["S5.0.0"][0])
        self.assertEqual(bad["S5.1.0"], ["missing decision"])

    def test_apply(self):
        good, _ = self.check(dec("S4.0.0", "drop"), dec("S5.0.0", "reject"),
                             dec("S5.1.0", "fix", "Er ist nicht da."), dec("Xv.sein.0", "keep"))
        report = apply_decisions(good, self.items, self.entries, self.concepts, VOCAB, None, "m")
        self.assertEqual({k: len(v) for k, v in report.items()},
                         {"fix": 1, "drop": 1, "reject": 1, "keep": 1})
        self.assertEqual([s.text for s in self.entries[4].meanings[0].sentences], ["Tom ist hier."])
        s50 = self.entries[5].meanings[0].sentences[0]
        self.assertIsNone(s50.review)
        self.assertIsNone(s50.notes)                     # reject leaves no trace
        s51 = self.entries[5].meanings[1].sentences[0]
        self.assertEqual((s51.text, s51.review, s51.ahead), ("Er ist nicht da.", None, True))
        self.assertIn("repaired by m", s51.notes)
        self.assertEqual(self.concepts["v.sein"].examples[0].review, "hmm")  # kept

    def test_fixes_go_through_the_language_check(self):
        class Lang:  # stand-in for hebrew/wordlist.py's nakdan check
            @staticmethod
            def review_texts(texts):
                return [["Niqqud: x."] if "nicht" in t else [] for t in texts]
        good, _ = self.check(dec("S5.1.0", "fix", "Er ist nicht da."), dec("S4.0.0", "reject"))
        report = apply_decisions(good, self.items, self.entries, self.concepts, VOCAB, Lang, "m")
        self.assertEqual(self.entries[5].meanings[1].sentences[0].review, "Niqqud: x.")
        self.assertIsNone(self.entries[4].meanings[0].sentences[0].review)   # not rewritten
        self.assertEqual(len(report["re-flagged"]), 1)

    def test_fixed_ahead_without_later_words_becomes_regular(self):
        good, _ = self.check(dec("S5.1.0", "fix", "Ich bin, er ist."))  # all known by 5
        self.assertIn("S5.1.0", good)
        apply_decisions(good, self.items, self.entries, self.concepts, VOCAB, None, "m")
        self.assertFalse(self.entries[5].meanings[1].sentences[0].ahead)


GEN = "generated by m (tools/generate.py, 2026-01-01)"


class Notes(unittest.TestCase):
    def setUp(self):
        e4 = entry(4, [sent("Er ist.")], [sent("Du bist.")])
        e4.base, e4.meanings[0].base, e4.meanings[1].base = "seyn", "seyn", "du"
        e4.notes = f"{GEN} | REVIEW warning: translation leaves out y"
        e4.meanings[0].notes = "REVIEW error: pos should be VERB | audited by m"
        e5 = entry(5, [sent("Er ist.", notes=["v.sein"])])
        self.entries = {4: e4, 5: e5}
        c = concept("v.sein", 5, "Er ist.", "Du bist.", related=["x.y"])
        c.notes = f"{GEN} | REVIEW warning: explanation overstates | REVIEW error: second"
        plain = concept("x.y", 5, "Ich bin.")
        plain.notes = GEN
        self.concepts = {"v.sein": c, "x.y": plain}
        self.items = note_items(self.entries, list(self.concepts.values()), 1, 9)

    def check(self, *decisions, lang=None, word_bases=None):
        return check_note_decisions(NoteAnswer(decisions=list(decisions)), self.items,
                                    self.entries, self.concepts, VOCAB, lang, word_bases)

    def apply(self, good):
        return apply_note_decisions(good, self.items, self.entries, self.concepts, "m")

    def test_parse_and_strip(self):
        n = f"{GEN} | REVIEW warning: a | b | audited | REVIEW error: c"
        self.assertEqual(note_flags(n), ["REVIEW warning: a", "REVIEW error: c"])
        self.assertEqual(strip_flags(n), f"{GEN} | b | audited")
        self.assertIsNone(strip_flags("REVIEW warning: only this"))
        self.assertEqual(note_flags(None), [])
        self.assertEqual(note_flags("the REVIEW notes come from the reviewer"), [])  # not a flag

    def test_collect_and_range(self):
        self.assertEqual([(i.ref, i.kind, len(i.flags)) for i in self.items],
                         [("E4", "entry", 1), ("M4.0", "meaning", 1), ("Cv.sein", "concept", 2)])
        self.assertEqual([i.ref for i in note_items(self.entries, list(self.concepts.values()), 5, 9)],
                         ["Cv.sein"])
        self.assertIn("5 er: Er ist.", notes_prompt(self.items, self.entries, self.concepts))

    def test_fix_is_checked(self):
        ex = [GenExample(text="Er ist.", en="x"), GenExample(text="Er ist in.", en="y")]  # 'in' = 9
        good, bad = self.check(
            NoteDecision(ref="E4", action="fix", translation=" x ", reason="r"),      # unchanged
            NoteDecision(ref="M4.0", action="fix", explanation="new", reason="r"),    # wrong kind
            NoteDecision(ref="Cv.sein", action="fix", examples=ex, reason="r"))
        self.assertEqual(good, {})
        self.assertIn("changed nothing", bad["E4"][0])
        self.assertIn("changed nothing", bad["M4.0"][0])
        self.assertIn("not known until order 9", bad["Cv.sein"][0])
        _, bad = self.check(NoteDecision(ref="Cv.sein", action="fix", examples=ex[:1], reason="r"))
        self.assertIn("exactly 2 examples", bad["Cv.sein"][0])
        self.assertEqual(bad["E4"], ["missing decision"])

    def test_fix_applies_and_removes_flag(self):
        ex = [GenExample(text="Er ist.", en="x"), GenExample(text="Ich bin.", en="I am.")]
        good, bad = self.check(
            NoteDecision(ref="E4", action="fix", translation="x; y", reason="r"),
            NoteDecision(ref="M4.0", action="fix", pos="VERB", base="sein", morph="3rd sg.",
                         gloss="x", reason="r"),
            NoteDecision(ref="Cv.sein", action="fix", explanation="softer", examples=ex, reason="r"))
        self.assertEqual(bad, {})
        self.assertIsNone(good["M4.0"].gloss)                # unchanged field is dropped
        report = self.apply(good)
        self.assertEqual({k: len(v) for k, v in report.items()}, {"fix": 3, "reject": 0, "keep": 0})
        e, m, c = self.entries[4], self.entries[4].meanings[0], self.concepts["v.sein"]
        self.assertEqual((e.translation, e.base), ("x; y", "sein"))   # entry base follows meaning 0
        self.assertEqual((m.pos, m.base, m.morph), ("VERB", "sein", "3rd sg."))
        self.assertEqual(m.notes, "audited by m | " + m.notes.split(" | ")[-1])
        self.assertTrue(e.notes.startswith(GEN + " | repaired by m"))
        self.assertEqual((c.explanation, c.title, c.first_entry, c.related),
                         ("softer", "t", 5, ["x.y"]))
        self.assertEqual([x.text for x in c.examples], ["Er ist.", "Ich bin."])
        self.assertIsNone(c.examples[0].notes)               # untouched example
        self.assertIn("repaired by m", c.examples[1].notes)
        self.assertEqual(self.entries[5].meanings[0].sentences[0].grammar_notes, ["v.sein"])
        self.assertEqual(note_items(self.entries, list(self.concepts.values()), 1, 9), [])
        self.assertIn("explanation: 'e' → 'softer'", report["fix"][2])

    def test_reject_changes_only_the_flag_and_keep_nothing(self):
        import copy
        before = copy.deepcopy((self.entries, self.concepts))
        good, bad = self.check(NoteDecision(ref="E4", action="reject", translation="z", reason="r"),
                               NoteDecision(ref="Cv.sein", action="reject", reason="r"),
                               NoteDecision(ref="M4.0", action="keep", reason="r"))
        self.assertEqual(bad, {})
        report = self.apply(good)
        self.assertEqual({k: len(v) for k, v in report.items()}, {"fix": 0, "reject": 2, "keep": 1})
        self.assertEqual(self.entries[4].notes, GEN)          # other notes parts stay
        self.assertEqual(self.concepts["v.sein"].notes, GEN)
        self.assertEqual(self.entries[4].meanings[0].notes, before[0][4].meanings[0].notes)  # kept
        for o in (self.entries[4], self.entries[4].meanings[0], self.concepts["v.sein"]):
            o.notes = None
        for o in (before[0][4], before[0][4].meanings[0], before[1]["v.sein"]):
            o.notes = None
        self.assertEqual((self.entries, self.concepts), before)

    def test_missing_decision_becomes_keep(self):
        report = self.apply({})
        self.assertEqual(len(report["keep"]), 3)
        self.assertEqual(len(note_items(self.entries, list(self.concepts.values()), 1, 9)), 3)

    def test_base_and_spelling_checks(self):
        _, bad = self.check(NoteDecision(ref="M4.0", action="fix", base="sein", reason="r"),
                            word_bases={4: "seyn"})
        self.assertIn("word list fixes", bad["M4.0"][0])
        good, _ = self.check(NoteDecision(ref="M4.0", action="fix", base="sein", reason="r"),
                             word_bases={4: "sein"})
        self.assertIn("M4.0", good)
        self.entries[4].meanings[1].base = "seyn"            # another meaning keeps the old base
        self.apply(good)
        self.assertEqual(self.entries[4].base, "seyn")

        class Strict:                                         # 'daß' is respelled 'dass'
            STRICT_SPELLING = True

            @staticmethod
            def modernize(tok):
                return "dass" if tok == "daß" else tok
        _, bad = self.check(NoteDecision(ref="Cv.sein", action="fix", explanation="Use daß.",
                                         reason="r"), lang=Strict)
        self.assertIn("old spelling", bad["Cv.sein"][0])


class Audit(unittest.TestCase):
    def setUp(self):
        self.entries = {
            8: entry(8, [sent("Er ist da."), sent("Du bist da.")]),
            9: entry(9, [sent("Er ist in.")], pos="ADP"),
            7: entry(7, [sent("Er ist nicht hier.")]),
        }

    def test_targets(self):
        self.assertEqual(audit_targets(self.entries, 1, 9), [7, 9])
        self.entries[9].notes = f"{AUDITED} by m"
        self.assertEqual(audit_targets(self.entries, 1, 9), [7])

    def test_check_and_apply(self):
        ans = AuditAnswer(additions=[
            AuditAddition(order=9, meaning=0, sentences=[AuditSentence(text="Tom ist in.", en="y"),
                                                         AuditSentence(text="Er ist in.", en="y")],
                          reason="r"),                       # second duplicates
            AuditAddition(order=7, meaning=None, gloss="g", base="b", pos="ADV",
                          sentences=[AuditSentence(text="Ich bin nicht da.", en="y")],
                          reason="r"),                       # 'da' (8) > 7: ahead
            AuditAddition(order=8, meaning=0, sentences=[AuditSentence(text="x da", en="y")],
                          reason="r"),                       # not requested
        ])
        ok, probs = check_additions(ans, [7, 9], self.entries, VOCAB, None)
        self.assertEqual(len(ok), 2)
        self.assertEqual(len(probs), 2)
        report = apply_additions(ok, self.entries, "m")
        self.assertEqual(len(report), 2)
        self.assertEqual(len(self.entries[9].meanings[0].sentences), 2)
        new = self.entries[7].meanings[1]
        self.assertEqual((new.gloss, new.sentences[0].ahead), ("g", True))

    def test_existing_meaning_needs_known_words(self):
        ans = AuditAnswer(additions=[AuditAddition(
            order=7, meaning=0, sentences=[AuditSentence(text="Er ist nicht da.", en="y")],
            reason="r")])
        ok, probs = check_additions(ans, [7], self.entries, VOCAB, None)
        self.assertFalse(ok)
        self.assertIn("uses later forms da", probs[0])


class Grain(unittest.TestCase):
    def setUp(self):
        self.grammar = Grammar(schema_version=1, language="de", concepts=[
            concept("a.one", 4, "Er ist."), concept("a.two", 4, "Tom ist.", related=["b"]),
            concept("b", 5, "Er ist.", related=["a.two", "c"]), concept("c", 5, "Er ist.")])
        self.entries = {4: entry(4, [sent("Er ist.", notes=["a.one"]),
                                     sent("Tom ist.", notes=["a.two"])]),
                        5: entry(5, [sent("Er ist.", notes=["b", "c"])])}

    def merge(self, ids, new_id="a", examples=("Tom ist.",)):
        return GrainMerge(ids=list(ids), new_id=new_id, title="T", explanation="E",
                          examples=[GenExample(text=t, en="y") for t in examples], reason="r")

    def test_check(self):
        ids = {c.id for c in self.grammar.concepts}
        ans = GrainAnswer(merges=[self.merge(["a.one", "b"], "x"),              # first_entry differs
                                  self.merge(["a.one", "a.two"], "b"),          # id clash
                                  self.merge(["a.one", "a.two"], "a", ["Tom ist hier."])],  # 'hier'
                          deletes=[GrainDelete(id="zzz", reason="r")])
        ok, probs = check_grain(ans, self.grammar.concepts, ids, VOCAB, None)
        self.assertEqual((ok.merges, ok.deletes), ([], []))
        self.assertEqual(len(probs), 4)

    def test_apply(self):
        ids = {c.id for c in self.grammar.concepts}
        ans, probs = check_grain(GrainAnswer(merges=[self.merge(["a.one", "a.two"])],
                                             deletes=[GrainDelete(id="c", reason="r")]),
                                 self.grammar.concepts, ids, VOCAB, None)
        self.assertEqual(probs, [])
        changed = apply_grain(ans, self.grammar, self.entries, "m")
        self.assertEqual(changed, {4, 5})
        self.assertEqual([c.id for c in self.grammar.concepts], ["a", "b"])
        self.assertEqual(self.grammar.concepts[1].related, ["a"])
        notes = [s.grammar_notes for s in self.entries[4].meanings[0].sentences]
        self.assertEqual(notes, [["a"], []])            # introduced once
        self.assertEqual(self.entries[5].meanings[0].sentences[0].grammar_notes, ["b"])


if __name__ == "__main__":
    unittest.main()
