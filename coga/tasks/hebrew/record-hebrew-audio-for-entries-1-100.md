---
title: Record Hebrew audio for entries 1-100
status: done
owner: ehsmeng
contexts:
- course/audio
workflow:
  name: build/agent-then-review
  steps:
  - name: build
    skills: []
    assignee: agent
  - name: review
    skills: []
    assignee: owner
  - name: finalize
    skills: []
    assignee: agent
agent: claude
---

## Description

Record the Hebrew audio for entries 1-100 in `TowerOfLLM-Hebrew` with
`tools/audio.py` (Chatterbox Multilingual, which lists Hebrew). The owner first
picks the Hebrew voice from short test clips, as for French, because German's
first voice was bad and went unnoticed until late.

Done means: `tools/ref_he.wav` exists, its source is recorded as licence-clean
(see Context), and the owner picked it by ear. A 25-word trial was approved by
the owner. Every entry in `TowerOfLLM-Hebrew/json/entries/` (1-100) has a
matching pushed mp3 in `audio/`, and every line was Whisper-checked (the run
logs show it). Fallback lines are listed in `REVIEW.md` for the owner. The
hub's `tools/` changes and `tools/ref_he.wav` land on a branch and PR, with
passing tests (`.venv-tools/bin/python -m unittest discover tools`, German and
French unaffected).

### Steps under `build/agent-then-review`

- **build**
  1. **Voice candidates.** Make 3-5 candidate reference clips (~6-10 s) and
     have the owner pick one; gender does not matter. Each candidate speaks the
     same short Hebrew test: one pointed sentence plus a few niqqud-only
     homographs (e.g. סֵפֶר / סִפֵּר), rendered through Chatterbox with that
     reference, so the owner judges the actual output, not only the clip.
     Sources to try, licence first (see Context): Chatterbox's own default
     voice speaking Hebrew; a CC0/CC BY Hebrew speech corpus clip (e.g. Mozilla
     Common Voice Hebrew, licence to be confirmed from the official source);
     a bootstrapped clip (Chatterbox output from one of those, re-used as the
     reference). If the owner supplies a recording of a consenting speaker,
     include it. Record on the blackboard how each clip was made and the exact
     licence text or URL for its source. **Gate:** the owner picks the voice
     before anything else in build runs. Ask them if they are present;
     otherwise `coga block --task <id> --reason "pick the Hebrew voice"` and
     continue after `unblock`. Never run the trial on a voice the owner has
     not heard.
  2. **Adapt `tools/audio.py` for `he`**, with tests in `tools/test_audio.py`:
     `CARRIER` (a noun-phrase carrier, e.g. "הַמִּלָּה:"), `TARGET_DBFS`,
     `PAUSE`, number words if needed, and the Whisper match (see Context).
     Whether Chatterbox reads pointed or unpointed text better is a trial
     question: try both on the candidates' homographs.
  3. **25-word trial** (`--range 1-25`), detached, with checkpoint pushes.
     Write on the blackboard: timing per word, attempts per line, failed and
     fallback lines, and what the owner should judge by ear (voice, Hebrew vs.
     English loudness, headword cuts, homograph pronunciation).
- **review**: the owner listens to the trial and approves or writes feedback.
- **finalize**: apply the feedback; if the recipe changed, regenerate the trial
  and let the owner listen again (French needed two trials). Once approved,
  run 26-100, record PID, log path and status command. Finish with
  `coga mark done` only after `status` shows 100 mp3s, `check-push` is clean
  and the hub PR is merged.
  Record the homograph spot-check findings and update `course/audio` with the
  Hebrew voice decision and lessons.

## Context

### Licence rule (hard requirement, owner 2026-12-11)

The reference voice must be republishable under CC BY 4.0 (see `course/audio`).
Read the licence from the official source before making a candidate; a
candidate with an unclear licence is not shown to the owner.

- **Ruled out: Piper `he_IL-saspeech-medium`**, the only Piper Hebrew voice.
  It is trained on SASPEECH (openslr.org/134), "Custom non-commercial", owned
  by the Israeli Public Broadcast Corporation, and it is the voice of a real,
  identifiable journalist. Do not clone it or any other identifiable person
  without their consent.
- **Ruled out:** Meta MMS-TTS (CC BY-NC).
- **Allowed (owner, 2026-12-11):** anonymous CC0 donor clips such as Common
  Voice Hebrew count as consented (the donor released them under CC0). Still
  confirm the current terms at the official distribution point.
- English lines keep Chatterbox's default voice, unchanged.

### Hebrew-specific audio points

- Whisper returns unpointed Hebrew: compare after stripping niqqud and
  normalising. Check that prefix clitics (ו, ה, ב, ל, מ, ש, כ) and plene vs.
  defective spelling do not cause false mismatches. `hebrew/spelling.txt`
  already exists; add `hebrew/homophones.txt` only for real homographs.
- `norm()` already strips niqqud (סֵפֶר -> ספר). The maqaf joins words
  (עַל־יַד -> עליד) while Whisper likely writes "על יד": handle it.
- `hebrew/spelling.txt` exists as the word list's variant -> course spelling
  file, and `load_spelling` will read it as the audio lookup too. Check that
  this double use is right (defective -> plene is the useful direction) or
  give audio its own file.
- Chatterbox's tokenizer (`chatterbox/models/tokenizers/tokenizer.py`) calls
  `add_hebrew_diacritics` (Dicta, package `dicta_onnx`) on Hebrew text.
  `dicta_onnx` is not in `.venv`, so today Chatterbox warns and uses our
  pointed text as given. Installing it could re-point text we already pointed;
  adding it to `tools/audio-requirements.txt` is an explicit decision.
- Whisper's Hebrew is weaker than its French: name the model used and expect
  a higher fallback rate.
- Defaults to set for `he`: `number_words` has no Hebrew; `TARGET_DBFS` /
  `PAUSE` fall back to German values until set by ear; `HEAD_MAX_CUT_POS`
  (0.53) was measured on French headwords, so expect to retune it.
- Niqqud-only homographs (סֵפֶר sefer / סִפֵּר siper) pass Whisper either way:
  only listening catches a wrong reading. Spot-check them and record findings.
- The headword carrier must be a noun phrase (imperatives make verbs read as
  commands), and Hebrew is non-LEGACY, so it gets the stricter headword checks.
- Hebrew book 1 is 1-100 only; `hebrew/language.toml` has `code = "he"`.
- Tempo (owner, 2026-12-11): Hebrew book 1 is slowed to 0.9x like French
  book 1 (`TEMPO`, beginners): add `"he": (100, 0.9)`.
- The run host, two-job GPU setup and worktree rules are in `course/audio`.

### Inputs

The content is final: hebrew/switch-to-the-israeli-cast is done
(TowerOfLLM-Hebrew 238fc67, Israeli cast, entry 60 fixed), so audio can start.

### Out of scope

- Changing the TTS engine or the English voice; entries beyond 100.

<!-- Ticket guide — keep this comment when filling in or updating the ticket.
It documents field shapes; these are examples, not values to copy into every
ticket. Omit optional fields and sections until needed. Editing rules come
from the base prompt; body regions from coga/tickets; blackboard conventions
(superseded designs, draft cleanup, oversized notes) from coga/blackboard.
Write requirements under ### subheadings of Description or Context; any other
level-two heading above the fence does not reach the launch prompt.

FRONTMATTER
The real values are in this ticket's YAML header. Required ordinary-ticket
keys are title, status, owner, and workflow. A minimal draft has workflow: null.

    title: Fix retry diagnostics           # What the work is called; identity comes from the file path.
    status: draft                          # CLI state: draft, active, in_progress, paused, blocked, done, canceled.
    owner: human-name                      # Accountable human; receives notifications and owner gates.
    agent: codex                           # Optional configured main agent; activation supplies the default if absent.
    contexts:                              # Optional facts to include in every launch; attach only what is needed.
      - service/retries
    skills:                                # Optional ticket-wide procedures, in addition to workflow step skills.
      - infra/testing-conventions
    workflow: code/with-review             # Draft reference or null; live tickets have the frozen mapping below.
    secrets:                               # Optional environment names mapped to references, never credentials.
      - API_TOKEN: env:LOCAL_API_TOKEN
      - SERVICE_KEY: op://automation-vault/service/api-key

The agent choice is not the current operator or the ticket interviewer.
Omit empty contexts, skills, and secrets lists. Each secrets entry has exactly
one unique name (no COGA_ prefix); env: reads the operator's environment and
op:// reads a 1Password item at launch, exposing the value under the left-hand
name. An unavailable reference prevents launch. Never put a literal secret here.

A workflow must be selected before activation. Creation with --workflow, or
activation of a draft reference, freezes its steps. CLI transitions manage step;
do not rewrite a live snapshot or advance it by editing YAML. Frozen example:

    workflow:
      name: code/with-review                # Selected workflow name.
      steps:
        - name: implement                  # Ordered step name.
          skills:                          # Optional procedures for this step; plural, never skill.
            - code/implement
          assignee: agent                  # Role: owner, agent, or other-agent (the configured peer).
          requires: branch                 # Optional completion gate: branch or pr.
    step: 1 (implement)                    # One-based position plus name; CLI removes this on completion.

An omitted step assignee inherits the previous role; the first defaults to
owner. The current step determines who holds the ticket. There is no top-level
assignment field. Removed keys slug, human, assignee, and watchers are invalid.
There is no execution-mode field: a sibling ticket.py supplies a script phase.

Repo extensions are string fields declared under [ticket.fields.<name>] in
coga.toml: description explains the field, values restricts its choices,
default seeds it, and required prevents activation while it is empty. Actual
values live below the extensions marker comment in the YAML header. Preserve
them; do not invent extension fields or change their definitions in config.

Machine-owned fields: delegate freezes a recurring parent's bootstrap/<name>
target; period_generation identifies its materialized run. Both belong only on
period tasks directly under tasks/recurring/. launch_generation is megalaunch's
session claim. Preserve these fields; do not add or clear them yourself.

BLACKBOARD (BELOW THE FENCE)
Keep current decisions and their reasons, verification, next actions, and
blockers here. Update current values in place instead of appending stale copies.

Optional ## Dev: branch: <name> when created; pr: <full /pull/ URL> when opened;
worktree: <path> only for a sandbox clone. One field per line, notes on separate
lines, omit unknown values. For multiple owned branches, the first branch is
the workflow branch.

Optional ## PR: one fenced YAML mapping of PR-preparation receipts (title,
author, head/base OIDs, review depth, files, review, checks). Record only actual
implementation and evidence, never placeholders; coga/internals/pr-publication/
preparation owns the fields and the publishing workflow the review rules.

Optional ## Blockers and ## Blocker reminders are CLI-maintained. Preserve
blocker IDs, timestamps, actor names, resolved answers, and reminder fingerprints
with last_reminded timestamps; use lifecycle commands to block or resolve them.

Recurring parents (coga/recurring/<name>/ticket.md) take schedule and related
template settings owned by coga/recurring/templates; do not add them to an
ordinary ticket.
-->

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Build 1: voice candidates (2026-12-11)

Script: `cache/voice-he/candidates.py` (gitignored cache). Output in
`cache/voice-he/out/`: `<cand>.wav` = the reference clip (24 kHz, silence
trimmed), `<cand>-test.mp3` = the test spoken by Chatterbox with that
reference, `heard.txt` = Whisper small transcripts. Settings: t=0.6, cfg 0.5,
exag 0.4, seed 1000+line, every line at -17 dBFS RMS, 0.8 s gaps.
Test lines: 1 `הַמִּלָּה: טוֹב.`; 2 `הוּא הָיָה בְּאֵילַת, וַאֲנִי הָיִיתִי בִּטְבֶרְיָה.`;
3 `הוּא סִפֵּר לִי עַל הַסֵּפֶר.` (pointed); 4 the same unpointed;
5 `סֵפֶר. סִפֵּר.`; 6 `דָּבָר. דִּבֵּר.`

Candidates and sources:
- A-default: Chatterbox's built-in voice (`conds.pt` in ResembleAI/chatterbox,
  MIT incl. weights). No reference clip.
- B-fleurs-m1: FLEURS he_il train `6824914904809382990.wav` (male, 9.8 s).
- C-fleurs-m2: FLEURS he_il train `3491195261338276318.wav` (male, 9.2 s).
  Speaker-embedding cosine with B is 0.91, so B and C may be the same speaker
  (FLEURS gives no speaker IDs).
- D-fleurs-f1: FLEURS he_il train `8968800125961437474.wav` (female, 8.9 s;
  female clips are noisier, ~39 dB SNR against ~65 dB for male ones).
- E-boot-default: Chatterbox default voice speaking a Hebrew text
  (`boot_text` in the script), the output re-used as the reference (5.9 s). MIT.

Licences, read at the source on 2026-12-11:
- FLEURS: https://huggingface.co/api/datasets/google/fleurs → `license:
  cc-by-4.0`, `gated: false`; the card says "All datasets are licensed under
  the Creative Commons license (CC-BY)". Speakers are anonymous (only gender
  is given). CC BY 4.0, not CC0: attribution needed (Google FLEURS, CC BY 4.0).
- Common Voice Hebrew: https://mozilladatacollective.com/datasets/cmu5pryjm010xmi07rcfd1gs1
  ("Common Voice Scripted Speech 27.0 - Hebrew", 151 MB, licence
  "Creative Commons Zero v1.0 Universal (CC0-1.0)"). Download needs a signed-in
  Mozilla Data Collective account and its terms, so not fetched by the agent.
- Piper saspeech and MMS-TTS: ruled out in the ticket.

Early observations (Whisper small, one take each): Hebrew output is rough with
every voice. Whisper often writes ר as ל (ספל, דבל) and drops the opening ה
of הוּא / הַמִּלָּה. Expect a high fallback rate with Whisper small; step 2
should try a bigger Whisper. The pointed vs unpointed comparison is lines 3/4.

Owner feedback on round 1 (2026-12-11): none is good. D had the least
noise and sounds most Israeli, but speaks too fast to tell the syllables apart.
A, B, C and E sound like non-native speakers. The owner is considering option 4,
a consenting speaker they know recording a reference clip. Recording brief sent
(script below). Chatterbox uses the first 6 s of the reference for the speech
model (pace, accent: `ENC_COND_LEN`) and the first 10 s for the vocoder
(timbre: `DEC_COND_LEN`), so pace in the first 6 s matters most.
Proposed script: הַיּוֹם בַּבֹּקֶר הָלַכְתִּי לַשּׁוּק עִם חָבֵר טוֹב. קָנִינוּ לֶחֶם, גְּבִינָה וְעַגְבָנִיּוֹת, וְאַחַר כָּךְ יָשַׁבְנוּ בְּבֵית קָפֶה קָטָן לְיַד הַיָּם.

ElevenLabs licence check (owner asked, 2026-12-11; terms and use policy
updated 2026-10-09):
- Terms s.4(c)(ii) https://elevenlabs.io/terms-of-use: "you retain all rights
  in and to your Output". s.1(c): commercial use only on paid plans; free use is
  non-commercial.
- Use Policy s.12 https://elevenlabs.io/use-policy prohibits making Output
  available to third parties "on terms more permissive than those that apply to
  you". It also prohibits using Output "to develop, train, fine-tune, or improve
  any AI model or service", or "to research or develop products or services that
  compete with ours".
- Reading (not legal advice): CC BY 4.0 lets anyone reuse the audio for
  anything, AI training included, which our own terms forbid. So a CC BY grant
  looks "more permissive" and conflicts with s.12. Using an ElevenLabs clip as
  the Chatterbox reference is worse: it also touches the AI and competing-product
  clauses. Not licence-clean under the owner's rule without written permission
  from ElevenLabs.
- Hebrew is supported by eleven_v3 / v4 (https://elevenlabs.io/docs/models),
  not by Multilingual v2 or Flash v2.5. Changing the engine is out of scope.

## Decision: voice D, provisional (owner, 2026-12-11)

The owner picked D (FLEURS he_il train/8968800125961437474.wav, female,
CC BY 4.0) for now; they are looking for a consenting voice actor. Swapping
voices later means regenerating all Hebrew audio. Plan agreed: trial 1-25 with
D now, and decide on 26-100 once the voice question is settled.

## Dev

branch: hebrew-audio
pr: https://github.com/ehsmeng/TowerOfLLM/pull/41

## Build 2: tools/audio.py for he (hub branch hebrew-audio, uncommitted)

- `tools/ref_he.wav` = D's clip (24 kHz, silence trimmed, 8.9 s); provenance
  and the "Google FLEURS" credit in `voice_ref()`'s docstring.
- `CARRIER["he"] = "הַמִּילָּה: "`: written in the course's full spelling,
  which matches Whisper's unpointed spelling once the points are stripped.
  (A defective spelling, הַמִּלָּה, would become המלה against Whisper's המילה.)
- `TEMPO["he"] = (100, 0.9)`. TARGET_DBFS / PAUSE "he" set to German values
  explicitly, until judged by ear.
- `WHISPER_MODEL = {"he": "large-v3-turbo"}` (small stays the default).
  Compared on the voice-candidate takes: turbo heard D's lines 1, 3 and 6
  exactly, medium did the same, small only 3 and 6. Turbo: 1.7 s per check,
  ~4.9 GB GPU peak, against 0.96 s and 1.5 GB for small. Turbo once
  hallucinated "תודה רבה" ×3 on voice A; such a take fails the check anyway.
- `duration_ok` counts letters, not niqqud (`strip_marks`). `syllables()`
  counts Hebrew vowel points (`hebrew_syllables`: shuruq counts, shva doesn't,
  mark order ignored), so the cut-into-headword check works for Hebrew.
  `sound_tokens` splits on the maqaf. `norm()` already strips niqqud; it joins
  across a maqaf, and match_ratio ignores spacing, so עַל־יַד = "על יד".
- `hebrew/spelling.txt` used as the audio respelling too: its pairs map
  defective → plene (מאד → מאוד, היתה → הייתה, אתך → איתך), the direction
  Whisper needs. No separate file. No `homophones.txt` yet.
- `dicta_onnx` not installed (decision): course text is already pointed
  (Dicta nakdan + review); Chatterbox then uses our points as given.
- Pointed vs unpointed (candidate test, lines 3/4): unpointed
  `הוא סיפר לי על הספר` came out garbled with every voice (Whisper:
  "ושתי פעולי על הסב", "אוסיפול לילסה"); pointed was heard exactly by
  turbo for both A and D. → keep pointed text.
- No digits in Hebrew sentence text, so no Hebrew number_words.
- Tests: `Hebrew` class in tools/test_audio.py; full suite 322 OK.

## Build 3: 25-word trial 1 (done 2026-12-11 22:13)

- Worktree `../TowerOfLLM-Hebrew-audio` (detached at origin/main), log dir
  `../TowerOfLLM-Hebrew-audio-logs/trial1` (run.log, run.out).
- Started 2026-12-11 20:26, PID 2603161:
  `setsid nohup .venv/bin/python tools/audio.py run hebrew --repo ../TowerOfLLM-Hebrew-audio --range 1-25 --device cuda --asr torch --push --log-dir ../TowerOfLLM-Hebrew-audio-logs/trial1`
- Status: `.venv/bin/python tools/audio.py status hebrew --repo ../TowerOfLLM-Hebrew-audio`
- Risk to watch: entries 11-17 are bare prefixes (הַ, בְּ, לְ, שֶׁ, מִ, וְ)
  as headwords; Whisper may never write them as a word.

- Result: 25 mp3s pushed (TowerOfLLM-Hebrew 2f02470, ba1cf49, 130d516).
  6,350 s = 254 s per word (French: ~280 s with two jobs). 353 lines, 1,092
  tries (3.1 per line). 66 fallback lines (19%): 40 Hebrew, 26 English; 19 of
  25 words have one. GPU: 6.3 GB allocated, 7.6 GB reserved → one job only.
- **Bug: every headword kept the carrier.** All 14 carrier passes were cut at
  ~0.03 s, and each clip alone was heard as "המילה + word". Cause:
  `pause_cut(inner=True)` took the silence before the one-word carrier as the
  pause, and the alone check allowed 2 words. Fixed: the inner pause must follow
  sound, and an alone clip that starts with the carrier word fails. Test added.
- **English names had no tolerance** (names.txt was Hebrew only): 17 of the 26
  English fallbacks were names (Donnie, Danny, ILAT, Yassi, Eido). Fixed: Latin cast
  forms in `hebrew/names.txt` (the word list ignores them, 114 names load).
- **Hebrew names behind a prefix had no tolerance** (בְּעַכּוֹ heard as בעקו,
  מיטבריה). Fixed: `load_names` adds Hebrew names with HEBREW_PREFIXES.
  Whisper rarely knows עכו: heard as עקו, רכו, הכו, הכור, ברקו.
- `hebrew/homophones.txt`: אַתָּה עַתָּה (headword 8 heard as "המילה עתה").
- Tests 325 OK after the fixes.
- **Open: words run together.** Short Hebrew lines come back as one phonetic
  word: לוטוב, חוטוב, הולאידו, הירונית, זלי, זאתי. The ה of הוּא / הִיא is
  dropped, as in natural speech. A consonant-skeleton comparison (joined, אעהוי
  dropped) would pass 23 of the 40 Hebrew fallbacks, but it is loose: it also
  passes למאיה → "למאה" and לֹא הָיָה לִי → "לואי עלי". Not adopted; for the owner.
- **Open: bare prefix headwords** (הַ, בְּ, לְ, שֶׁ, מִ, וְ): Whisper can't write
  one alone (אה, Hah?, Devanagari and Cyrillic text). For the owner.
- **Open: "Yesss!"** (entry 10 English) can never match; change the text or keep the fallback.
- Next: rerun 1-25 as trial 2 in a fresh log dir with the fixes (seeds per line, so
  unchanged lines reproduce; headwords and name lines change).

## Build 4: 25-word trial 2 (started 2026-12-12 08:55, python PID 2643975)

- Owner (2026-12-12): change "Yesss!" in the JSON; re-record; "if a particular word
  does not pass at all, just take the sound file with least errors". So the check
  stays strict, and fallback lines (bare prefixes too) use the best take.
- Entry 10 English is now "Yes!" (TowerOfLLM-Hebrew 7764507). The book PDF still
  says "Yesss!" until it is next built.
- The fallback ranked carrier takes with the carrier counted, so for מִ "המילה מילה"
  beat a clean "מי". Fixed for `he` only (`SCORE_WITHOUT_CARRIER`, `after_carrier`).
- `hebrew/homophones.txt`: added מִ מִי and כׇּל קוֹל (identical sound). Tests 326 OK.
- Run: `--redo --entries 1,...,25 --batch 25 --log-dir ../TowerOfLLM-Hebrew-audio-logs/trial2`.
  Batch 25 because --redo leaves deleted files in the worktree, and a checkpoint
  can't rebase over them: one push at the end.
- Don't edit tools/audio.py while it runs. Next: compare with trial 1, write the
  listening list here, owner listens, commit the hub branch, `coga bump`.

### Trial 2 result (done 2026-12-12 10:11)

- 25 mp3s pushed in one commit (TowerOfLLM-Hebrew 6e02b0a). 4,468 s = 179 s per
  word (trial 1: 254). 353 lines, 772 tries (2.2 per line; trial 1: 3.1).
- 24 fallback lines (7%; trial 1: 66, 19%): 17 Hebrew, 7 English, in 15 of 25 words.
  Full list: `../TowerOfLLM-Hebrew-audio-logs/trial2/REVIEW.md`, raw takes in `rejected/`.
- Headwords: 24 of 25 pass. Fallback: 11 הַ (heard "אה"). No headword clip was heard
  with the carrier in it.
- Entries 26-100 at this rate: about 3.7 h.
- **Owner should judge by ear** (mp3s in `../TowerOfLLM-Hebrew-audio/audio/`):
  - Headwords Whisper passed in the phrase but heard differently as a clip:
    6 הוּא ("חו"), 7 הִיא ("תודה רבה"), 17 וְ ("זה"), 21 שֶׁל ("שלא"); and 11 הַ.
  - Least certain lines: 2 זֶה עִידּוֹ? ("זה ידע"), 22 דָּנִי הָיָה בְּעַכּוֹ? ("תניהיה ברקו"),
    22 לֹא הָיָה לִי. ("לואי עלי"), 23 הֵם מֵעַכּוֹ? and 24 אַתְּ מֵעַכּוֹ? ("מרקו").
  - Words run together (4, 6, 7, 19, 20, 25): natural speech or too slurred?
  - Voice D (provisional) and tempo 0.9: are the syllables clear enough?
  - Loudness of Hebrew against English.
  - Homographs read by the points: אַתְּ / אֶת (24, 13), שֶׁל (21), כׇּל (20).
- Hold 26-100 until the owner has approved the trial and decided on the voice.

## Review: owner feedback on trial 2 (2026-12-12)

- The only problem the owner has with trial 2: no gap between two sentences in one line (e.g. entry 10,
  first example, "יֵשׁ? כֵּן, יֵשׁ."). Wanted: **500 ms of silence between sentences in the target language**;
  the English translation stays as it is.
- It applies to all languages (code default, German included), but do **not** re-run French or German now.
- Then re-run Hebrew 1-25 with the change, and the owner listens again before 26-100.
- Cause: `lines()` sends the whole text as one line to Chatterbox; `PAUSE` is only added after each line.
- Suggested (not built or tested): keep one take per line, find the sentence boundary from Whisper's word
  times plus the quietest point between the two words, and bring the silence there to 500 ms. Do it after
  the tempo stretch, or 0.9x makes it 555 ms. The alternative, one take per sentence, gives clean
  boundaries but makes many very short prompts, which Chatterbox often hallucinates. A take whose
  sentences run together with no quiet point needs handling (reject, or sentence by sentence).
- The voice (D, provisional) was not mentioned; ask before 26-100.

## Finalize 1: 500 ms between sentences, trial 3 (started 2026-12-12 15:30, python PID 2676031)

- Owner (2026-12-12, in session): approved the gap method below; **voice D for 26-100** (decided).
  26-100 still waits for the owner's approval of trial 3 by ear.
- Built in tools/audio.py (hub branch hebrew-audio, 6e01900; not pushed yet, no PR yet). Code worktree:
  `cache/hub-hebrew-audio`; main checkout stays on main. One take per line; `sentence_gap` finds the
  quiet between the sentences, `spread` stretches each sentence on its own and sets the silence to
  `SENTENCE_PAUSE` (0.5 s). No pause in a take = retry; a fallback is split at its quietest point.
  All languages, LEGACY too; English lines unchanged; German/French not re-run. Tests 330 OK.
- Checked on the 24 two-sentence lines of 1-25, reproduced from their trial 2 seeds: silence came out
  0.47-0.51 s in all 24, and all keep the trial 2 take (23 pass; entry 14 "יֵשׁ לְעִידּוֹ?" was already a fallback).
- Run (from the code worktree): `--redo --entries 1,...,25 --batch 25 --push`, log dir
  `../TowerOfLLM-Hebrew-audio-logs/trial3` (run.log, run.out, REVIEW.md). One push at the end.
- Status: `.venv/bin/python tools/audio.py status hebrew --repo ../TowerOfLLM-Hebrew-audio`
- Next: compare with trial 2 (only two-sentence lines should differ), owner listens, then run 26-100
  (~3.7 h, fresh log dir), update `course/audio`, hub PR merged, `coga mark done`.

### Trial 3 result (done 2026-12-12 16:46)

- 25 mp3s pushed (TowerOfLLM-Hebrew d781ad7), 4,503 s, no errors. Every line uses the same take as trial 2
  (the chosen takes in the two run logs are identical), so only the sentence pauses changed: the 15 entries
  with two-sentence lines are longer, the other 10 have the same length. Same 24 fallback lines as trial 2.
- **Waiting for the owner to listen** (e.g. entry 10, first example). Then 26-100 with voice D.

## Finalize 2: entries 26-100 (started 2026-12-12 16:55, python PID 2699449)

- Owner approved trial 3 (entries 1-25 are final) and the 26-100 run, voice D.
- Run from `cache/hub-hebrew-audio`: `--range 26-100 --device cuda --asr torch --push`, log dir
  `../TowerOfLLM-Hebrew-audio-logs/run-26-100` (run.log, run.out, REVIEW.md), a push every 10 words.
- Status: `.venv/bin/python tools/audio.py status hebrew --repo ../TowerOfLLM-Hebrew-audio`
- If it dies: run the same command again, it skips finished mp3s. Don't edit tools/audio.py meanwhile.
- Then: `status` = 100, `check-push` clean, fallback list to the owner, homograph spot-check notes,
  update `course/audio`, merge main into hebrew-audio (only this ticket file conflicts: take main's), hub PR.
- 20:15: 46 of 75 words done, ~260 s per word; expected end ~22:20.
- `course/audio` drafted, uncommitted in `cache/hub-hebrew-audio` (one TODO line: 1-100 totals, homograph check).
- Owner approved (2026-12-12): after the run, add to TowerOfLLM-Hebrew README "Licence and credits" and push:
  "**Audio voice:** synthetic speech made with Chatterbox Multilingual; the Hebrew voice is based on a recording
  from [Google FLEURS](https://huggingface.co/datasets/google/fleurs), licensed under CC BY 4.0."

### Result 26-100 (done 2026-12-12 22:32)

- No errors. `status` 100/100, `check-push` clean, all 100 on origin/main (TowerOfLLM-Hebrew f9afe88).
- 1-100 (trial 3 + this run): 1,930 lines, 3,967 tries, 246 s per word; 109 fallback lines (96 he, 13 en) in 52 words,
  7 of them headwords. Combined list, worst first: `../TowerOfLLM-Hebrew-audio-logs/REVIEW-1-100.md`.
- Headword fallbacks: אַל/על, לוֹ/לא, אַף/עף sound the same, so likely fine; אָמַר (heard אמה) and הַ, כְּשֶׁ, מַשֶּׁהוּ need an ear.
- Homographs by niqqud in 1-100: only אֶת/אַתְּ (13, 24) and בַּיִת/בֵּית (51, 83). Not yet listened to.
- FLEURS credit pushed to the course README (333a4c3). Its status text still says entries, audio and book are not built: stale.
- `course/audio` finished; main merged into hebrew-audio (kept main's copy of this ticket); tests 330 OK; hub PR #41 open.
- Left: owner listens (re-record bad words with `--entries N --redo` in a log dir with failed.jsonl records, for fresh
  seeds), owner merges #41, then `coga mark done`, remove worktree `cache/hub-hebrew-audio`.

### Owner listening fixes (2026-12-12)

- 00043 headword had an extra "a-i": the doubled try's copies ran together and the cut kept the start of the second.
  Fixed in tools/audio.py (hub 2399fea: reject such a cut), re-recorded and pushed (90bef99). Only the headword changed.
- Suspects for the same fault by loudness at the cut, not listened to: 00047, 00067, 00074, 00086; less likely 00071.
  Asked the owner whether to re-record them.
- Owner (2026-12-13): 43 fixed; 47, 67, 74, 86 had the fault, re-recorded and pushed (fe24964), each ends cleanly; 74 is
  a fallback (Whisper hears עף/עב for אַף) and needs the owner's ear. Owner says 11, 62, 85 fine, 71 ends abruptly but ok.
- Owner (2026-12-13): 47, 67, 74, 86 good now. Merged hub PR #41 (c4e66b1). README status text updated and pushed (f60c0a1).
  Not reported on by the owner: the worst-scoring sentences (98, 41, 89, 43, 85) and the niqqud pairs (13, 24, 51, 83).
