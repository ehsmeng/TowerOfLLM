---
name: korean/content-generation
description: Korean hooks (Kiwi splitting, register from endings, hunspell flag), cast and places, romanization style, owner decisions, cost and known gaps for generating and repairing Korean course content with tools.generate and tools.repair.
---

# Korean content generation

Shared setup (API key, model and effort, reviewer limits, learning-order and
known-words rules, resumable runs, the repair order grain → flags → audit →
notes) is in `german/content-generation`; it applies to Korean unless this
page says otherwise. The word list, its register marks and the corpus are in
`korean/word-list`. Commands:

    python -m tools.generate korean --repo ../TowerOfLLM-Korean --from 101 --to 200 --model claude-opus-5-5
    python -m tools.repair flags korean --repo ../TowerOfLLM-Korean --from 101 --to 200
    python -m tools.checker korean --repo ../TowerOfLLM-Korean
    python -m tools.schema validate korean --repo ../TowerOfLLM-Korean

## Hooks

The content section of `korean/wordlist.py`. German, French and Hebrew define
none of the Korean-only ones, so their prompts and schemas are unchanged.

- `split_text` (a sentence's forms, by Kiwi, read by `tools.checker.tokenize`
  in place of `TOKEN_RE`/`split_clitics`) and `analyze` (cached Kiwi run;
  the cast is added as user words so 민수가 splits as 민수 + 가).
- `text_register`: `polite` when any form is polite (an ending in -요, -죠,
  -ㅂ니다, -ㅂ시다, or 저/제가, 네 "yes"), else `casual`; None when mixed.
  `tools.generate.set_registers` stores it on every sentence and example the
  tools write; `tools.checker` reports a stored register that no longer
  matches its text.
- `check_text`: mixed register, misspelling (Kiwi's spelling fix), non-Hangul
  letters or Hanja, Hangul Kiwi did not analyze, a name outside the cast.
- `normalize_text`, `review_texts` + `check_ready` (hunspell, below), `PROMPT`,
  `TRANSLIT`, `check_translit`, and the cast `PEOPLE`, `CITIES`, `PLACES`,
  `NOT_CAST`.
- No `VERBS`: `tools.verbs` does not run for Korean (below).

## Owner decisions (2026-12-13)

- Both registers, mixed: casual (반말) and polite (해요체, -ㅂ니다 where
  natural), each sentence in one register, chosen by the situation.
  1-100 came out 658 casual / 273 polite: forms 1-28 are almost all casual
  (야, 있어, 너), the first polite verb is 있어요 (#29).
- Numbers as Hangul words, never digits; Hangul only (no Latin, no Hanja);
  standard spacing; no quotation marks around speech.
- Romanization: one per headword, Revised Romanization as pronounced
  (있어요 isseoyo, 있는 inneun, 입니다 -imnida), lowercase, no accents; a
  leading hyphen on particles, copula forms and plural 들 (-eun, -ieyo,
  -deul); a homograph follows its first meaning (와 wa "come", not -wa).
- Cast: 민수, 준호, 현우 (male), 유나, 지수, 미나 (female): vowel-final
  given names only, because a consonant-final name takes the suffix 이
  (지민이가), which Kiwi reads as one NNP+XSN word that is not in the list.
  The cost: no 지민이-style forms, no vocative 아 after a name. Polite
  sentences rarely name anyone (씨 is outside 1-100).
- Places: 서울, 부산, 제주, 대구, 인천, 강릉 (경주 left out: form #4204).
  All twelve are `names.txt` person/place lines; none is a word-list form, so
  `words.json` did not change. The other names.txt people (foreign film
  characters) are `NOT_CAST` and flagged by `check_text`.
- Verb appendix: not made. Korean verbs inflect for tense × register, not
  person, so `tools.verbs` (person × tense tables from kaikki) needs a new
  design the owner approves first. Open.

## Hunspell flag

`review_texts` runs hunspell `ko_KR` on every new text and adds a
"Spelling: hunspell (ko_KR) does not accept" review comment; it is a flag,
not a violation. Words holding a cast name are skipped. hunspell rejects
correct colloquial forms: polite 요 on a non-verb (저도요, 제가요, 오늘요,
그냥요, 더요, 집에요) and the vocative 아들아. On 1-100 these 10 texts were
rejected by `repair flags`; a rerun of `review_texts` over all texts still
lists them, and that is expected.

## Splitting limits

- Kiwi keeps verb forms whole (와서, 가서, 앉아서), so a form such as 서
  (#92) never stands for the connector -아서/-어서; that meaning was removed
  by hand (2026-12-13). Its real uses are 여기서/어디서 (short 에서) and
  서다 "stand". Expect the same for other ending fragments in the list:
  give them only meanings Kiwi can produce as a separate form.
- Homographs share one entry (이, 네, 한, 와); see `korean/word-list`.
- 101-250 (owner accepted as is, 2026-12-21): 데 155 "place" only, not the
  -는데 connector (Kiwi keeps 있는데 whole); 시 241 o'clock / poem / city, no
  honorific -시-; 어 126 interjection only; 죠 111, 이죠 147, 이지 158 only
  after a separate word (거죠); 엔 153 = 에 + 는; 적 179 (-ㄴ 적 있다, enemy);
  자 145, 오 180, 온 219, 이나 188 homographs. No "not to be confused" notes;
  -는데 and honorific -시- have no grammar concept yet (a later book).
- 씨 is #105: polite sentences now name people (지수 씨). No consonant-final
  name entered 1-250, so the cast is unchanged.

## Cost and run (1-100, 2026-12-13, Opus 5.5 high)

About $8.2 in total, $0.65 per 10 words (Hebrew ~$1.1, French ~$0.48).

| Pass | Cost | Result |
|---|---|---|
| generate 1-10 (pilot) | $0.52 | 67 sentences, 10 concepts |
| generate 11-100 | $5.98 | 6 items dropped |
| repair grain | $0.26 | 85 concepts, nothing to merge |
| repair flags | $0.60 | fix 23, drop 0, reject 18 |
| repair audit | $0.58 | 29 audited, 10 additions |
| repair flags again | $0.00 | nothing flagged |
| repair notes | $0.24 | fix 7, keep 1 (entry 92, removed by hand) |

Result: 100 entries, 931 sentences (34 ahead), 85 concepts, translit on all
100, no review comments and no REVIEW notes left; checker and validator
clean. Audit additions are not reviewed (shared known gap).

## Cost and run (101-250, 2026-12-21, Opus 5.5 high)

$11.11 in total, $0.74 per 10 words. generate $9.12 (15 batches, 0 dropped,
22 texts flagged); grain $0.32 (111 concepts, nothing to merge); flags $0.88
(82: fix 54, drop 2, reject 26, mostly hunspell on 잠깐만요, noun + 뿐, 뭘요);
flags again $0; audit $0.48 (14 audited, 8 additions); notes $0.31 (fix 16,
reject 1). Result: 150 entries, 1,494 sentences (944 casual / 550 polite,
13 ahead), 111 new concepts; whole book 2,471 sentences, 196 concepts. Entries
1-100 were not touched.

## Course repo practice

Commit locally; push only after the owner has signed off the range. 1-100:
signed off and pushed 2026-12-13 (HEAD 2136ebd); 101-250 signed off and
pushed 2026-12-21 (HEAD 025e97d). The owner does not read
Korean, so the sign-off found no obvious problems but is not a language
review; a native-speaker check of 1-250 is still worth having.
