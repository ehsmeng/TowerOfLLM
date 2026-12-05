"""Tests for tools/repo.py and the input/output split of tools.schema.LanguagePaths.
Run: python -m unittest tools.test_repo"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from tools.repo import commit, git, require_repo
from tools.schema import LanguagePaths, validate_language

EXAMPLE = Path(__file__).resolve().parent.parent / "docs" / "example" / "german"


class Paths(unittest.TestCase):
    def test_inputs_in_hub_outputs_in_repo(self):
        p = LanguagePaths(Path("hub/german"), Path("TowerOfLLM-German"))
        self.assertEqual(p.config, Path("hub/german/language.toml"))
        self.assertEqual(p.names, Path("hub/german/names.txt"))
        self.assertEqual(p.order, Path("hub/german/order.txt"))
        self.assertEqual(p.words, Path("TowerOfLLM-German/json/words.json"))
        self.assertEqual(p.entry(1, "ich"), Path("TowerOfLLM-German/json/entries/00001 ich.json"))
        self.assertEqual(p.audio(1, "ich"), Path("TowerOfLLM-German/audio/00001 ich.mp3"))

    def test_one_root_serves_both(self):
        p = LanguagePaths(EXAMPLE)
        self.assertEqual(p.out, EXAMPLE)
        self.assertEqual(p.words, EXAMPLE / "json/words.json")

    def test_validate_split_layout(self):
        with tempfile.TemporaryDirectory() as d:
            root, repo = Path(d) / "hub" / "german", Path(d) / "TowerOfLLM-German"
            root.mkdir(parents=True)
            shutil.copy(EXAMPLE / "language.toml", root)
            shutil.copytree(EXAMPLE / "json", repo / "json")
            self.assertEqual(validate_language(root, repo), [])


class Commit(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name).resolve()
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", "t")
        git(self.repo, "config", "user.email", "t@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")

    def tearDown(self):
        self.tmp.cleanup()

    def log(self) -> list[str]:
        r = git(self.repo, "log", "--format=%s", check=False)
        return r.stdout.split("\n")[:-1] if r.returncode == 0 else []

    def test_commits_only_named_paths(self):
        (self.repo / "json/entries").mkdir(parents=True)
        (self.repo / "json/entries/00001 ich.json").write_text("{}")
        (self.repo / "other.txt").write_text("not mine")
        self.assertTrue(commit(self.repo, [self.repo / "json/entries"], "Content: 1"))
        self.assertEqual(self.log(), ["Content: 1"])
        self.assertIn("?? other.txt", git(self.repo, "status", "--short").stdout)

    def test_nothing_to_commit(self):
        (self.repo / "a.json").write_text("{}")
        self.assertTrue(commit(self.repo, [self.repo / "a.json"], "first"))
        self.assertFalse(commit(self.repo, [self.repo / "a.json"], "again"))
        self.assertFalse(commit(self.repo, [], "empty"))
        self.assertEqual(self.log(), ["first"])

    def test_deletions_are_committed(self):
        d = self.repo / "json/entries"
        d.mkdir(parents=True)
        (d / "00001 ich.json").write_text("{}")
        commit(self.repo, [d], "add")
        (d / "00001 ich.json").unlink()
        self.assertTrue(commit(self.repo, [d], "clear"))
        self.assertEqual(git(self.repo, "ls-files").stdout, "")

    def test_require_repo(self):
        self.assertEqual(require_repo(self.repo, git_checkout=True), self.repo)
        (self.repo / "sub").mkdir()
        with self.assertRaises(SystemExit):
            require_repo(self.repo / "sub", git_checkout=True)   # inside, but not the top
        with self.assertRaises(SystemExit):
            require_repo(self.repo / "missing")
        self.assertEqual(require_repo(self.repo / "sub"), self.repo / "sub")   # readers need no git


if __name__ == "__main__":
    unittest.main()
