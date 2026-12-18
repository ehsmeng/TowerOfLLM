---
name: spanish/content-generation
description: Spanish hooks (RAE 2010 spelling, ¿¡, al/del, y/e and o/u, hunspell flag), owner decisions on cast, register, past tense, lo/le, pronouns and typography, plus the verb appendix (tenses, exceptions, kaikki traps), cost and known gaps for generating and repairing Spanish course content with tools.generate and tools.repair.
---

# Spanish content generation

Shared setup (API key, model and effort, reviewer limits, learning-order and
known-words rules, resumable runs, the repair order grain → flags → audit →
flags → notes) is in `german/content-generation`; it applies to Spanish unless
this page says otherwise. The word list, its spelling map and the places the
checker rejects (Nueva York, Buenos Aires, ...) are in `spanish/word-list`.

    python -m tools.generate spanish --repo ../TowerOfLLM-Spanish --from 201 --to 300 --model claude-opus-5-5
    python -m tools.repair flags spanish --repo ../TowerOfLLM-Spanish --from 201 --to 300
    python -m tools.checker spanish --repo ../TowerOfLLM-Spanish
    python -m tools.schema validate spanish --repo ../TowerOfLLM-Spanish

## Owner decisions (2026-12-15)

- Cast, fixed: Marcus, Zach, Sandra, Elsa, Erik, Nico, Norah, Charlie, Leanna
  and Ana, Pablo, Pedro, Carlos, María, Juan, Miguel, Marta, Elena, Luis,
  Laura, Jorge, Carmen, Antonio, Nuria (`PEOPLE`). Everyone else in `names.txt`
  is `NOT_CAST`: still accepted by the checker, never suggested. Dan, Linda,
  Lucía, Marco and Julio must stay out, because they are also course words.
- Places: Madrid, Barcelona, Sevilla, Londres, París, Roma.
- Register: tú / vosotros by default, usted / ustedes for polite address; the
  English shows which when it matters ("(formal)", "you all").
- Past: the perfect for today and unfinished periods (hoy he comido), the
  preterite for finished time (ayer comí).
- Direct object for a male person: only `lo`. The grammar note at `le` (#55)
  says "le vi" is also common and accepted in Spain.
- Subject pronouns are dropped where Spanish drops them; kept for contrast,
  clarity, or when the entry is the pronoun.
- Typography: ¿ and ¡ always, no space inside; no quotation marks if
  avoidable, else « » without inner spaces. Two-speaker lines use the Spanish
  dash (—¿Está Nuria? —No.); their English uses normal quotes.
- Direct API calls, not `--batch-api`.

## Hooks

The content section of `spanish/wordlist.py`; tests in `tools/test_spanish.py`.
Nothing under `tools/` changed for content except that test file.

- `STRICT_SPELLING = True`: sólo, éste, video are violations.
- `check_text`: a missing opening or closing ¿? ¡!; `a el` / `de el` (lowercase
  only, so "a él" and "de El Escorial" pass); y/e and o/u by sound ("y hielo"
  and "¿Y Inés?" are right; before i + vowel, as in ion, neither is flagged).
- `normalize_text`: spaces, curly and straight quotes to « », NFC.
- `review_texts` / `check_ready`: hunspell `es_ES`, a review flag and not a
  violation; names are skipped. It flagged nothing in 1-200.
- `PROMPT`, `PEOPLE`, `CITIES`, `PLACES`, `NOT_CAST`. `VERBS`: see below.
- Not caught by code, so the reviewer's job: leísmo, a missing personal a,
  Latin American usage, a wrong accent pair (tu/tú, si/sí) when both known, and
  a capital on a common word in mid-sentence ("Pero ¿Qué es?"): as for French,
  the checker does not flag a case-only change.

## Cost and run (1-200, 2026-12-15, Opus 5.5 high)

$14.79 in all; generation cost $0.62 per 10 words. Entries 11-200 took 65 minutes.

| Pass | Cost | Result |
|---|---|---|
| generate 1-10 (pilot) | $0.48 | 60 sentences |
| generate 11-200 | $11.88 | 0 items dropped |
| repair grain | $0.43 | 2 merges, 0 deletions |
| repair flags | $0.85 | 57 flags: fix 48, drop 3, reject 6 |
| repair audit | $0.84 | 30 entries audited, 25 additions |
| repair flags again | $0.00 | nothing flagged |
| repair notes | $0.31 | 18 flags: fix 17, reject 1 |

Result: 200 entries, 2,128 sentences (59 ahead), 239 concepts, no review
comments left.

## Entries 201-250 (2026-12-18, owner asked for 50 more)

Same model, passes and order as 1-200. $4.04 in all: generate $3.04 (0 items
dropped), grain $0.27 (no changes), flags $0.31 (10 fixes), audit $0.21 (1
entry, 2 additions at `alguna`), flags again $0.00, notes $0.21 (1 fix, 1
reject). Result: 50 entries, 553 sentences, 57 concepts. The agent read every
sentence and changed one by hand ("Fue Juan en lugar de Marta" → "Juan fue
...", #216, where fue read as "it was"). Book 1 became 1-250 (owner); the
1-200 PDF was removed from the course repo.

## Verb appendix (owner, 2026-12-15)

`python -m tools.verbs spanish --repo ../TowerOfLLM-Spanish` builds
`json/verbs.json`; all Spanish behaviour is in `VERBS` in `spanish/wordlist.py`.

- 20 verbs, like German and French: the top 10 are all irregular. The first
  regular ones are deber (#14) and hablar (#15); there is no regular -ir verb
  (vivir is #24).
- Tenses, 8: presente, pretérito perfecto, pretérito indefinido, imperfecto,
  futuro, condicional, presente de subjuntivo, imperativo. Labels are Spanish
  with English in brackets.
- Rows: yo, tú, él/ella/usted, nosotros/nosotras, vosotros/vosotras,
  ellos/ellas/ustedes. Imperative: tú, usted, nosotros/nosotras,
  vosotros/vosotras, ustedes, affirmative only.
- Form column: the bare form, no pronoun and no "que" (hablo, he hablado, hable).
- `participles` has the keys `gerund` and `past`; `tools/book.typ` prints
  "gerund" without "participle".
- English: "you (formal)" for usted, "you all" for vosotros, "you all (formal)"
  for ustedes.
- Exceptions, for rows without a natural use (`_VERB_EXCEPTIONS`; the hints go
  into that verb's prompts):
  - haber: present él is "ha / hay"; the perfect and the simple past have only
    the él row (ha habido, hubo); no imperative.
  - poder, deber, gustar: no imperative. gustar keeps six persons; the row is
    the person who is liked (Me gustas).
  - estar: the tú imperative is "está / estate", since Spain says estate.
  - saber: no tú imperative (sabe reads as "he knows").
- kaikki traps: voseo forms are tagged `vos-form` / `with-vos`, attached pronouns
  `combined-form`; a reflexive table (me voy, vete) follows its own infinitive
  inside the verb's record; there is no compound perfect, so it is checked as
  haber's present plus the participle; old or misspelt pages (her, seer, hechar,
  podrir) claim forms of common verbs and are not indexed (`verb_keep`). dame and
  dale are tagged `error-unrecognized-form` but are good forms, and count for dar.
- Cost (Opus 5.5 high): ranking $0.39, pilot of haber and hablar $0.34, the other
  18 verbs $3.36, re-rank after the code review $0.02; $4.11 in all. 0 kaikki mismatches in 909 forms. One flag stayed
  open (estar, above) and was settled by hand.
- For "ha / hay" and "está / estate" the check wants hay and estate in the example.
- After the run the estar and saber cells and 13 translations were edited by hand,
  in `cache/verbs/spanish/` too, so a re-run from that cache reproduces
  `verbs.json`. `--force` would lose the translation edits.

## Known gaps

- Audit additions are not seen by the reviewer (shared gap). For 1-200 the
  agent read every sentence and concept afterwards and edited five entries by
  hand: él, al, del, mis, uno.
- Audit appends a missing core meaning last. Check that the core meaning comes
  first: `al` and `del` had opened with a side use, and were reordered.
- Forms whose partner word comes late have one or two, mostly ahead,
  sentences: un, el, ha, he, has, han (before hecho, #151) and sus.
- `vosotros` verb forms are outside 1-200; only `os` (#192) shows them.
