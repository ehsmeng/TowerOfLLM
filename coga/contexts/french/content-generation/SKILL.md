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
sentence and example, so the model needn't. The book model makes that space
non-breaking through the `typeset_text` hook; see `course/book-pdf` § French
typography.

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
comments left on sentences or grammar examples.

The reviewer's flags on whole concepts, meanings and entries sit in `notes`
(`REVIEW <severity>: …`) and `flags` never saw them: 65 were left (50
concepts, 14 meanings, 1 entry). `python -m tools.repair notes french --repo
../TowerOfLLM-French --from 1 --to 1000` cleared them (2026-12-06): 61 fixed,
4 rejected, 0 kept, $0.55 (10 calls, one per 100 entries), plus $0.25 for a
trial on a scratch copy. No REVIEW part is left in French `notes`; the only
NOTE boxes the PDF prints are the "uses a word from later" lines of ahead
sentences.

## Rules from the notes pass (owner, 2026-12-06)

- A grammar explanation may name forms taught after the concept's
  `first_entry` (`verb.avoir.present` at 28 mentions `j'ai`, entry 30). Only
  examples obey the known-words rule; a flag that only objects to this is
  rejected.
- The notes pass may change a meaning's gloss, pos, morph and base and an
  entry's translation and base, besides a concept's title, explanation and
  examples. Lemmas (`base`) follow the 1990 spelling like everything else
  (connaitre, assoir).

## Editorial decisions from the 1–1,000 run (owner, 2026-12-06)

- `suis` = suivre ("follow") is not taught as a meaning of entry 6: "Je le
  suis" confuses learners. Direct-object pronouns are introduced at 28
  ("Elle l'a."), because no transitive verb exists before then.
- The German grain policy (merge only same word and same first_entry;
  delete gloss-only concepts) applies to French.

## Verb appendix (owner, 2026-12-06)

`python -m tools.verbs french --repo ../TowerOfLLM-French` builds
`json/verbs.json` the German way (see `german/content-generation` § Verb
appendix: no reviewer comments, `count_splits` kept but not printed). All
French behaviour is in the `VERBS` hook of `french/wordlist.py`.

- Tenses: present, imparfait, passe_compose, plus_que_parfait, passe_simple,
  futur_simple, futur_anterieur, conditionnel_present, subjonctif_present,
  imperatif (tu/nous/vous), plus participles. Persons je, tu, il/elle/on,
  nous, vous (formal or several), ils/elles.
- Form column: the bare verb form, except an elided je (`j'ai`,
  `j'étais allé(e)`) and the subjonctif's que + pronoun (`que je sois`,
  `qu'il soit`, `que j'aie`). être compounds show agreement as `allé(e)`,
  `allé(e)s` (nous, ils/elles), `allé(e)(s)` (vous); examples agree with
  their real subject. The checker enforces this layout.
- Passé simple forms keep the traditional spelling (`nous fûmes`); all other
  forms and every example follow the 1990 spelling, numbers as words,
  obligatory elision, no `l'on`; `normalize_text` fixes typography.
- A missing person or imperative is allowed only where kaikki marks it `-`
  (falloir: il/elle/on only; a tested rule, since falloir is not printed).
  pouvoir has no imperative in kaikki, so it prints 9 tenses. Wiktionary's marginal imperatives (devoir
  `dois`, vouloir `veuillons`) are kept because kaikki lists them.
- Ranking: entry forms are also ambiguous when kaikki has another verb or a
  non-verb homograph (`suis` = suivre 2.5%); pronominal entry bases count for
  the verb (se passer → passer); agreed participles count. kaikki headwords
  are indexed in 1990 spelling (connaître → connaitre), and pages without a
  table, alt-of spellings (estre) and pronominal headwords are skipped.
- kaikki gives compound tenses only as "<tense> of avoir/être + past
  participle" (dual-auxiliary verbs like passer list both); compound cells
  are checked against the auxiliary's table plus the participle.
- Selection: falloir ranks #21 (6,329 against donner's 6,766), so the
  20-verb appendix has no impersonal verb. The next five are falloir,
  laisser, mettre, demander and partir, which matters if the appendix grows.
- Owner approved (2026-12-06): the passé composé of être is `j'ai été`
  (avoir auxiliary, as kaikki gives it), with passive examples ("J'ai été
  surpris…"); the labels "Passé simple (simple past, written)",
  "Conditionnel présent (conditional)" and "Subjonctif présent (present
  subjunctive)".
- Cost (2026-12-06, Opus 5.5 / high): ranking $0.34, 20 verbs with review and
  repair $4.58. 0 kaikki mismatches; 16 reviewer flags, all fixed.

## Known gaps

- Homographs across meanings pass the known-words rule: once the participle
  `été` is known, "l'été" (summer) passes too. Only the reviewer catches it.
- Environment: `tools.generate` needs pydantic ≥ 2.11 (2.10.3 emitted a
  dangling `$ref` for the twin models GenExample / GenAheadSentence; the API
  rejected it) and Brotli ≥ 1.2 for the anthropic 2.x HTTP client.
