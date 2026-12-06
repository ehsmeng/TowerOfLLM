---
name: french/content-generation
description: French editorial policy (1990 spelling, numbers, elision, l', inversion, typography, cast) and the French hooks for generating course content with tools.generate and checking it with tools.checker.
---

# French content generation

Shared setup (API key, model and effort, cost profile, reviewer limits,
learning-order and known-words rules, resumable runs) is in
`german/content-generation`; it applies to French unless this page says
otherwise. German editorial points (grammar grain, verb appendix) don't carry
over automatically. Commands:

    python -m tools.generate french --repo ../TowerOfLLM-French --from 1 --to 100
    python -m tools.checker french --repo ../TowerOfLLM-French
    python -m tools.schema validate french --repo ../TowerOfLLM-French

All French behaviour sits in hooks in `french/wordlist.py`; the tools stay
language-neutral. German prompts render byte-identical to before the hooks
existed (verified 2026-12-06).

## Spelling: 1990 rectified (owner, 2026-12-05)

- Every sentence uses the rectified spelling, like the forms in `words.json`:
  connait, plait, diner, ile, boite, gout, coute, sure (fem.), évènement.
- Kept circumflex, as in the word list: sûr and mûr (masculine singular), dû,
  crû, jeûne, and passé simple / imperfect subjunctive forms (fût, eût).
- Enforced: `STRICT_SPELLING = True` makes the checker flag any token that
  `modernize` (via `french/spelling.txt`) would respell ("old spelling (write
  'diné')"). German keeps the old behaviour: old spelling is silently mapped.
  A case-only change (Monsieur -> monsieur in `FOLD_LOWER`) is not flagged.

## Numbers

Written as words, never digits, hyphenated throughout the 1990 way:
`vingt-et-un`, `trente-deux`, `deux-cents`. The tokenizer splits a hyphenated
number into its parts, and each part must be a known form.

## Elision, l', and l'on

- Elision is obligatory and is written as in standard French: j'ai, l'homme,
  c'est, qu'il, n'est, d'accord, jusqu'à, s'il. An elided word counts as its
  full form for the known-words rule (j' = je, c' = ce, s'il = si + il).
- `l'` is a `SHARED` placeholder (le/la). The checker treats it as known from
  the earlier of `le` (14) and `la` (15), and `later` / the PDF report it as
  that form. A sentence for the entry `le` or `la` must contain the full word.
- Missing elision is a violation (`check_text` hook): je ai, le homme, si il,
  que elle, etc. Mute h elides; h aspiré doesn't. `H_ASPIRE` in
  `french/wordlist.py` lists every aspirated h-form in `words.json` (all
  5,000 classified by hand); a new h-form is treated as mute unless added.
  Hyphenated pronouns (`donne-le à Marie`, `est-ce à toi`) are not checked.
- Not caught by code (the reviewer's job): contractions that aren't made
  (de le livre -> du livre; "de le faire" is correct), and elision before
  names, which the regex treats like any other vowel-initial word.
- `l'on` is forbidden (owner, 2026-12-06): write `on`. The checker flags it as
  "drops an apostrophe part", since the frequency hook drops the euphonic l'.
- No spoken shortenings (t'es, t'as, j'sais, y a), and `ne` is never dropped.

## Questions and inversion

Rising intonation (`Tu es là ?`) and `est-ce que` are the everyday forms.
Inversion is used where natural, written with hyphens and the euphonic -t-
(`Où est-il ?`, `A-t-il faim ?`). The tokenizer splits off the trailing
pronoun and drops the -t-, so `a-t-il` needs `a` and `il`; `est-ce` needs
`est` and `ce`.

## Typography (owner, 2026-12-06)

A plain space before `? ! : ;` and inside `« »`, and the straight apostrophe
`'`. The generator's `normalize_text` hook enforces this on every generated
sentence and example, so the model needn't. The PDF (later ticket) should
render that space as a non-breaking (narrow) space.

## Register and cast

- Standard, neutral French; tu among friends and family, vous for polite
  address or several people, and the English shows which when it matters.
- Mid-sentence lowercase for monsieur, madame, days, months, languages.
- Cast: `person` names from `french/names.txt` minus `NOT_CAST` (surnames and
  famous or political figures: Trump, Poutine, Hitler, Jésus, Smith, ...).
  Places suggested: `PLACES` (Paris, Londres, Rome, Berlin, Tokyo, Moscou).

## Cost

Pilot 1–100 (Opus 5.5 / high, 2026-12-06): $4.84, i.e. ~$0.48 per 10 words
(German: ~$0.55–0.60). 942 sentences, 84 concepts, 0 drops.
101–1,000 (2026-12-06): $52.29 (~$0.58 per 10 words), about 4 h. Review pass
with `tools/repair.py` on 1–1,000: grain $1.19, flags $2.34 (162 flags:
134 fixed, 25 rejected, 2 dropped, 1 resolved by hand), audit $2.55 (118
entries, 102 additions, 15 missing core meanings). The full course cost
about $64. Result: 10,587 sentences (99 ahead), 617 concepts, no review
comments left.

## Editorial decisions from the 1–1,000 run (owner, 2026-12-06)

- `suis` = suivre ("follow") is not taught as a meaning of entry 6: "Je le
  suis" confuses learners. Direct-object pronouns are introduced at 28
  ("Elle l'a."), because no transitive verb exists before then.
- The German grain policy (merge only same word and same first_entry;
  delete gloss-only concepts) applies to French.

## Known gaps

- Homographs across meanings pass the known-words rule: once the participle
  `été` is known, "l'été" (summer) passes too. Only the reviewer catches it.
- Environment: `tools.generate` needs pydantic ≥ 2.11 (2.10.3 emitted a
  dangling `$ref` for the twin models GenExample / GenAheadSentence; the API
  rejected it) and Brotli ≥ 1.2 for the anthropic 2.x HTTP client.
