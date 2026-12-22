# Data format and repo layout

Every language uses the same layout and file format, so the code in `tools/`
works for any of them. `tools/schema.py` is the source of truth for field
names. This page explains them. Validate with:

```
python -m tools.schema validate german --repo ../TowerOfLLM-German   # exit 1 + one line per error
python -m tools.schema validate docs/example/german                  # the illustrative data set
python -m tools.schema jsonschema [entry|words|grammar|verbs]   # JSON Schema export
```

## Layout

A language lives in two repos. Its **inputs** are in this hub, under
`<lang>/`. Its **outputs** are at the root of its own course repo
(`TowerOfLLM-German`, `TowerOfLLM-French`, …). Every tool takes the input
directory as its first argument and the course repo checkout as `--repo`:

```
python -m tools.checker german --repo ../TowerOfLLM-German
```

`tools.schema.LanguagePaths(root, out)` maps both. With one directory it
serves as both roots, which is how `docs/example/german/` works.

Hub (TowerOfLLM):

```
tools/                         shared Python (language-neutral)
  schema.py                    dataclasses, load/dump, validator, LanguagePaths
  repo.py                      --repo handling, commit/push into the course repo
  frequency.py                 corpus download + count + rank -> <repo>/json/words.json
  pdf.py, book.typ             book model + Typst template -> <repo>/<book file>.pdf
  generate.py                  entry content generation (Anthropic API) -> <repo>/json/
  repair.py                    review/repair pass over generated content (flags, audit, grain, notes)
  checker.py                   known-words rule checker
  contrib.py                   reader-contributed sentences: add, review, release, THANKS.md
  verbs.py                     verb appendix generation -> <repo>/json/verbs.json
  audio.py                     audio generation (Chatterbox TTS) -> <repo>/audio/ and json/timings/
  timings.py                   line timings for mp3s that already exist -> <repo>/json/timings/
  ref_<code>.wav               target-language reference voice for audio.py
  en_spelling.txt              British -> American spelling map for audio.py English-line checks
  audio-requirements.txt       pinned venv requirements for audio.py
  test_*.py                    unit tests (python -m unittest discover tools, in a venv from requirements.txt, not the audio .venv)
fonts/                         vendored OFL fonts for the PDF (EB Garamond, Source Sans 3; Noto Serif/Sans Hebrew; Noto Serif/Sans KR; Gveret Levin)
cache/                         raw corpus downloads, PDF book models, logs (gitignored)
docs/format.md                 this file
docs/example/german/           illustrative data set: inputs and outputs in one directory (test fixture)
german/
  language.toml                code, names, word_count, max_reorder, reorder_exempt, registers, source, [[books]]
  wordlist.py                  German hooks for tools/frequency.py (spelling, clitics, exclusions)
  names.txt                    proper names excluded from the word list
  homophones.txt               optional (French): same-sounding words, accepted for a headword by tools/audio.py
  spelling.txt                 optional (French): other spelling -> course spelling (wordlist.py, tools/audio.py)
  order.txt                    learning-order reorders applied by tools/frequency.py
french/ …                      same shape
hebrew/ …                      same shape, plus:
  nakdan.py                    niqqud + prefix segmentation with Dicta's models (own venv), run by wordlist.py
  nakdan-requirements.txt      pinned venv requirements for nakdan.py
  script.toml                  optional: how to read the script, printed before the word pages (tools/pdf.py)
korean/ …                      same shape, plus:
  corpus.py                    reads the OpenSubtitles release (wordlist.py read_corpus hook)
  kiwi.py                      splits lines into forms and registers with the Kiwi analyzer
  script.toml                  optional: "Reading Korean", printed before the word pages (tools/pdf.py)
  sounds.toml                  optional: sound-change rules, a "Sound" box each on the first entry
                               up to `detect_until` that shows the rule (tools/pdf.py, schema `Sounds`)
  sounds.py                    the rules' detectors, by spelling (wordlist.py sound_rules hook)
```

Course repo (TowerOfLLM-German), outputs at the root:

```
json/
  words.json                   word forms in learning order
  grammar.json                 grammar concepts, each with the entry that introduces it
  verbs.json                   the 20 most common verbs, fully conjugated (PDF appendix; optional, Korean has none)
  entries/00001 ich.json       one file per word form
  timings/00001 ich.json       what each line of the entry's mp3 says and when (optional per course)
audio/00001 ich.mp3            one file per entry, same stem as its JSON
first 250 german words.pdf     one per [[books]] entry, exactly 250 words each: filename = `file` + .pdf
README.md, LICENSE             learner-facing; CC BY 4.0
THANKS.md                      contributors and their sentence counts (tools.contrib; never hand-edited)
CONTRIBUTING.md                how readers send sentences (mail address, TOML); GitHub only, never in the PDF
```

Reader suggestions collect on a long-lived `contributions` branch of the
course repo and are merged into `main` by `python -m tools.contrib release`
(see its docstring for the whole loop).

Tools that write outputs commit them in the course repo (`generate` once per
batch; `generate --no-commit` leaves its files uncommitted for trial runs) and,
with `--push`, rebase onto `origin/main` and push. Readers
(`checker`, `schema validate`, `audio.py status`) need no git.

Small language-specific code (spelling modernization, name/foreign-word
filters) goes in the hub's `<lang>/` next to `language.toml`. Shared logic
stays in `tools/`.

## Learning order vs. frequency rank

Words are taught in **learning order** (`order`), which is frequency order
with small changes so that early sentences can be formed. For example, `ich`
and `bin` are moved to the front so that "Ich bin." is possible at order 2.
Each word also records its `frequency_rank` (its position in the source
frequency list). `language.toml` `max_reorder` (50 for German) limits how far
a word may move: `|order − frequency_rank| ≤ max_reorder`. The exception is
the forms listed in `language.toml` `reorder_exempt`, which may move earlier
without limit. Each language decides its own list: German exempts `ja` and
`nein`; French and Korean exempt none (`reorder_exempt = []`); Hebrew exempts `כֵּן` and `לֹא`; Spanish exempts `sí`.

The reorders live in `<lang>/order.txt`, a short, reviewable list of forms in
learning order (with `@N` to jump to position N), applied by
`python -m tools.frequency <lang> --repo <course repo>`. Positions it does not list are filled in
frequency order. Do not hand-edit `words.json`.

`order` drives the filenames. **The learning order must be final before
content and audio are generated.** Reordering later means renaming every
entry and mp3 after the moved word and rechecking the known-words rule. The
reordering itself is done by the word-list tickets.

## Filenames

- The stem is `<order, zero-padded to 5 digits> <form>`, e.g. `00002 bin`,
  `00016 für`. JSON and mp3 use the same stem (`schema.stem()`).
- Umlauts and ß are kept as UTF-8. Filenames and all text are **NFC**
  (composed characters), and the validator rejects anything else. This matters
  on macOS, which can hand back NFD names.
- The order prefix makes names unique, even on case-insensitive filesystems
  (`Sie` vs `sie`).

## Word forms, case, spelling

The `form` field holds a word form exactly as it is taught. Following the
frequency-list ticket, sentence-initial capitals are folded to lowercase. A
capitalized form stays capitalized only when it is really a noun, so `Essen`
and `essen` can be two different words. The schema stores whatever form it is
given; the frequency-list ticket owns the folding rule. Spelling and grammar
follow each language's modern standard: German uses the reformed spelling
(1996/2006), French the 1990 rectified spelling (`french/spelling.txt`,
enforced by `STRICT_SPELLING` in `french/wordlist.py`). Hebrew forms carry
niqqud in plene spelling (ktiv male): the unpointed corpus letters plus
points, so a form without its niqqud is what a reader sees unpointed
(`hebrew/wordlist.py`). Prefixes (ו ה ב ל מ כ ש) are forms of their own.
Hebrew sentences are fully pointed too. The checker splits their prefixes
against the word list and matches tokens without cantillation or meteg, with
qamats qatan read as qamats (`כָּל` = `כׇּל`). The nakdan points each
generated sentence again, and any word it points differently is flagged in
`review`.

Every inflected form is its own entry (`bin`, `ist`, `war`).

## Entry (`json/entries/NNNNN <form>.json`)

| field | meaning |
|---|---|
| `schema_version` | currently `1` |
| `language` | ISO 639-1, must match `language.toml` `code` |
| `order`, `form` | must match `words.json` and the filename |
| `translit` | optional romanization of `form`, for a script a learner can't read yet (Hebrew); headword only, never on sentences |
| `base` | primary lemma (what `words.json` shows) |
| `translation` | headline English translation for the page header |
| `meanings[]` | one or more, in teaching order |
| `notes` | optional free text, allowed on every object; never rendered |

**Meaning:** `gloss` (short English), `base` (lemma for *this* meaning),
`pos` (UPOS tag: NOUN, VERB, AUX, DET, PRON, …), optional `morph`
(free-text morphology, e.g. "simple past, 1st/3rd person singular"), and
`sentences[]`. Base and POS are stored per meaning so that homographs fit in
one entry: `sein` = "to be" (VERB, base `sein`) and "his" (DET, base `sein`);
`die` = article and relative pronoun.

**Sentence limits:** the generator writes at most **10 per meaning**
(`MAX_SENTENCES_PER_MEANING`), fewer when the known vocabulary doesn't allow
more; entries with several meanings are longer than others. This is a
generator policy, not a data rule: the validator does not enforce it, so
reader contributions may take a meaning past 10 (owner, 2026-12-09).

**Sentence:** `text` (target language), `en` (English), and `grammar_notes[]`
(ids of grammar concepts this sentence *introduces*), plus optional `review`:
the automatic reviewer's comment, which the PDF prints after the sentence
(unlike `notes`), and optional `contributor`: the name of the reader who
suggested the sentence, only if they want credit (`THANKS.md` counts these).
A contributed sentence is otherwise like any other; its `en` is ours, and the
contributor's own English, if given, is kept in `notes` as
`contributor's English: ...`. Grammar examples take the same optional `review`. The keys are fixed
(`text`/`en`), not language codes, so the same code reads every language.

**Register.** A language whose `language.toml` lists `registers` (Korean:
`["casual", "polite"]`) marks every sentence with one of them, as
`"register": "polite"`. The same field is required on grammar examples and on
the example sentences in `verbs.json`. The validator rejects a missing or
unlisted value, and rejects the field in a language without `registers`
(German, French, Hebrew), where it is simply left out.

**Ahead sentences.** Some meanings can't be shown with the known words (an
article before any noun is taught). Such a meaning gets 1–2 sentences marked
`"ahead": true` (written by the ahead pass in `tools/generate.py`). They may
use any form in `words.json`, including later ones, and must use at least one;
the PDF prints the borrowed forms with their learning numbers under the
sentence. An ahead sentence introduces no grammar (`grammar_notes` empty).
`ahead` is omitted when false. The generator writes 1–2 ahead sentences only
for a meaning with no regular sentence (`MAX_AHEAD_PER_MEANING`); a reader
contribution that borrows 1–2 later forms is ahead too, next to regular
sentences. Both are generator/contribution policies, not validator rules.

Early entries may have zero sentences (order 1 has no prior vocabulary).

## Word list (`json/words.json`)

Has `schema_version`, `language`, `source`, and `words[]`. Each item in
`words[]` has `order`, `form`, `frequency_rank`, `count` and `base`. The
validator checks that:

- orders are contiguous from 1 in array order;
- forms are unique, and `frequency_rank` values are unique;
- `|order − frequency_rank| ≤ max_reorder`, except that `reorder_exempt`
  forms may be any distance earlier.

An item may also have `register`, for a form that carries one by itself
(Korean `있어요` is polite, `있어` casual); it is left out when the form is
neutral or ambiguous, and must be one of `language.toml` `registers`.

`base` may be `null` while the list is being built, or when the form's
meanings have different lemmas (`sie`). When `base` is set, it must equal the
entry's `base`.

## Grammar (`json/grammar.json`)

Has `schema_version`, `language`, and `concepts[]`. Each concept has:

- `id`: dotted lowercase, e.g. `verb.sein.praeteritum`
- `title`
- `explanation`: English, shown in the PDF on first use
- `first_entry`: the order of the entry that introduces the concept
- `related[]`: ids of other concepts
- `examples[]`: sentences that use the concept, each `{text, en, review?, notes?}`.
  The target is 3. Use fewer when the vocabulary up to `first_entry` can't
  support 3 natural sentences. Examples may only use forms with
  order ≤ `first_entry`.

The explanation text lives only here. A sentence just lists the id. The
validator checks that:

- every id used in a sentence exists in `grammar.json`;
- each concept is introduced in exactly one sentence, and that sentence is in
  the entry at `first_entry` (this is checked once that entry exists);
- every id in `related` exists;
- `examples` has at most 3 items, each with non-empty `text`/`en`.

The validator does **not** check *semantic* first use, such as whether
`Präteritum` really appeared earlier without a note. It also skips the
known-words rule, both for entry sentences and for grammar examples. These
belong to the sentence checker (`tools/checker.py`).

## Verbs (`json/verbs.json`)

Source data for the PDF appendix. Has `schema_version`, `language`, and
`verbs[]`: the 20 most common verbs, sorted by `total_count` descending.
`total_count` is the summed `count` of all the verb's forms in `words.json`,
grouped by `base` (`bin` + `ist` + `war` + … → `sein`; `suis` + `est` + … →
`être`). Count only forms whose entry has a VERB/AUX meaning with that base,
so possessive `sein` is not counted; a form shared with a non-verb word or
another verb is counted in part (`count_splits`). How the bases are found is
in `tools/verbs.py` and each file's `notes`.

Each verb has:

- `base` (infinitive), `translation` ("to be"), `total_count`
- `tenses[]`: each item is `{tense, label, forms, examples?}`. `tense` is a
  lowercase ASCII id and `label` the table heading; both come from the
  language's `VERBS` hook in `<lang>/wordlist.py`:
  - German: `praesens`, `praeteritum`, `perfekt`, `plusquamperfekt`,
    `futur_i`, `futur_ii`, `konjunktiv_i`, `konjunktiv_ii`, `imperativ`.
  - French: `present`, `imparfait`, `passe_compose`, `plus_que_parfait`,
    `passe_simple`, `futur_simple`, `futur_anterieur`,
    `conditionnel_present`, `subjonctif_present`, `imperatif`.

  `forms` maps person/number labels to forms, in display order (`"ich":
  "bin"`, …; the German imperative has only `du`/`ihr`/`Sie`, the French one
  `tu`/`nous`/`vous`). A person or the imperative is omitted where the verb
  has none (modal imperatives; French `falloir` has only `il/elle/on`).
  Tense ids and person labels are data, so other languages use their own
  without schema changes. Compound tenses store the full phrase
  (`"bin gewesen"`, `"suis allé(e)"`). Forms carry no subject pronoun, except
  in French: an elided je (`"j'ai"`) and the subjonctif's que + pronoun
  (`"que je sois"`, `"qu'il soit"`); être compounds mark agreement as
  `allé(e)`, `allé(e)s`, `allé(e)(s)`. `examples` maps a person label to one minimal sentence
  using that form, `{text, en, notes?}`, printed beside it. Verb examples
  carry no `review`: `tools/verbs.py` acts on every reviewer flag (fixes the
  example or drops the flag) and the PDF never prints one in the appendix.
- `participles`: e.g. `{"present": "seiend", "past": "gewesen"}`
- `count_splits` (optional): forms whose `count` is shared with non-verb
  meanings (possessive `sein`, `meine` = "my" vs. `meinen`) or with another
  verb. Each is `{form, count, verb_share, notes?}`: `count` is the form's full
  count in `words.json`, `verb_share` (strictly between 0 and 1) the
  model-estimated share that belongs to this verb, and only
  `round(count * verb_share)` goes into `total_count`. Data only: the PDF does
  not print it.

Top-level `persons` maps every person label used in `forms` to English
(`"ich": "I"`, `"sie/Sie": "they / you (formal)"`, `"il/elle/on": "he / she /
it / one"`); the PDF prints it under the label.

The validator checks structure (unique verbs, unique tense ids per verb,
non-empty NFC forms), the sort order, that each `base` occurs in
`words.json` (as a form, or as a `base`) or as an entry meaning's `base`,
that `count_splits` counts match `words.json` and shares are in (0, 1), that every person label is in `persons` (when given) and that
`examples` only uses persons of its tense. It does not recompute
`total_count`. Verb tables and their examples are exempt from the known-words
rule.

## Line timings (`json/timings/NNNNN <form>.json`)

For apps that highlight the line being spoken or play one sentence on tap. One
file per mp3, same stem. An mp3 holds 1 + 2n lines: the headword, then each
sentence in the target language followed by its English translation (n =
sentences over all meanings).

```json
{
 "schema_version": 2,
 "language": "de",
 "order": 22,
 "audio": "00022 was.mp3",
 "audio_sha256": "<sha256 of the mp3 bytes>",
 "duration": 33.15,
 "method": "silence",
 "lines": [
  {"kind": "head", "start": 0.0, "end": 0.39, "text": "was"},
  {"kind": "target", "sentence": 0, "start": 1.94, "end": 2.84, "text": "Was ist das?"},
  {"kind": "en", "sentence": 0, "start": 3.55, "end": 4.22, "text": "What is that?"}
 ]
}
```

- `start` / `end`: speech onset and offset in seconds on the mp3's timeline
  (as ffmpeg and browsers decode it, encoder delay removed), 3 decimals.
  A player that ignores the LAME header plays about 46 ms late.
- `sentence`: 0-based across all meanings, in entry order.
- `text`: the entry string the line was recorded from, in NFC: the entry's `form`
  for `head`, the sentence's `text` for `target`, its `en` for `en`. It is the
  **raw** string, not the spoken one: outside German the audio leaves out
  parenthesised remarks (`"Are you (plural) here?"` is spoken "Are you here?"),
  but `text` keeps them, so compare it with the entry as it is.
- A `text` that differs from the entry means the entry was edited, or its
  sentences reordered, after the mp3 was recorded: don't highlight from that
  file. Any difference counts, also in a remark that is not spoken. The remedy is
  always to re-record the entry (`audio.py run --entries N --redo`), never to
  refresh the text alone.
- `lines`: exactly 1 + 2n, in playback order, sorted, no overlaps, inside
  `duration`. Each line object sits on one line of the file, so a diff shows what moved.
- `method`: `"generator"` when `tools/audio.py` recorded the mp3 (exact clip
  lengths), `"silence"` when `tools/timings.py` derived them from an existing
  mp3 (silences aligned to the text, each line checked by Whisper).
- `audio_sha256` ties the file to one recording. A re-recorded mp3 needs new
  timings (`audio.py` writes them; `timings.py run` for an older mp3), and a
  stale hash is an error for consumers.
- The validator (`schema.check_timings`) accepts a course without
  `json/timings/`. Once a course has it, every mp3 needs a timings file with a
  matching hash and matching texts, and every timings file its mp3. Only on a
  `contributions` branch does `tools/contrib.py` skip this, until the release
  re-records the changed entries.
- `schema_version` is the timings' own (`TIMINGS_SCHEMA_VERSION`); the other JSON
  files have theirs. Version 1 had no `text`.

## Example

`docs/example/german/` is an **illustrative** set, not real data:
`language.toml` (copy of German's), `words.json` with invented counts and
ranks showing a reorder (`ich`, `bin` first), entries `00001 ich` (zero
sentences), `00002 bin` (one sentence) and `00015 war` (six sentences, two
grammar introductions), a matching `grammar.json` with examples, and
`verbs.json` with `sein` fully conjugated. The tests use it as their fixture.
The real `json/words.json` is in TowerOfLLM-German, built by
`python -m tools.frequency german --repo ../TowerOfLLM-German` (method in its
`notes` and in the `tools/frequency.py` docstring).
