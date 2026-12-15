---
name: spanish/word-list
description: Owner decisions and known limits behind the ranked Spanish word-form list (json/words.json in TowerOfLLM-Spanish) and its learning order.
---

# Spanish word list

`json/words.json` in TowerOfLLM-Spanish is built like the French and German
lists (see `german/word-list` for how). It is final: neither it nor the
learning order changes unless the owner explicitly says so, so never rebuild
it. The spelling map, the folded capitals and the exclusions are in
`spanish/wordlist.py` and `spanish/names.txt`; the opening order is in
`spanish/order.txt`. This topic keeps what those files do not say.

## Owner decisions (2026-12-14/15)

- Variety: Peninsular (Spain) Spanish. vosotros forms are taught, with Spain
  vocabulary (coche, ordenador, móvil) and a Castilian voice later.
- Attached pronouns stay whole: `dámelo`, `decirte`, `hacerlo` are entries. So
  are the contractions `al` and `del`. Nothing is split.
- Source: Tatoeba `spa` export of 2026-12-15, counts only (CC BY 2.0 FR).
- 5,000 forms; book 1 covers 1-200, and the course is expected to grow.
- Spelling follows the RAE's 2010 Ortografía: `solo`, `este`, `ese`, `aquel`
  without an accent, also as pronouns. Course sentences must do the same.
- Pairs that are two words (tu/tú, si/sí, el/él, esta/está, que/qué,
  como/cómo, aun/aún, cual/cuál) are separate entries.
- Merged variants: video → vídeo, futbol → fútbol, período → periodo, and
  mas → más, which gives up the rare literary *mas* ("but").
- `reorder_exempt = ["sí"]`. `no` is rank 5 and needs none. `hola` (#1120) and
  `gracias` (#302) were offered and stay at their frequency rank, so book 1
  has neither.
- `usted` and `ustedes` are kept: both are normal in Spain.
- Excluded as Latin American (category `american`): voseo forms (vos, tenés,
  sos …) and computadora, computador, celular, birome, palta, nomás. Words
  also used in Spain, if with another main meaning, are kept: carro, auto,
  jugo, papa, enojado, manejar. Teach their Spain use.
- Numbers follow frequency: `dieciséis` is in; `veintiuno` and `veintiún` miss
  the top 5,000. "treinta y uno" is three forms.
- The learning order of 1-200 was signed off on 2026-12-15.

## Known limits

- Missing accents in Tatoeba ("¿Que es?", "El no vino") cannot be told from
  the other word of a pair, so a few counts go to the wrong one. Pattern
  searches found tens of cases against thousands of correct ones.
- Names are screened down to rank ~7,600 of the first build. Raising
  `word_count` needs more screening first, as for German.
- The checker rejects Nueva York, Buenos Aires, Gran Bretaña and Nueva Zelanda:
  `Nueva`, `Buenos` and `Gran` are excluded capitals but not names
  (`NAME_PARTS` in `spanish/wordlist.py` says why). The content stage must
  avoid these places or add a multi-word rule.
- A few names in `names.txt` are also list words (`dan`, `linda`, `lucía`,
  `marco`, `julio`, `mancha`, `china`, `irán`). The audio check accepts near
  spellings for those, as for French `pierre`, so listen to them. The checker
  also passes the person and place names among them at the start of a sentence
  before the word is taught ("Dan agua ...").
- Set `STRICT_SPELLING = True` in `spanish/wordlist.py` before generating
  content. Until then the checker accepts "Sólo quiero éste."
- Cross-check (sanity only, never a source: CC BY-SA): 744 of the top 1,000
  are in the top 1,000 of the OpenSubtitles 2018 list (hermitdave/
  FrequencyWords). The misses are written against spoken register: subtitles
  rank hola, oh, vale higher; Tatoeba ranks francés, inglés, idioma higher.
- This host has the hunspell `es_ES` dictionary (Debian hunspell-es, noted by
  the owner 2026-12-15) for a spelling check of generated sentences, as a
  review flag like Korean's. It flags 7 of the 5,000 forms, none in 1-200:
  gatito, cojones, picnic, vámonos, sushi, Halloween, cabilo. The list is
  final, so these stay. It accepts `sólo`, so it does not replace
  `STRICT_SPELLING`.
