---
title: Generate French audio files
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

Generate one mp3 per French word entry for book 1 (forms 1–1,000), in the same
format as the German course: the headword, then each French sentence followed
by its English translation. Output is `audio/<stem>.mp3` in the
`TowerOfLLM-French` course repo, with the same stem as the entry JSON. The
French content and PDF are finished, so audio is the last missing output.

The English lines keep the American voice used in the German audio. That is
Chatterbox's default voice, which `tools/audio.py` already uses for every
`en` line, so nothing changes there. The French voice and the other
parameters are not settled: they are sorted out on a 25-word trial
(`--range 1-25`) before the full run.

Done means every entry in `TowerOfLLM-French/json/entries/` (1,000 files) has
a matching, pushed mp3 in `audio/`, every line was Whisper-checked, the lines
that fell back to a best take are listed for the owner in `REVIEW.md` in the
log dir, and the hub's `tools/` changes are committed with passing tests
(`python3 -m unittest discover tools`, which must still pass for German).

### Steps under `build/agent-then-review`

- **build**
  1. Make a few candidate French reference clips (e.g. Piper French voices,
     male and female, about 6 s each, as `ref_de.wav` was made) and have the
     owner pick one. It becomes `tools/ref_fr.wav`. Record on the blackboard
     how the chosen clip was made and its source voice's licence.
  2. Adapt `tools/audio.py` for French (see Context), with tests.
  3. Run the 25-word trial, detached, with checkpoint pushes to the course
     repo. Write on the blackboard: timing per word, attempts per line, the
     failed and fallback lines, and the points the owner should judge by ear
     (French voice, French vs. English loudness, headword cuts, pauses).
- **review**: the owner listens to the trial and approves or writes feedback.
- **finalize**: apply the feedback. If the recipe changed, delete and
  regenerate the trial mp3s and let the owner listen again; expect more than
  one round (German needed three pilots). When the owner approves, start the
  full run for 1–1,000 as a detached process, record its PID, log path and
  status command on the blackboard, and end the session. A later session runs
  `coga mark done` only after `status` shows 1,000 mp3s and `check-push` is
  clean.

## Context

### Decisions (owner, 2026-12-06)

- Scope is all 1,000 forms, as in German; the first 25 are the trial.
- English voice: unchanged (Chatterbox default, the American voice).
- French voice: the agent proposes candidate clips, the owner picks.
- One ticket for trial and full run, as in German: tuning rounds after the
  review happen inside finalize.
- Homophones: a heard homophone counts as a match on the headword line, via a
  per-language table (details below).
- No target fallback rate is set; report the trial's rate and let the owner
  judge.
- Trial mp3s are pushed to `TowerOfLLM-French` as they are generated. This
  overrides the workflow's "don't commit yet": the run is long and resumable.
- Run host is this machine (`super`): GTX TITAN X 12 GB, 32 cores, venv
  `~/TowerOfLLM/.venv` (Python 3.11, torch 2.6.0+cu124). Run with
  `--device cuda`.
- The run works in a dedicated git worktree of the course repo,
  `~/TowerOfLLM-French-audio`, so checkpoint commits never touch
  `~/TowerOfLLM-French`. Code and venv come from the hub checkout. Logs go to
  `~/TowerOfLLM-French-audio-logs/` (the tool's default, `DIR/../<name>-logs/`).

### What has to change in `tools/audio.py`

Usage and the recipe are in the module docstring and constants. It is
language-neutral in its interface (`run french --repo DIR`) but these parts
only know German. Treat the list as a starting point and grep for more:

- `voice_ref`: `run` exits with "no voice reference" until
  `tools/ref_fr.wav` exists.
- Number words (`_UNITS`, `_TENS`, `_BIG`, `_ONE`, `number_words`): only `de`
  and `en`. Whisper writes number words as digits, so without a French
  mapping such a line fails every retry. French needs its own composition
  rules (`vingt et un`, `soixante-dix`, `quatre-vingts`, `un`/`une`).
  The entries contain no digits, so the exposure is Whisper writing digits
  for number words; `un`/`une` are everywhere as articles, so the French
  `_ONE` list matters most. The `$` handling in `Engine.check` is
  English-only.
- Transcript normalising (`norm`): accented letters and `œ` already survive
  because `\w` is Unicode, and apostrophes and hyphens are stripped on both
  sides (`l'école` becomes `lécole`). The real risks are Whisper writing
  `oe` for `œ` and splitting hyphenated forms (`États-Unis`, `peut-être`)
  or elisions into two words. Apostrophe headwords are `aujourd'hui` and
  `quelqu'un`.
- Homophone headwords: `Engine.check` requires the last heard word of the
  headword line to equal the headword exactly. French has many headwords
  that sound alike (`il`/`ils`, `elle`/`elles`, `est`/`es`/`et`, `ce`/`se`,
  `a`/`à`, `ou`/`où`, `la`/`là`), and seven of them are in the first 25
  (`il`, `est`, `elle`, `et`, `es`, `ils`, `elles`). Unhandled, each burns
  all 12 `HEADWORD_ATTEMPTS` and falls back. Add a French homophone table
  (keyed by language, headword line only) so a heard homophone counts as a
  match. Sentence lines keep the exact match.
- `CARRIER = "Das Wort: "` in `headword_spellings`: needs a French carrier
  phrase, and `pause_cut` assumes the carrier ends in the "t" closure of
  "Wort". The capitalised variant gives `A.` for `a`. About 43 headwords
  have two letters or fewer, the case that hallucinated most in German.
- `TARGET_DBFS` and `PAUSE` are keyed by line kind, not language, and were
  set by ear for the lower German voice. Make them per language so French
  can differ while German keeps its values.
- Defaults such as `code: str = "de"`, the argparse help and docstrings.
- Names: the name-tolerant match reads the hub's `french/names.txt`.

Keep every change keyed by language code so German output is unaffected.
`tools/test_audio.py` covers the pure helpers; add French cases there.

### Lessons from the German run

- Never edit `tools/audio.py` while a run is using it: the process keeps the
  old code, and a restart costs the word in progress.
- Verify before the long run that the worktree can push non-interactively
  (`check-push`). `check_push` rebases the worktree onto origin/main first.
- A word whose line never passes gets a best-take mp3 plus a `review.jsonl`
  record with its takes in `rejected/<word>/`; the owner listens to those.
  `failed.jsonl` is for unexpected errors only.
- German on this GPU: about 9 s per try and 330–340 s per word for one job,
  6.5–8 s per try with two jobs sharing the GPU (12 GB fits two, split by
  `--range`, each with its own worktree and log dir; `REVIEW.md` is per log
  dir, so merge them at the end). That is roughly 4 days for one job and 2
  for two. Measure the trial and put a French estimate on the blackboard.
- Run command used for German on this machine (adapt paths and range):
  `cd ~/TowerOfLLM-audio && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8
  setsid nohup ~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py run
  german --repo ~/TowerOfLLM-audio --range 1-600 --push --device cuda
  --asr torch >> <log dir>/run.out 2>&1 < /dev/null &`. `--asr torch` runs
  Whisper on the GPU; the default faster-whisper backend is CPU-only and
  slow here (no AVX2).
- The audio venv has no `anthropic`, so run the test suite with system
  `python3 -m unittest discover tools`, not `.venv/bin/python`.
- Piper is not installed. Put it in a throwaway venv under `cache/`, never
  in the pinned `.venv`. Piper voice licences vary per voice: read the
  chosen voice's model card before using its clip.
- The German ticket (`coga/tasks/generate-german-audio-files/ticket.md`,
  done) holds the full history of the recipe if a decision needs its reason.

### Out of scope

- Changing the TTS engine or the English voice.
- Forms beyond 1,000, and regenerating any German audio.

### Context to correct in the same change

`coga/contexts/course/audio/SKILL.md` is attached and partly stale. Where it
disagrees with this ticket, the ticket wins; fix it in finalize:
"`number_words` only knows German and English", "a word with a line that
never passes gets no mp3" (the tool now ships the best take and logs it),
"the owner chose CPU on a separate machine", and the two-week estimate.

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

## Build, 2026-12-06

### Step 1: French reference clip (owner picked `siwis-female.wav`, 2026-12-06)

Candidates in `cache/ref-candidates-fr/` (gitignored), made with Piper 1.9.0 in
the throwaway venv `cache/piper-venv` (models in `cache/piper-voices/`), each
about 6.5 s, default settings, text: "Bonjour et bienvenue. Aujourd'hui, nous
allons apprendre quelques mots de français, tranquillement, un par un."

Command: `echo "<text>" | cache/piper-venv/bin/python -m piper -m
cache/piper-voices/fr_FR-<voice>.onnx [-s <speaker>] -f <out>.wav`

| clip | Piper voice | dataset licence (model card) | note |
|---|---|---|---|
| `siwis-female.wav` | fr_FR-siwis-medium | CC BY 4.0 | fine-tuned from US English hifi_tts_92 |
| `upmc-jessica-female.wav` | fr_FR-upmc-medium, speaker 0 | CC BY-SA 4.0 | same base as siwis |
| `upmc-pierre-male.wav` | fr_FR-upmc-medium, speaker 1 | CC BY-SA 4.0 | same base as siwis |
| `gilles-male.wav` | fr_FR-gilles-low | CC0 | 16 kHz; lacks the nasal-vowel phoneme (Piper warns), so nasals are off |
| `tom-male.wav` | fr_FR-tom-medium | AGPLv3 | 44.1 kHz |

Not made: fr_FR-mls-medium (125 unlabelled speakers, CC BY 4.0).
The clip is a prompt-only reference, as `ref_de.wav` was; none of these
licences was checked beyond the model card.

Chosen: `siwis-female.wav`, copied unchanged to `tools/ref_fr.wav` (22.05 kHz
mono, 6.2 s). Source voice Piper `fr_FR-siwis-medium`: SIWIS dataset CC BY 4.0,
fine-tuned from the US English hifi_tts_92 base model (model card only).

### Step 2: `tools/audio.py` for French (uncommitted in the hub)

All keyed by language; German values and behaviour are as before, except the
shared matching fixes marked (shared).

- Carrier: `CARRIER = {"de": "Das Wort: ", "fr": "Le mot : "}`;
  `headword_spellings(form, code)`.
- `TARGET_DBFS` and `PAUSE` are per language (`recipe()`); French starts with
  the German values, to be set by ear after the trial.
- Homophones: new hub input `french/homophones.txt` (424 groups), read by
  `load_homophones`. On the headword line (all three spellings) a heard member
  of the headword's group counts as the headword. Built from the kaikki French
  IPA for the 1,000 headwords against the 5,000 forms of words.json, with
  e/ɛ, ø/œ/ə and a/ɑ merged, then edited by hand; method in the file header.
  41 headwords had no IPA and got hand-written groups.
- Spelling (found while building, not in the ticket): the course uses the 1990
  rectified spelling (`connait`, `diner`, `plait`, `coute`) and Whisper writes
  the traditional one, which would fail every retry. Heard French words are
  respelled through the existing `french/spelling.txt` (`load_spelling`).
- Numbers: French 0–999,999 (`_fr_number`), `un`/`une`. `spell_symbols`
  turns `4 $`, `10 €`, `3h`, `15h30`, `30 000`, `1er` back into words (French
  only; the English `$4` rule is unchanged).
- (shared) `spell_numbers` prefers the target word at the same position, so
  "1 homme et 1 femme" matches "un homme et une femme".
- (shared) `norm` spells `œ`/`æ` out as `oe`/`ae` on both sides.
- (shared) a headword that Whisper splits ("après midi") is still found
  (`headword_tail`).
- `LanguagePaths.homophones` / `.spelling` in `tools/schema.py`;
  `docs/format.md` lists the two files.
- Tests: `French` class in `tools/test_audio.py`; `python3 -m unittest
  discover tools` passes (210 tests).

### Step 3: trial

- Worktree `~/TowerOfLLM-French-audio` (detached at origin/main), `check-push`
  OK. Logs: `~/TowerOfLLM-French-audio-logs/`.
- Run command (from the hub; the language dir must be absolute or relative to
  the hub, not to the worktree):
  `cd ~/TowerOfLLM && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8
  setsid nohup .venv/bin/python tools/audio.py run ~/TowerOfLLM/french --repo
  ~/TowerOfLLM-French-audio --range 1-25 --push --device cuda --asr torch >>
  ~/TowerOfLLM-French-audio-logs/run.out 2>&1 < /dev/null &`
- Status: `.venv/bin/python tools/audio.py status french --repo
  ~/TowerOfLLM-French-audio --range 1-25`
- Checkpoint: trial 1–25 finished 2026-12-06 22:49, 25/25 mp3s, pushed to
  `TowerOfLLM-French` main (HEAD 816cbf5, three commits). One job on the GPU.

Trial numbers (progress.jsonl):

- 25 words, 269 lines, 458 attempts, 2,411 s: 96 s per word, 1.70 attempts
  per line, 5.3 s per attempt, 10.8 lines per word (early entries are short).
- Estimate for 1–1,000: the entries hold 10,587 sentences, so about 22,200
  lines; at 1.70 x 5.3 s that is about 55 h (2.3 days) for one job, roughly
  half with two jobs if the GPU sharing behaves as in German. Later lines are
  longer, so treat it as a lower bound.
- Headword line: 22 of 25 passed on the first try (`il`, `est`, `elle`,
  `et`, `es`, `ils`, `elles` included); `les` took 4, `nous` 5, `ce` failed
  all 12.
- Fallback: 10 lines in 5 of 25 words (3.7 % of lines), all in `REVIEW.md` /
  `review.jsonl` in the log dir, takes in `rejected/<word>/`:
  - `00004 ce` headword: every try hallucinated ("Si. Si.", "sous", "Le mot
    se suit"); the mp3 uses "Ce" cut at 0.28 s before a junk tail.
  - `00007 avec` English "She's with Yidir.": heard "Yiddur" plus a long junk
    tail, cut off.
  - 8 French sentence lines where Whisper wrote a homophone and nothing else
    differed: `Es-tu …` heard as "Et tu" / "est-tu" (`00019 es`, `00021
    nous`, `00023 elles`), and `… avec elles` heard as "elle" in 6 of the 7
    sentences of `00023 elles`. Each burned all 8 tries.

For the owner to judge by ear (trial mp3s in `~/TowerOfLLM-French-audio/audio/`
or the course repo):

1. French voice (siwis reference) across words; whether it stays the same
   voice from line to line.
2. French vs. English loudness. Levels are still the German ones (headword
   -14, French -17, English -20 dBFS); the German +3 dB was for a lower male
   voice, so the female French voice may now be too loud against the English.
3. Headword cuts after "Le mot :" (no "t" closure as after "Wort"): clipped
   onsets or a trace of "mot", especially `00004 ce`, `00016 les`, `00021 nous`.
4. Pauses (1.5 s after the headword, 0.5 s after French, 0.9 s after English).
5. Decision wanted: sentence lines are matched exactly (ticket decision), but
   8 of the 10 fallbacks were sentence-line homophones that Whisper cannot
   hear apart (`elles`/`elle`, `es`/`est`/`et`). Plural and verb-form
   headwords come up all through the book, so this will be the main fallback
   source in the full run. Option for finalize: accept a homophone on a
   sentence line when it stands where the target word stands. Cost: a take
   that really says the wrong homophone passes, which is inaudible by
   definition; `REVIEW.md` gets much shorter and the run faster.
6. `00023 elles`: listen to the six fallback lines; they are probably fine
   takes (see 5).

Not done / open:

- Hub changes are uncommitted (workflow: commit in finalize): `tools/audio.py`,
  `tools/schema.py`, `tools/test_audio.py`, `tools/ref_fr.wav`,
  `french/homophones.txt`, `docs/format.md`.
- `coga/contexts/course/audio/SKILL.md` corrections are for finalize.
- `cache/piper-venv`, `cache/piper-voices`, `cache/ref-candidates-fr` can be
  deleted once the voice is final.

### Entry edits during review (owner, 2026-12-07)

- `00010 ne` gained "Je ne sais pas." and `00022 ils` gained "Ils ne sont pas
  ici." (both ahead sentences; course repo commit 3d1cd2b). Owner: no PDF or
  mp3 regeneration for now. So `00010 ne.mp3` and `00022 ils.mp3` from the
  trial and `first 1000 french words.pdf` are stale: in finalize, delete and
  regenerate those two mp3s (or all trial mp3s if the recipe changes) and
  rebuild the PDF.
- Hub code for French audio is committed (567686d).

## Review round 1: owner feedback (2026-12-07) and diagnosis

Owner feedback on trial 1–25:

- English lines: do not speak what is in parentheses ("(plural)", "(formal)",
  "(feminine)"); fine in print, confusing by ear.
- Headword is not the word: `00003 elle` (noise), `00005 je` ("bojeu"),
  `00009 lui` (puff of white noise), `00018 tu` (loud puff of pink noise),
  `00020 vous` (starts right, chopped off early), `00023 elles` ("space
  sound").
- Noise between lines: `00007` just before "Is it with her?"; `00023` before
  "Are you with them?" (music effect / fart sound).
- Not yet answered by the owner: voice, loudness, pauses, and the
  sentence-line homophone decision (point 5 above).

Diagnosis from run.log (no audio re-analysis yet):

- Bad headwords: all passed Whisper on try 1, so nothing retried; the cut is
  wrong, not the take. Good headwords were cut at 0.59–0.74 s; the bad ones at
  1.14–1.22 s (`elle`, `lui`, `tu`, `vous`, `elles`), i.e. after the word, so
  the clip is trailing noise, then amplified to -14 dBFS. In four of those
  Whisper wrote the headword with guillemets or a hyphen ("« elle »",
  "-tu ?"), which shifts the word list `pause_cut` works from. `je` was cut at
  0.44 s, inside "mot": no pause was found after the vowel-final "mot", the
  risk noted for the French carrier.
- Parentheses: 220 English lines contain them (166 "(formal)"); no French
  line does.
- `00007`: the French line "C'est avec elle ?" passed with a 1.5 s span
  (similar lines 0.9 s) and the end cut ran on to its cap: a non-speech tail
  inside an accepted take.
- `00023`: the noise is the tail of fallback French takes ("Es-tu avec
  elles ?", "Tu es avec elles ?", cut at 2.1–2.3 s), chosen only because
  every take failed on the `elles`/`elle` homophone.

Proposed for finalize (not started; owner to confirm):

1. Speak English without parenthesised parts (print keeps them); the Whisper
   check uses the same stripped text.
2. Headword cut: ignore punctuation-only Whisper words; reject a carrier take
   when no pause is found before the headword, or when the cut clip is far
   quieter than the take (noise), so it retries instead of shipping.
3. Try a carrier ending in a stop, "Écoute : <mot>.", as "Wort" does, and
   compare with "Le mot :" on the 25 headwords before choosing.
4. Reject a take whose end cut runs to the cap (sound still going after
   Whisper's last word).
5. Accept homophones on sentence lines (position-matched), pending the owner.
6. Then delete and regenerate all 25 trial mp3s for a second listen.

## Review round 1 applied; trial 2 (2026-12-07)

Owner decisions (2026-12-07): the six proposed fixes approved, including
homophones on sentence lines. French voice and level are good. French should
be about 10 % slower for beginners if quality does not suffer, but only for
words 1–1,000, not for a later book.

Done in this (review-step) session, at the owner's direction; hub changes
uncommitted (`tools/audio.py`, `tools/test_audio.py`), tests pass (216):

- `LEGACY = {"de"}`: German keeps the old recipe (parentheses spoken, none of
  the new take checks). Everything below applies to other languages.
- `spoken_text`: parenthesised remarks are not spoken (both languages' lines).
- Headword cut: punctuation-only Whisper words dropped; the cut is the first
  pause of at least 0.06 s after the start of the carrier's last word that
  sound follows (`pause_cut(inner=True)`); a carrier take fails if there is no
  such pause, if the cut clip's peak is more than 20 dB under the take's, or
  if Whisper hears the cut clip alone as nothing or as more than two words.
- A take still sounding at the END_RUN cap fails the duration check.
- `same_sounding`: on a sentence line a heard homophone in the target word's
  place passes (hyphens and apostrophes split words; names tolerated).
- `TEMPO = {"fr": (1000, 0.9)}`: French lines (headword and sentences) of
  entries 1–1,000 are slowed to 0.9 with ffmpeg `atempo` (pitch kept).
- Carrier stays "Le mot : ". Compared on 31 short headwords x 2 tries:
  "Le mot :" 53/62 passed, "Écoute :" 48/62, "Répète :" 35/62 (verbs get read
  as commands: "Écoute-moi").

Trial 2 (1–25, all 25 regenerated; trial 1 mp3s removed in course commit
94f58ba, new ones pushed, HEAD 11c7d68; includes the new sentences of `ne`
and `ils`). Trial 1 logs: `~/TowerOfLLM-French-audio-logs-trial1/`.

- 25 words, 273 lines, 413 attempts, 2,208 s: 88 s per word, 1.51 attempts
  per line, 5.3 s per attempt. Estimate for 1–1,000 (about 22,200 lines):
  roughly 50 h for one job.
- Fallback: 2 lines (trial 1: 10): `00004 ce` headword (same as before, "Ce"
  cut at 0.28 s) and `00007 avec` English "She's with Yidir.".
- 10 French lines passed through the homophone rule; `00023 elles` now has
  no fallback.
- New guards fired on the headwords that were wrong: `je` and `tu` (no
  pause; passed on try 3 as bare "Je." / "Tu."), `vous` (cut clip heard as a
  Whisper hallucination; passed as "vous, vous."). `elle`, `lui`, `elles`
  now cut at 0.66–0.68 s like the good ones.
- Normal-speed copies from trial 1 for comparing the tempo:
  `~/TowerOfLLM-French-audio-logs/compare-trial1/` (`pas`, `vous`, `sont`).

For the owner to judge in trial 2: the headwords of 3, 5, 9, 18, 20, 23;
`00004 ce` (still a fallback); the 0.9 tempo (quality, and whether 10 % is
enough); `00007` and `00023` for leftover noises; no parentheses spoken.

Next (finalize): commit the hub changes; if approved, start the full run
1–1,000; fix `coga/contexts/course/audio/SKILL.md`; rebuild the French PDF
for the new `ne` / `ils` sentences.

## Full run started (2026-12-07 08:05)

Owner (2026-12-07): all 25 trial 2 mp3s sound great; run the rest as two
parallel jobs, as for German. Recipe is hub commit 33c76a5. Do not edit
`tools/audio.py` while these run.

| job | range | worktree | log dir | python PID |
|---|---|---|---|---|
| 1 | 26–502 | `~/TowerOfLLM-French-audio` | `~/TowerOfLLM-French-audio-logs/` | 1086436 |
| 2 | 503–1000 | `~/TowerOfLLM-French-audio2` | `~/TowerOfLLM-French-audio2-logs/` | 1086772 |

The split is by line count (about 10,950 lines each). Both push to
`TowerOfLLM-French` main every 10 mp3s.

- Alive: `pgrep -af "tools/audio.py run"`
- Status (from `~/TowerOfLLM`):
  `.venv/bin/python tools/audio.py status french --repo ~/TowerOfLLM-French-audio --range 1-502`
  `.venv/bin/python tools/audio.py status french --repo ~/TowerOfLLM-French-audio2 --range 503-1000 --log-dir ~/TowerOfLLM-French-audio2-logs`
- Logs: `run.log` (and `run.out`) in each log dir; `REVIEW.md` per log dir,
  to be merged for the owner at the end.
- Restart a job (it skips finished mp3s), from `~/TowerOfLLM`:
  `LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8 setsid nohup
  .venv/bin/python tools/audio.py run ~/TowerOfLLM/french --repo <worktree>
  --range <range> --push --device cuda --asr torch >> <log dir>/run.out 2>&1
  < /dev/null &`

Left before `coga mark done`: `status` shows 1,000 mp3s (pull the course repo
or count in both worktrees); `check-push` clean in both worktrees; merged
`REVIEW.md` handed to the owner; `coga/contexts/course/audio/SKILL.md`
corrected; French PDF rebuilt for the new `ne` / `ils` sentences; throwaway
`cache/piper-*` and `cache/ref-candidates-fr` removed if the owner agrees.

## Full run done; review rounds 2–3 (2026-12-09)

Full run ended 2026-12-08 23:53: 1,000 mp3s on `TowerOfLLM-French` main,
about 1.6 days with two jobs. Then, all at the owner's request:

- Entry edits, each with its mp3s regenerated: Tiziri → Norah (9 words),
  Yuba → Nico (7), Fadil → Charlie (8; Charlie added to `french/names.txt`),
  Kabyle → English (15 listed words; 322 became "Sa famille parle anglais."
  since "anglaise" is order 2890). Kabyle remains in 19 unlisted entries and
  in grammar.json examples: left as is, owner not asked.
- Round 2 (owner ear): 50 se, 162 eu, 503 plutôt headwords wrong. Fixed;
  "u" added to the eu homophones. Hub 9ab15fa adds two headword checks
  (cut inside a 2+ syllable word; clip heard alone as the word plus more),
  thresholds from replaying all 1,000 headwords with their original seeds;
  partir, appelle, importe, gâteau regenerated with them.
- Round 3 (owner went through the merged REVIEW.md): 96 sais, 153 cet,
  222 fut, 350 premier (trailing noise), 371 vue, 441 feu, 617 étions. All
  fallback takes. Hub 8fc6dfb: flagged cuts rank last, similarity before word
  count, doubled try cut to one copy, digits before homophones ("7" = cet),
  `tools/en_spelling.txt` (British/American, café/cafe). Owner: all good.
- PDF rebuilt and pushed (course 6e2b7c2).
- Merged review list: `~/TowerOfLLM-French-review/REVIEW.md`, with
  `reviewed.txt` holding every word the owner has heard; it lists only
  fallback lines from after round 3 (cet, premier, feu, étions, all heard).
- Log dirs, all under `~/`: TowerOfLLM-French-{audio,audio2,rename,fix,
  cutcheck,charlie,english,review3}-logs.
- `coga/contexts/course/audio/SKILL.md` corrected and given the lessons.
- Not done: `cache/piper-venv`, `cache/piper-voices`, `cache/ref-candidates-fr`
  and `~/TowerOfLLM-French-{cutcheck,review3}-old` are still on disk; the
  owner never confirmed deleting them.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: Context: course audio run-host facts, declined German bulk regeneration, French porting lessons
