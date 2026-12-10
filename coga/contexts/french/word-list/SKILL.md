---
name: french/word-list
description: Owner decisions and known limits behind the ranked French word-form list (json/words.json in TowerOfLLM-French) and its learning order, where they differ from German.
---

# French word list

`json/words.json` in TowerOfLLM-French is built like the German list (see
`german/word-list` for the shared rules: never hand-edit, rebuild with
`python -m tools.frequency french --repo ../TowerOfLLM-French`, cached export,
signed-off order). The mechanism (elision folding, `l'` split, hyphen and
inversion splitting, number words, the 1990 map, `FOLD_LOWER`) is documented
in `french/wordlist.py`; `french/spelling.txt`, `names.txt` and `order.txt`
explain themselves in their headers. This topic keeps what those files do
not say.

## Owner decisions (2026-12-05/06)

- Source: Tatoeba `fra` export, counts only (CC BY 2.0 FR). Lexique 3 (film
  subtitles) is a sanity cross-check only: it is CC BY-SA and must never feed
  the list. The first build's cross-check: 751 of the top 1,000 overlap; the
  misses are spoken-register words (oh, ah, ouais, hein, ok, salut, merde),
  expected for a written-sentence corpus.
- 1990 merges that create homographs are accepted as the reference gives them
  (`mûrs → murs`, `sûre → sure`, `boîte → boite`, `paraît → parait`), as are
  its loanword respellings (leadeur, designeur, égo); all are low-ranked.
- Keep all four one-letter words `a à y ô` (`SHORT_WORDS`).
- `ci` (from `ce jour-ci`, `fois-ci`) is a form of its own (#667).
- The all-caps abbreviations `IA` and `CD` are excluded (`names.txt`,
  `other`). Kept: `tamazight` (Tatoeba bias), `clef` next to `clé`, `saoul`.
- No reorder exemptions: `reorder_exempt = []`, so oui, non, merci and
  bonjour follow frequency. This overrides German's ja/nein rule for French.
- The opening order in `french/order.txt` (every move within ±50) was signed
  off on 2026-12-06. Content, grammar and audio for 1–1,000 depend on it, so
  changing a position ≤ 1,000 needs an owner decision, as for German.

## Gotchas

- `tools.repo` push and `check_push` run `git fetch origin main` first, which
  fails on an empty remote. The first push of a new course repo is a plain
  `git -C ../TowerOfLLM-<Lang> push -u origin main`.
