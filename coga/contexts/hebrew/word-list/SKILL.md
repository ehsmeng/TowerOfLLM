---
name: hebrew/word-list
description: Owner decisions, model pins and known gaps behind the pointed (niqqud) Hebrew word-form list (json/words.json in TowerOfLLM-Hebrew) and its learning order, where they differ from German and French.
---

# Hebrew word list

`json/words.json` in TowerOfLLM-Hebrew is built like the German list (see
`german/word-list`: never hand-edit, rebuild with
`python -m tools.frequency hebrew --repo ../TowerOfLLM-Hebrew`, cached export,
signed-off order). How raw corpus tokens become pointed forms (matres fix,
prefix split, standalone stem pointing) is documented in `hebrew/wordlist.py`;
the model runner and its venv setup are in `hebrew/nakdan.py`;
`spelling.txt`, `names.txt` and `order.txt` explain themselves in their
headers. This topic keeps what those files do not say.

## Owner decisions (2026-12-10)

- Proof of concept for a right-to-left course: book 1 is forms 1–100
  (`[[books]]` id `1-100`); a 1–1000 book may follow.
- Forms carry niqqud in plene spelling (ktiv male): corpus letters plus
  points, so a form without niqqud is the unpointed corpus token. Homographs
  split by pointing (סֵפֶר / סָפַר / סִיפֵּר are separate forms).
- Defective/plene variants are merged to the Academy's plene spelling
  (`hebrew/spelling.txt`), reviewed for every pair reaching the top 1,000.
- Prefixes ו ה ב ל מ כ ש are split off and each counts toward one canonical
  pointed form (וְ הַ בְּ לְ מִ כְּ שֶׁ); multi-letter כְּשֶׁ, מִשֶּׁ … stay one
  form. Pronominal suffixes stay (לִי, שֶׁלִּי). בבקשה, בסדר, היום, הלילה,
  הערב are kept whole (`WHOLE`), also behind another prefix (וְהַיּוֹם ->
  וְ + הַיּוֹם).
- Hebrew geresh/gershayim (׳ ״) count as the ASCII ' " the corpus mostly uses.
- Transliteration: one romanization per headword, not per sentence, as an
  optional `translit` field on the entry, filled by content generation. Not
  in `words.json`; not built yet (content ticket).
- `reorder_exempt = ["כֵּן", "לֹא"]` (like German ja/nein).
- The opening order (10 forms in `hebrew/order.txt`) was signed off; content
  and audio for 1–100 will depend on it. The owner re-confirmed 1–100 after
  the peer-review fixes (2026-12-10) swapped יוֹם to #58 and הַיּוֹם to #70.

## Owner decisions after the 1-100 content review (2026-12-10)

- Cast: Israeli names that are not ordinary Hebrew words: יוֹסִי, דָּנִי,
  עִידּוֹ (male), רוֹנִית, מָאיָה, לִיאַת (female). Spares: יוֹנָתָן, גִּלְעָד,
  שִׁמְעוֹן, אֲבִיגַיִל, אֶפְרָת, דּוֹרִית. Every names.txt name is dropped from
  the word list, so a name that is also a word (איתי, אור, גיל, שירה, שחר,
  טל, תמר, יעל, …) is rejected; absence from words.json does not prove a
  name safe. Old Tatoeba names stay in names.txt (they are frequent tokens)
  but are kept out of the cast.
- Places: Israeli single-word cities ירושלים, חיפה, אילת, נתניה, טבריה, עכו.
  No multi-word names (תל אביב, באר שבע, רמת גן hold word-list forms).
- Existing content is switched by mechanical substitution, not regeneration
  (hebrew/switch-to-the-israeli-cast).
- Prefix vowels: adopt the next-letter rule "b+"
  (hebrew/prefix-vowel-next-letter-rule).
- The 15 nakdan disagreements left in 1-100 (רוֹצֶה/רוֹצָה, אַתְּ/אֶת, לְךָ,
  נִרְאֶה, שָׁם, מָה הָיָה …) are nakdan errors; the text is kept.

## Nakdan and segmenter

- Dicta's `dictabert-large-char-menaked` (niqqud) and `dictabert-seg`
  (prefixes), both CC BY 4.0: use permitted with attribution (course README,
  `words.json` notes, `source` in `language.toml`). No LLM vocalizes the
  corpus (cost, accuracy). Nakdimon was the fallback; not needed.
- Both break on Dicta's 2026-09-15 "Sync modeling code" revisions (garbled
  output under transformers 5, unloaded segmenter weights under 4.x). They
  are pinned to earlier revisions and run under transformers 4.46.3 in their
  own venv (`cache/nakdan-venv`); the audio venv has transformers 5. Changing
  a pin changes the cache file name, so the whole corpus is re-pointed
  (~40 min on the GTX TITAN X).
- `cache/hebrew-nakdan/<revisions>.tsv` keeps the raw model output per
  sentence, so post-processing changes rebuild without the GPU (~30 s). A
  sentence whose pointed letters no longer match its input is skipped with a
  warning rather than stopping the build.

## Sanity check (2026-12-10 build)

Random halves of the corpus (3 seeds) against the full corpus: top 100
overlap 95–99, top 500 480–484, top 1,000 967–975, top 5,000 ~4,650.

## Known gaps

- Spelling variants below rank 1,000 are not merged (e.g. לְהִכָּנֵס /
  לְהִיכָּנֵס, תִּתֵּן / תִּיתֵּן). Review them before a 1,000-word book.
- The article hidden in a pointed prefix (בַּבַּיִת) is not counted toward הַ.
- Nakdan errors become forms (rare in the top 100; e.g. לָקַחַתָּ). Not
  reviewed below the top 100.
- Tatoeba register: formal אֵינֶנִּי (#32) and אָנוּ (#38) rank high.
- Names are screened only to rank 5,000 (`names.txt` header). A name glued to
  an unsplit prefix (שמרי "that Mary") has to be listed as written.
- `nakdan.seg_boundaries` lines up segmenter words with a free substring
  search; if the segmenter normalizes a word, a boundary could land in a later
  word. Not seen in the data; untested beyond the top 100.
