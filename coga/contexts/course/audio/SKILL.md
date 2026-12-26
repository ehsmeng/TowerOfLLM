---
name: course/audio
description: Why the course audio uses Chatterbox Multilingual, the licence rule any TTS must meet, the rejected candidates and fallback notes, and the non-negotiables of the audio recipe.
---

# Course audio (TTS)

Usage and the recipe itself: the module docstring and constants of
`tools/audio.py`, with the pinned environment in `tools/audio-requirements.txt`.
It runs as `tools/audio.py run german --repo <TowerOfLLM-German checkout>`:
entries are read from and mp3s written to the course repo (`audio/`), with
checkpoint commits and pushes there (`--push`); names come from the hub's
`german/names.txt`, the language code from `german/language.toml`, and the
target voice from `tools/ref_<code>.wav`. Optional per-language inputs in the
hub: `<lang>/homophones.txt` (a heard homophone counts on the bare headword,
and on a target-language sentence line each word may be a homophone of the
word in its place; owner, 2026-12-07) and `<lang>/spelling.txt` (heard spelling -> course spelling); English lines
go through `tools/en_spelling.txt` (British/American pairs, café/cafe).
Another language needs its own reference clip; `number_words` knows German,
English, French, Korean and Spanish. German keeps the original recipe (`LEGACY`); later
languages get the stricter checks (parenthesised remarks not spoken,
headword cut checks).
Each mp3 holds the word, then each sentence in the target language followed
by its English translation (owner choice: the fullest of the three options).
Two sentences in one target-language line ("יֵשׁ? כֵּן, יֵשׁ.") get 500 ms of silence
between them (`SENTENCE_PAUSE`; owner, 2026-12-12). This applies to every
language, but German and French were not re-run: any later re-record there,
contribution releases included, changes their two-sentence lines. English
lines keep the model's own pauses.

## Licence rule (owner, 2026-11-26)

Course content is CC BY 4.0, so a TTS service is usable only if its terms
let us republish the generated audio under that licence. Check the terms
before cost: cost never decided anything (even the full format, ~565k
characters for 1,000 words, was under ~$100 on every paid service checked).

## Decision (owner, 2026-11-29)

- Chatterbox Multilingual (Resemble AI, MIT including weights): free, local,
  no account or key. Its output carries Resemble's always-on, inaudible Perth
  watermark.
- Ruled out: Apple `say`. Secondary sources say the macOS licence limits
  system voices to personal, non-commercial use (official text not read).
- Fallback if Chatterbox fails: paid services. Licence notes from the 2026-11-29
  research, a starting point only: OpenAI and ElevenLabs (paid plans) give the
  customer the output (but see ElevenLabs under the Hebrew voices below); Google's "Generated Output is Customer Data" clause may
  not cover TTS; Azure's ownership terms were not read. OpenAI and Azure ask
  for disclosure that the voice is synthetic.
- German reference voice `tools/ref_de.wav` (`ref_<code>.wav` per language), owner choice by
  ear, 2026-12-22: two of Thorsten Müller's own recordings (Thorsten-Voice `TV-44kHz-Full`,
  subset `TV-2022.10-Neutral`, CC0; ids in the hub `README.md`), joined, 7.7 s. It replaced a clip
  made with Piper `de_DE-thorsten-high`, a model fine-tuned from the US "lessac" voice, whose
  dataset licence is research-only. All 1,000 entries were re-recorded with it.
- French reference voice `tools/ref_fr.wav` (owner choice, 2026-12-06): Piper
  `fr_FR-siwis-medium` (SIWIS data, CC BY 4.0, fine-tuned from the US
  `hifi_tts_92` voice), same prompt-only use. French 1–1,000 (one book until
  2026-12-22, now books 1–4) is slowed to 0.9x (`TEMPO`, owner: beginners); later entries are not.
- Hebrew reference voice `tools/ref_he.wav` (owner choice by ear, 2026-12-11,
  confirmed for all of book 1 on 2026-12-12): one anonymous female speaker from
  Google FLEURS, `he_il` train `8968800125961437474.wav`, CC BY 4.0, so credit
  "Google FLEURS". Book 1 (1-250 since 2026-12-19) is slowed to 0.9x like French. Another voice
  means re-recording all the Hebrew audio.
- Hebrew voices ruled out on licence: Piper `he_IL-saspeech-medium`
  (non-commercial, and the voice of an identifiable journalist) and Meta MMS-TTS
  (CC BY-NC). ElevenLabs (terms read 2026-12-11): its use policy forbids passing
  output on under more permissive terms, which CC BY 4.0 would do, so treat it as
  ruled out for every language unless they give written permission. Allowed but
  not tried: Common Voice Hebrew (CC0; the download needs a Mozilla Data
  Collective account).
- Korean voices (owner choice by ear, 2026-12-13): two anonymous Google FLEURS
  `ko_kr` dev speakers, CC BY 4.0 (HF card `license: cc-by-4.0`), credit "Google
  FLEURS". `tools/ref_ko.wav` (male, `14672125264380305625.wav`) speaks every
  Korean line; `tools/ref_ko_female.wav` (female, `13739283558221213629.wav`)
  speaks only lines listed verbatim in `korean/female.txt`, i.e. lines only a
  woman would say (오빠, 남편...). That list is empty for 1-100, so all of book 1
  is the male voice. English lines keep Chatterbox's default voice. Book 1
  (1-250 since 2026-12-21; still no female-voice line) is slowed to 0.9x. Ruled out: KSS (CC BY-NC-SA), MMS-TTS; Piper has no Korean;
  Zeroth-Korean (openslr 40, CC BY 4.0) and Common Voice were not tried.

- Spanish voice (owner choice by ear, 2026-12-15): the unnamed female peninsular
  talker of the Sharvard corpus, CC BY 3.0 (https://datashare.ed.ac.uk/handle/10283/574,
  doi 10.7488/ds/75), credit "Aubanel, García Lecumberri, Cooke (2014)".
  `tools/ref_es.wav` joins four original recordings (s010, s008, s007, s003), not
  Piper output. Book 1 (1-250 since 2026-12-18) is slowed to 0.9x. Rejected for not separating c/z from s:
  Chatterbox's default voice and OHF-Voice `es_ES-dave` (CC0); the male Sharvard
  talker did so in half the takes. Not offered: Piper carlfm (origin unclear), MLS
  (identifiable readers), FLEURS `es_419` (Latin American). Common Voice not tried.

## Non-negotiables

- Every line is transcribed by Whisper and retried until it matches; never
  ship an unchecked take. Trials produced hallucinated speech, doubled lines,
  invented English tails, padding-only takes caught only by the duration
  check, and once profanity. A line that never passes ships its best take
  (fallback), logged in `review.jsonl` / `REVIEW.md` with every take kept
  under `rejected/<word>/`; the owner listens to that list.
- Runs are detached, resumable and on the GPU (`--device cuda --asr torch`),
  two jobs sharing one GPU, each in its own worktree of the course repo.
  French 1–1,000 (2026-12-07/08): ~22,000 lines in about 1.6 days with two
  jobs, ~280 s per word per job. German: ~46 s per try on a CPU laptop, ~9 s
  on the GPU alone, 6.5–8 s per try with two jobs; 1,000 words took about 2
  days with two jobs. Never edit `tools/audio.py` while a run uses it.

## Line timings (2026-12-19)

Timings are part of recording audio: every mp3 has `json/timings/<same stem>.json`
(format: `docs/format.md`, rules: `schema.check_timings`), committed with it.
Since 2026-12-22 (v2) each line also records the entry's raw `text`, so an edit
made after recording is caught.

- `audio.py` writes them as it builds each mp3 (`method: "generator"`, from the
  clip and pause lengths), before the mp3's atomic rename, and `--redo` replaces
  both. So a growing course, a contribution release or a new language needs no
  extra step. It cross-checks against the silence alignment and only logs a
  difference over 0.1 s.
- `tools/timings.py run` derives them for mp3s recorded before this
  (`method: "silence"`): silences aligned to the text by dynamic programming,
  then Whisper (the language's `WHISPER_MODEL`, owner 2026-12-19) hears each cut
  line. A line counts if heard exactly, or "near" (off by about one word with no
  word of a neighbouring line; owner, 2026-12-19). Pass the audio runs'
  `review.jsonl` with `--fallbacks` so known fallback lines are not held twice.
  Nothing is written for a file it can't vouch for: it goes to `REVIEW.md`.
- A held file is re-recorded with `audio.py run --entries N --redo` (owner,
  2026-12-19), which gives it generator timings. The lines do not come out the
  same: 13 German re-records (2026-12-19) changed length by up to 1.8 s (later
  cut fixes, `SENTENCE_PAUSE`), so the owner listens to them before they ship.
- Editing or reordering an entry that has an mp3 (even only a parenthesised remark)
  makes `validate` and `timings.py check` fail until it is re-recorded with
  `audio.py run --entries N --redo`. Never copy the new text into the timings file
  or clear the error with `timings.py run --redo`: that marks stale audio as good.
- The `contributions` branch is the exception: its entries change before their audio,
  so `tools.contrib` and `checker --contributions` skip the timings check there. A
  plain `schema validate` on that branch reports the changed entries; `release`
  re-records them, commits audio and timings together, and checks `main` in full.
- ffmpeg removes libmp3lame's encoder delay using the LAME header, so mp3 time =
  wav sample time. A player that ignores that header is about 46 ms late.
- Expected line lengths come from `RATES` in `tools/timings.py`, one row per
  language, measured with `timings.py rates` (the cross-check uses it too).

## Running on the GPU host (2026-12-03/07)

- User lingering is off on the run hosts, so detach with `setsid nohup`
  under `LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8`, appending to
  `<log dir>/run.out`; `systemd-run --user` dies at logout. Launch from the
  hub and give the language dir as an absolute or hub-relative path
  (`run ~/TowerOfLLM/french --repo <worktree>`).
- When two jobs push to the same main, a push can lose the race ("cannot lock
  ref"). The next checkpoint retries it by design. Each job has its own log
  dir and so its own `REVIEW.md` / `reviewed.txt`: merge them for the owner.
- Why `--asr torch` (openai-whisper): the host's GTX TITAN X is Maxwell
  (sm_52, 12 GB). CTranslate2 4.9.1 wheels have no sm_52 kernels ("invalid
  device ordinal"). transformers' Whisper keeps every attention map for word
  timestamps (1.9–7 GB per check), so it was rejected. openai-whisper took
  0.87 s per check against 5.5 s for CPU faster-whisper (the Xeons have no
  AVX2). On 148 rejected takes both backends gave the same pass/fail on 145,
  and the owner heard no difference.
- The audio `.venv` has no `anthropic`, so run the test suite with
  `.venv-tools/bin/python -m unittest discover tools` (the `requirements.txt`
  venv; setup in the repo context's Tests bullet), not `.venv/bin/python`. Install Piper
  (for reference clips) in a throwaway venv under `cache/` (e.g.
  `cache/piper-venv`), never in the pinned `.venv`.

## German re-record (2026-12-22/24)

All of 1-1,000 was recorded again for the new voice, with timings; this replaced the
2026-12-05 decision against a bulk rerun. German stays `LEGACY`.

- Cost: 21,842 lines, 36,849 tries (1.69 per line), 272 s per word per job, two jobs, 39 h.
  330 fallback lines (1.5%) in 244 words; from that list the owner rejected 8, 7 of
  them headwords (dass, sehe, isst, wen, trug, fehlt, Urlaub).
- A bare headword can come out with the wrong vowel in nearly every try (sehe as "siehe",
  wen as "Wien"), so new seeds don't help. Other carriers ("Ich sage: X.") or cutting the
  word from the end of a natural sentence ("Ich weiß, was ich dort sehe.") did. The owner
  then picked among several takes per word.
- "Ms." is read "em ess" in English lines, and Whisper writes "Ms." either way. The two
  lines in entry 149 were spoken as "Miss"; `audio.py` does not know this.
- So a plain `--redo` or a contribution release of 46, 149, 465, 474, 802, 824, 934 or 963
  loses the picked takes and brings the faults back: have the owner listen again.
- Headwords cut too late (found 2026-12-25): the `LEGACY` cut takes the longest quiet run in
  Whisper's span, and when Whisper ends the word late, that is the silence after the word.
  "ist" (4) and "dein" (164) shipped as 0.07 and 0.05 s; the owner picked new takes, so a
  re-record of those two loses the picks as well. `HEAD_MIN_SECONDS` (0.12 s) now rejects such
  a take in every language, and `timings.py check` reports it. It misses longer bad clips:
  neuen (397), also (491), Monat (601), singen (786) and starb (790) had the same late cut
  (75% or more into the span) and Whisper heard no word in them; voll (843) was borderline.
  The owner picked new takes for all six (2026-12-26), so a re-record of them loses the picks
  too. No take of "starb" passed the check: Whisper writes "Stab" or "Stop" for good ones.
- Whisper often loses the opening consonant (Gestern as "Esstern", Passt as "Hast"). The
  owner marked none of those lines bad.

Known check limit: Whisper normalises reduced pronunciations ("nich" is
written "nicht"), so a dropped sound in a sentence passes the check. Only
listening catches it.

## Lessons from the French run (2026-12-09)

- Whisper cannot vouch for a bare short headword: every problem the owner
  heard was a headword or a fallback take ("mot fut", "sais sais", "tôt" for
  "plutôt", a trailing "aaammm"). Owner listening to `REVIEW.md` is part of
  the job, not optional; budget a round of fixes after it.
- Seeds are per line and attempt (`seed_base` 1000), so rerunning a word in a
  fresh log dir reproduces every unchanged line exactly; only edited lines and
  lines the newer checks reject come out different. A `failed.jsonl` record
  for the word in the log dir moves it onto fresh seeds instead. Use this to
  fix one line or one headword without re-recording what the owner approved.
- Whisper spells differently from the course: homophones ("Le mot 7" = cet,
  "U" = eu), 1990 rectified spelling, British English, café. Fix these in the
  lookup files, not by loosening the match.
- Carrier choice, measured on 31 short headwords x 2 tries: "Le mot :" passed
  53/62, "Écoute :" 48/62, "Répète :" 35/62. Imperative carriers make the
  model read verb headwords as commands ("Écoute-moi"), so use a noun-phrase
  carrier ("Das Wort:", "Le mot :"). A carrier ending in a vowel has no stop
  closure to cut in. That is why non-LEGACY languages get the stricter
  headword checks (pause required, clip loudness, a second hearing).
- Reference-voice candidates (licences from the model cards only):
  fr_FR-siwis-medium CC BY 4.0 (chosen); fr_FR-upmc-medium CC BY-SA 4.0;
  fr_FR-gilles-low CC0, but 16 kHz and missing the nasal-vowel phoneme;
  fr_FR-tom-medium AGPLv3; fr_FR-mls-medium CC BY 4.0 (125 unlabelled
  speakers, not tried).
- Porting: a new language inherits German's `TARGET_DBFS` / `PAUSE`
  (`recipe()`) until they are set by ear. Symbol spelling (`spell_symbols`:
  €, $, 15h30, 1er) is per language, and English `$N` is handled separately.
  If the course uses a spelling reform, Whisper writes the traditional
  spelling, so `<lang>/spelling.txt` is needed from the first trial. French
  needed two 25-word trials before the full run (German: three pilots), so
  plan for at least two.
- Entry edits made during the audio review (owner, 2026-12-09) replaced
  "Kabyle" with "English" in 15 listed words. "Kabyle" still appears in 19
  other entries and in `grammar.json` examples. These were left as they are,
  and the owner was not asked about them.
- After editing entry text (a name, a word), regenerate only those words:
  delete their mp3s in the audio worktree and `run` without `--push` (deleted
  files block the push pre-check's rebase), then commit and push by hand.

## Lessons from the Hebrew run (2026-12-11/12)

- The reference clip sets the accent and the pace. Of five candidates, the
  Chatterbox default voice, a clip bootstrapped from it and two male FLEURS clips
  sounded non-native to the owner; only the female FLEURS clip sounded Israeli.
  Chatterbox takes pace and accent from the first 6 s of the clip and timbre
  from the first 10 s.
- Give Chatterbox the pointed text. Unpointed, the same sentence came out garbled
  with every voice. `dicta_onnx` is deliberately not installed: it could
  re-point text the course has already pointed.
- Whisper `small` is too weak for Hebrew: `WHISPER_MODEL` uses `large-v3-turbo`
  (1.7 s per check). With Chatterbox that reserves 7.6 GB of the 12 GB GPU, so
  run one Hebrew job at a time.
- A one-word carrier ("הַמִּילָּה:") broke the headword cut in trial 1: the silence
  before the carrier was taken for the pause, and every headword kept the carrier.
  The pause must now follow sound, and a clip that starts with the carrier fails.
- `names.txt` needs the Latin spellings of the cast too: 17 of the 26 English
  fallbacks in trial 1 were names ("Donnie" for Dani). Hebrew names are also
  matched behind a prefix (`HEBREW_PREFIXES`).
- `hebrew/spelling.txt` (defective -> full spelling) serves both the word list
  and the audio check. `homophones.txt` is only for words that sound the same
  (אַתָּה / עַתָּה).
- Expect more fallbacks than in French. Short lines run together as in natural
  speech and Whisper writes one word ("לוטוב" for לֹא טוֹב), and it cannot write a
  bare prefix (הַ) alone. The check stays strict and the take with the fewest
  errors ships (owner, 2026-12-12). Comparing consonants only would pass most of
  them, but also wrong words (לְמָאיָה heard as "למאה"), so it was not adopted.
- Whisper cannot tell apart words that differ only in niqqud (סֵפֶר / סִפֵּר): only
  listening does.
- Cost of 1-100: 1,930 lines, 3,967 tries (2.1 per line), 246 s per word with one
  job, about 6.8 h in all. 109 lines (6%) in 52 words are fallbacks: 96 Hebrew,
  13 English; 7 of them are headwords (הַ, אַל, לוֹ, כְּשֶׁ, מַשֶּׁהוּ, אַף, אָמַר). Trial 1,
  before the fixes, had 19% fallbacks and 254 s per word.
- A doubled headword try ("הָיִיתִי, הָיִיתִי.") can run its two copies together, and
  the cut then keeps the start of the second ("hayiti-hayi", entry 43, found by the
  owner; Whisper had passed it). Since 2026-12-12 such a take is rejected: the clip
  must be 25 dB below its peak at the cut. Headwords recorded before that (German,
  French, Hebrew 1-100) were not checked for it.
- The only words in 1-100 that differ in niqqud alone are אֶת / אַתְּ and
  בַּיִת / בֵּית (entries 13, 24, 51, 83), so those are the ones to check by ear.
- 201-250 (2026-12-19): 1,024 lines, 2,032 tries (1.98 per line; headwords 3.36), 269 s
  per word with one job, 3.7 h in all. 40 fallback lines (3.9%) in 25 words: 39 Hebrew,
  1 English; 6 of them headwords (לְעִיתִּים, בֵּין, תִּהְיֶה, יְדֵי, מִמֶּנִּי, מַכִּיר). The
  English one (#240, "Dani is a year older than me.") was cut before invented speech.
  שֵׁנִי / שְׁנֵי (208, 244) differ in niqqud alone: check them by ear.

## Lessons from the Korean run (2026-12-13)

- Chatterbox 0.1.7 splits Hangul into jamo itself: no Korean dependency needed.
  Its multilingual `generate()` did not drop speech tokens >= 6561 (the English
  path does), which crashed S3Gen with a CUDA assert; `tools/audio.py` patches
  that in at runtime (`TOKEN_PATCH_*`). The patch only affects takes that crashed.
- Whisper `large-v3-turbo`, one job on the GPU. It writes numbers as digits
  ("4시", "1만"), so `spell_symbols` splits a digit from a Hangul counter and
  `number_words` covers native and Sino-Korean forms. Spacing differences are
  ignored, syllables stay strict. Hangul cast names are compared by jamo at 0.8
  (민소 passes for 민수). `korean/homophones.txt` has the merged ㅐ/ㅔ, ㅙ/ㅚ
  pairs (내/네, 게/개, 돼/되); -예요/-에요 after a vowel count as the same.
- The carrier "단어: X." passed only about a quarter of the time: Chatterbox runs
  단어 into the headword or says it wrong. The rotation (doubled, bare) carried
  the rest; headwords took 3.7 tries on average. No other carrier was tried.
- Cost of 1-100: 1,962 lines, 3,249 tries (1.66 per line), 188 s per word with one
  job (26-100: 199 s), about 5.2 h in all. 39 fallback lines (2%) in 26 words,
  3 of them headwords (거, 것, 지). Many English fallbacks are Whisper's
  spelling, not the voice: "10,000" for ten thousand, "Jizu", "an Incheon".
- Owner approved the 25-word trial by ear; the owner does not read Korean, so a
  native listener for the fallback list is still worth having.
- 101-250 (2026-12-21): 3,138 lines, about 5,200 tries (1.66 per line), 218 s per word
  with one job, 9.1 h in all. 60 fallback lines (1.9%) in 41 words: 46 Korean, 14
  English; 12 of them headwords (씨, 생각, 줘, 같이, 이죠, 놈, 엔, 데, 곳, 보고, 않아, 아뇨).
  Several are Whisper, not the voice: 한 말이야 is heard 한 마리야 (말이 is said 마리,
  so the take is right), 씨가 as "C가". No female-voice line in 1-250.

## Lessons from the Spanish run (2026-12-15/16)

- The accent comes from the reference clip, and Whisper cannot check it: it writes
  "casa" for caza too. Voices were compared by the hiss level of "Esta casa/caza es
  buena." over 6 takes each, then by the owner's ear. Settle the accent in the voice
  test, before the word trial: entries 1-10 hold almost no c/z.
- Whisper `large-v3-turbo`, one job. `small` was as good on bare headwords but failed
  correct whole sentences ("esta" for está): the 10-word trial went from 4 fallback
  lines to 0, at the same time per word.
- Carrier "La palabra: ". Whisper often drops the opening "La", which is cut away
  anyway, so it may be missing (`CARRIER_ARTICLE`): 44/48 passes against 31/48
  without that rule.
- c/z and s are not homophones in `spanish/homophones.txt`, so a correct vez heard as
  "ves" ends as a fallback. Listen, don't loosen.
- Cost of 1-200: 4,456 lines, 6,453 tries (1.45 per line; headwords 1.76), 210 s per
  word with one job, 11.7 h in all. 20 fallback lines (0.4%) in 15 words: 12 Spanish,
  8 English, 2 of them headwords (vez, han). About half are the right words followed by
  invented speech that the tool cut off.
- The run used its own hub worktree, so the main checkout stayed free for other work.
- 201-250 (2026-12-19): 1,156 lines, 1,664 tries (1.44 per line; headwords 1.28), 220 s per
  word with one job, 3.1 h in all. 2 fallback lines in 2 words, neither a headword: pronto
  (heard "ser" for hacer) and vamos ("too" heard as "to", an English homophone).
- `TEMPO` holds the last slowed entry per language. When a book grows, raise it before
  recording, or the new entries come out at normal speed.

## Contribution releases (2026-12-10)

- `python -m tools.contrib release <lang> --repo <course> --device cuda --asr
  torch --push` merges `contributions` into `main`, deletes the mp3s of the
  changed entries once, then runs `tools/audio.py run --entries ...` with a
  fresh log dir `<repo>-logs/release-YYYYmmdd`. Unchanged lines reproduce
  exactly (per-line seeds), so only the new sentences sound different.
- It is resumable: state in `cache/contrib/<lang>-release.json`; rerunning
  skips mp3s already written. A scratch trial took ~800 s for 5 entries.
- `audio.py run --entries 12,345 [--redo]` is also the tool for re-recording
  a few words by hand (`--redo` deletes those mp3s first).
- Listen to the release's `REVIEW.md` like any other run.
