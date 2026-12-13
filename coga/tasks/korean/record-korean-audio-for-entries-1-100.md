---
title: Record Korean audio for entries 1-100
status: in_progress
owner: ehsmeng
contexts:
- course/audio
- korean/content-generation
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
step: 3 (finalize)
agent: claude
---

## Description

Record the Korean audio for entries 1-100 in `TowerOfLLM-Korean` with
`tools/audio.py` (Chatterbox Multilingual; confirm it lists `ko`). The owner
first picks the Korean voice from short test clips, as for French and Hebrew.

Done means: `tools/ref_ko.wav` exists, its source is recorded as licence-clean
(see Context), and the owner picked it by ear. A 25-word trial was approved by
the owner. Every entry in `TowerOfLLM-Korean/json/entries/` (1-100) has a
matching pushed mp3 in `audio/`, and every line was Whisper-checked (the run
logs show it). Fallback lines are listed in `REVIEW.md` for the owner. The
hub's `tools/` changes and `tools/ref_ko.wav` land on a branch and PR, with
passing tests (`.venv-tools/bin/python -m unittest discover tools`; German,
French and Hebrew unaffected).

### Steps under `build/agent-then-review`

- **build**
  1. **Voice candidates.** Make 3-5 candidate reference clips (~6-10 s) and
     have the owner pick one; gender does not matter. Each candidate speaks the
     same short Korean test, rendered through Chatterbox with that reference,
     so the owner judges the actual output, not only the clip: one casual and
     one polite sentence (e.g. -아/어 vs. -아요/어요 endings), a number, and a
     few short bare headwords. Sources to try, licence first (see Context):
     Google FLEURS `ko_kr` (the Hebrew voice came from FLEURS), Zeroth-Korean
     (OpenSLR 40), Common Voice Korean, and Chatterbox's default voice speaking
     Korean as a baseline. If the owner supplies a recording of a consenting
     speaker, include it. Record on the blackboard how each clip was made and
     the exact licence text or URL for its source. **Gate:** the owner picks
     the voice before anything else in build runs. Ask them if they are
     present; otherwise `coga block --task <id> --reason "pick the Korean
     voice"` and continue after `unblock`. Never run the trial on a voice the
     owner has not heard.
  2. **Adapt `tools/audio.py` for `ko`**, with tests in `tools/test_audio.py`:
     `CARRIER` (a noun-phrase carrier, e.g. "단어:"), `TARGET_DBFS`, `PAUSE`,
     `TEMPO` (0.9x for book 1, as French and Hebrew), Korean `number_words`,
     the Whisper model, and the Whisper match (see Context).
  3. **25-word trial** (`--range 1-25`), detached, with checkpoint pushes.
     Write on the blackboard: timing per word, attempts per line, failed and
     fallback lines, and what the owner should judge by ear (voice, Korean vs.
     English loudness, headword cuts, casual vs. polite endings, numbers).
- **review**: the owner listens to the trial and approves or writes feedback.
- **finalize**: apply the feedback; if the recipe changed, regenerate the trial
  and let the owner listen again. Once approved, run 26-100, record PID, log
  path and status command. Finish only after `status` shows 100 mp3s,
  `check-push` is clean and the hub PR is merged. Update `course/audio` with
  the Korean voice decision and lessons.

## Context

### Licence rule (hard requirement, owner 2026-11-26)

The reference voice must be republishable under CC BY 4.0 (see `course/audio`).
Read the licence from the official source before making a candidate; a
candidate with an unclear licence is not shown to the owner. Licences below are
from memory and must be confirmed:

- **Candidates:** Google FLEURS `ko_kr` (CC BY 4.0; credit "Google FLEURS");
  Zeroth-Korean, openslr.org/40 (believed CC BY 4.0); Mozilla Common Voice
  Korean (CC0; anonymous CC0 donor clips count as consented, owner
  2026-12-11; the download needs a Mozilla Data Collective account, and the
  Korean set is small); Chatterbox's own default voice (MIT).
- **Ruled out:** KSS dataset (CC BY-NC-SA), Meta MMS-TTS (CC BY-NC),
  ElevenLabs (use policy, see `course/audio`). Piper has no Korean voice.
  Do not clone any identifiable person without their consent.
- English lines keep Chatterbox's default voice, unchanged.

### Korean-specific audio points

- Check how Chatterbox's tokenizer handles Hangul (it may decompose syllables
  into jamo) and whether any optional Korean dependency is missing from
  `.venv`; adding one to `tools/audio-requirements.txt` is an explicit decision.
- Whisper may space words differently from the course (particles, auxiliary
  verbs, compounds). Do not fail a line on spacing alone, but keep the match
  strict on the syllables themselves; put real homophones in
  `korean/homophones.txt` and spelling variants in `korean/spelling.txt`.
- Whisper writes numbers as digits or in either number system (Sino-Korean
  일/이/삼, native 하나/둘/셋); `number_words` must accept the forms the
  course uses.
- Name the Whisper model used (Hebrew needed `large-v3-turbo`, which leaves
  room for only one job on the 12 GB GPU) and expect a fallback rate between
  French and Hebrew.
- `names.txt` needs the Latin spellings of the cast too, for English lines
  (Hebrew lesson).
- Korean is non-LEGACY, so it gets the stricter headword checks; the carrier
  must be a noun phrase. Bare short headwords and endings (particles such as
  이/가, 은/는) will be hard for Whisper; owner listening to `REVIEW.md` is
  part of the job.
- Korean book 1 is 1-100 only; `korean/language.toml` has `code = "ko"` and
  `registers = ["casual", "polite"]`.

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

## Build progress

### Step 1: voice candidates (2026-12-13). Waiting for the owner to pick
- Chatterbox 0.1.7 lists `ko`. Its tokenizer splits Hangul syllables into jamo itself
  (`korean_normalize`, plain arithmetic), so no Korean dependency is missing from `.venv`.
- Licences, read from the official sources:
  - Google FLEURS: HF card README (`huggingface.co/datasets/google/fleurs/raw/main/README.md`)
    YAML `license: cc-by-4.0`; text: "All datasets are licensed under the Creative Commons
    license (CC-BY)". Credit "Google FLEURS".
  - Zeroth-Korean, openslr.org/40: "License: Attribution 4.0 International (CC BY 4.0)".
    Not tried: one 10 GB tarball (105 speakers). Held back for a second round.
  - Common Voice Korean: not tried (needs a Mozilla Data Collective account).
  - Chatterbox default voice: MIT (the package's built-in `conds.pt`).
- How the clips were made: `cache/voice-ko/candidates.py`, using the FLEURS `ko_kr` dev split
  (226 clips, downloaded to `cache/voice-ko/fleurs-dl`). Kept clips with 6.5-11 s of speech
  after trimming silence (top_db 35). Ranked them by noise floor and grouped speakers by
  Chatterbox voice-encoder cosine > 0.85 (9 speakers), then took the cleanest clip of the
  two cleanest female and two cleanest male speakers. Each clip is trimmed, resampled to
  24 kHz and peak-normalised to 0.9.
  - A-default: Chatterbox built-in voice
  - B-fleurs-f1: dev `13739283558221213629.wav`, 9.5 s, noise -42 dB
  - C-fleurs-f2: dev `2035815945356407947.wav`, 7.6 s, noise -33 dB (only 1 clip by this speaker)
  - D-fleurs-m1: dev `14312951511006146211.wav`, 7.6 s, noise -52 dB
  - E-fleurs-m2: dev `14672125264380305625.wav`, 9.4 s, noise -49 dB
- Test (one seed each, T 0.6 / cfg 0.5 / exag 0.4): 단어: 있어요. / 단어: 가. / 단어: 는. /
  내가 한 말이야. / 안에 사람이 있어요. / 네 시에 봐요. / 사람이 한 만 명 있어요.
  Output: `cache/voice-ko/out/<cand>-test.mp3`, the reference itself as `<cand>-ref.mp3`,
  and the Whisper large-v3-turbo transcripts in `out/heard.txt`.
- First look from Whisper, one take each, so only indicative: "단어: 가." is the weak line
  (A "파-노-카", C "탄오가", D garbled). 단어 was sometimes heard as 간어/관어/탄어. Whisper
  writes numbers as digits (네 시 → "4시", 한 만 → "1만"). number_words has to cover this.
- Owner, 2026-12-13: B and E are both OK. Asked to hear B on lines only a woman would say.
  Entries 1-100 have none (no 오빠/언니/누나/형, and the grammar doesn't mark the speaker's
  gender), so `cache/voice-ko/female_lines.py` renders 7 written test lines, 2 takes each
  (오빠/언니 address, 엄마 여기 있어, 아내, 우리 아들, 남자친구, 임신했어요), to
  `out/B-female-lines.mp3`. Whisper: 12/14 takes exact; misses are 민소 for 민수 and 네 for 내,
  one each.
- **Voice decision (owner, 2026-12-13):** lines only a woman would say use voice B
  (FLEURS dev `13739283558221213629.wav`), every other Korean line uses voice E
  (FLEURS dev `14672125264380305625.wav`). English lines keep Chatterbox's default voice.
  Entries 1-100 contain no woman-only lines, so all of 1-100 is voice E.
  How lines get marked for B: proposed to the owner, not decided yet.
- Owner chose option 1: a hub list `korean/female.txt` (exact texts), empty for 1-100.

### Step 2: tools/audio.py for ko (branch `korean/audio`, not committed yet)
- `tools/ref_ko.wav` = E, `tools/ref_ko_female.wav` = B (copied from `cache/voice-ko/out`).
  `voice_ref(code, voice)`; `load_voice_lines` reads `<lang>/female.txt`; `run` refuses to
  start if a listed line is in no entry (`missing_voice_lines`) or the female ref is missing.
  `Engine.line(..., voice=)` picks the conds, so English keeps the default voice.
- `CARRIER["ko"] = "단어: "`, `TARGET_DBFS` / `PAUSE` = German values until judged by ear,
  `TEMPO["ko"] = (100, 0.9)`, `WHISPER_MODEL["ko"] = large-v3-turbo` (one job on the GPU),
  `SCORE_WITHOUT_CARRIER` + ko.
- `GLUED_CARRIER` (ko): Whisper often writes "단어: 가." as one word "단어가" (noun + particle).
  `glued_carrier()` accepts it, the cut then needs a real pause inside that word (inner
  pause_cut from the word start), and the "carrier still in the clip" check also catches
  a glued "단어…" heard alone. cut_into_headword is skipped for it (the span holds the carrier).
- Numbers: `number_words(n, "ko")`: native 1-99 in every form (하나/한, 넷/네/넉/너,
  스물/스무) and then Sino-Korean up to 99,999,999. `spell_symbols` (ko) splits "4시" into "4 시"
  and drops thousands commas.
- Spacing: already ignored by `match_ratio` (joined compare); syllables stay strict.
- `syllables()` counts Hangul blocks.
- Names: `load_names` adds the Hangul cast with particles (`KOREAN_SUFFIXES`: 민수가, 서울에서).
  Hangul names are compared by jamo at >= 0.8 (`HANGUL_NAME_RATIO`), so 민소 passes for 민수,
  but 미나가 fails for 민수가. Other languages keep the character ratio of 0.6.
  `korean/names.txt` gets the Latin cast and cities (Hyeonu too: some English lines spell
  현우 that way; content left as it is). Latin forms can't reach words.json (forms are Hangul).
- `korean/homophones.txt`: 내/네, 내가/네가, 게/개, 에/애, 돼/되 (merged ㅐ/ㅔ, ㅙ/ㅚ).
- Tests: `tools/test_audio.py` class Korean (9 tests). Full suite: 407 tests OK.
- No new dependency: Chatterbox splits Hangul into jamo itself.

### Step 3: 25-word trial (started 2026-12-13)
- Worktree `../TowerOfLLM-Korean-audio` (detached, origin/main ab46835), logs in
  `../TowerOfLLM-Korean-audio-logs/` (run.out, run.log, progress.jsonl, REVIEW.md).
- Run 1 (PID 2869784) died at entry 5 ("준호야, 여기 있어.", try 1): CUDA device-side assert in
  S3Gen. Cause: Chatterbox's multilingual generate() doesn't drop speech tokens >= 6561 (the
  English tts.py does). Fix: a second runtime patch (`TOKEN_PATCH_*`, `PATCHES`) adds that
  filter. The same seed then gave a 2.96 s take. German, French and Hebrew can't change: such a
  take always crashed. 2 tests. Entries 1-4 were done before the crash; entry 5 reruns on fresh
  seeds (failed.jsonl).
- Run 2: PID 2873030 (setsid forks: `$!` is the wrapper, find the job with `pgrep -af "python tools/audio.py"`). Status: `.venv/bin/python tools/audio.py status korean --repo ../TowerOfLLM-Korean-audio --range 1-25`
- Run 2 ended 18:46: `RUN end: 21 written (8 with fallback lines to review), 3580s`.
  `status` shows 25/25 mp3s; pushed, TowerOfLLM-Korean main = 465c2fd (3 checkpoint commits).

#### Trial results (1-25)
- 445 lines, 750 tries: **1.69 tries per line** (Hebrew 2.1). **155 s per word**, one job
  (Hebrew 246). About 4.3 h for 26-100 at this rate, more because later entries are longer.
- **10 fallback lines (2.2%)** in 8 words, 5 Korean and 5 English. **No headword fallbacks.**
  - 00002 야 '나야?': heard "나야" + invented Korean junk (junk cut off). Listen.
  - 00006 너 '너야?' and '너야!': heard '오야' both times. Listen: 너 or 오?
  - 00011 저 '저 여기예요!': heard + junk "뿜데 0 대 1을 2에" (cut off). Listen.
  - 00014 는 '저는 여기예요.': heard 여기에요, the same sound. **Fixed in the check since**
    (`korean_yeyo`).
  - EN 00005 'Hyunwoo, stay here.': heard "Hyun Woo". **Fixed since** (match_ratio joins words
    before the name tolerance).
  - EN 00007 "Eh, it's fine." heard "Hey"; 00018/00020 "...in Incheon" heard "an Incheon";
    00019 'Are you going too?' heard "to" (an English homophone; not added: it would change
    the English check for every language).
- **Headwords:** the carrier "단어: X." passed only 9 of 34 tries (French "Le mot :" 53/62).
  Chatterbox runs 단어 and the headword together ("no pause before the headword", 8), or says
  the carrier wrong (관어, 한오, 히타노). The rotation took over: of the 25 headwords, 9 passed
  with the carrier, 7 doubled ("왜, 왜." cut to one), and 9 bare ("여기."). Average 3 tries.
  Whisper never wrote carrier + particle as one word, so `GLUED_CARRIER` never fired.
  A carrier test like French's (another carrier, e.g. "다음 단어: ") would cost a run; it's
  for the owner to decide.
- 00017 이 passed as Whisper "2.": Sino-Korean 이 = 2, so the number check counts it. Correct.

#### Owner: what to judge by ear
- Voice E overall, Korean vs English loudness (both still German's levels: head -14,
  target -17, en -20 dBFS), and the 0.9x tempo.
- Headword cuts, especially **00018 이야** and **00020 이에요**: their cut clip alone was
  heard as "야" / "예요", so the 이 at the start may be clipped. Also 00008 왜, 00013 가 and
  00021 그 (cut out of a doubled take).
- Casual vs polite endings: 00005 있어 (casual) against 00010 예요 and 00020 이에요 (polite).
- Numbers: 00012 네 has "네 시에 봐요." (four o'clock).
- The fallback list: `/home/ehsmeng/TowerOfLLM-Korean-audio-logs/REVIEW.md`; mp3s in
  `/home/ehsmeng/TowerOfLLM-Korean-audio/audio/`.

#### State of the hub branch
- `korean/audio`: committed after the session as 561d85b (rebased on main, pushed to
  origin/korean/audio, no PR yet). It holds tools/audio.py,
  tools/test_audio.py, korean/names.txt, korean/homophones.txt, korean/female.txt,
  tools/ref_ko.wav, tools/ref_ko_female.wav. 411 tests OK.
- The two check fixes (korean_yeyo, joined-before-names) came after the trial. They only
  change which takes pass, and only on lines that failed before. The trial mp3s were not
  regenerated.

## Review (owner, 2026-12-13)
- **Trial 1-25 approved by ear:** "everything sounded well so far. Let's do the rest." No
  recipe changes, so the trial isn't regenerated.
- Since the trial, the hub branch has two check fixes (korean_yeyo, joined-before-names).
  They only affect lines that failed. 26-100 runs with them.
- **Owner request for finalize:** when all 100 mp3s are done, report which mp3s contain
  female-voice lines (`[ko] female voice` in run.log). The owner expects that voice to be
  too quiet. For 1-100 `korean/female.txt` is empty, so the expected answer is none, and
  that should be confirmed from the 26-100 run log ("0 female-voice lines").
- Also in this session, outside the audio scope: the Korean book's word spaces were widened to
  250% (owner; 200% first): hub PR #48 (https://github.com/ehsmeng/TowerOfLLM/pull/48, branch
  korean/pdf-spacing), rebuilt book pushed to TowerOfLLM-Korean a41845a. Merge the PR together
  with the audio PR. **Merged by the owner 2026-12-13.**

## Finalize
- 26-100 run started 2026-12-13 19:20 from hub worktree `cache/hub-korean-audio` (branch
  korean/audio, 561d85b); course worktree moved to origin/main a41845a first. Job PID 2897091,
  log `/home/ehsmeng/TowerOfLLM-Korean-audio-logs/run.out` (same log dir as the trial).
  Status: `.venv/bin/python tools/audio.py status korean --repo ../TowerOfLLM-Korean-audio`
  (run from `cache/hub-korean-audio`). Expected ~3.5-4.5 h.
- run.log 19:21:44: "0 female-voice lines", so no mp3 in 26-100 uses voice B (owner's question).
- Run ended 2026-12-13 23:31: `RUN end: 75 written (18 with fallback lines to review), 14982s`.
  `status`: 100/100 mp3s; `check-push`: OK; origin/main of TowerOfLLM-Korean has 100 files in
  audio/ (HEAD 3db1692).
- 26-100: 1,517 lines, 2,499 tries (1.65 per line), 199 s per word, headwords 3.9 tries.
  1-100 overall: 39 fallback lines in 26 words (2%), headword fallbacks 00027 거, 00039 것,
  00096 지. 29 of them are in 26-100 (19 Korean, 10 English). Full list:
  `/home/ehsmeng/TowerOfLLM-Korean-audio-logs/REVIEW.md`. Worth noting: 00055 게 (3 lines
  heard as 개/걔, the 게가 form isn't in homophones.txt), 00051/00052 English "ten thousand"
  heard as "10,000" (the English check rejects 10,000 and 10000 for "ten thousand", match 0.72; not fixed), 00062 '지수 건'
  heard '수건', 00027 '내 거'/'엄마 거' heard as 내가/엄마가.
- Female voice: 0 female-voice lines in both runs, so no mp3 in 1-100 uses voice B.
- Hub PR #49 https://github.com/ehsmeng/TowerOfLLM/pull/49 (korean/audio, rebased on main, plus
  the course/audio update). 411 tests OK. Waiting for the owner to merge; then `coga mark done`.
