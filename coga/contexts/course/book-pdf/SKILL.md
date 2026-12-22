---
name: course/book-pdf
description: Owner decisions for the course book PDF (tools/pdf.py + tools/book.typ) — what is fixed, what was declined and why, and the measured build scale.
---

# Course book PDF

Usage and what gets printed: the module docstring of `tools/pdf.py`. Books
are `[[books]]` in the hub's `<lang>/language.toml` (id, title, file, first,
last), so another book (e.g. words 1,001–1,250) or another language needs
config, not code. Without `--book` every book of the language is rendered. The data is read from the course repo given as `--repo`
(`python -m tools.pdf german --repo ../TowerOfLLM-German`), and the PDF is
written to and committed at that repo's root (`--push` to publish); pilots
(`--to`) and `--out` files are not committed. This topic keeps the owner decisions the code does not explain.

## Every book has exactly 250 words (owner, 2026-12-22)

- A general rule for every language: each PDF covers exactly 250 words
  (`BOOK_WORDS` in `tools/schema.py`; `schema validate` rejects anything else;
  `--to` pilots are exempt). German and French, one 1–1,000 book until then,
  are four books each: ids `1-250`, `251-500`, `501-750`, `751-1000`. A course
  grows by whole books of 250.
- Names: book 1 is "The First 250 German Words" (`first 250 german words.pdf`),
  later ones "German Words 251–500" (`german words 251-500.pdf`).
- The verb appendix (the same 20 verbs, about 80 pages) is in every book, so
  each stands alone. Declined: in book 1 only.
- Grammar § numbers run through the whole course, so German book 2 starts at
  §162, and "see also" lines can point into another book. Page numbers restart.
- "How to use this book" in a later book says which earlier words it assumes
  (`LATER` in `book.typ`).
- Sections below that say "the 1–1,000 book" predate the split.

## Decided by the owner (2026-11-28; ask before changing)

- Toolchain: Typst (pip `typst`, no system dependencies), chosen over
  LaTeX, HTML→PDF and ReportLab for typography and scale. Python builds a
  JSON book model; `tools/book.typ` lays it out and stays language-neutral.
- One word per page, always. Declined: two short words per page, although
  most words fill less than half a page.
- Keep every fine-grained grammar concept; print each once, on the page of
  its `first_entry`. Merging is done in the data (see `german/content-generation`),
  not in the PDF; the code hook if that changes is `in_range` in
  `build_model`.
- German words inside English explanations are not italicised. Declined
  because it would need markup in `grammar.json`.
- Reviewer remarks are labelled "NOTE" (the owner found "REVIEWER"
  confusing). `pdf.py` still prints any `review` text and `REVIEW` flag in
  `notes`, but the owner's later policy is that the data carries none; the
  verb appendix never prints reviews.
- A meaning the known words can't show gets `ahead` sentences (not a
  "no sentences yet" line), printed with a NOTE listing the borrowed words
  and their numbers.
- The verb appendix shows the German pronouns with English, one column:
  person | form | example sentence over its smaller italic translation.
  Long forms are not hyphenated.
- Indexes and cross-references use word numbers, not page numbers, so they
  survive layout changes.
- Fonts (EB Garamond, Source Sans 3; OFL) are vendored in `fonts/`, since
  the project is open source.
- The colophon names the model and says the sentences were checked by
  program; the owner approved publishing that wording.

## French typography and language-neutral front matter (owner, 2026-12-06)

- Spacing: the data keeps a plain space before `? ! : ;` and inside `« »`;
  the book model makes it non-breaking through the language hook
  `typeset_text` in `<lang>/wordlist.py` (German has none). Mixed widths, as
  in French printing: narrow no-break space (U+202F) before `? ! ;`, no-break
  space (U+00A0) before `:` and inside `« »`. Declined: narrow throughout.
- The hook runs on sentences, examples, concept titles and explanations
  (explanations quote French sentences), never on translations or glosses.
- EB Garamond has no U+202F glyph; Typst takes that space from Source Sans 3
  by font fallback. It is blank, so only its width differs.
- Word forms get typographic apostrophes like everything else (`j’ai`,
  `aujourd’hui`): `form`, `base` and participles are in `SMART_KEYS`.
- The legend's sample borrowed-words note is the first real one in the book,
  and the ochre reviewer paragraph and the colophon's "remarks are printed,
  marked NOTE" clause appear only when the book has reviewer notes; otherwise
  the colophon says "what it flagged was corrected or checked and left as is"
  (owner's wording; it covers flags that were rejected rather than fixed). The
  template computes both from the model, so this applies to German too at its
  next render (the committed German PDF still has `Beispiel (1234)`).
- Verb appendix: the person column is 27.5 mm (was 25 mm), so "you
  (informal, one person)" fits on one line and three tense tables fit on a
  page (French 1,196 → 1,176 pages), at the cost of a 2.5 mm narrower example
  column. The gap between the verb name and its participles line was widened
  too (the descenders nearly touched). Both are in the shared template, so
  the German book changes at its next render (1,142 → 1,140 pages); the
  committed German PDF still has the old layout.

## Right-to-left books (owner, 2026-12-11)

- Direction is the `DIRECTION` hook in `<lang>/wordlist.py` (default
  `"ltr"`); `build_model` puts `language.dir` in the model only when it is
  `"rtl"`, and an entry's `translit` only when set, so LTR models stay
  byte-identical.
- The book frame stays an English LTR book (left binding, number left of the
  headword, English headings and indexes). Declined: mirroring the whole book.
- Target | English pairs and the verb tables mirror for RTL: target text flush
  with the right margin, English flush left (verb tables: sentence | form |
  person, all right-aligned). Declined: Hebrew in the left column.
- `translit` prints under the headword before the translation (`aní · I`),
  for any language whose entries have one.
- A right-to-left phrase inside English text (glosses, morph, explanations,
  plain strings in the data) is boxed by a show rule, so digits and `+` next
  to it don't join its run. Spaces and `...` keep words in one phrase; `, / =
  +` split phrases, so a Hebrew list in English reads left to right. A Hebrew
  sentence quoted with an internal comma (`מִי שֶׁרוֹצֶה, יָכוֹל`) therefore
  shows its two halves left to right; fixing that would need markup in the
  data. The box cannot wrap: accepted (owner, 2026-12-11), since book 1's
  longest quoted phrase is 6 words, about a third of a line. Boxing each word
  instead would reverse the word order; a phrase long enough to overflow
  needs a breakable isolation instead.
- Geresh and gershayim are written `'` / `"` in the data (`ג'ינס`, `צה"ל`);
  `smart_quotes` turns a quote between Hebrew-script characters into ׳ / ״,
  which keeps the word one phrase. A `translit` apostrophe (ayin, aleph) is
  always ’, never an opening quote.
- Fonts: Noto Serif Hebrew and Noto Sans Hebrew (OFL, vendored), listed after
  EB Garamond / Source Sans 3, so they supply only Hebrew letters and niqqud;
  punctuation in Hebrew lines stays EB Garamond. SBL Hebrew was rejected (not
  an open license). Dagesh, shin/sin dots and hataf vowels were checked by eye
  at 400 dpi.
- A Hebrew verb has no participles; its `participles.infinitive` prints as
  "infinitive <form>". Present cells written "a / b" (אֲנִי, אֲנַחְנוּ) fit
  the 31 mm form column on one line (longest: מְדַבְּרִים / מְדַבְּרוֹת).

- Hebrew word spaces are 150% of the font's (`RTL_SPACE` in `book.typ`:
  every right-to-left run, set with `target()` or boxed in an English line),
  so readers see where a pointed word ends (owner, 2026-12-13).
- "Reading Hebrew" (owner, 2026-12-13): an overview before the word pages,
  from the optional, hand-written `hebrew/script.toml` (schema `Script` in
  `tools/schema.py`): consonants with final forms, vowels, shva and the
  khataf vowels, vav and yod as vowels, and other cases (furtive patakh,
  final he, dagesh, geresh). Sounds are spelled as in the headword
  transliteration; an example that is a word in the book's range gets its
  number. It is four pages, not one: the owner asked for "a page", and
  legible tables need about four at this page size. A language without the
  file gets no `script` key in the model.
- Handwritten letters (owner, 2026-12-14): the consonant table has a second
  column with each letter in Hebrew cursive, set in Gveret Levin
  (AlefAlefAlef, OFL 1.1, vendored with `fonts/OFL-GveretLevin.txt`, credited
  in the colophon). Turned on per section by `handwriting = "<font family>"`
  in `script.toml`; each row then gets `hand`, the sign without combining
  marks (`handwritten()` in `tools/pdf.py`: dagesh and shin/sin dots are not
  written by hand). Pairs (כ ך) are parted by a fixed gap because the font's
  word space is too narrow. The owner finds it "a bit rough to read for a
  beginner" but chose it for its clean license (2026-12-14). Rejected: Ktav
  Yad CLM (Culmus), the neatest, but plain GPL-2 without the font-embedding
  exception (its author, Maxim Iorsh, could be asked to add it); Refoyl, no
  license in the file; Nachlaot, its file says "Converted from
  ...\DAVKA\NACHLAOT.TF1", "Copyright 1991, Atech Software" (a commercial
  font, despite Open Siddur listing it as GPL+FE); Dana Yad, no stated
  license and "not to be distributed"; Miri, Nehama, ShArpie and other OFL
  "handwriting" fonts are print style, not cursive.

## Korean (owner, 2026-12-13)

- Fonts: Noto Serif KR and Noto Sans KR (OFL), listed after EB Garamond /
  Source Sans 3 and the Hebrew fonts, so they supply only Hangul; credited in
  the colophon through `script-fonts`. The vendored copies are the noto-cjk
  `SubsetOTF/KR` files cut down further to Hangul only (jamo and syllables;
  no Hanja, Latin or kana) with fontTools `pyftsubset`, as noted in
  `fonts/OFL-Noto*KR.txt`: Serif Regular, Medium, SemiBold, Sans Regular,
  Medium, 15 MB in all. The owner chose to keep every weight over dropping
  Serif Medium (11 MB) or cutting to the 2,350 common syllables (3 MB; a rare
  syllable would print as a blank box with no warning). Typst picks Sans
  Medium for the semibold sans labels (title page, index initials).
- Line breaking: Typst with `lang: "ko"` breaks between any two Hangul
  syllables (Unicode line breaking). A show rule boxes every space-delimited
  run that contains Hangul, with its punctuation and particle hyphens, so lines
  break only at spaces. Checked by tool: with the rule, the full book's
  extracted text has no line ending mid-word (17 without it). A box cannot wrap;
  Korean words are short, so this is accepted.
- Register: `registers` in `language.toml` puts `language.registers` and each
  sentence's and grammar example's `register` in the model (other models
  unchanged). The first register (casual) is the default and unmarked; a polite
  sentence gets ` · polite` in grey after its English (owner picked this over a
  small-caps tag after the Korean on non-default or on all sentences). The
  how-to-use page explains it once, with the book's first polite sentence as its
  sample. The headword carries no mark: its translation already says
  "(polite)".
- No verb appendix: Korean has no `verbs.json`, and the book has no appendix
  (`appendix: null` in the model).
- The word index files a Hangul syllable under its initial consonant (ㄱ, ㄲ,
  ㄴ …), in the jamo order the sort key already gives.
- A headword in Hangul gets 0.7 em leading (0.5 for Latin) so the
  romanization line under it doesn't crowd it.
- "Reading Korean" (owner, 2026-12-13): the Hebrew overview mechanism, from
  `korean/script.toml`: syllable blocks, consonants (ㅇ silent or ng, ㄹ r or
  l), vowels (에 and 애 alike, the readings of 의). Letter sounds only; no
  per-letter boxes, since entries 2 and 4 alone bring 21 new letters. In a
  left-to-right book the overview's sign and example columns are flush left
  (Hebrew keeps them flush right).
- Sound boxes (owner, 2026-12-13): each sound-change rule in the optional
  `<lang>/sounds.toml` (schema `Sounds`) is a box like the grammar box,
  labelled SOUND, on the first entry up to `detect_until` (250 since 2026-12-21,
  was 50; a setting) whose
  headword or any sentence shows it. Placement is computed at every render by
  the `sound_rules(text)` hook (Korean: `korean/sounds.py`, by spelling,
  within one written word, no cross-word sandhi): no LLM, nothing stored in the
  entry JSON, so adding sentences only needs a re-render. The render prints
  each rule's entry and the rules that never showed. A rule spelling can't
  show takes `entry = N` (Korean: tensing after the -ㄹ modifier, 할 수, on #38
  수). The box prints a fixed example with its pronunciation and the word on
  its own page that shows the rule, romanized when that word is a course
  headword. Only entries with a box get a `sounds` key, so other book models
  are unchanged. The owner said this may be rolled back: it is one hub PR plus
  one Korean re-render.
- Data, not template: a meaning that can never have a sentence of its own goes
  in the form that carries it. Entry 14 는's present-modifier meaning (always
  written on a verb: 있는, 하는) was dropped; it is taught on 있는 (#72).

## Spanish (owner, 2026-12-15)

- ñ is a letter of its own after n in both indexes (antes, año, años):
  `INDEX_LETTERS = {"ñ": "n"}` in `spanish/wordlist.py`. Other accents still fold.
- No word is split at a line end in a sentence, a grammar example, a verb example
  or their translations (`HYPHENATE = False`): "ca-sa", "Ma-drid" and "Lon-don"
  are hard on a beginner. Explanations are justified and still hyphenate. German
  and French keep hyphenation; the owner was not asked about changing them.
- The verb tables' English person labels stay "you (informal, several)" and
  "they / you (formal, several)", although the example translations say "you all".
- Headword spacing, all Latin-script books: the tails of y, q and p overlapped the
  translation under the headword. It now has 1 em of leading (was 0.5), with the
  gap above the rule cut from 0.6 to 0.4 em. Less than 1 em still touches (qué /
  what); keeping the 0.6 em gap spills a Spanish page. Hebrew and Korean are
  unchanged. The committed German and French PDFs have the old spacing until their
  next render (1,142 and 1,176 pages with it).

## Verifying a template change (2026-12-06)

- "German unchanged" means: rebuild the German book model
  `cache/pdf/de-1-250.json` before and after the change and diff it
  (identical except `built`). `python -m unittest discover tools` overwrites
  that file with the 2-entry test fixture (`tools/test_pdf.py` calls
  `compile_pdf`, which writes `cache/pdf/<code>-<book id>.json`), so rebuild
  the German model after running the tests and before diffing.
- French text is set with Typst `lang: "fr"`. Elisions and hyphenated
  inversions (`a-t-il`, `est-ce`) were checked and do not break.
- "Other books unchanged" for `tools/book.typ`: render each book with `main` and
  with the branch (`--out`) and compare `pdftoppm -r 40 x.pdf | sha256sum`. Give
  `pdftoppm` no output name: `-` there writes page files into the current directory.
- Owner-accepted (2026-12-06): an ahead note may cite a word outside the book
  (French entry 1 cites `pleut (1181)`), as in German.

## Measured

German, four books (2026-12-22): 357, 346, 354, 344 pages; French: 378, 361,
353, 348; 3.7–4.3 MB each.
Full 1–1,000 book (2026-11-29): 1,142 pages, 11.8 MB, ~6 s, 0.8 GB peak RAM.
French 1–1,000 (2026-12-06): 1,176 pages, 12.5 MB, ~8 s; four pages per verb
(ten tenses), as for German.
Hebrew 1–100 (2026-12-11): 172 pages, ~1 s; 1–200 (2026-12-14): 286 pages, 4.1 MB, ~4 s.
Korean 1–100 (2026-12-13): 114 pages, 1.5 MB, ~4 s; with the overview and
sound boxes (2026-12-14): 120 pages, 1.6 MB, ~8 s; 1–250 (2026-12-21): 284 pages,
3.7 MB, 196 concepts, 10 of 11 Sound boxes (double-l never shows).
Spanish 1–200 (2026-12-15): 326 pages, 3.8 MB, ~3 s; 239 concepts, 20 verbs in
eight tenses.
Build time and size are not a constraint at this scale. The full PDF is
tracked in git in the course repo (TowerOfLLM-German, TowerOfLLM-French,
TowerOfLLM-Hebrew, TowerOfLLM-Korean, TowerOfLLM-Spanish), not in the hub.
