"""Tests for tools/checker.py.  Run: python -m unittest tools.test_checker"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.checker import Vocabulary, check_language, main, tokenize
from tools.frequency import load_language_module
from tools.schema import WordList, WordListItem

REPO = Path(__file__).resolve().parent.parent
EXAMPLE = REPO / "docs" / "example" / "german"


def vocab(*forms: str, names: set[str] = frozenset()) -> Vocabulary:
    words = [WordListItem(order=i, form=f, frequency_rank=i, count=1) for i, f in enumerate(forms, 1)]
    return Vocabulary(WordList(1, "de", "test", words), set(names))


class SplitClitics:  # stand-in for german/wordlist.py
    @staticmethod
    def split_clitics(tok: str) -> list[str]:
        head, *rest = tok.replace("’", "'").split("'")
        return [head] + ["es" for r in rest if r.lower() == "s"]


class Modernize:  # stand-in for german/wordlist.py
    @staticmethod
    def modernize(tok: str) -> str:
        return {"daß": "dass", "Daß": "Dass"}.get(tok, tok)


def bad(v: Vocabulary, text: str, upto: int, lang=None) -> list[str]:
    return [x.token for x in v.check(text, upto, "t", lang)]


class TokenRules(unittest.TestCase):
    V = vocab("ich", "bin", "sie", "Sie", "essen", "Essen", "auf", "im", "geht", "es", "drei")

    def test_sentence_start_folds(self):
        self.assertEqual(bad(self.V, "Ich bin.", 2), [])

    def test_capital_mid_sentence_is_exact(self):
        self.assertEqual(bad(self.V, "ich bin Essen.", 2), ["Essen"])   # noun is order 6
        self.assertEqual(bad(self.V, "ich bin Essen.", 6), [])
        self.assertEqual(bad(self.V, "Ich bin Ich.", 2), ["Ich"])        # no form "Ich"

    def test_capital_after_gap_is_ambiguous(self):
        self.assertEqual(bad(self.V, "Ich bin. Sie bin: Ich", 3), [])   # Sie -> sie(3)

    def test_sie_at_start_matches_either(self):
        self.assertEqual(bad(self.V, "Sie bin.", 3), [])
        self.assertEqual(bad(self.V, "ich bin Sie.", 3), ["Sie"])        # formal Sie is order 4

    def test_punctuation(self):
        self.assertEqual(bad(self.V, "„Ich bin, bin!“ – (ich)…", 2), [])

    def test_digits_forbidden(self):
        self.assertEqual(bad(self.V, "Ich bin 3, 2026!", 2), ["3", "2026"])

    def test_spelled_out_numbers_must_be_known(self):
        self.assertEqual(bad(self.V, "Ich bin drei.", 2), ["drei"])

    def test_contraction_is_its_own_form(self):
        self.assertEqual(bad(vocab("in", "dem", "ich", "bin"), "Ich bin im.", 4), ["im"])

    def test_separable_particle_is_plain_token(self):
        self.assertEqual(bad(self.V, "Ich bin auf.", 7), [])

    def test_clitics_split(self):
        self.assertEqual(bad(self.V, "Geht's?", 10, SplitClitics), [])
        self.assertEqual(bad(self.V, "Geht's?", 9, SplitClitics), ["es"])

    def test_dropped_apostrophe_part_is_flagged(self):
        self.assertEqual(bad(self.V, "Ich bin wie'n.", 10, SplitClitics), ["wie'n", "wie"])
        self.assertEqual(bad(self.V, "Ich bin hab'.", 10, SplitClitics), ["hab"])

    def test_old_spelling_is_modernized(self):
        self.assertEqual(bad(vocab("dass", "ich"), "Daß ich, daß ich.", 2, Modernize), [])
        self.assertEqual(bad(vocab("dass", "ich"), "Daß ich.", 2), ["Daß"])   # no hook

    def test_real_german_hook(self):
        lang = load_language_module(REPO / "german")
        v = vocab("ich", "weiß", "dass", "es", "geht", "Tom", names={"Tom"})
        self.assertEqual(bad(v, "Ich weiß, daß es Tom geht's.", 6, lang), [])

    def test_names_pass(self):
        v = vocab("ich", "bin", names={"Tom", "Berlin"})
        self.assertEqual(bad(v, "Ich bin Tom. Tom bin Berlin.", 2), [])

    def test_hyphen_compound_is_one_token(self):
        self.assertEqual([t.text for t in tokenize("Die E-Mail.")], ["Die", "E-Mail"])

    def test_language_tokenizer_hook(self):
        he = load_language_module(REPO / "hebrew")
        self.assertEqual([t.text for t in tokenize("סֵפֶר טוֹב.", he)], ["סֵפֶר", "טוֹב"])


class LanguageLevel(unittest.TestCase):
    """Runs on the example split the way the real course is: inputs in a hub
    directory, outputs at the root of a separate language repo (--repo)."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "hub" / "german"          # inputs: language.toml
        self.repo = self.tmp / "TowerOfLLM-German"        # outputs: json/
        self.root.mkdir(parents=True)
        shutil.copy(EXAMPLE / "language.toml", self.root)
        shutil.copytree(EXAMPLE / "json", self.repo / "json")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def edit(self, rel: str, fn) -> None:
        p = self.repo / "json" / rel
        d = json.loads(p.read_text(encoding="utf-8"))
        fn(d)
        p.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")

    def test_example_is_clean(self):
        self.assertEqual(check_language(self.root, repo=self.repo), [])

    def test_entry_and_grammar_violations_and_range(self):
        # 'für' is order 16: too late for entry 15. 'Tom' has no names hook here.
        self.edit("entries/00015 war.json", lambda d: d["meanings"][0]["sentences"].append(
            {"text": "Das war für Tom.", "en": "That was for Tom."}))
        self.edit("grammar.json", lambda d: d["concepts"][0]["examples"].append(
            {"text": "Ich bin da.", "en": "I am there."}))          # 'da' is 14 > first_entry 2
        got = check_language(self.root, repo=self.repo)
        self.assertEqual(len(got), 3, got)
        self.assertIn("00015 war meanings[0].sentences[6]: 'für' not known until order 16 (limit 15)", got[0])
        self.assertIn("'Tom' not in word list", got[1])
        self.assertIn("grammar 'verb.sein.praesens' (first_entry 2) examples[1]: 'da'", got[2])
        self.assertEqual(len(check_language(self.root, 1, 2, repo=self.repo)), 1)     # only the grammar example
        self.assertEqual(check_language(self.root, 16, repo=self.repo), [])
        self.assertEqual(main([str(self.root), "--repo", str(self.repo), "--from", "16"]), 0)
        self.assertEqual(main([str(self.root), "--repo", str(self.repo)]), 1)

    def test_missing_entries_with_explicit_range(self):
        # example has entries 1, 2, 15 only
        self.assertEqual(check_language(self.root, 1, 2, repo=self.repo), [])
        got = check_language(self.root, 1, 4, repo=self.repo)
        self.assertEqual(len(got), 2, got)
        self.assertTrue(got[0].startswith("00003 ") and got[0].endswith("entry missing (range 1..4)"), got)
        self.assertEqual(check_language(self.root, repo=self.repo), [])                 # no --to: no gap check
        self.assertEqual(main([str(self.root), "--repo", str(self.repo), "--from", "14", "--to", "15"]), 1)

    def test_schema_errors_stop_the_check(self):
        self.edit("entries/00002 bin.json", lambda d: d.update(bogus=1))
        got = check_language(self.root, repo=self.repo)
        self.assertTrue(got and all(g.startswith("schema: ") for g in got), got)


class Ahead(unittest.TestCase):
    V = vocab("die", "ist", "hier", "Frau", "Haus")

    def test_ahead_may_use_later_forms(self):
        self.assertEqual(bad(self.V, "Die Frau ist hier.", 3), ["Frau"])
        self.assertEqual([x.token for x in self.V.check("Die Frau ist hier.", 3, "t", None, ahead=True)], [])

    def test_ahead_still_needs_word_list_forms(self):
        self.assertEqual([x.token for x in self.V.check("Die Frau ist hier, die Katze.", 3, "t", None, ahead=True)],
                         ["Katze"])

    def test_ahead_must_borrow_something(self):
        self.assertEqual([x.token for x in self.V.check("Die ist hier.", 3, "t", None, ahead=True)],
                         ["ahead"])

    def test_later_lists_forms_once_in_order(self):
        self.assertEqual(self.V.later("Hier ist die Frau, die Frau Haus.", 3, None),
                         [("Frau", 4), ("Haus", 5)])
        self.assertEqual(self.V.later("Hier ist die Frau.", 5, None), [])



class French(unittest.TestCase):
    """The real french/wordlist.py hooks: elision, shared l', 1990 spelling."""
    L = load_language_module(REPO / "french")

    def v(self, *forms, names=frozenset()):
        words = [WordListItem(order=i, form=f, frequency_rank=i, count=1) for i, f in enumerate(forms, 1)]
        return Vocabulary.for_language(WordList(1, "fr", "test", words), self.L)

    def test_elision_counts_as_full_form(self):
        v = self.v("je", "ai", "ce", "est", "que", "il", "moi")
        self.assertEqual(bad(v, "J'ai. C'est moi. Qu'il est moi !", 7, self.L), [])
        self.assertEqual(bad(v, "J’ai.", 2, self.L), [])                     # curly apostrophe

    def test_l_apostrophe_known_from_le_or_la(self):
        v = self.v("elle", "a", "la", "le", "vue")
        self.assertEqual(bad(v, "Elle l'a vue.", 2, self.L), ["l'", "vue"])  # la is order 3
        self.assertEqual(bad(v, "Elle l'a vue.", 5, self.L), [])
        self.assertEqual(v.later("Elle l'a vue.", 2, self.L), [("la", 3), ("vue", 5)])

    def test_l_apostrophe_without_targets_is_unknown(self):
        self.assertEqual(bad(self.v("elle", "a"), "Elle l'a.", 2, self.L), ["l'"])

    def test_old_spelling_is_a_violation(self):
        v = self.v("il", "a", "diné", "est", "sûr", "sure")
        self.assertEqual(bad(v, "Il a dîné.", 6, self.L), ["dîné"])
        self.assertEqual(bad(v, "Il a diné. Il est sûr, il est sure.", 6, self.L), [])

    def test_case_fold_is_not_a_spelling_problem(self):
        v = self.v("monsieur", "est", "là")
        self.assertEqual(bad(v, "Monsieur est là.", 3, self.L), [])

    def test_missing_elision(self):
        v = self.v("je", "ai", "si", "il", "est", "là", "donne", "le", "à", "Marie", "ce", "toi", "onze")
        self.assertEqual(bad(v, "Je ai.", 13, self.L), ["Je ai"])
        self.assertEqual(bad(v, "Si il est là.", 13, self.L), ["Si il"])
        self.assertEqual(bad(v, "Donne-le à Marie. Est-ce à toi ? Il est le onze.", 13, self.L), [])
        v = self.v("le", "homme", "héros", "je", "hais", "habite")
        self.assertEqual(bad(v, "Le homme.", 6, self.L), ["Le homme"])             # mute h
        self.assertEqual(bad(v, "Le héros. Je hais. J'habite.", 6, self.L), [])   # h aspiré
        self.assertEqual(bad(v, "Je habite.", 6, self.L), ["Je habite"])

    def test_l_on_and_inversion_and_numbers(self):
        v = self.v("si", "on", "a", "il", "vingt", "et", "un")
        self.assertEqual(bad(v, "Si l'on a.", 7, self.L), ["l'on"])        # write "on"
        self.assertEqual(bad(v, "A-t-il vingt-et-un ?", 7, self.L), [])

    def test_whole_words_with_apostrophe(self):
        v = self.v("quelqu'un", "est", "là", "aujourd'hui", "ne", "pas")
        self.assertEqual(bad(v, "Quelqu'un est là aujourd'hui ? Aujourd'hui, il n'est pas là.",
                             6, self.L), ["il"])         # only the unknown 'il'

    def test_check_language_french(self):
        """check_language on a French course dir: l' and elision through the real hooks."""
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copytree(REPO / "french", tmp / "french", ignore=shutil.ignore_patterns("__pycache__"))
        words = ["il", "est", "elle", "ce", "je", "le", "la", "homme", "a"]
        (tmp / "json" / "entries").mkdir(parents=True)
        (tmp / "json" / "words.json").write_text(json.dumps({
            "schema_version": 1, "language": "fr", "source": "test",
            "words": [{"order": i, "form": f, "frequency_rank": i, "count": 1}
                      for i, f in enumerate(words, 1)]}), encoding="utf-8")
        toml = (REPO / "french" / "language.toml").read_text(encoding="utf-8")
        toml = toml.split("[[books]]")[0].replace("word_count = 5000", "word_count = 9")
        (tmp / "french" / "language.toml").write_text(toml, encoding="utf-8")

        def entry(n, form, text, ahead=False):
            s = {"text": text, "en": "x", **({"ahead": True} if ahead else {})}
            (tmp / "json" / "entries" / f"{n:05d} {form}.json").write_text(json.dumps({
                "schema_version": 1, "language": "fr", "order": n, "form": form, "base": form,
                "translation": "x", "meanings": [{"gloss": "x", "base": form, "pos": "X",
                                                  "sentences": [s]}]}), encoding="utf-8")
        entry(8, "homme", "L'homme est là ? Il est homme.", ahead=True)   # là is not a form here
        probs = check_language(tmp / "french", 8, 8, tmp)
        self.assertTrue(any("'là' not in word list" in p for p in probs), probs)
        entry(8, "homme", "C'est l'homme.")
        self.assertEqual(check_language(tmp / "french", 8, 8, tmp), [])
        entry(8, "homme", "Ce est le homme.")
        self.assertEqual(len(check_language(tmp / "french", 8, 8, tmp)), 2)  # ce est, le homme


class Hebrew(unittest.TestCase):
    """Pointed text: prefixes split against the word list (bind_words), niqqud
    normalized for matching (hebrew/wordlist.py)."""
    FORMS = ["אֲנִי", "הַ", "בְּ", "וְ", "לְ", "שֶׁ", "בַּיִת", "לִי", "שֶׁלִּי", "כׇּל", "הַיּוֹם", "הוּא",
             "זֶה", "עִיר", "חָבֵר", "עֲבוֹדָה", "אֱלוֹהִים", "שְׁנַיִם", "יְמֵי"]

    def setUp(self):
        self.he = load_language_module(REPO / "hebrew")
        words = [WordListItem(order=i, form=f, frequency_rank=i, count=1)
                 for i, f in enumerate(self.FORMS, 1)]
        self.v = Vocabulary.for_language(WordList(1, "he", "t", words), self.he)

    def toks(self, text):
        return [t.text for t in tokenize(text, self.he)]

    def test_prefixes_split_against_the_word_list(self):
        self.assertEqual(self.toks("וּבַבַּיִת"), ["וְ", "בְּ", "בַּיִת"])   # hidden article: no הַ
        self.assertEqual(self.toks("הַבַּיִת שֶׁהוּא"), ["הַ", "בַּיִת", "שֶׁ", "הוּא"])
        self.assertEqual(bad(self.v, "וּבַבַּיִת", 7, self.he), [])
        self.assertEqual(bad(self.v, "וּבַבַּיִת", 6, self.he), ["בַּיִת"])

    def test_prefix_needs_a_vowel_it_can_take(self):
        self.assertEqual(self.toks("הִבַּיִת"), ["הִבַּיִת"])       # ה takes the article vowels only
        self.assertEqual(self.toks("בֻּבַּיִת"), ["בֻּבַּיִת"])     # qubuts: never a prefix vowel
        self.assertEqual(self.toks("לִשְׁנַיִם"), ["לְ", "שְׁנַיִם"])   # hiriq ל is a real prefix vowel
        self.assertEqual(self.toks("מִלִּי"), ["מִ", "לִי"])
        self.assertEqual(self.toks("מַלִּי"), ["מַלִּי"])

    def test_prefix_vowel_fits_the_next_letter(self):
        for word in ("הָבַּיִת", "בָּבַּיִת", "הֶבַּיִת", "לֶזֶה"):   # qamats, segol: not before ב / ז
            self.assertEqual(self.toks(word), [word])
        self.assertEqual(self.toks("לָעִיר"), ["לְ", "עִיר"])       # qamats before a guttural
        self.assertEqual(self.toks("בָּזֶה"), ["בְּ", "זֶה"])        # or pretonic before ז
        self.assertEqual(self.toks("הֶחָבֵר"), ["הַ", "חָבֵר"])     # segol before ה ח ע
        self.assertEqual(self.toks("בַבַּיִת"), ["בְּ", "בַּיִת"])   # patach is free, dagesh or not
        self.assertEqual(self.toks("בַּבַיִת"), ["בְּ", "בַּיִת"])

    def test_prefix_hiriq_needs_a_shva_or_yod(self):
        for word in ("בִּבַּיִת", "לִבַּיִת", "וִבַּיִת", "וִהַבַּיִת"):
            self.assertEqual(self.toks(word), [word])
        self.assertEqual(self.toks("בִּימֵי"), ["בְּ", "יְמֵי"])
        self.assertEqual(self.toks("וִלְבַּיִת"), ["וְ", "לְ", "בַּיִת"])  # checked inside the prefix too
        self.assertEqual(self.toks("מִזֶּה"), ["מִ", "זֶה"])        # מ: hiriq is its own vowel

    def test_prefix_vowel_copies_a_hataf(self):
        self.assertEqual(self.toks("לַעֲבוֹדָה"), ["לְ", "עֲבוֹדָה"])
        self.assertEqual(self.toks("בֶּאֱלוֹהִים"), ["בְּ", "אֱלוֹהִים"])
        self.assertEqual(self.toks("בֶּאֲנִי"), ["בֶּאֲנִי"])       # segol before hataf patach

    def test_prefix_vav_qamats_before_any_letter(self):
        self.assertEqual(self.toks("וָזֶה"), ["וְ", "זֶה"])         # וָ before a stressed syllable
        self.assertEqual(self.toks("וָלִי"), ["וְ", "לִי"])
        self.assertEqual(self.toks("וֶבַּיִת"), ["וֶבַּיִת"])       # but וֶ keeps the segol rule
        self.assertEqual(self.toks("וֶחָבֵר"), ["וְ", "חָבֵר"])

    def test_next_letter_rule_skipped_before_a_name(self):
        self.assertEqual(self.toks("לָיוֹסִי"), ["לְ", "יוסי"])     # names have no fixed pointing
        self.assertEqual(self.toks("לֻיוֹסִי"), ["לֻיוֹסִי"])       # the vowel table still holds

    def test_whole_form_wins(self):
        self.assertEqual(self.toks("שֶׁלִּי"), ["שֶׁלִּי"])       # "my", not שֶׁ + לִי
        self.assertEqual(self.toks("וְהַיּוֹם"), ["וְ", "הַיּוֹם"])
        self.assertEqual(bad(self.v, "שֶׁלִּי", 8, self.he), ["שֶׁלִּי"])

    def test_niqqud_normalized_for_matching(self):
        self.assertEqual(self.toks("כָּל"), ["כׇּל"])              # qamats = qamats qatan
        self.assertEqual(self.toks("אֲנִ֑י"), ["אֲנִי"])            # cantillation ignored
        self.assertEqual(bad(self.v, "אַנִי", 12, self.he), ["אַנִי"])       # a wrong vowel is another word

    def test_names_in_any_pointing_also_behind_a_prefix(self):
        self.assertEqual(bad(self.v, "לְיוֹסִי", 5, self.he), [])
        self.assertEqual(self.toks("לְיוֹסִי"), ["לְ", "יוסי"])
        self.assertEqual(bad(self.v, "בִּירוּשָׁלַיִם", 5, self.he), [])

    def test_names_outside_the_cast_flagged(self):
        # the old Tatoeba cast stays in names.txt (out of the word list) but not in text
        self.assertEqual(bad(self.v, "לְתוֹם", 5, self.he), ["לְתוֹם"])
        self.assertEqual(bad(self.v, "הוּא בְּלוֹנְדּוֹן", 12, self.he), ["בְּלוֹנְדּוֹן"])
        for name in self.he.PEOPLE:
            self.assertEqual(self.he.NAMES[name], "person")
        for name in self.he.CITIES:
            self.assertEqual(self.he.NAMES[name], "place")

    def test_unpointed_and_latin_flagged(self):
        self.assertEqual(bad(self.v, "אני Tom", 12, self.he), ["Tom", "אני", "אני"])
        reasons = [x.reason for x in self.v.check("אני", 12, "t", self.he)]
        self.assertIn("no niqqud (point every word, names too)", reasons)

    def test_corpus_build_unchanged_without_bind(self):
        he = load_language_module(REPO / "hebrew")              # fresh module, nothing bound
        self.assertEqual(he.split_clitics("וּבַבַּיִת"), ["וּבַבַּיִת"])
        self.assertEqual(he.modernize("כָּל"), "כָּל")

    def test_normalize_text(self):
        self.assertEqual(self.he.normalize_text(" זֶה\u200f  טוֹב֑ ׳ "), "זֶה טוֹב '")

    def test_niqqud_diffs(self):
        d = self.he.niqqud_diffs("הוּא בְּבַיִת.", "הוּא בַּ\ue001בַּיִת.")
        self.assertEqual(d, [("בְּבַיִת", "בַּבַּיִת")])
        self.assertEqual(self.he.niqqud_diffs("כָּל הַיּוֹם", "כׇּל הַ\ue001יּוֹם"), [])
        self.assertEqual(self.he.niqqud_diffs("לְמַרִי", "לְ\ue001מֶרִי"), [])   # names skipped
        self.assertEqual(self.he.niqqud_diffs("לָמַרִי", "לְ\ue001מֶרִי"), [])   # prefix too (nakdan unreliable)
        self.assertEqual(self.toks("לֻמַרִי"), ["לֻמַרִי"])                    # but never an impossible vowel

    def test_translit_syllables(self):
        ct = self.he.check_translit
        self.assertEqual(ct("רוּחַ", "rúakh"), [])                 # furtive patach: two syllables
        self.assertEqual(ct("רוּחַ", "ruakh"), ["'ruakh': mark the stressed syllable (á é í ó ú)"])
        self.assertEqual(ct("בַּיִת", "báyit"), [])
        self.assertEqual(ct("כֵּן", "ken"), [])
        self.assertEqual(ct("בֵּית", "beit"), [])                  # diphthong: one syllable
        self.assertEqual(ct("כְּדֵי", "kdei"), [])
        self.assertEqual(ct("אֲנִי", "aní"), [])
        self.assertEqual(ct("בֵּית", "béit"), ["'béit': one syllable, no stress mark"])


if __name__ == "__main__":
    unittest.main()
