"""Tests for the `register` field (tools/schema.py): required on every sentence
and example of a language that lists `registers`, rejected elsewhere."""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.schema import Example, Sentence, json_schema, to_dict, validate_language

EXAMPLE = Path(__file__).resolve().parent.parent / "docs" / "example" / "german"


class Register(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "lang"
        shutil.copytree(EXAMPLE, self.root)

    def opt_in(self):
        p = self.root / "language.toml"
        p.write_text('registers = ["casual", "polite"]\n' + p.read_text())

    def rewrite(self, change):
        """Apply `change` to every sentence/example dict in the data set."""
        def walk(x):
            if isinstance(x, dict):
                if "text" in x and "en" in x:
                    change(x)
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        for p in (self.root / "json").rglob("*.json"):
            data = json.loads(p.read_text())
            walk(data)
            p.write_text(json.dumps(data, ensure_ascii=False))

    def test_every_book_has_exactly_250_words(self):
        cfg = self.root / "language.toml"
        text = cfg.read_text(encoding="utf-8")
        for last in (249, 1000):
            cfg.write_text(text.replace("last = 250", f"last = {last}"), encoding="utf-8")
            self.assertTrue(any(f"has {last} words; every book has exactly 250" in e
                                for e in validate_language(self.root)))

    def test_not_used_by_default(self):
        self.assertEqual(validate_language(self.root), [])
        self.assertNotIn("register", to_dict(Sentence("a", "b")))
        self.assertNotIn("register", to_dict(Example("a", "b")))

    def test_rejected_without_opt_in(self):
        self.rewrite(lambda s: s.update(register="polite"))
        self.assertTrue(any("not in language.toml registers" in e for e in validate_language(self.root)))

    def test_required_everywhere_after_opt_in(self):
        self.opt_in()
        errs = [e for e in validate_language(self.root) if "missing register" in e]
        self.assertTrue(any("sentences[" in e for e in errs))
        self.assertTrue(any("grammar.json" in e for e in errs))
        self.assertTrue(any("verbs.json" in e for e in errs))

    def test_valid_after_opt_in(self):
        self.opt_in()
        self.rewrite(lambda s: s.update(register="casual"))
        self.assertEqual(validate_language(self.root), [])

    def test_other_values_rejected(self):
        self.opt_in()
        self.rewrite(lambda s: s.update(register="formal"))
        self.assertTrue(any("'formal' not in" in e for e in validate_language(self.root)))

    def test_word_register_optional_but_checked(self):
        self.opt_in()
        self.rewrite(lambda s: s.update(register="casual"))
        p = self.root / "json" / "words.json"
        data = json.loads(p.read_text())
        data["words"][0]["register"] = "polite"
        p.write_text(json.dumps(data))
        self.assertEqual(validate_language(self.root), [])
        data["words"][0]["register"] = "rude"
        p.write_text(json.dumps(data))
        self.assertTrue(any("'rude' not in" in e for e in validate_language(self.root)))

    def test_json_schema_keeps_it_optional(self):
        s = json_schema(Sentence)["$defs"]["Sentence"]
        self.assertIn("register", s["properties"])
        self.assertNotIn("register", s["required"])


if __name__ == "__main__":
    unittest.main()
