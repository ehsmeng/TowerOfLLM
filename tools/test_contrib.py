"""Offline tests for tools/contrib.py and the checker's contribution rule (no API calls,
no audio). Run: python -m unittest tools.test_contrib"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tools import timings as T
from tools.checker import check_contributions, check_language, contributed
from tools.contrib import (BRANCH, INTENT, PENDING_EN, ContribError, Ctx, NewMeaning, Report,
                           ReviewAnswer, Suggestion, Target, Verdict, add_suggestions,
                           apply_proposals, apply_verdicts, changed_orders, check_verdicts,
                           cmd_add, cmd_apply, cmd_release, dirty, find_entry, intent_of,
                           is_reviewed, parse_mail, precheck, review_prompt, stamp_reviewed,
                           thanks_md, unreviewed)
from tools.repo import git
from tools.schema import Entry, Meaning, Sentence, load_json

FIXTURE = Path(__file__).resolve().parent.parent / "docs" / "example" / "german"


def entry(order, form, *meanings):
    return Entry(1, "de", order, form, form, "x",
                 [Meaning(g, form, "PRON", None, [Sentence(t, "x") for t in ts]) for g, ts in meanings])


class Mail(unittest.TestCase):
    def test_full_and_minimal(self):
        name, s = parse_mail('name = " Anna  Schmidt "\n\n[[suggestion]]\nword = "sein"\n'
                             'sentence = "Sein  Hund schläft."\nenglish = "His dog sleeps."\n\n'
                             '[[suggestion]]\nword = 45\nsentence = \'Er sagt "ja".\'\n')
        self.assertEqual(name, "Anna Schmidt")
        self.assertEqual(s, [Suggestion("sein", "Sein Hund schläft.", "His dog sleeps."),
                             Suggestion(45, 'Er sagt "ja".')])
        name, s = parse_mail('[[suggestion]]\nword = "12"\nsentence = "Da."\nenglish = " "\n')
        self.assertIsNone(name)
        self.assertEqual(s, [Suggestion(12, "Da.")])

    def test_errors_are_readable(self):
        for text, msg in [('[[suggestion]]\nword = "x"\nsentence = "Er sagt "ja"."\n', "single quotes"),
                          ('[[suggestion]]\nword = "x"\n', "sentence is required"),
                          ('[[suggestion]]\nsentence = "Da."\n', "word is required"),
                          ('[[suggestion]]\nword = "x"\nsentence = "y"\nfoo = 1\n', "unknown key"),
                          ('name = "A"\n', "no [[suggestion]]"),
                          ('mail = 1\n[[suggestion]]\nword = "x"\nsentence = "y"\n', "unknown key")]:
            with self.subTest(msg=msg), self.assertRaises(ContribError) as cm:
                parse_mail(text)
            self.assertIn(msg, str(cm.exception))


class Entries(unittest.TestCase):
    def setUp(self):
        self.es = {9: entry(9, "sie", ("she", ["Sie ist da."])),
                   10: entry(10, "Sie", ("you (formal)", [])),
                   15: entry(15, "war", ("was", ["Das war es."]), ("other", []))}

    def test_find_entry(self):
        self.assertEqual(find_entry("war", self.es), 15)
        self.assertEqual(find_entry("War", self.es), 15)       # unique ignoring case
        self.assertEqual(find_entry("Sie", self.es), 10)       # exact wins
        self.assertEqual(find_entry(9, self.es), 9)
        with self.assertRaisesRegex(ContribError, "give the number"):
            find_entry("SIE", self.es)
        with self.assertRaisesRegex(ContribError, "not an entry"):
            find_entry("Hund", self.es)
        with self.assertRaisesRegex(ContribError, "no entry 3"):
            find_entry(3, self.es)

    def test_add_appends_to_first_meaning(self):
        added = add_suggestions(self.es, "Anna", [Suggestion("war", "Er war da.", "He was there."),
                                                  Suggestion(9, "Sie war da.")])
        self.assertEqual(added, [(15, "Er war da."), (9, "Sie war da.")])
        s = self.es[15].meanings[0].sentences[-1]
        self.assertEqual((s.text, s.en, s.contributor), ("Er war da.", PENDING_EN, "Anna"))
        self.assertEqual(intent_of(s), "He was there.")
        self.assertIsNone(self.es[9].meanings[0].sentences[-1].notes)

    def test_add_refuses_duplicates_atomically(self):
        with self.assertRaisesRegex(ContribError, "suggestion 2: .*already has"):
            add_suggestions(self.es, None, [Suggestion("war", "Er war da."),
                                            Suggestion("war", "Das war es.")])
        self.assertEqual(len(self.es[15].meanings[0].sentences), 1)
        with self.assertRaisesRegex(ContribError, "already has"):
            add_suggestions(self.es, None, [Suggestion("war", "Er war da."),
                                            Suggestion("war", "Er war da.")])

    def test_add_uses_typography_hook(self):
        class Fr:
            normalize_text = staticmethod(lambda t: t.replace(" ?", " ?"))
        add_suggestions(self.es, None, [Suggestion("war", "War er da ?")], Fr)
        self.assertEqual(self.es[15].meanings[0].sentences[-1].text, "War er da ?")

    def test_thanks(self):
        self.es[9].meanings[0].sentences += [Sentence("a", "b", contributor="bob"),
                                             Sentence("c", "d", contributor="Anna")]
        self.es[15].meanings[1].sentences += [Sentence("e", "f", contributor="Anna"),
                                              Sentence("g", "h")]
        md = thanks_md(self.es, "German")
        self.assertIn("| Anna | 2 |\n| bob | 1 |\n", md)
        self.assertIn("do not edit by hand", md)
        self.assertIn("No contributions yet.", thanks_md({1: entry(1, "ich", ("I", []))}, "German"))


class GitFlow(unittest.TestCase):
    """The fixture as a one-directory course repo with a main branch."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "german"
        shutil.copytree(FIXTURE, self.repo)
        for args in (("init", "-q", "-b", "main"), ("config", "user.name", "t"),
                     ("config", "user.email", "t@example.com"), ("add", "-A"),
                     ("commit", "-q", "-m", "init")):
            git(self.repo, *args)
        self.x = Ctx.make(self.repo, self.repo)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def add(self, toml: str) -> None:
        mail = self.tmp / "mail.toml"
        mail.write_text(toml, encoding="utf-8")
        self.assertEqual(cmd_add(self.x, mail, push=False), 0)

    def test_add_review_apply(self):
        self.add('name = "Anna"\n'
                 '[[suggestion]]\nword = "bin"\nsentence = "Ich bin da."\nenglish = "I am here."\n'
                 '[[suggestion]]\nword = "war"\nsentence = "Es war nicht so."\n'
                 '[[suggestion]]\nword = "bin"\nsentence = "Ich bin nicht da, und er war da."\n'
                 '[[suggestion]]\nword = "war"\nsentence = "Ich bin da."\n')
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), BRANCH)
        self.assertIn("Contribution: Anna", git(self.repo, "log", "-1", "--format=%s").stdout)
        self.assertEqual(changed_orders(self.repo, self.x.paths.entries_dir, "main", BRANCH), [2, 15])

        cs = contributed(self.x.paths, self.x.vocab(), None)
        got = {(c.order, c.text): c.verdict for c in cs}
        self.assertEqual(got, {(2, "Ich bin da."): "ahead",
                               (2, "Ich bin nicht da, und er war da."): "report",
                               (15, "Es war nicht so."): "regular",
                               (15, "Ich bin da."): "regular"})   # known at 15, but no 'war' 
        probs = check_contributions(self.repo, self.repo)
        self.assertTrue(any("should be ahead" in p for p in probs))
        self.assertTrue(any("5 later forms" in p for p in probs))
        self.assertEqual(len(unreviewed(self.x)), 4)

        entries, _ = self.x.entries()
        cs = contributed(self.x.paths, self.x.vocab(), None)
        report = Report()
        todo = precheck(cs, entries, None, report)
        self.assertTrue(entries[2].meanings[0].sentences[1].ahead)
        drops = {p["text"]: p["reason"] for p in report.proposals}
        self.assertIn("'war' does not occur", drops["Ich bin da."])        # the one filed under war
        self.assertIn("at most 2", drops["Ich bin nicht da, und er war da."])
        self.assertEqual(len(todo), 3)

        # Fake model answer: one move, one new meaning, one restatement + mismatch.
        entries[15].meanings.append(Meaning("other", "sein", "AUX", None, []))
        targets = [Target(f"c{k}", c, intent_of(entries[c.order].meanings[c.meaning].sentences[c.index]))
                   for k, c in enumerate(todo, 1)]
        by_text = {t.c.text: t.ref for t in targets}
        ans = ReviewAnswer(verdicts=[
            Verdict(ref=by_text["Ich bin da."], meaning=None, en="I'm here.",
                    new_meaning=NewMeaning(gloss="am (here)", base="sein", pos="AUX"),
                    mismatch="This says 'I am there'; did you mean ...?", reason="r"),
            Verdict(ref=by_text["Es war nicht so."], meaning=1, en="It wasn't like that.",
                    review="Fine but odd.", restates="m0s5", reason="r"),
            Verdict(ref=by_text["Ich bin nicht da, und er war da."], meaning=0,
                    en="I'm not there, and he was there.", reason="r"),
        ])
        good, bad = check_verdicts(ans, targets, entries)
        self.assertEqual(bad, {})
        prompt = review_prompt(entries, targets)
        self.assertIn("intent: I am here.", prompt)
        self.assertIn("borrowed: da", prompt)
        self.assertNotIn("m0s1: Ich bin da.", prompt)     # contributed ones are not "existing"
        apply_verdicts(good, targets, entries, "m", report)
        moved = entries[15].meanings[1].sentences[-1]
        self.assertEqual((moved.text, moved.en, moved.review), ("Es war nicht so.", "It wasn't like that.",
                                                                "Fine but odd."))
        self.assertTrue(is_reviewed(moved))
        self.assertEqual(moved.contributor, "Anna")
        self.assertEqual(len(report.mismatch), 1)
        actions = sorted((p["action"], p["text"]) for p in report.proposals)
        self.assertIn(("new_meaning", "Ich bin da."), actions)
        self.assertIn(("drop", "Es war nicht so."), actions)
        md = report.markdown(Path("p.json"))
        self.assertIn("NEW MEANING", md)
        self.assertIn("restates 'Das war nicht so.'", md)

        keep = [p for p in report.proposals if p["action"] == "new_meaning"]
        changed, log = apply_proposals(keep, entries)
        self.assertEqual(changed, {2})
        self.assertEqual(entries[2].meanings[-1].gloss, "am (here)")
        self.assertEqual(entries[2].meanings[-1].sentences[0].text, "Ich bin da.")

    def test_check_verdicts(self):
        entries, _ = self.x.entries()
        e = entries[15]
        e.meanings[0].sentences.append(Sentence("Er war es.", PENDING_EN))
        from tools.checker import Contributed
        t = Target("c1", Contributed(15, "war", 0, 6, "Er war es.", [], [], False), None)
        ans = ReviewAnswer(verdicts=[Verdict(ref="c1", meaning=3, en="", restates="m9s0", reason="r"),
                                     Verdict(ref="zz", meaning=0, en="x", reason="r")])
        good, bad = check_verdicts(ans, [t], entries)
        self.assertEqual(good, {})
        self.assertEqual(len(bad["c1"]), 3)
        good, bad = check_verdicts(ReviewAnswer(verdicts=[]), [t], entries)
        self.assertEqual(bad, {"c1": ["no verdict returned"]})

    def test_add_needs_clean_checkout_off_branch(self):
        p = self.repo / "json" / "entries" / "00002 bin.json"
        p.write_text(p.read_text(encoding="utf-8") + " ", encoding="utf-8")
        with self.assertRaisesRegex(ContribError, "uncommitted"):
            self.add('[[suggestion]]\nword = "bin"\nsentence = "Ich bin da."\n')


class WithTimings(GitFlow):
    """The same flow in a course with audio and line timings: entries change on
    `contributions`, their audio and timings only at release."""

    def setUp(self):
        super().setUp()
        self.paths = self.x.paths
        self.paths.audio_dir.mkdir()
        for p in sorted(self.paths.entries_dir.glob("*.json")):
            self.record(p, b"old")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "audio")
        self.assertEqual(check_language(self.repo, repo=self.repo), [])

    def record(self, entry_file: Path, sound: bytes) -> None:
        """A stand-in for audio.py: an "mp3" and its timings, from the entry as it is now."""
        e = json.loads(entry_file.read_text(encoding="utf-8"))
        mp3 = self.paths.audio_dir / f"{entry_file.stem}.mp3"
        mp3.write_bytes(sound + entry_file.stem.encode())
        lines = T.expected_lines(e, "de")
        doc = T.build_doc("de", e["order"], mp3.name, T.sha256(mp3), len(lines), "generator", lines,
                          [(i, i + 0.5) for i in range(len(lines))])
        T.write_doc(doc, T.timings_path(mp3, self.paths.timings_dir))

    def release(self) -> list[list[str]]:
        """cmd_release with the audio run and the PDF build stubbed; the audio commands run."""
        runs = []

        def audio(cmd, **kw):
            runs.append(cmd)
            for n in cmd[cmd.index("--entries") + 1].split(","):
                f = next(self.paths.entries_dir.glob(f"{int(n):05d} *.json"))
                self.assertFalse((self.paths.audio_dir / f"{f.stem}.mp3").exists())
                self.record(f, b"new")
            return subprocess.CompletedProcess(cmd, 0)

        with mock.patch("tools.contrib.CACHE", self.tmp / "cache"), \
             mock.patch("tools.contrib.subprocess", SimpleNamespace(run=audio)), \
             mock.patch("tools.pdf.build_model"), \
             mock.patch("tools.pdf.compile_pdf", lambda model, out: out.write_bytes(b"pdf")):
            self.assertEqual(cmd_release(self.x, False, Path("python"), "cpu", "faster"), 0)
        return runs

    def test_add_then_release(self):
        self.add('name = "Anna"\n[[suggestion]]\nword = "war"\nsentence = "Es war nicht so."\n')
        # Stale timings are fine on the branch, and only there.
        self.assertEqual(check_contributions(self.repo, self.repo), [])
        self.assertIn("1 + 2n", " ".join(check_language(self.repo, repo=self.repo)))

        entries, files = self.x.entries()       # the review, plus an edited old sentence
        s = entries[15].meanings[0].sentences[-1]
        s.en = "It wasn't like that."
        stamp_reviewed(s, "m")
        entries[2].meanings[0].sentences[0].en += " (edited)"
        self.x.save(entries, files, [2, 15])
        git(self.repo, "commit", "-q", "-am", "review")
        self.assertIn("00002 bin.json: line 2 (en)", " ".join(check_language(self.repo, repo=self.repo)))

        runs = self.release()
        self.assertEqual([c[c.index("--entries") + 1] for c in runs], ["2,15"])
        self.assertEqual(git(self.repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "main")
        self.assertEqual(check_language(self.repo, repo=self.repo), [])
        self.assertEqual(dirty(self.repo), [])          # the next add or release can start
        done = git(self.repo, "-c", "core.quotePath=false", "show", "--name-only", "--format=").stdout
        for f in ("audio/00015 war.mp3", "json/timings/00015 war.json", "json/timings/00002 bin.json"):
            self.assertIn(f, done)
        self.assertNotIn("00001 ich", done)
        self.assertEqual(git(self.repo, "rev-parse", BRANCH).stdout, git(self.repo, "rev-parse", "main").stdout)
        self.add('[[suggestion]]\nword = "war"\nsentence = "War es nicht so?"\n')

    def test_release_fails_on_stale_timings_on_main(self):
        self.add('[[suggestion]]\nword = "war"\nsentence = "Es war nicht so."\n')
        entries, files = self.x.entries()
        s = entries[15].meanings[0].sentences[-1]
        s.en = "It wasn't like that."
        stamp_reviewed(s, "m")
        self.x.save(entries, files, [15])
        git(self.repo, "commit", "-q", "-am", "review")
        with mock.patch.object(self, "record", lambda f, sound: (
                self.paths.audio_dir / f"{f.stem}.mp3").write_bytes(sound)):   # no new timings
            with self.assertRaisesRegex(ContribError, "00015 war.json"):
                self.release()

    def test_apply(self):
        self.add('[[suggestion]]\nword = "war"\nsentence = "Es war nicht so."\n'
                 '[[suggestion]]\nword = "war"\nsentence = "War es nicht so?"\n')
        f = self.tmp / "p.json"
        f.write_text(json.dumps({"items": [{"action": "drop", "order": 15, "text": "War es nicht so?"}]}),
                     encoding="utf-8")
        self.assertEqual(cmd_apply(self.x, f, push=False), 0)
        self.assertEqual(dirty(self.repo), [])


if __name__ == "__main__":
    unittest.main()
