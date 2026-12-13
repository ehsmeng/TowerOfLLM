---
name: korean/word-list
description: Owner decisions, corpus licence notes, measurements and known gaps behind the ranked Korean word-form list (json/words.json in TowerOfLLM-Korean), its casual/polite register marks and its learning order, where they differ from German, French and Hebrew.
---

# Korean word list

`json/words.json` in TowerOfLLM-Korean is built by `tools.frequency` like the
German list (see `german/word-list`), from another corpus. Which subtitles are
read is in `korean/corpus.py`, how a line becomes forms and registers in
`korean/kiwi.py`, the hooks in `korean/wordlist.py`; `names.txt` and
`order.txt` explain themselves in their headers. This topic keeps what those
files do not say.

## Owner decisions (2026-12-12/13)

- 5,000 forms; book 1 is forms 1-100 only, but the course is expected to grow,
  so nothing is built for 100 words only.
- Particles are split off and are entries of their own; verb and adjective
  forms stay whole, each its own entry.
- Sound-dependent pairs are two entries (은 and 는, 이 and 가, 을 and 를).
- The copula is split off the noun, one entry per form (이에요, 예요, 이야, 야).
- Contractions stay whole (난, 그건, 뭘, 게 = 것+이), and so do pronouns that
  change before 가 (내가, 제가, 네가, 누가). The agent added 내게/제게/네게 and
  the colloquial 니가 under the same rule.
- Compound endings split at the standard spaces, also when typed without them:
  할수있어요 = 할 + 수 + 있어요; 하고 있어요 = 하고 + 있어요.
- Plural 들 is split off. Dependent nouns, counters and number words are
  ordinary entries; digits are not counted.
- Swear words are kept (like French merde).
- Names follow the German policy: people, cities, regions, planets and brands
  out, countries and languages in.
- Both casual and polite Korean are taught, mixed. Every sentence carries
  `register` (`casual` / `polite`), and so may a word-list item (below).
- The owner signed off the learning order 1-100 as proposed (2026-12-13):
  frequency order moved at most 50 places (`order.txt`), no exemptions. 안녕,
  고마워, 감사합니다 and 아뇨 stay outside book 1, where frequency puts them.
- One romanization per headword (`translit`, as Hebrew), filled by content
  generation; not built yet.

## Corpus and licence

- OpenSubtitles v2024, OPUS `raw/ko.zip`: the only release file with the year
  (in the path). Titles from 2010 on, one subtitle per title. Tatoeba has only
  15,979 Korean sentences and served as a cross-check.
- The Hugging Face card says ODC-BY, which covers the collection; the film
  dialogue itself is copyrighted. The owner decided to use it after discussing
  this (2026-12-13): publish word counts only, never commit subtitle text,
  credit OPUS and opensubtitles.org with links, and **delete the local copy
  (`cache/ko.zip`, `cache/korean/`) once the list is signed off**. Done
  2026-12-13, after `json/words.json` was built and pushed.
- opensubtitles.org's terms block automated reading; the owner read its
  disclaimer page (2026-12-13). It forbids commercial use and allows "use and
  distribution for non-commercial, scientific and educational purposes"; it
  claims no ownership of the subtitles (user-made, removed on request). The
  owner confirmed TowerOfLLM is non-commercial, so the use fits. The word
  counts are published as CC BY 4.0, which itself allows commercial reuse; we
  hold the counts to be facts, not the subtitle documents. If the course is
  ever sold or used commercially, revisit this first.
- The list can't be rebuilt afterwards without downloading 1.7 GB again; a
  final list is never rebuilt anyway.
- Repeated lines are counted (`DEDUPE = False`): dropping them pushes everyday
  formulas (감사합니다, 여보세요) out of the top 1,000.

## Register

- A form is marked when at least half its occurrences are casual (or polite)
  and at most 5% the other (`registers` in `korean/wordlist.py`); otherwise the
  field is left out. Polite comes from the ending (-요, -죠, -ㅂ니다, -ㅂ니까,
  -시오); casual is any other ending that closes the sentence, including the
  plain style (있다, 간다), since there are only two values.
- A few words carry a register themselves: 너/넌/널/네가 casual (1-3% of their
  lines end politely), 저/제/제가 polite (about 70%). 나/내/난 are left
  unmarked (12-18%).
- 네 is both "yes" (polite) and "your" (casual), so it is unmarked.
- -어 forms that mostly occur inside a sentence (생각해, 말해) are unmarked,
  though as a full sentence they are casual. An unmarked form is not proof of
  neutrality; the sentence's own `register` is what counts.

## Measurements (2026-12-13)

- 31,990,170 lines, about 153 M forms. Random halves (3 seeds): top 100
  overlap 99-100, top 1,000 991-992, top 5,000 4,891-4,896.
- Overlap with Tatoeba: 72/100, 332/500, 643/1,000.
- 977 of the top 1,000 are particles, copula forms or in the National
  Institute of Korean Language learner list (5,965 words, 2003, KOGL Type 1; a
  cross-check only). The rest are mostly names (now excluded) and swear words.
- Bias, accepted: crime and war words rank high (경찰 #193, 총 #313, 시체),
  translationese 그녀 #106; home words rank low (김치, 가을, 교실 outside or
  near the end of 5,000).
- A build takes about 40 minutes and 10 GB of memory on 32 threads; 25 with
  the Kiwi analysis cached (`cache/korean/kiwi-<version>-<corpus hash>.tsv`).

## Known gaps

- The content tools don't write `register` yet, and the calls to
  `validate_entry` in `tools/generate.py` don't pass the language's registers,
  so a sentence that has one is rejected there. The content ticket must do
  both, and cover `tools.repair`, `tools.contrib` and `tools.verbs`.
- `tools.checker` can't split Korean text yet: `split_clitics` returns the
  token unchanged because `preprocess` already split the corpus. Content needs
  a splitter against the word list (as Hebrew's `bind_words`) or Kiwi itself.
- One spelling is one entry, so homographs share it (이: particle, "this",
  "two"; 네: "yes", "your").
- Kiwi cuts unknown foreign names into syllables; the frequent ones are in
  `names.txt` as `foreign`, rarer ones are only screened to rank 6,500.
- Kiwi reads a few spaceless auxiliaries as one verb (해봐 is mostly split,
  546 times it is not), and colloquial -구 for -고 (라구) stays its own form.
- This host has the hunspell `ko_KR` dictionary (`/usr/share/hunspell/`,
  Debian hunspell-ko, installed by the owner 2026-12-13) for a later spelling
  check of generated sentences, with the `hunspell` binary (it flags
  할께요 → 할게요 and 핵교 → 학교).
