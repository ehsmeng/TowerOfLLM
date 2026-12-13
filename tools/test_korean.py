"""Tests for the Korean content hooks in korean/wordlist.py (split_text,
text_register, check_text, normalize_text, review_texts, check_translit) and
for how tools.checker, tools.generate, tools.repair, tools.contrib and
tools.verbs use them; and the sound-change detectors (korean/sounds.py,
``sound_rules``) behind the book's Sound boxes. Kiwi (pinned in requirements.txt) is run; the
hunspell test is skipped on a host without hunspell's ko_KR dictionary.
No API calls.  Run: python -m unittest tools.test_korean"""

from __future__ import annotations

import dataclasses
import unittest
from pathlib import Path

from tools.checker import Vocabulary, _register_mismatch, tokenize
from tools.contrib import ContribError, Suggestion, add_suggestions
from tools.frequency import load_language_module
from tools.generate import (GenBatch, GenConcept, GenEntry, GenExample, GenMeaning,
                            GenSentence, check_batch, entry_ok, to_concept, to_entry)
from tools.repair import (AuditAddition, AuditAnswer, AuditSentence, FlagAnswer, FlagDecision,
                          apply_decisions, check_additions, check_decisions, flagged_items)
from tools.schema import (Entry, Meaning, Sentence, WordList, WordListItem, validate_entry)

REPO = Path(__file__).resolve().parent.parent
KO = load_language_module(REPO / "korean")
REGISTERS = ["casual", "polite"]

FORMS = ["나", "는", "학교", "에", "여기", "가요", "저", "있어요", "있어", "가"]
WORDS = WordList(1, "ko", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                                for i, f in enumerate(FORMS, 1)])
VOCAB = Vocabulary.for_language(WORDS, KO)


class Splitting(unittest.TestCase):
    def test_particles_split_against_the_sentence(self):
        self.assertEqual(KO.split_text("나는 학교에 가요."), ["나", "는", "학교", "에", "가요"])
        self.assertEqual(KO.split_text("할수있어요?"), ["할", "수", "있어요"])
        self.assertEqual(KO.split_text("내가 할게."), ["내가", "할게"])

    def test_checker_tokenizes_with_split_text(self):
        self.assertEqual([t.text for t in tokenize("나는 학교에 가요.", KO)],
                         ["나", "는", "학교", "에", "가요"])

    def test_known_words_rule_on_parts(self):
        self.assertEqual(VOCAB.check("나는 학교에 가요.", 6, "", KO), [])
        vs = VOCAB.check("나는 학교에 가요.", 5, "", KO)
        self.assertEqual([(v.token, v.reason) for v in vs], [("가요", "not known until order 6 (limit 5)")])
        self.assertIn("not in word list", [v.reason for v in VOCAB.check("나는 집에 가요.", 10, "", KO)])

    def test_text_problems(self):
        def problems(text):
            return {t: r for t, r in KO.check_text(text)}
        self.assertEqual(problems("나는 학교에 가요."), {})
        self.assertIn("not Hangul", problems("나는 school에 가요.")["school"])
        self.assertIn("not Hangul", problems("나는 學校에 가요.")["學校"])
        self.assertEqual(problems("할께요.")["할께요"], "misspelled (write '할게요')")
        self.assertIn("mixes casual and polite", problems("저는 학교에 갈게.")["register"])


class Cast(unittest.TestCase):
    def test_cast_split_before_particles(self):
        self.assertEqual(KO.split_text("민수가 부산에 갔어."), ["민수", "가", "부산", "에", "갔어"])
        self.assertEqual(KO.split_text("미나야, 강릉에서 왔어?"), ["미나", "야", "강릉", "에서", "왔어"])

    def test_cast_is_in_names_and_suggested(self):
        for name in KO.PEOPLE + KO.CITIES:
            self.assertIn(KO.NAMES[name], ("person", "place"))
        self.assertEqual({f for f, c in KO.NAMES.items() if c == "person"} - KO.NOT_CAST,
                         set(KO.PEOPLE))

    def test_name_outside_the_cast(self):
        self.assertEqual(KO.check_text("유나가 서울에 있어요."), [])
        self.assertIn("name outside the cast", dict(KO.check_text("존이 왔어."))["존"])


class Register(unittest.TestCase):
    def test_from_endings(self):
        self.assertEqual(KO.text_register("나는 학교에 가요."), "polite")
        self.assertEqual(KO.text_register("네, 감사합니다."), "polite")
        self.assertEqual(KO.text_register("밥 먹었어?"), "casual")
        self.assertEqual(KO.text_register("여기?"), "casual")         # no polite marker: casual
        self.assertIsNone(KO.text_register("저는 학교에 갈게."))     # mixed

    def test_formal_propositive_is_polite(self):
        for t in ("같이 갑시다.", "시작합시다.", "먹읍시다.", "저도 같이 갑시다."):
            self.assertEqual(KO.text_register(t), "polite", t)
        self.assertEqual(KO.check_text("저도 같이 갑시다."), [])

    def test_checker_reports_a_stale_register(self):
        s = Sentence("여기 있어요.", "It is here.", register="casual")
        self.assertIn("marked 'casual' but reads as 'polite'", "".join(_register_mismatch(s, "w", KO)))
        s.register = "polite"
        self.assertEqual(_register_mismatch(s, "w", KO), [])
        self.assertEqual(_register_mismatch(s, "w", None), [])

    def test_generated_entries_get_registers(self):
        e = to_entry(GenEntry(order=6, form="가요", base="가다", translation="go", meanings=[
            GenMeaning(gloss="go", base="가다", pos="VERB", sentences=[
                GenSentence(text="나는 학교에 가요.", en="I go to school."),
                GenSentence(text="여기 가요?", en="Going here?")])]), "ko", KO)
        self.assertEqual([s.register for s in e.meanings[0].sentences], ["polite", "polite"])
        self.assertEqual(validate_entry(e, "e", REGISTERS), [])
        self.assertTrue(entry_ok(e, VOCAB, KO, REGISTERS))
        c = to_concept(GenConcept(id="particle.topic", title="t", explanation="x", first_entry=9,
                                  examples=[GenExample(text="나는 여기 있어.", en="x")]), KO)
        self.assertEqual(c.examples[0].register, "casual")

    def test_without_registers_the_validator_complains(self):
        e = to_entry(GenEntry(order=6, form="가요", base="가다", translation="go", meanings=[
            GenMeaning(gloss="go", base="가다", pos="VERB", sentences=[
                GenSentence(text="나는 학교에 가요.", en="x")])]), "ko")
        self.assertIn("missing register", " ".join(validate_entry(e, "e", REGISTERS)))
        self.assertFalse(entry_ok(e, VOCAB, KO, REGISTERS))

    def test_check_batch_drops_mixed_sentence(self):
        b = GenBatch(entries=[GenEntry(order=9, form="있어", base="있다", translation="be", meanings=[
            GenMeaning(gloss="be (casual)", base="있다", pos="VERB", sentences=[
                GenSentence(text="나는 여기 있어.", en="x"),
                GenSentence(text="저는 여기 있어.", en="x")])])], new_concepts=[])
        p = check_batch(b, [9], WORDS, VOCAB, [], KO, "ko", REGISTERS)
        self.assertEqual(p.bad_sentences, {(9, 0, 1)})
        self.assertTrue(any("mixes casual and polite" in m for m in p.messages))
        self.assertTrue(any("missing register" in m for m in p.messages))


def ko_entry(order, *texts):
    ss = [Sentence(text=t, en="x", register=KO.text_register(t)) for t in texts]
    return Entry(schema_version=1, language="ko", order=order, form=FORMS[order - 1],
                 base=FORMS[order - 1], translation="x",
                 meanings=[Meaning(gloss="x", base="x", pos="VERB", sentences=ss)])


class ToolsSetRegister(unittest.TestCase):
    def test_repair_fix_resets_register(self):
        entries = {8: ko_entry(8, "여기 있어요.", "나는 여기 있어요.")}
        entries[8].meanings[0].sentences[0].review = "say it casually"
        items = flagged_items(entries, [], 1, 10)
        good, bad = check_decisions(FlagAnswer(decisions=[FlagDecision(
            ref="S8.0.0", action="fix", text="저 여기 있어요.", en="I am here.", reason="r")]),
            items, entries, {}, VOCAB, KO)
        self.assertEqual(bad, {})
        apply_decisions(good, items, entries, {}, VOCAB, KO, "m")
        self.assertEqual(entries[8].meanings[0].sentences[0].register, "polite")
        good, _ = check_decisions(FlagAnswer(decisions=[FlagDecision(
            ref="S8.0.0", action="fix", text="나는 여기 있어.", en="I am here.", reason="r")]),
            items, entries, {}, VOCAB, KO)
        self.assertEqual(good, {})            # 있어 (9) is after entry 8

    def test_audit_additions_get_registers(self):
        entries = {9: ko_entry(9, "여기 있어?")}
        ok, probs = check_additions(AuditAnswer(additions=[AuditAddition(
            order=9, meaning=0, sentences=[AuditSentence(text="나는 학교에 있어.", en="x")],
            reason="r")]), [9], entries, VOCAB, KO)
        self.assertEqual(probs, [])
        self.assertEqual(ok[0][1][0].register, "casual")

    def test_contributions_get_registers(self):
        entries = {8: ko_entry(8, "여기 있어요.")}
        add_suggestions(entries, None, [Suggestion(8, "학교에 있어요."), Suggestion(8, "여기 있어.")], KO)
        self.assertEqual([s.register for s in entries[8].meanings[0].sentences[1:]], ["polite", "casual"])

    def test_mixed_contribution_is_refused(self):
        entries = {8: ko_entry(8, "여기 있어요.")}
        with self.assertRaisesRegex(ContribError, "suggestion 2: .* mixes casual and polite"):
            add_suggestions(entries, None, [Suggestion(8, "학교에 있어요."), Suggestion(8, "저 있어.")], KO)
        self.assertEqual(len(entries[8].meanings[0].sentences), 1)      # nothing added

    def test_verb_examples_get_registers(self):
        from tools.test_verbs import DE
        from tools.verbs import GenExample as VerbExample, GenForm, GenTense, GenVerb, Ranked, to_verb
        lang = dataclasses.replace(DE, text_register=KO.text_register)   # German's tables, Korean text
        g = GenVerb(base="있다", translation="to be", present_participle="x", past_participle="x",
                    tenses=[GenTense(tense="praesens", forms=[GenForm(person="ich", form="있어요")],
                                     examples=[VerbExample(person="ich", text="여기 있어요.", en="x")])])
        v = to_verb(g, Ranked("있다", 1, [], []), "n", lang)
        self.assertEqual(v.tenses[0].examples["ich"].register, "polite")


class Text(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(KO.normalize_text("  나는   학교에 가요 . "), "나는 학교에 가요.")

    def test_translit_letters(self):
        self.assertEqual(KO.check_translit("감사합니다", "gamsahamnida"), [])
        self.assertEqual(KO.check_translit("는", "-neun"), [])
        self.assertEqual(KO.check_translit("중앙", "jung-ang"), [])
        self.assertEqual(KO.check_translit("치마", "chima"), [])
        self.assertTrue(KO.check_translit("감사합니다", "Gamsahamnida"))
        self.assertTrue(KO.check_translit("저", "jeo-"))
        self.assertTrue(KO.check_translit("좋아", "zoa"))
        self.assertTrue(KO.check_translit("커피", "keopi coffee"))

    @unittest.skipIf(KO.check_ready(), "no hunspell ko_KR here")
    def test_hunspell_review(self):
        out = KO.review_texts(["나는 학교에 가요.", "할께요."])
        self.assertEqual(out[0], [])
        self.assertTrue(out[1][0].startswith(KO.SPELLING_REVIEW + " 할께요 (suggests 할게요"))


class SoundRules(unittest.TestCase):
    """korean/sounds.py: which sound changes a written word shows, by spelling."""

    def rules(self, word: str) -> set[str]:
        return {r for r, w in KO.sound_rules(word)}

    def test_each_rule_on_its_textbook_example(self):
        cases = {
            "voicing": ["여기", "친구", "어디"],
            "linking": ["있어", "집에", "서울에"],
            "final-stops": ["것", "있다", "밖"],
            "double-finals": ["없어", "괜찮아", "많다"],
            "silent-h": ["좋아", "괜찮아", "싫어"],
            "aspiration": ["좋다", "축하해", "못해"],
            "tensing": ["있다", "학교", "먹고", "좋습니다"],
            "nasalisation": ["합니다", "있는", "먹는", "국립"],
            "r-to-n": ["강릉", "정류장", "국립"],
            "double-l": ["연락", "설날"],
            "palatalisation": ["같이", "굳이", "닫혀"],
        }
        self.assertEqual(set(cases), set(KO.SOUND_RULES))
        for rule, words in cases.items():
            for w in words:
                with self.subTest(rule=rule, word=w):
                    self.assertIn(rule, self.rules(w))

    def test_no_false_alarms(self):
        self.assertEqual(self.rules("나"), set())
        self.assertEqual(self.rules("아니"), set())                  # ㄴ between vowels: no rule
        self.assertNotIn("linking", self.rules("좋아"))             # silent ㅎ instead
        self.assertNotIn("linking", self.rules("같이"))             # palatalised instead
        self.assertNotIn("linking", self.rules("안녕"))             # ㅇ after ㄴ is ng, not linking
        self.assertNotIn("final-stops", self.rules("집"))           # ㅂ is p anyway
        self.assertNotIn("final-stops", self.rules("있어"))         # before a vowel: linking
        self.assertNotIn("tensing", self.rules("좋다"))             # aspiration instead
        self.assertNotIn("voicing", self.rules("가"))               # only inside a word
        self.assertNotIn("voicing", self.rules("할게요"))           # -ㄹ ending: hal-kke-yo
        self.assertNotIn("final-stops", self.rules("있는"))         # nasal: in-neun
        self.assertNotIn("final-stops", self.rules("못해"))         # aspirated: mo-tae

    def test_within_one_written_word(self):
        # 못 해 has a space: no aspiration across it, but 못 alone ends in t
        self.assertEqual(KO.sound_rules("못 해."), [("final-stops", "못")])
        self.assertEqual(KO.sound_rules("나 여기에 있어."),
                         [("voicing", "여기에"), ("linking", "있어")])


if __name__ == "__main__":
    unittest.main()
