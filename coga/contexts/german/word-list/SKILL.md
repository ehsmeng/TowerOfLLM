---
name: german/word-list
description: Owner decisions, known gaps and growth/porting rules behind the ranked German word-form list (json/words.json in TowerOfLLM-German) and its learning order.
---

# German word list

`json/words.json` in the course repo (TowerOfLLM-German) orders the whole course: every entry, grammar concept
and mp3 is keyed by its learning `order`. How the list is built is in the
module docstring of `tools/frequency.py` and the hooks in `german/wordlist.py`;
the file shape and the `order.txt` / `max_reorder` / `reorder_exempt` rules
are in `docs/format.md`. This topic keeps the decisions and limits those files
do not explain.

## Changing the list

- **The list is final (owner, 2026-12-13, every language):** `words.json`
  never changes, and neither does the learning order (`german/order.txt`)
  unless the owner explicitly says so. Never rebuild, reorder or commit either
  as part of other work.
- How it was built, for a list not yet signed off: exclusions go in
  `<lang>/names.txt`, reorders in `<lang>/order.txt` (inputs stay in the hub),
  never by hand in `words.json`; then
  `python -m tools.frequency <lang> --repo <course repo>` writes and commits
  `json/words.json` there. It uses the cached export; `--refresh`, or a
  fresh clone without a cache, downloads a new one, and the counts change
  because Tatoeba's export changes daily.
- Don't run it for German even to look: the cached export is newer than the
  one the published list was built from, so the result differs at most
  positions, and it overwrites `words.json`.
- The learning order was signed off by the owner on 2026-11-27, and content,
  grammar and audio for 1–1,000 depend on it: a moved position means renaming
  entries and mp3s and re-running the checker.
- `german/names.txt` `person` names also feed the content generator's random
  cast (`tools/generate.py`), so adding a person name there changes
  generation too.

## Owner decisions (2026-11-26/27)

- Source is Tatoeba (counts only), not Der Zauberberg as first planned.
- Count word forms, not lemmas; `base` stays null in `words.json`.
- `words.json` holds the top `word_count` (5,000) forms, not every candidate;
  no +50 margin past the cut-off (enough forms below 5,000 to reorder with).
- Countries are kept as vocabulary (category `country`); persons, cities,
  planets, brands are excluded. Dual-use words that are also common nouns
  (Gott, Koch, Bauer, Rose, Ernst, Bach, Weiß, Fischer) are kept; `Mark` and
  `Jesus` are excluded.
- `Sie`/`sie` and similar pairs are split by their mid-sentence ratio, even
  though sentence-initial `Sie` may skew formal/3rd person. Accepted.
- Old ß spelling is common in Tatoeba (`daß` ~8.6k vs `dass` ~40k), so
  `modernize` maps a hand-checked list; no rule can decide it (`Fuß` stays,
  `Buße` ≠ `Busse`). Swiss/typo `ss` spellings are deliberately not mapped.
- Ties are alphabetical, never export order (the export changes daily).
- The opening order (first 56 positions in `order.txt`) was chosen so early
  sentences work ("Ich bin hier.", "Das ist ein …"); after that, frequency
  order. Pinning more than 56 was judged to add little. `ja`/`nein` are
  `reorder_exempt` for German. Exemptions are decided per language: French
  has none (see `french/word-list`).

## Known gaps

- No automatic filter for abbreviations/units (`Dr`, `ca`, `km`) or foreign
  fragments (`de`): they were caught by hand in review and listed in
  `names.txt` as `other`/`foreign`. Suggested follow-ups (not built): a
  stoplist of common abbreviations, or flagging short lowercase forms; flag
  forms whose sentences are mostly another language. Unowned so far.
- Names are screened only down to rank ~5,800 (see the header of
  `names.txt`). If the owner ever decides to raise `word_count` (e.g. to
  10,000), screen the capitalized forms below that and extend `names.txt`
  first — owner condition.

## Porting to another language

The procedure is in `course/new-language`. From German, keep the rule that
genitive-s auto-exclusion applies only to capitalized excluded forms
(otherwise excluding `de` would also drop `des`), or its equivalent for the
new language.
