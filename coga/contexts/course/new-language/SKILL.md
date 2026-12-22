---
name: course/new-language
description: How to add a language to the course, from empty course repo to audio — the order of work and its owner gates, the wordlist.py hooks by stage, the per-language audio settings, what a non-Latin script needs, and the script that proves the existing courses did not change.
---

# Adding a language

This page gives the order and the rules; each stage links to the topic that
owns the detail. `<lang>` is the hub input directory (`korean`), `<code>` the
ISO 639-1 code (`ko`), `<repo>` the course checkout (`../TowerOfLLM-Korean`).
Run everything from the hub with `.venv-tools/bin/python`, except audio (`.venv`).

## Two rules

- **Word lists and learning order are final (owner, 2026-12-13).** In every
  language, the published `json/words.json` never changes, and neither does
  the learning order (`<lang>/order.txt`) unless the owner explicitly says so.
  Never regenerate, reorder or commit either as part of other work, and never
  run `tools.frequency` on a finished language: it overwrites `words.json` and
  commits it. A new language's list becomes final when the owner signs it off.
- **Language behaviour goes in hooks** in `<lang>/wordlist.py`, with a neutral
  default in `tools/`, never in `if language == ...` branches. A language that
  doesn't define a hook must behave exactly as before. Audio is the exception
  today (below).

## Order of work

| Stage | Create in the hub | Run | Gate before the next stage |
|---|---|---|---|
| 1. Course repo | README and `coga/context.md` mentions | checklist in `course/repos` | the owner created the GitHub repo; first push done |
| 2. Word list | `language.toml`, `wordlist.py`, `names.txt`, `order.txt` | `python -m tools.frequency <lang> --repo <repo>` | `tools.schema validate` passes; names screened; **owner signs off the learning order** (final from here) |
| 3. Content | content hooks, `PROMPT` | `python -m tools.generate <lang> --repo <repo> --from 1 --to 10` (pilot), then the range; then `tools.repair` `grain`, `flags`, `audit`, `notes` | `tools.checker` and `tools.schema validate` pass; no review flags left; owner has read the pilot and the result |
| 4. Verbs | `VERBS` | `python -m tools.verbs <lang> --repo <repo>` (`--rank-only` first) | owner approves tenses, labels and layout; kaikki mismatches in `cache/verbs/<lang>/report.md` read |
| 5. Book | `[[books]]` in `language.toml` (exactly 250 words each), typography hooks | `python -m tools.pdf <lang> --repo <repo> --to 20 --out x.pdf`, then the full book | owner approves the PDF |
| 6. Audio | `tools/ref_<code>.wav`, settings in `tools/audio.py`, lookup files | `.venv/bin/python tools/audio.py run <lang> --repo <worktree> --range 1-25`, then the range (writes `json/timings/` with each mp3) | owner picks the voice (licence first) and listens to `REVIEW.md` |

- Stage 2 sets entry and mp3 filenames, so nothing after it may start before
  the sign-off. Decisions to bring to the owner: what counts as one form
  (clitics, particles, spelling variants), what is excluded, which forms are
  `reorder_exempt` (German ja/nein, French none, Spanish sí), and the opening order.
  Read `german/word-list`, `french/word-list` and `hebrew/word-list` for what
  was decided and why; `docs/format.md` for the file rules.
- Stage 2 trap: auto-excluding a name's genitive-s form must apply only to
  capitalized names (see `german/word-list` § "Porting to another language").
- Stage 3 costs API credit: setup, cost and repair policy are in
  `german/content-generation`; the editorial decisions a language needs
  (spelling standard, numbers, register, typography, cast) are best seen in
  `french/content-generation`.
- Stage 4 needs stage 3: the ranking reads the entries. It also needs the
  kaikki extract, which is downloaded once (the error message prints the
  command). See `french/content-generation` § "Verb appendix".
- Stage 5 needs `json/verbs.json`. `--out` and `--to` keep a trial from being
  committed. See `course/book-pdf`.
- Stage 6: see `course/audio`, including its "Porting" bullet. Line timings
  come with every mp3 (`course/audio` § "Line timings"); after the first run,
  add the language's row to `RATES` in `tools/timings.py` (`timings.py rates`).
- Each course gets its own contexts (`<lang>/word-list`,
  `<lang>/content-generation`) for the owner's decisions, listed in
  `coga/context.md`.

## Hooks in `<lang>/wordlist.py`

Required: `EXPORT_URL`, `modernize`, `split_clitics`, `is_excluded`
(`frequency.load_language_module` fails without them), plus `VERBS` for
`tools.verbs`. Everything else is optional. To list the module-level hooks,
grep `tools/` for `getattr(lang`, `getattr(x.lang` and `hasattr(lang`.

| Stage | Hooks | Read by; explained in |
|---|---|---|
| Word list | `SHORT_WORDS`, `SHARED`, `SCRIPT`, `TOKEN_RE`, `read_corpus`, `DEDUPE`, `preprocess`, `registers`, `NOTES` | `tools.frequency`, its docstring. `TOKEN_RE` and `SHARED`, like `modernize` and `split_clitics`, are also used by `tools.checker` |
| Names | `NAMES` (form -> category, from `names.txt`) | `tools.checker` (people and places always pass), `tools.generate` (person names for the prompts). Optional in code, needed in practice |
| Checking | `STRICT_SPELLING` (flag old spellings), `check_text` (text -> problems), `bind_words` (gets the word-list forms first), `split_text` (text -> forms, replaces `TOKEN_RE`/`split_clitics` in `tokenize`) | `tools.checker`; `tools.repair` also reads `STRICT_SPELLING` |
| Registers | `text_register` (text -> register or None); with `registers` in `language.toml` | `tools.generate.set_registers`, used by generate, repair, contrib; `tools.checker` reports a stale stored register |
| Prompts | `PROMPT` (keys and defaults: `PROMPT_DEFAULTS` in `tools/generate.py`), `PLACES`, `NOT_CAST` | `tools.generate`; `PROMPT` also `tools.repair`, `tools.contrib` |
| Generated text | `normalize_text` | `tools.generate`, `tools.repair`, `tools.contrib` |
| Outside review | `review_texts`, `check_ready` | `tools.generate` (docstring step 6), `tools.repair` |
| Transliteration | `TRANSLIT`, `check_translit` | `tools.generate` (docstring step 7) |
| Verbs | `VERBS`, a dict of `verbs.VerbLang` fields. Required: those without a default, except `key`, `name`, `code` (filled in); and either `kaikki_cell` or `paradigm` | `tools.verbs`. It does not fall back to the module-level hooks: pass `normalize_text`, `bind_words`, `review_texts`, `check_ready` and `text_register` in the dict too |
| Book | `typeset_text`, `DIRECTION` (`"ltr"`/`"rtl"`) | `tools.pdf`, its docstring |

## Audio settings (not hooks)

`tools/audio.py` does not load `wordlist.py`. Per language it has:

- Tables keyed by code: `TARGET_DBFS`, `PAUSE` (default: German's values),
  `TEMPO` (default 1.0), `CARRIER` (default: no carrier phrase),
  `WHISPER_MODEL` (default `small`), `SCORE_WITHOUT_CARRIER`. Don't add a new
  language to `LEGACY`: that keeps German's old recipe.
- Code: `number_words` knows German, English and French (other languages'
  digits stay digits, so those takes fail the check); `spell_symbols` has a French
  branch; `HEBREW_PREFIXES` and the syllable count have Hebrew ones.
- Files: `tools/ref_<code>.wav`, `<lang>/names.txt`, and optionally
  `<lang>/homophones.txt` and `<lang>/spelling.txt`.

## What a new script can need (Hebrew beyond French)

- Word list: `SCRIPT`, its own `TOKEN_RE`, and `preprocess` when the written
  text lacks something the course teaches. Hebrew adds niqqud and splits
  prefixes with outside models: pinned, in their own venv, raw output cached
  under `cache/` so later changes need no GPU. Check the models' licence.
  See `hebrew/word-list` and `hebrew/nakdan.py`. Korean needs a morphological
  analyzer to split particles, and a corpus that is not Tatoeba (`read_corpus`,
  `DEDUPE`); see `korean/word-list`.
- Speech registers: `registers` in `language.toml` makes the validator require
  `register` on every sentence and example (Korean: casual / polite).
- Content: splitting against the word list (`bind_words`), a second check of
  what the model writes (`review_texts`, `check_ready`), and one
  transliteration per headword (`TRANSLIT`, stored as `translit`). See
  `hebrew/content-generation` § "Hooks".
- Verbs: matching spelling variants (`index_key`, `index_form`), an own
  `lemmatizer` if simplemma lacks the language, and other participles
  (`gen_model`, `participles`).
- Book: an open-licence font in `fonts/`, added to the font lists in
  `tools/book.typ`; `DIRECTION`. See `course/book-pdf` § "Right-to-left books".
- Audio: a bigger Whisper model, and Latin spellings of the cast in
  `names.txt`. See `course/audio` § "Lessons from the Hebrew run".

## Proving the other courses did not change

Do this for every change under `tools/` made for a new language.

1. **Word lists: look, never rebuild** (owner, 2026-12-13). Both must print
   nothing:

       git diff main -- german/order.txt french/order.txt hebrew/order.txt
       for l in German French Hebrew; do git -C ../TowerOfLLM-$l diff --stat origin/main -- json/words.json; done

2. **Tests:** `.venv-tools/bin/python -m unittest discover tools`. They pin
   the German and French verb prompts and request schemas.
3. **Compare `main` with the branch** using the script below. It dumps, per
   language, the checker's result on the published course, the system prompts
   (generate, repair, contrib, translit, verbs), a fresh verb index, the verb
   ranking and the book model, plus all request schemas. It only reads the
   course repos and `cache/`, and cannot make a paid call. Save it as
   `$S/dump.py` in a scratch directory, then from the hub, on the branch:

       mkdir -p $S/base $S/before $S/after && git archive main | tar -x -C $S/base && ln -s $PWD/cache $S/base/cache
       PY=$PWD/.venv-tools/bin/python; C=$(dirname $PWD); L="german french hebrew"
       (cd $S/base && PYTHONPATH=. $PY $S/dump.py $S/before $C $L)
       PYTHONPATH=. $PY $S/dump.py $S/after $C $L
       diff -r -x kaikki $S/before $S/after && echo unchanged

   About 1.5 minutes per side. Use empty output directories and leave the
   course checkouts alone in between. Any difference must be intended and
   named in the PR. It needs this host's `cache/` (kaikki extracts,
   `verbs/<lang>/shares.json`); a missing file stops it.

Traps the script avoids, if you check by hand instead:
`tools.verbs --rank-only` overwrites `cache/verbs/<lang>/ranking.json`, can
bill for missing shares, and uses the cached index, which hides a change to
the indexing code (`--reindex` overwrites it). A full `tools.pdf` run commits the PDF unless given `--out`.
The tests overwrite `cache/pdf/de-1-1000.json` with a fixture.

```python
"""Run from a hub tree's root: PYTHONPATH=. python dump.py OUT COURSES_DIR german french hebrew"""
import dataclasses, hashlib, json, sys
from pathlib import Path
import pydantic
from tools import checker, contrib, frequency, generate as G, pdf, repair as R, verbs as V
from tools.schema import LanguagePaths, WordList, load_config, load_json

hub, out, courses = Path.cwd(), Path(sys.argv[1]), Path(sys.argv[2])
assert Path(V.__file__).is_relative_to(hub), V.__file__     # the tree under test, not another one

class NoCalls:                                              # an uncached share fails instead of billing
    def call(self, *a, **k): raise RuntimeError("cache/verbs/<lang>/shares.json is incomplete")

def put(name, obj):
    (out / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1, sort_keys=True, default=str))

put("schemas.json", {f"{m.__name__}.{n}": c.model_json_schema()
                     for m in (G, R, V, contrib) for n, c in vars(m).items()
                     if isinstance(c, type) and issubclass(c, pydantic.BaseModel) and c.__module__ == m.__name__})
for name in sys.argv[3:]:
    root, repo = hub / name, courses / f"TowerOfLLM-{name.capitalize()}"
    cfg, lang = load_config(root), frequency.load_language_module(root)
    words = load_json(WordList, LanguagePaths(root, repo).words)      # the published list, only read
    put(f"{name}-checker.json", checker.check_language(root, repo=repo))
    slots = {**G.PROMPT_DEFAULTS, **getattr(lang, "PROMPT", {})}
    vl = V.load_verb_lang(root)
    put(f"{name}-prompts.json", {
        "generate": dataclasses.asdict(G.prompts_for(cfg, lang, words)),
        "repair": {t: R.system_prompt(cfg, lang, words, getattr(R, t).replace("{name}", cfg.name))
                   for t in dir(R) if t.endswith("_TASK")},
        "contrib": contrib.REVIEW_SYSTEM.format(name=cfg.name, spelling=slots["spelling"],
                                                review_rules=slots["review_rules"]),
        "translit": getattr(lang, "TRANSLIT", None),
        "verbs": vl.prompts, "verb_schemas": [vl.model.model_json_schema(),
                                              V.repair_model(vl).model_json_schema()]})
    V.KAIKKI_ROOT = out / "kaikki"                          # fresh index: the cached one would hide a change
    vl.kaikki_dir.mkdir(parents=True)
    vl.kaikki_path.symlink_to(hub / "cache" / "kaikki" / name / vl.kaikki_path.name)
    index = json.dumps({**V.build_index(vl), "built": ""}, sort_keys=True)
    put(f"{name}-verb-index.json", hashlib.sha256(index.encode()).hexdigest())
    rs, shares, *_ = V.ranking(root, repo, vl, NoCalls(), V.DEFAULT_TOP, False)
    put(f"{name}-ranking.json", [dataclasses.asdict(r) for r in V.rank(rs, shares, V.DEFAULT_TOP)])
    for book in cfg.books:
        put(f"{name}-book-{book.id}.json", {**pdf.build_model(root, book, None, repo), "built": ""})
```

Known gaps:

- No test covers this script: if a function it calls is renamed, fix it here.
- It doesn't cover per-batch user messages, `tools/book.typ` (compare rendered
  pages, see `course/book-pdf` § "Verifying a template change") or the
  list-building code in `tools.frequency` (finished lists are never rebuilt).
- The `words.json` diff in step 1 compares with `origin/main`, so it misses a
  list that was already pushed; `git log -- json/words.json` there shows that.
- Hebrew verb prompts, and every language's content prompts, have no pinned
  hash in the tests; only the script compares them.
- Audio has no unchanged check beyond `tools/test_audio.py`. Keep other
  languages' table rows as they are. Seeds are fixed per line and attempt, so
  re-recording a word on the GPU should reproduce its unchanged lines, except
  two-sentence lines recorded before `SENTENCE_PAUSE` (2026-12-12: German and
  French); see `course/audio`. Nobody has made that a check.
