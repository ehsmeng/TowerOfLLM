---
name: hebrew/content-generation
description: Hebrew hooks, niqqud review loop, translit style, prefix-split limits and cost for generating and repairing Hebrew course content with tools.generate and tools.repair.
---

# Hebrew content generation

Shared setup (API key, model and effort, reviewer limits, learning-order and
known-words rules, resumable runs, the repair order grain → flags → audit →
notes) is in `german/content-generation`; it applies to Hebrew unless this
page says otherwise. The word list, the cast and places, `names.txt`, the
prefix vowel rule and its exemptions, and the nakdan model pins are in
`hebrew/word-list`; this page does not repeat them. Commands:

    python -m tools.generate hebrew --repo ../TowerOfLLM-Hebrew --from 101 --to 200 --model claude-opus-5-5
    python -m tools.repair flags hebrew --repo ../TowerOfLLM-Hebrew --from 101 --to 200
    python -m tools.checker hebrew --repo ../TowerOfLLM-Hebrew
    python -m tools.schema validate hebrew --repo ../TowerOfLLM-Hebrew

## Hooks

All Hebrew behaviour sits in optional hooks in `hebrew/wordlist.py`. German
and French define none of them, so their prompts and request schemas are
unchanged (prompt hashes checked 2026-12-10).

- `bind_words`: called by `Vocabulary.for_language` with the word-list forms.
  It keeps module-level state (`_FORMS`), so use one word list per process.
  Without it (the corpus build) nothing is split against the lexicon.
- `split_clitics`, `modernize`, `check_text` (Latin letters, an unpointed
  word, a name outside the cast), `normalize_text` (NFC, no cantillation,
  meteg or bidi controls, ASCII geresh/gershayim, single spaces).
- `review_texts` + `check_ready`: the niqqud review (below).
- `PROMPT` (Hebrew rule text for the shared prompt keys, incl.
  `extra_rules` and `review_rules`), `TRANSLIT` (system prompt for the
  translit call) and `check_translit`.
- Tool side, in `tools.generate`: `lang_ready` (calls `check_ready`),
  `lang_review` (calls `review_texts`, appends to `review`), `fill_translit`
  and `backfill_translit`. `tools.repair` imports `lang_ready` and
  `lang_review`.
- Matching key (`form_key`): NFC, cantillation and meteg removed, qamats
  qatan counted as qamats (כָּל = כׇּל), Hebrew geresh as ASCII.

## Niqqud review loop

- The model's pointing is never trusted alone. `review_texts` points every
  new sentence and grammar example again with the nakdan (`preprocess`,
  cached under `cache/hebrew-nakdan/`) and `niqqud_diffs` compares word by
  word under `form_key`. Each disagreement becomes a `review` comment
  ("Niqqud: the nakdan points …"), a flag, not a violation, so a wrong
  nakdan can be overruled.
- In generate it runs after the reviewer. In repair it runs on every
  rewrite: flags fixes, audit additions, notes examples, grain merges. A
  rewrite the nakdan disagrees with is reported under `re-flagged`; run
  `repair flags` again until no flags are left (1-100 needed two passes).
- The nakdan is often wrong on unpointed-ambiguous text: רוֹצֶה/רוֹצָה after
  אֲנִי, אַתְּ/אֶת, לְךָ/לֵךְ, נִרְאֶה/נִרְאָה, שָׁם/שֵׁם, עִם/עַם. Reject those. On
  1-100 the repair model rejected them and fixed the 2 real errors
  (בְּרַכֶּבֶת → בָּרַכֶּבֶת, כְּעֵת).
- `review_texts` runs only on new output. Numbers on 1-100 (2026-12-10),
  each counting something different:
  - First `repair flags` pass: fix 29, drop 2, reject 15 (decisions on
    flagged texts). The second pass rejected 2 flags on audit additions.
  - Rerun of `niqqud_diffs` over all 1,129 texts (917 sentences + 212
    grammar examples) at implement time: 20 flags, most likely taken during
    the dropped prefix-before-name experiment (15 + 5; inferred, not
    reproduced).
  - Same rerun in the owner-review brief, names skipped: 15 flagged texts,
    one word each (13 distinct sentences; 2 grammar examples repeat them).
    All 15 are nakdan errors; the owner kept them as written (2026-12-10).
  - After the cast switch, over 1,127 texts: 21 = the 15 kept + 6 new of
    the same classes (incl. כְּבַיִת → כַּבַּיִת, "like a home" is
    indefinite). Reviewed by hand, not through `repair flags`.
- Cast names are skipped in the comparison (`_is_name`), prefixes included:
  foreign names had no standard pointing (24 of 26 pilot flags were names).
  Comparing the prefix before a name was tried and dropped (owner,
  2026-12-10): its 5 new flags were all nakdan errors (לָטוֹנִי, מְמָּארִי,
  לַסְמִי). A word spelled like a cast name passes as the name. The cast
  itself: `hebrew/word-list`.
- `check_ready`, via `lang_ready`, runs in generate (`run`,
  `run_fill_ahead`) and in repair `main` before any API call, so a missing
  nakdan stops the run before credit is spent. It needs the nakdan venv
  (`cache/nakdan-venv`, or `HEBREW_NAKDAN_PYTHON`) even when every text is
  already in the nakdan cache.

## Transliteration

- One per headword (`Entry.translit`), not per sentence. `fill_translit`
  fills it with a separate small call per batch, not through the generation
  schema, so the German and French request schemas stay identical.
  `backfill_translit` fills kept entries that lack one (on a rerun of the
  range), without regenerating them. A translit that fails after the
  retries is dropped and reported; rerun the range to fill it.
- Style (owner, 2026-12-10): modern Israeli; kh for ח and soft כ, ts for צ;
  ' only for a glottal stop between vowels; a prefix form ends in a hyphen
  (ha-, be-); lowercase; stress marked with an acute accent on every word of
  two or more syllables (aní, éfo, ha-yóm). Full rules: `TRANSLIT`.
- `check_translit` enforces the letters and the stress rule: each vowel
  letter counts as a syllable, except an unaccented i-diphthong before a
  consonant or the word's end (beit, kdei); rúakh is two syllables.

## Prefix split

- `split_clitics` (lexicon-first, via `bind_words`): a whole known form or
  cast name wins; otherwise peel a prefix from `PREFIXES` (ו ה ב ל מ כ ש,
  or כש מש לכש בש לש), point the stem as it stands alone (`_stem`) and
  repeat on it.
- `PREFIX_VOWELS` limits each prefix letter to vowels it can take; the b+
  next-letter rule (`_fits_next`) then rejects legal-but-wrong vowels
  (הָבַּיִת, בִּבַּיִת). Rule and exemptions: `hebrew/word-list`.
- Remaining exposure: a wrong vowel on a known stem that the rules allow
  (patach is free, so a missing article dagesh passes; qamats on ו is free;
  מ and ש have no next-letter check; a prefix before a cast name skips
  it), and a word outside the 5,000 forms, which fails as unknown.
- Whole forms are never prefix + stem: כָּזֶה (#291), כַּיּוֹם (#3853),
  כְּכׇל (#2601). A sentence using one before its rank fails the known-words
  rule and is dropped (11 sentences in entry 60 כְּ on 1-100). A gloss must
  not teach the split ("כָּזֶה = כְּ + זֶה"). Everyday "like" is כְּמוֹ
  (#118). Entry 60 was fixed in hebrew/switch-to-the-israeli-cast.

## Cost

1-100 (Opus 5.5, 2026-12-10; prices drift): about $10.9 including repair,
about $1.1 per 10 words (French ~$0.48).

| Pass | Cost | Result |
|---|---|---|
| generate 1-10 (pilot) | $0.65 | |
| generate 11-100 | $7.69 | |
| repair grain | $0.42 | nothing to apply |
| repair flags | $0.94 | fix 29, drop 2, reject 15 |
| repair audit | $0.75 | 20 audited, 8 additions |
| repair flags again | $0.05 | 2 rejected |
| repair notes | $0.39 | fix 5 |

Result: 100 entries, 917 sentences (25 ahead), 73 concepts, translit on all
100, no review comments and no REVIEW notes left.

101-200 (Opus 5.5, 2026-12-14): $10.62 in all, the same per word as 1-100.

| Pass | Cost | Result |
|---|---|---|
| generate 101-200 | $8.27 | 0 dropped |
| repair grain | $0.42 | 60 concepts, nothing to apply |
| repair flags | $0.79 | fix 16, reject 25, 1 re-flagged |
| repair flags again | $0.02 | 1 rejected |
| repair audit | $0.74 | 14 additions (5 new meanings) |
| repair notes | $0.38 | fix 4 |

Result: 100 entries, 1,013 sentences (5 ahead), 60 concepts (178 examples),
translit on all 100. Book 1-200: 1,928 sentences (28 ahead), 133 concepts.
Niqqud rerun over 101-200: 26 flagged texts (21 sentences + 5 examples),
all the known nakdan classes above (רוֹצֶה/רוֹצָה ×13, plus definiteness
guesses such as לַמְּכוֹנִית, לִילָדִים) except one real inconsistency: entry
120 wrote הַיְלָדִים without the article dagesh, fixed by hand to הַיְּלָדִים
as everywhere else (owner, 2026-12-14).

201-250 (Opus 5.5, 2026-12-19, owner asked for 50 more): $6.40 in all, a
little cheaper per word than 1-200.

| Pass | Cost | Result |
|---|---|---|
| generate 201-250 | $4.60 | 0 dropped |
| repair grain | $0.40 | 38 concepts, nothing to apply |
| repair flags | $0.59 | fix 9, reject 11, 1 re-flagged |
| repair flags again | $0.02 | 1 rejected |
| repair audit | $0.43 | 4 audited, 0 additions |
| repair notes | $0.36 | fix 3 |

Result: 50 entries, 487 sentences (1 ahead), 38 concepts (111 examples),
translit on all 50. Book 1-250: 2,415 sentences (29 ahead), 171 concepts.
The agent read every sentence; no hand edits. Niqqud rerun over 598 texts:
11 flagged, all nakdan errors of the known classes (רוֹצֶה/רוֹצָה ×4, and
article or dagesh guesses such as בַּתְאוּנָה, לִילָדִים, בַּעֲבוֹדָה).

## Course repo practice

Commit locally and push only after the owner has reviewed the range (1-100:
pushed 2026-12-10 after review, HEAD 6301f06; the cast switch followed as
238fc67. 101-200: pushed 2026-12-14 after review, a0314d1. 201-250:
pushed 2026-12-19 after review, 9d3852e; audio e62912b).

## Book and verb appendix

- Book 1 is "The First 250 Hebrew Words" (`[[books]]` id `1-250`, owner,
  2026-12-19); it replaced the 1-200 PDF, which had replaced the 1-100 one.
- The verb appendix prints the top 20 verbs by corpus count, independent of
  the book range, so it was not regenerated for 101-200. עָזַר (143 לַעֲזוֹר)
  is taught but not in the appendix; the owner chose to leave it
  (2026-12-14).

## Open (2026-12-19)

- Nothing open for 1-250 but the owner's listen to the 201-250 fallback
  lines (`course/audio`). A 1,000-word book needs the owner's call on the
  spelling variants below rank 1,000 first (`hebrew/word-list`, Known gaps).
