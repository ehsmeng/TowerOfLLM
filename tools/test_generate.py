"""Offline tests for tools/generate.py (no API calls).  Run: python -m unittest tools.test_generate"""

from __future__ import annotations

import unittest
from pathlib import Path

from tools.checker import Vocabulary
from tools.generate import (GenBatch, GenConcept, GenEntry, GenExample, GenMeaning,
                            GenSentence, Review, ReviewIssue, apply_review, check_batch,
                            drop_failing, to_concept, to_entry, uses_form)
from tools.schema import GrammarConcept, WordList, WordListItem

FORMS = ["ich", "bin", "du", "ist", "er"]
WORDS = WordList(1, "de", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                                for i, f in enumerate(FORMS, 1)])
VOCAB = Vocabulary(WORDS, {"Tom"})


def s(text, notes=()):
    return GenSentence(text=text, en="x", grammar_notes=list(notes), notes=None)


def entry(order, form, *sentences):
    return GenEntry(order=order, form=form, base=form, translation="x", notes=None,
                    meanings=[GenMeaning(gloss="x", base=form, pos="PRON", morph=None,
                                         sentences=list(sentences))])


def concept(cid, first, *examples):
    return GenConcept(id=cid, title="t", explanation="e", first_entry=first, related=[],
                      examples=[GenExample(text=t, en="x") for t in examples])


def batch(*entries, concepts=()):
    return GenBatch(entries=list(entries), new_concepts=list(concepts))


class Check(unittest.TestCase):
    def check(self, b, existing=()):
        return check_batch(b, [4, 5], WORDS, VOCAB, list(existing), None, "de")

    def test_clean_batch(self):
        b = batch(entry(4, "ist", s("Tom ist hier.")),  # 'hier' unknown -> flagged
                  entry(5, "er", s("Er ist.")))
        p = self.check(b)
        self.assertEqual(p.bad_sentences, {(4, 0, 0)})
        ok = batch(entry(4, "ist", s("Tom ist.", ["v.sein"])), entry(5, "er", s("Er ist.")),
                   concepts=[concept("v.sein", 4, "Tom ist.")])
        self.assertFalse(self.check(ok))

    def test_known_words_limit_per_entry(self):
        p = self.check(batch(entry(4, "ist", s("Er ist.")), entry(5, "er", s("Er ist."))))
        self.assertEqual(p.bad_sentences, {(4, 0, 0)})  # 'er' is order 5

    def test_must_use_form(self):
        p = self.check(batch(entry(4, "ist", s("Ich bin.")), entry(5, "er", s("Er ist."))))
        self.assertEqual(p.bad_sentences, {(4, 0, 0)})

    def test_wrong_entries_is_fatal(self):
        p = self.check(batch(entry(4, "ist")))
        self.assertTrue(p.fatal)

    def test_grammar_rules(self):
        old = GrammarConcept(id="old", title="t", explanation="e", first_entry=2)
        b = batch(entry(4, "ist", s("Tom ist.", ["old"]), s("Du bist.", [])),
                  entry(5, "er", s("Er ist.", ["new"]), s("Ich bin er.", ["new"])),
                  concepts=[concept("new", 4, "Er ist.")])
        p = self.check(b, [old])
        self.assertIn((4, 0, 0), p.bad_sentences)       # re-introduces 'old'
        self.assertIn("new", p.bad_concepts)            # introduced twice
        self.assertIn(("new", 0), p.bad_examples)       # 'er' unknown at first_entry 4

    def test_drop_cleans_up(self):
        b = batch(entry(4, "ist", s("Tom ist hier.", ["c"]), s("Tom ist.")),
                  entry(5, "er", s("Er ist.")),
                  concepts=[concept("c", 4, "Tom ist.")])
        p = self.check(b)
        cleaned, dropped = drop_failing(b, p, [])
        self.assertFalse(self.check(cleaned))
        self.assertEqual(cleaned.new_concepts, [])      # lost its introducing sentence
        self.assertEqual(len(dropped), 2)


class PerEntryRetry(unittest.TestCase):
    def check(self, b):
        return check_batch(b, [4, 5], WORDS, VOCAB, [], None, "de")

    def test_bad_orders_and_split(self):
        from tools.generate import split_batch
        b = batch(entry(4, "ist", s("Tom ist.", ["c4"])),
                  entry(5, "er", s("Er ist hier.", ["c5"])),        # 'hier' unknown
                  concepts=[concept("c4", 4, "Tom ist."), concept("c5", 5, "Er ist.")])
        p = self.check(b)
        self.assertEqual(p.bad_orders, {5})
        kept_e, kept_c, bad_e, bad_c = split_batch(b, p)
        self.assertEqual([e.order for e in kept_e], [4])
        self.assertEqual([c.id for c in kept_c], ["c4"])
        self.assertEqual([c.id for c in bad_c], ["c5"])

    def test_bad_concept_example_fails_its_entry(self):
        b = batch(entry(4, "ist", s("Tom ist.", ["c"])), entry(5, "er", s("Er ist.")),
                  concepts=[concept("c", 4, "Er ist.")])               # 'er' unknown at 4
        self.assertEqual(self.check(b).bad_orders, {4})

    def test_merge(self):
        from tools.generate import merge_retry
        b = batch(entry(4, "ist", s("Tom ist.", ["c4"])), entry(5, "er", s("Er ist hier.")),
                  concepts=[concept("c4", 4, "Tom ist.")])
        sub = batch(entry(5, "er", s("Er ist.")), entry(4, "ist", s("ignored")))
        m = merge_retry(b, [b.new_concepts[0]], sub, {5})
        self.assertEqual(m.entries[0].meanings[0].sentences[0].text, "Tom ist.")
        self.assertEqual(m.entries[1].meanings[0].sentences[0].text, "Er ist.")
        self.assertFalse(self.check(m))
        # retry that leaves an entry out keeps the old (still failing) version
        m2 = merge_retry(b, [b.new_concepts[0]], batch(), {5})
        self.assertEqual(self.check(m2).bad_orders, {5})

    def test_prompt_precomputes_allowed_forms(self):
        from tools.generate import batch_prompt
        pr = batch_prompt(WORDS, [3, 5], [], [], [])
        self.assertIn("KNOWN FORMS (allowed in every entry below):\nich bin\n", pr)
        self.assertIn("3\tdu\tdu\n5\ter\tdu ist er", pr)

    def test_compact_schema(self):
        from anthropic.lib._parse._transform import transform_schema
        sch = transform_schema(GenSentence)
        self.assertEqual(sch["required"], ["text", "en"])


class Resume(unittest.TestCase):
    def test_entry_ok(self):
        from tools.generate import entry_ok
        self.assertTrue(entry_ok(to_entry(entry(4, "ist", s("Tom ist.")), "de"), VOCAB, None))
        self.assertFalse(entry_ok(to_entry(entry(4, "ist", s("Er ist.")), "de"), VOCAB, None))


class Misc(unittest.TestCase):
    def test_uses_form_case(self):
        self.assertTrue(uses_form("Ist er da?", "ist", None))
        self.assertFalse(uses_form("ich bin Ist.", "ist", None))
        self.assertTrue(uses_form("Sie ist da.", "Sie", None))

    def test_review_notes(self):
        e = to_entry(entry(4, "ist", s("Tom ist.")), "de")
        c = to_concept(concept("c", 4, "Tom ist."))
        rev = Review(issues=[
            ReviewIssue(order=4, meaning=0, sentence=0, concept_id=None, example=None,
                        severity="warning", issue="odd"),
            ReviewIssue(order=None, meaning=None, sentence=None, concept_id="c", example=0,
                        severity="error", issue="bad"),
            ReviewIssue(order=9, meaning=0, sentence=0, concept_id=None, example=None,
                        severity="error", issue="nowhere")])
        unplaced = apply_review([e], [c], rev)
        self.assertEqual(e.meanings[0].sentences[0].review, "odd")
        self.assertIsNone(e.meanings[0].sentences[0].notes)
        self.assertEqual(c.examples[0].review, "bad")
        self.assertEqual(len(unplaced), 1)


class People(unittest.TestCase):
    def test_batch_people_random_but_reproducible(self):
        from tools.generate import batch_people
        pool = [f"N{i}" for i in range(30)]
        a = batch_people("de", 1, pool)
        self.assertEqual(a, batch_people("de", 1, list(reversed(pool))))
        self.assertEqual(len(set(a)), 6)
        self.assertTrue(set(a) <= set(pool))
        self.assertNotEqual(a, batch_people("de", 11, pool))
        self.assertEqual(sorted(batch_people("de", 1, ["A", "B"])), ["A", "B"])


class Force(unittest.TestCase):
    def setUp(self):
        import shutil, tempfile
        from pathlib import Path
        from tools.schema import Grammar, LanguagePaths, dump_json
        self.tmp = Path(tempfile.mkdtemp())
        self.paths = LanguagePaths(self.tmp)
        for n, f in [(1, "ich"), (2, "bin"), (3, "du")]:
            dump_json(to_entry(entry(n, f), "de"), self.paths.entry(n, f))
        dump_json(Grammar(1, "de", [to_concept(concept("a", 1)), to_concept(concept("b", 2))]),
                  self.paths.grammar)
        self.addCleanup(shutil.rmtree, self.tmp)

    def test_clears_range(self):
        from tools.generate import clear_range, existing_entries
        from tools.schema import Grammar, load_json
        clear_range(self.paths, "de", 2, 3)
        self.assertEqual(sorted(existing_entries(self.paths)), [1])
        self.assertEqual([c.id for c in load_json(Grammar, self.paths.grammar).concepts], ["a"])

    def test_refuses_with_later_entries(self):
        from tools.generate import clear_range, existing_entries
        with self.assertRaises(SystemExit):
            clear_range(self.paths, "de", 1, 2)
        self.assertEqual(len(existing_entries(self.paths)), 3)   # nothing deleted

    def test_refuses_to_delete_readers_sentences(self):
        from tools.generate import clear_range, existing_entries
        from tools.schema import Entry, Sentence, load_json, dump_json
        p = self.paths.entry(3, "du")
        e = load_json(Entry, p)
        e.meanings[0].sentences.append(Sentence("Du.", "You.", contributor="Anna"))
        dump_json(e, p)
        with self.assertRaisesRegex(SystemExit, r"\[3\]"):
            clear_range(self.paths, "de", 2, 3)
        self.assertEqual(len(existing_entries(self.paths)), 3)



class Ahead(unittest.TestCase):
    """Ahead pass checks and application, plus the schema rules for `ahead`."""
    V = Vocabulary(WordList(1, "de", "t", [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                                          for i, f in enumerate(["die", "ist", "hier", "Frau"], 1)]),
                   set())

    def entry(self):
        from tools.schema import Entry, Meaning
        return Entry(1, "de", 1, "die", "der", "the", [Meaning("the", "der", "DET")])

    def answer(self, *texts, order=1):
        from tools.generate import GenAhead, GenAheadItem, GenAheadSentence
        return GenAhead(items=[GenAheadItem(order=order, meaning=0, sentences=[
            GenAheadSentence(text=t, en="x") for t in texts])])

    def test_check_and_apply(self):
        from tools.generate import apply_ahead, check_ahead
        e = self.entry()
        targets = [(e, 0)]
        out = self.answer("Die Frau ist hier.", "Die Katze ist hier.")
        msgs, bad = check_ahead(out, targets, self.V, None, 4)
        self.assertEqual(bad, {(1, 0, 1)})                      # 'Katze' not in the list
        filled, dropped = apply_ahead(out, targets, bad, self.V, None, "generated by m")
        self.assertEqual(filled, [(1, 0)])
        [s_] = e.meanings[0].sentences
        self.assertTrue(s_.ahead)
        self.assertEqual(len(dropped), 1)

    def test_regular_fill_wins(self):
        from tools.generate import apply_ahead
        e = self.entry()
        e.order = 4  # everything known: the fill sentence is a regular one
        apply_ahead(self.answer("Die Frau ist hier.", order=4), [(e, 0)], set(), self.V, None, "n")
        self.assertFalse(e.meanings[0].sentences[0].ahead)

    def test_missing_item_reported(self):
        from tools.generate import GenAhead, check_ahead
        msgs, _ = check_ahead(GenAhead(items=[]), [(self.entry(), 0)], self.V, None, 4)
        self.assertTrue(any("missing" in m for m in msgs))

    def test_schema_rules(self):
        from tools.schema import Sentence, from_dict, SchemaError, to_dict, validate_entry
        e = self.entry()
        # Generator policies are not data rules (owner, 2026-12-09): mixing ahead and
        # regular sentences, >2 ahead and >10 sentences per meaning all validate.
        e.meanings[0].sentences = ([Sentence("a", "b", ahead=True)] * 3
                                   + [Sentence("c", "d")] * 11)
        self.assertEqual(validate_entry(e, "e"), [])
        e.meanings[0].sentences = [Sentence("a", "b", contributor="Anna")]
        self.assertEqual(validate_entry(e, "e"), [])
        self.assertEqual(to_dict(e.meanings[0].sentences[0])["contributor"], "Anna")
        e.meanings[0].sentences = [Sentence("a", "b", contributor=" ")]
        self.assertTrue(any("contributor" in x for x in validate_entry(e, "e")))
        e.meanings[0].sentences = [Sentence("a", "b", ["x.y"], ahead=True)]
        self.assertTrue(any("cannot introduce" in x for x in validate_entry(e, "e")))
        self.assertNotIn("ahead", to_dict(Sentence("a", "b")))
        self.assertTrue(to_dict(Sentence("a", "b", ahead=True))["ahead"])
        with self.assertRaises(SchemaError):
            from_dict(Sentence, {"text": "a", "en": "b", "ahead": 1})



class CommitFlag(unittest.TestCase):
    """--no-commit: files are written but nothing is committed; no git checkout needed."""
    def call(self, *extra):
        import tempfile
        from unittest import mock
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, "run", return_value=0) as run:
            rc = g.main(["german", "--repo", d, "--to", "10", *extra])
        return rc, run

    def test_no_commit_reaches_run(self):
        rc, run = self.call("--no-commit")
        self.assertEqual(rc, 0)
        self.assertFalse(run.call_args.kwargs["git"])

    def test_default_needs_a_checkout(self):
        with self.assertRaises(SystemExit):     # a plain temp dir is not a git checkout
            self.call()

    def test_push_conflicts_with_no_commit(self):
        with self.assertRaises(SystemExit):
            self.call("--no-commit", "--push")



class LanguagePrompts(unittest.TestCase):
    """prompts_for: language wording comes from the module hooks (PROMPT, PLACES, NOT_CAST)."""
    def render(self, lang_dir: str):
        from pathlib import Path
        from tools.frequency import load_language_module
        from tools.generate import prompts_for
        from tools.schema import WordList, WordListItem, load_config
        root = Path(__file__).resolve().parent.parent / lang_dir
        words = WordList(1, "xx", "t", [WordListItem(order=1, form="w", frequency_rank=1, count=1)])
        return prompts_for(load_config(root), load_language_module(root), words)

    def test_german_wording(self):
        p = self.render("german")
        self.assertIn('"sie" (she/they) and "Sie" (formal you)', p.system)
        self.assertIn("No apostrophe shortenings (geht's, hab')", p.system)
        self.assertIn("nouns and Sie must match", p.ahead)
        self.assertNotIn("FRENCH", p.system + p.ahead + p.review)
        self.assertIn("Berlin, Wien", p.system)
        self.assertNotIn("Einstein", p.people)

    def test_french_wording(self):
        p = self.render("french")
        for text in (p.system, p.ahead):
            self.assertIn("FRENCH RULES", text)
            self.assertIn("1990 rectified spelling", text)
            self.assertNotIn("geht's", text)
        self.assertIn("Elision is obligatory", p.system)
        self.assertIn("House style", p.review)
        self.assertIn("Paris, Londres", p.system)
        self.assertNotIn("Trump", p.people)
        self.assertIn("Marie", p.people)

    def test_hebrew_wording(self):
        p = self.render("hebrew")
        for text in (p.system, p.ahead):
            self.assertIn("HEBREW RULES", text)
            self.assertIn("fully pointed (niqqud)", text)
            self.assertNotIn("FRENCH", text)
        self.assertIn("Niqqud: the nakdan points", p.review)
        self.assertIn("יְרוּשָׁלַיִם", p.system)
        self.assertNotIn("לוֹנְדּוֹן", p.system)
        self.assertEqual(sorted(p.people), sorted(["יוסי", "דני", "עידו", "רונית", "מאיה", "ליאת"]))

    def test_unknown_prompt_key_is_an_error(self):
        from unittest import mock
        import tools.generate as g
        from tools.schema import WordList
        with self.assertRaises(ValueError):
            g.prompts_for(mock.Mock(name="X"), mock.Mock(PROMPT={"bogus": "x"}), WordList(1, "x", "t", []))


class Normalize(unittest.TestCase):
    def test_french_typography(self):
        from pathlib import Path
        from tools.frequency import load_language_module
        from tools.generate import GenAhead, GenAheadItem, GenAheadSentence, normalize
        fr = load_language_module(Path(__file__).resolve().parent.parent / "french")
        b = GenBatch(entries=[entry(1, "il", s("Tu es là? «Oui» ; c’est ça!"), s("Il est là."))],
                     new_concepts=[GenConcept(id="x", title="x", explanation="x", first_entry=1,
                                              examples=[GenExample(text="Où\u00a0? Ici !", en="x")])])
        normalize(b, fr)
        self.assertEqual(b.entries[0].meanings[0].sentences[0].text, "Tu es là ? « Oui » ; c'est ça !")
        self.assertEqual(b.entries[0].meanings[0].sentences[1].text, "Il est là.")
        self.assertEqual(b.new_concepts[0].examples[0].text, "Où ? Ici !")
        a = GenAhead(items=[GenAheadItem(order=1, meaning=0, sentences=[GenAheadSentence(text="Là?", en="x")])])
        self.assertEqual(normalize(a, fr).items[0].sentences[0].text, "Là ?")

    def test_no_hook_leaves_text(self):
        b = GenBatch(entries=[entry(1, "ich", s("Ich? Ja!"))], new_concepts=[])
        from tools.generate import normalize
        normalize(b, object())
        self.assertEqual(b.entries[0].meanings[0].sentences[0].text, "Ich? Ja!")


class LangReview(unittest.TestCase):
    """lang_review: the optional review_texts hook writes printed review comments."""
    def test_comments_appended(self):
        from tools.generate import lang_review
        from tools.schema import Example, Sentence

        class Lang:
            @staticmethod
            def review_texts(texts):
                return [["Niqqud: b."] if t == "b" else [] for t in texts]
        a, b, c = Sentence(text="a", en="x"), Sentence(text="b", en="x", review="Odd."), Example(text="b", en="x")
        self.assertEqual(lang_review([a, b, c], Lang), 2)
        self.assertEqual((a.review, b.review, c.review), (None, "Odd. Niqqud: b.", "Niqqud: b."))

    def test_no_hook(self):
        from tools.generate import lang_review
        from tools.schema import Sentence
        self.assertEqual(lang_review([Sentence(text="a", en="x")], object()), 0)


class LangReady(unittest.TestCase):
    """lang_ready: the optional check_ready hook stops a run before any API call."""
    def test_exits_with_the_hooks_message(self):
        from tools.generate import lang_ready

        class Lang:
            @staticmethod
            def check_ready():
                return "no nakdan"
        with self.assertRaises(SystemExit) as cm:
            lang_ready(Lang)
        self.assertEqual(cm.exception.code, "no nakdan")

    def test_ready_or_no_hook(self):
        from tools.generate import lang_ready

        class Lang:
            @staticmethod
            def check_ready():
                return None
        lang_ready(Lang)
        lang_ready(object())


class Translit(unittest.TestCase):
    """fill_translit: one extra call, only for a language with a TRANSLIT prompt."""
    class Gen:
        def __init__(self, *answers):
            self.answers, self.prompts = list(answers), []

        def call(self, system, user, schema, label):
            self.prompts.append(user)
            return schema.model_validate(self.answers.pop(0))

    def entries(self):
        from tools.schema import Entry, Meaning
        return [Entry(schema_version=1, language="he", order=n, form=f, base=f, translation="x",
                      meanings=[Meaning(gloss="x", base=f, pos="PRON")])
                for n, f in ((1, "אֲנִי"), (2, "זֶה"))]

    def test_fill_and_retry(self):
        from tools.generate import fill_translit
        from tools.frequency import load_language_module
        from pathlib import Path
        he = load_language_module(Path(__file__).resolve().parent.parent / "hebrew")
        es = self.entries()
        gen = self.Gen({"items": [{"order": 1, "translit": "ani"}, {"order": 2, "translit": "ze"}]},
                       {"items": [{"order": 1, "translit": "aní"}, {"order": 2, "translit": "ze"}]})
        self.assertEqual(fill_translit(gen, es, he, 3, "t"), [])
        self.assertEqual([e.translit for e in es], ["aní", "ze"])
        self.assertIn("mark the stressed syllable", gen.prompts[1])

    def test_left_out_after_retries(self):
        from tools.generate import fill_translit
        es = self.entries()
        lang = type("L", (), {"TRANSLIT": "x"})
        gen = self.Gen({"items": [{"order": 1, "translit": "ani"}]},
                       {"items": [{"order": 1, "translit": "ani"}]})
        missing = fill_translit(gen, es, lang, 1, "t")
        self.assertEqual(es[0].translit, "ani")
        self.assertIsNone(es[1].translit)
        self.assertEqual(len(missing), 1)

    def test_no_hook_no_call(self):
        from tools.generate import fill_translit
        gen = self.Gen()
        self.assertEqual(fill_translit(gen, self.entries(), object(), 3, "t"), [])
        self.assertEqual(gen.prompts, [])

    def test_backfill_only_entries_without_one(self):
        import tempfile
        from tools.generate import backfill_translit
        from tools.schema import Entry, load_json
        es = self.entries()
        es[1].translit = "ze"
        lang = type("L", (), {"TRANSLIT": "x"})
        gen = self.Gen({"items": [{"order": 1, "translit": "aní"}]})
        with tempfile.TemporaryDirectory() as d:
            have = {e.order: (Path(d) / f"{e.order}.json", e) for e in es}
            self.assertEqual(backfill_translit(gen, have, [1, 2], lang, 1, "t"), (1, []))
            self.assertEqual(load_json(Entry, have[1][0]).translit, "aní")
            self.assertFalse(have[2][0].exists())                 # already had one: untouched
        self.assertEqual(len(gen.prompts), 1)
        self.assertNotIn("זֶה", gen.prompts[0])
        self.assertEqual(backfill_translit(self.Gen(), have, [1, 2], object(), 1, "t"), (0, []))


if __name__ == "__main__":
    unittest.main()


class CachedPrompts(unittest.TestCase):
    """Attempt 1 is today's prompt split in two blocks; retries reuse block 1."""
    def args(self):
        ctx = [to_entry(entry(1, "ich", s("ich bin")), "de")]
        return WORDS, [2, 4], [to_concept(concept("verb.sein", 2, "ich bin"))], ctx, ["Tom", "Anna"]

    def test_attempt_one_unchanged(self):
        from tools.generate import batch_blocks, batch_prompt
        # The text batch_prompt produced before the prompt was split into blocks.
        before = ('KNOWN FORMS (allowed in every entry below):\nich\n\nPERSON NAMES FOR THIS BATCH: '
                  'Tom, Anna\n\nGRAMMAR CONCEPTS ALREADY INTRODUCED (id, entry, title):\nverb.sein\t'
                  '(entry 2)\tt\n\nOTHER ENTRIES (for style and consistency; do not repeat or return '
                  'them):\n[{"schema_version": 1, "language": "de", "order": 1, "form": "ich", "base": '
                  '"ich", "translation": "x", "meanings": [{"gloss": "x", "base": "ich", "pos": "PRON", '
                  '"sentences": [{"text": "ich bin", "en": "x", "grammar_notes": []}]}]}]\n\nWRITE THESE '
                  'ENTRIES (order<TAB>form<TAB>forms also allowed in this entry, on top of the KNOWN '
                  'FORMS):\n2\tbin\tbin\n4\tist\tbin du ist')
        blocks = batch_blocks(*self.args())
        self.assertEqual(len(blocks), 2)
        self.assertEqual("\n\n".join(blocks), before)
        self.assertEqual(batch_prompt(*self.args()), before)
        self.assertTrue(blocks[1].startswith("WRITE THESE ENTRIES"))

    def test_retries_reuse_the_prefix(self):
        import tools.generate as g
        good = batch(entry(2, "bin", s("ich bin")), entry(4, "ist", s("er ist")))  # er: not known at 4
        fixed = batch(entry(4, "ist", s("du ist")))
        calls = []

        class FakeGen:
            def call(self, system, user, schema, label):
                calls.append(user)
                return [good, fixed][len(calls) - 1]

        w, targets, prior, ctx, people = self.args()
        out, problems = g.generate_entries(FakeGen(), "sys", w, VOCAB, None, "de", targets,
                                           prior, ctx, people, 3, "2-4")
        self.assertFalse(problems)
        self.assertEqual(len(calls), 2)
        self.assertIsInstance(calls[0], list)
        self.assertEqual(calls[1][0], calls[0][0])          # same cached block
        self.assertEqual(len(calls[1]), 2)
        retry = calls[1][1]
        self.assertIn("KEPT ENTRIES OF THIS BATCH", retry)
        self.assertIn('"order": 2', retry)
        self.assertIn("4\tist\tbin du ist", retry)          # same allowed forms as attempt 1
        self.assertNotIn("\n2\tbin", retry)
        self.assertIn("PREVIOUS ANSWER:", retry)

    def test_user_content(self):
        from tools.generate import user_content
        self.assertEqual(user_content("hi"), "hi")
        self.assertEqual(user_content(["a", "b"]),
                         [{"type": "text", "text": "a", "cache_control": {"type": "ephemeral"}},
                          {"type": "text", "text": "b"}])
        self.assertEqual(user_content(["a", "b"], "1h")[0]["cache_control"],
                         {"type": "ephemeral", "ttl": "1h"})


class BatchApi(unittest.TestCase):
    def u(self, inp=0, out=0, read=0, write=0, w1h=0):
        from types import SimpleNamespace as NS
        return NS(input_tokens=inp, output_tokens=out, cache_read_input_tokens=read,
                  cache_creation_input_tokens=write,
                  cache_creation=NS(ephemeral_1h_input_tokens=w1h, ephemeral_5m_input_tokens=write - w1h))

    def test_usage_prices(self):
        from tools.generate import Usage
        u = Usage()
        u.add(self.u(1_000_000, 1_000_000, 1_000_000, 2_000_000, 1_000_000))
        # 4 in + 20 out + 0.20 read + 1M 5-min write at 5.00 + 1M 1-h write at 8.00
        self.assertAlmostEqual(u.cost("claude-opus-5-5"), 4 + 20 + 0.2 + 5 + 8)
        self.assertNotIn("batch", str(u))
        b = Usage()
        b.add(self.u(1_000_000, 1_000_000), batch=True)
        self.assertAlmostEqual(b.cost("claude-opus-5-5"), 12.0)
        self.assertIn("batch price", str(b))
        b.add(self.u(1_000_000))                            # a direct call (refusal resend)
        self.assertAlmostEqual(b.cost("claude-opus-5-5"), 16.0)

    def gen(self, d, client, log="log.jsonl", reuse=True):
        from unittest import mock
        import tools.generate as g
        with mock.patch.dict("os.environ", {g.KEY_ENV: "k"}):
            gen = g.Generator("claude-opus-5-5", "high", Path(d) / log, batch_api=True, reuse=reuse)
        gen.client = client
        return gen

    def test_params_match_direct_call(self):
        import tempfile
        from anthropic.lib._parse._transform import to_json_output_format
        with tempfile.TemporaryDirectory() as d:
            p = self.gen(d, None).batch_params("sys", ["a", "b"], GenBatch)
        self.assertNotIn("fallbacks", p)
        self.assertEqual(p["output_config"], {"effort": "high", "format": to_json_output_format(GenBatch)})
        self.assertEqual(p["system"][0]["cache_control"], {"type": "ephemeral", "ttl": "1h"})
        self.assertEqual(p["messages"][0]["content"][0]["cache_control"], {"type": "ephemeral"})

    def message(self, stop_reason="end_turn"):
        import anthropic.types as at
        text = batch(entry(2, "bin", s("ich bin"))).model_dump_json()
        return at.Message(id="msg_1", type="message", role="assistant", model="claude-opus-5-5",
                          stop_reason=stop_reason, stop_sequence=None,
                          content=[at.TextBlock(type="text", text=text)],
                          usage=at.Usage(input_tokens=10, output_tokens=5))

    def fake_client(self, kind="succeeded"):
        from types import SimpleNamespace as NS
        from unittest import mock
        msg = self.message()
        c = mock.MagicMock()
        c.messages.batches.create.return_value = NS(id="msgbatch_new")
        c.messages.batches.retrieve.return_value = NS(processing_status="ended", results_url="u")
        c.messages.batches.results.side_effect = lambda _id: iter(
            [NS(custom_id="call", result=NS(type=kind, message=msg))])
        return c

    def key(self, gen, user):
        import hashlib, json
        params = gen.batch_params("sys", user, GenBatch)
        return hashlib.sha256(json.dumps(params, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def test_batch_call_stores_answer(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            gen = self.gen(d, c)
            out = gen.call("sys", ["a", "b"], GenBatch, "t")
            self.assertEqual(out.entries[0].order, 2)
            c.messages.batches.create.assert_called_once()
            self.assertEqual(gen.usage.batched.input, 10)
            rec = json.loads(gen._record_path(self.key(gen, ["a", "b"])).read_text())
            self.assertEqual(rec["id"], "msgbatch_new")
            self.assertEqual(rec["message"]["content"][0]["text"], out.model_dump_json())

    def test_resume_reuses_stored_answer(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.gen(d, self.fake_client()).call("sys", ["a", "b"], GenBatch, "t")
            c = self.fake_client()
            gen = self.gen(d, c, log="later.jsonl")             # a later run
            out = gen.call("sys", ["a", "b"], GenBatch, "t")
            self.assertEqual(out.entries[0].order, 2)
            c.messages.batches.create.assert_not_called()
            c.messages.batches.retrieve.assert_not_called()
            self.assertEqual(gen.usage.cost("claude-opus-5-5"), 0.0)   # paid by the earlier run

    def test_reused_answer_used_once_per_run(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.gen(d, self.fake_client()).call("sys", ["a", "b"], GenBatch, "t")
            c = self.fake_client()
            gen = self.gen(d, c, log="later.jsonl")
            gen.call("sys", ["a", "b"], GenBatch, "t")      # reused
            gen.call("sys", ["a", "b"], GenBatch, "t")      # the same prompt again: asked anew
            c.messages.batches.create.assert_called_once()

    def test_reroll_asks_again(self):
        import tempfile
        from unittest import mock
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d:
            self.gen(d, self.fake_client()).call("sys", ["a", "b"], GenBatch, "t")
            c = self.fake_client()
            self.gen(d, c, log="later.jsonl", reuse=False).call("sys", ["a", "b"], GenBatch, "t")
            c.messages.batches.create.assert_called_once()

    def test_same_run_repeat_asks_again(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            gen = self.gen(d, c)
            gen.call("sys", ["a", "b"], GenBatch, "t")
            gen.call("sys", ["a", "b"], GenBatch, "t")     # e.g. a retry prompt that repeats
            self.assertEqual(c.messages.batches.create.call_count, 2)

    def test_unusable_answer_not_kept(self):
        import tempfile
        from types import SimpleNamespace as NS
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            msg = self.message("max_tokens")
            c.messages.batches.results.side_effect = lambda _id: iter(
                [NS(custom_id="call", result=NS(type="succeeded", message=msg))])
            gen = self.gen(d, c)
            with self.assertRaises(RuntimeError):
                gen.call("sys", ["a", "b"], GenBatch, "t")
            self.assertFalse(gen._record_path(self.key(gen, ["a", "b"])).exists())

    def test_refusal_resend_is_kept(self):
        import tempfile
        from types import SimpleNamespace as NS
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            refused = self.message("refusal")
            c.messages.batches.results.side_effect = lambda _id: iter(
                [NS(custom_id="call", result=NS(type="succeeded", message=refused))])
            gen = self.gen(d, c)
            with mock.patch.object(gen, "call_direct", return_value=self.message()) as direct:
                gen.call("sys", ["a", "b"], GenBatch, "t")
            direct.assert_called_once()
            later = self.gen(d, self.fake_client(), log="later.jsonl")
            with mock.patch.object(later, "call_direct") as direct2:
                self.assertEqual(later.call("sys", ["a", "b"], GenBatch, "t").entries[0].order, 2)
            direct2.assert_not_called()
            later.client.messages.batches.create.assert_not_called()

    def test_failed_batch_forgets_its_answers(self):
        import tempfile
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d:
            kept = self.gen(d, self.fake_client())
            kept.call("sys", ["x", "y"], GenBatch, "earlier batch")
            this = self

            @g.forget_failed_batch
            def run():
                gen = this.gen(d, this.fake_client(), log="run.jsonl")
                gen.begin_batch()
                gen.call("sys", ["a", "b"], GenBatch, "t")
                raise SystemExit("still failing after drops")
            with self.assertRaises(SystemExit):
                run()
            self.assertFalse(kept._record_path(self.key(kept, ["a", "b"])).exists())
            self.assertTrue(kept._record_path(self.key(kept, ["x", "y"])).exists())

    def test_api_error_keeps_answers(self):
        import tempfile
        from unittest import mock
        import anthropic
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d:
            this = self

            @g.forget_failed_batch
            def run():
                gen = this.gen(d, this.fake_client(), log="run.jsonl")
                gen.begin_batch()
                gen.call("sys", ["a", "b"], GenBatch, "t")
                raise anthropic.APIConnectionError(request=mock.Mock())
            with self.assertRaises(anthropic.APIConnectionError):
                run()
            gen = self.gen(d, None)
            self.assertTrue(gen._record_path(self.key(gen, ["a", "b"])).exists())

    def test_direct_resend_restored_as_beta_message(self):
        import tempfile
        from unittest import mock
        import anthropic.types.beta as bt
        with tempfile.TemporaryDirectory() as d:
            gen = self.gen(d, self.fake_client())
            gen.call("sys", ["a", "b"], GenBatch, "t")
            key = self.key(gen, ["a", "b"])
            rec = gen._read_record(key)
            gen._write_record(key, {**rec, "direct": True})
            later = self.gen(d, self.fake_client(), log="later.jsonl")
            msg, reused, _ = later.call_batch("sys", ["a", "b"], GenBatch, "t")
            self.assertTrue(reused)
            self.assertIsInstance(msg, bt.BetaMessage)

    def test_poll_survives_transient_error(self):
        import tempfile
        from types import SimpleNamespace as NS
        from unittest import mock
        import anthropic
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g.time, "sleep"):
            c = self.fake_client()
            c.messages.batches.retrieve.side_effect = [
                anthropic.APIConnectionError(request=mock.Mock()),
                NS(processing_status="ended", results_url="u")]
            self.gen(d, c).call("sys", "plain", GenBatch, "t")
            c.messages.batches.create.assert_called_once()

    def test_resume_collects_running_batch(self):
        import datetime as dt, tempfile
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            gen = self.gen(d, c)
            gen._write_record(self.key(gen, ["a", "b"]),
                              {"id": "msgbatch_old", "created": dt.datetime.now().isoformat()})
            gen.call("sys", ["a", "b"], GenBatch, "t")
            c.messages.batches.create.assert_not_called()
            c.messages.batches.retrieve.assert_called_with("msgbatch_old")

    def test_old_records_pruned(self):
        import datetime as dt, tempfile
        with tempfile.TemporaryDirectory() as d:
            gen = self.gen(d, None)
            gen._write_record("old", {"id": "x", "created": (dt.datetime.now() - dt.timedelta(days=30)).isoformat()})
            gen._write_record("new", {"id": "y", "created": dt.datetime.now().isoformat()})
            gen = self.gen(d, None)
            self.assertEqual(sorted(p.stem for p in gen.batch_dir.glob("*.json")), ["new"])

    def test_expired_batch_is_resubmitted(self):
        import tempfile
        from types import SimpleNamespace as NS
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            ok = c.messages.batches.results.side_effect
            c.messages.batches.results.side_effect = [iter([NS(custom_id="call", result=NS(type="expired"))]),
                                                      ok("x")]
            self.gen(d, c).call("sys", "plain", GenBatch, "t")
            self.assertEqual(c.messages.batches.create.call_count, 2)

    def test_batch_without_results_is_resubmitted(self):
        import tempfile
        from types import SimpleNamespace as NS
        with tempfile.TemporaryDirectory() as d:
            c = self.fake_client()
            c.messages.batches.retrieve.side_effect = [NS(processing_status="ended", results_url=None),
                                                       NS(processing_status="ended", results_url="u")]
            self.gen(d, c).call("sys", "plain", GenBatch, "t")
            self.assertEqual(c.messages.batches.create.call_count, 2)

    def test_flag_reaches_run(self):
        import tempfile
        from unittest import mock
        import tools.generate as g
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, "run", return_value=0) as run:
            g.main(["german", "--repo", d, "--to", "10", "--no-commit", "--batch-api"])
        self.assertTrue(run.call_args.kwargs["batch_api"])
        self.assertTrue(run.call_args.kwargs["reuse"])
        with tempfile.TemporaryDirectory() as d, mock.patch.object(g, "run", return_value=0) as run:
            g.main(["german", "--repo", d, "--to", "10", "--no-commit", "--batch-api", "--force"])
        self.assertFalse(run.call_args.kwargs["reuse"])
