---
title: Generate German audio files
status: done
owner: ehsmeng
agent: claude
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
---

## Description

Generate one audio file per word with the chosen TTS service, pilot first and then all words. Output: `german/audio/00001 ich.mp3` … for every entry.

Steps under `build/agent-then-review`: **build** sets up the venv, writes `tools/audio.py`, and generates the 100-word pilot (`00001`–`00100`), noting failures and timing per file on the blackboard. **review**: the owner listens to the pilot and approves it or writes feedback. **finalize** applies the feedback, then runs every remaining entry unattended, with checkpoint pushes. Done means every entry in `german/json/entries/` (1,000 files) has a matching mp3 in `german/audio/` and all of them are pushed, with any lines that failed for good listed on the blackboard.

## Context

Project: German vocabulary course for English speakers, with word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR; counts only, sentences are newly written). Content is CC BY 4.0, code MIT. Target: 1,000 word forms in learning order (frequency order, adjusted by at most 50 positions so early sentences can be formed); a second 1,000 (words 1,001–2,000) may follow later, possibly as its own PDF. `words.json` keeps 5,000 ranked forms so the course can grow without rebuilding the list. Pilot: first 100 words. Layout: shared Python in `tools/`, data in `german/json/` (one JSON file per word), audio in `german/audio/`, PDF `german/first 1000 german words.pdf`. Later languages (e.g. `french/json/`) mirror the same layout.

- Naming (decided): `german/audio/<5-digit zero-padded learning order> <form>.mp3` (same stem as the entry JSON), e.g. `german/audio/00001 ich.mp3`.
- Contents per the decision in select-tts-service. Make reruns idempotent and resumable (skip existing files) to control cost.
- TTS decided in select-tts-service (2026-11-29): **Chatterbox Multilingual, CPU, on this machine** — the repo checkout this ticket runs from *is* the separate CPU machine chosen in select-tts-service (x86_64, 8 cores, ~59 GB RAM; checked 2026-11-29). It has system Python 3.14, `uv` and `ffmpeg`, but no Python 3.11 and no cached Hugging Face weights yet, so setup must provision 3.11 (e.g. `uv python install 3.11` / `uv venv -p 3.11`) and download the model on first run. The trial findings and the reasons for the choice are in the `course/audio` context (select-tts-service itself was archived 2026-12-01, so read it from git history if needed); the prototype is in `prototype/` next to this ticket (`verified.py`, `ref_de.wav`, README with env + patch) — rebuild it as `tools/audio.py`.
- Setup (decided 2026-11-29): this machine is the only run host, so making the run reproducible on a fresh machine is **out of scope**. Still keep a pinned venv here (Python 3.11, chatterbox-tts 0.1.7, CPU torch 2.6, `setuptools<81`, faster-whisper), and have the tool apply the short-text patch to Chatterbox's `alignment_stream_analyzer.py` itself so a venv rebuild needs no hand steps. Use the committed `prototype/ref_de.wav` as the German reference clip. Model weights (a few GB) download on first run.
- Long unattended run (days): log each failed line and continue rather than stopping; skip files already written; one unexplained `UnicodeDecodeError` seen in the trial.
- mp3 format per word: the word, then each German sentence followed by its English (decided in select-tts-service).
- Recipe from select-tts-service (copied here, since that ticket may be archived): German voice imitates `prototype/ref_de.wav` (made with Piper `de_DE-thorsten-high`; that Piper model was fine-tuned from the US "lessac" voice, which may restrict commercial use, but this was judged fine for a prompt-only reference). English uses the default voice. **Every line gets a Whisper `small` check** (accept only if word match ≥ 0.85 and the duration is plausible; otherwise retry with calmer settings: temperature 0.8→0.3, cfg 0.5→0.3, exaggeration 0.5→0.25). This is mandatory: one trial take contained profanity. Trim each clip to Whisper's word span (−0.08 s / +0.25 s, 20 ms fades), normalise to −20 dBFS RMS, pause 0.5 s after German and 0.9 s after English. Output carries Chatterbox's always-on Perth watermark. Timing on this host is ~37 s per line on CPU, about 22,000 lines in total: roughly 22 h for the pilot and 9–10 days for the full course.
- Encoding (decided 2026-11-29): mono, 24 kHz, 64 kbit/s CBR (`ffmpeg … -codec:a libmp3lame -ac 1 -ar 24000 -b:a 64k`), replacing the prototype's `-q:a 4`. Expected total ~0.4–0.7 GB, kept in plain git.
- Failed lines (decided 2026-11-29): if any line of a word still fails the Whisper check after all retries, **do not write that word's mp3**. Log the word and line and move on, so a rerun retries the whole word and "skip existing" never hides a gap.
- Long run (decided 2026-11-29): in finalize, start the full run as a detached process (`nohup` or `systemd-run --user`) that writes a log file. Record its PID, log path and status command on the blackboard, then end the session. The owner or a later session checks the log and runs `coga mark done` once every entry has an mp3 (or is listed as failed) and the final push succeeded. The checkpoint commits replace the workflow's single "commit the work".
- Pilot push (decided 2026-11-29): checkpoint pushes start during build, so the pilot mp3s are pushed as they are generated. This overrides the workflow's "don't commit yet" for the audio. The pilot also takes about 22 h, so build runs it detached the same way. If the review changes the recipe, finalize deletes and regenerates the affected pilot files, and the old versions stay in git history.
- Robustness: load the models once per process (the prototype reloads them on every run). Write each mp3 atomically (temp file, then rename) so a crash never leaves a truncated file that "skip existing" would treat as done. Run under a UTF-8 locale (the trial's `UnicodeDecodeError` came from the ascii codec).
- Venv lives in `.venv/` (gitignored). Give the pure helpers in `tools/audio.py` (naming, the skip-existing check, line assembly) small unit tests.
- Push auth: `origin` is HTTPS (`https://github.com/ehsmeng/TowerOfLLM`), so an SSH key won't help unless the remote changes. A credential helper or PAT is needed.
- Depends on: produce-first-1000-german-words-pdf (TTS last, by request), select-tts-service.
- Checkpoint pushes (decided 2026-11-29): after every 25 new mp3 files, commit them and push to GitHub (plain git, no LFS). A failed push is logged and retried at the next checkpoint without stopping generation; the final partial batch is pushed at the end. Before the long run starts, verify the machine can push non-interactively (git author identity set, GitHub auth via SSH key or credential helper) and fail loudly if not.

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Build (agent, 2026-11-29)

### What exists (uncommitted in the main checkout, for review)
- `tools/audio.py`: `run` / `status` / `check-push`. It loads Chatterbox and Whisper once per process, applies the short-text patch to the venv's `alignment_stream_analyzer.py` by itself (fails loudly if upstream changed), re-execs under UTF-8 mode when the locale isn't UTF-8, writes each mp3 to `.<name>.partial` and then `os.replace`s it into place, and skips finished mp3s. The recipe is unchanged from `prototype/verified.py` (same attempts, seeds, check, trim, −20 dBFS, pauses). Encoding is now `-ac 1 -ar 24000 -b:a 64k`.
- A line that fails all 8 tries means no mp3 for that word. It's logged to `failed.jsonl`, and the run moves on. Any other exception is logged with its traceback and the run continues; 5 unexpected errors in a row abort the run, since that's systematic (e.g. ffmpeg gone).
- `tools/test_audio.py`: 10 unit tests (naming, skip-existing/partials, line assembly, patch idempotence). `python3 -m unittest tools.test_audio`.
- `tools/ref_de.wav`: a copy of `prototype/ref_de.wav`, so the tool doesn't depend on this task dir surviving archiving.
- `tools/audio-requirements.txt`: full `uv pip freeze` of `.venv` (Python 3.11, torch 2.6.0+cpu, chatterbox-tts 0.1.7, setuptools 80.10.2, faster-whisper 1.2.1), with the rebuild command in its header.

### Run layout (decided with human: separate worktree)
- The long runs work in a detached git worktree, `~/TowerOfLLM-audio`, so checkpoint commits never touch the main checkout. Code and venv come from the main checkout: `/home/ehsmeng/TowerOfLLM/.venv/bin/python /home/ehsmeng/TowerOfLLM/tools/audio.py run --repo ~/TowerOfLLM-audio ...`.
- Checkpoint (every 25 new mp3s, plus once at the end): commit only those files → `fetch` → `rebase origin/main` (only audio commits, so no conflicts) → `push HEAD:main`. A failed push is logged and retried at the next checkpoint.
- Logs: `~/TowerOfLLM-audio-logs/` holds `run.log` (every try), `progress.jsonl` (seconds/attempts per word) and `failed.jsonl`.
- Push auth: the `gh` credential helper is configured for github.com, and the git identity is set. `check-push` verifies both before a `--push` run.
- Lingering is off for this user, so the run starts with `setsid nohup` (not `systemd-run --user`, which would die at logout).

### Short-word fix (decided with human, 2026-11-29: "rotate + relax")
- The first smoke run of `00001 ich` **failed all 8 tries**. The bare headword is too short a prompt, and the model said "Tschüss", "Bis bald" or invented sentences. An experiment (scratchpad, 3 tries each) found no single reliable spelling: `ich, ich.` 3/3 but `du, du.` 0/3 (Whisper heard "2 2"); `X.` / `X!` 0–2/3. Five takes were heard exactly right but rejected by the duration rule: Whisper puts one-syllable words at ~0.2 s, right at the old 0.2 s minimum.
- Changes: (1) **headword line only**: 12 tries instead of 8, and the spelling rotates per try: `x, x.` → `X.` → `X!` → … (the doubled take is cut to the first word by the existing repeat logic). Authored one-word sentences ("Ich?", "Du!") keep their punctuation, since it carries the intonation. (2) **any one-word line**: duration minimum 0.1 s, and no "non-speech ≤ 2.5 s" rule (the clip is trimmed to Whisper's span anyway). Whisper match ≥ 0.85 stays mandatory for every line.
- Smoke after the fix (words 1–3, no push): all written. ich 272 s, 11 attempts over 7 lines; bin 186 s, 6/5; du 242 s, 8/5. ~28 s per attempt, ~1.5 attempts per line. Files: mono, 24 kHz, ~64 kbit/s, 7–9.5 s.
- Also fixed: checkpoints now commit *every* untracked finished mp3 in `german/audio`, not just this run's (otherwise smoke or interrupted-run files would never be committed).

### Pilot run (started 2026-11-29 16:08, detached)
- PID **1128306** (restarted 2026-11-29 19:45 with carrier headwords + seed offset; earlier 909780, 2105326, 1367076): `setsid nohup .venv/bin/python tools/audio.py run --repo ~/TowerOfLLM-audio --range 1-100 --push` (UTF-8 env). 00001–00003 were already there from the smoke run and go into the first checkpoint.
- Status: `/home/ehsmeng/TowerOfLLM/.venv/bin/python /home/ehsmeng/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio --range 1-100`. Alive: `pgrep -f "audio.py run"`. Live: `tail -f ~/TowerOfLLM-audio-logs/run.log`. stdout/stderr: `~/TowerOfLLM-audio-logs/pilot.out`.
- Estimate from the smoke run: ~4 min per word, so **~6–7 h** for 97 words (faster than the ticket's 22 h estimate, since the first words are short). Later words have longer sentences, so it'll slow down.
- Per-file timing and failures: `progress.jsonl` / `failed.jsonl` in the log dir. `status` summarises them.

### For the human to judge in review
1. **Clipping of one-syllable words.** With the relaxed duration rule, the trim relies on Whisper's ~0.2 s word span (+0.25 s tail). Listen to headwords and lines like "Du!", "Ich?".
2. **Headword prosody.** The headword now comes from `x, x.` / `X.` / `X!`, so it may sound like an exclamation in some files. OK, or prefer neutral?
3. **English "Me!" vs Whisper "me."** Short English lines passed on try 1; check they sound natural rather than clipped.
4. Samples to start with: `~/TowerOfLLM-audio/german/audio/00001 ich.mp3`, `00002 bin.mp3`, `00003 du.mp3` (also on `main` after the first checkpoint push).
5. Code is **uncommitted** in the main checkout (`tools/audio.py`, `tools/test_audio.py`, `tools/ref_de.wav`, `tools/audio-requirements.txt`). The running pilot uses it from there, so don't edit `tools/audio.py` until finalize. Commit it with finalize, or say so if you want it committed now.
6. **`00005 er` failed (12/12 tries heard as "Ja"/"Ja, ja").** That's suspiciously consistent. Either Chatterbox really says "ja", or it says "Er" and Whisper maps a lone vowel to "ja". Listen to the two reproduced takes (same seeds as tries 1–2): `/tmp/claude-1005/-home-ehsmeng-TowerOfLLM/51d7af02-c6c7-4ca7-b82b-3e9a3f26d4e6/scratchpad/er/take1 er er.wav` and `.../scratchpad/er/take2 Er.wav` (scratchpad; may be cleared on reboot). If it's Whisper, finalize could check a one-word headword inside a carrier phrase (e.g. synthesize and check "Er." with an initial_prompt, or accept a known-confusion list). If it's the model, try other spellings ("Ehr.").
7. **Name-tolerant match (decided with human, 2026-11-29; pilot restarted).** `00006 sie` failed because Whisper spells "Leanna" as "Leana"/"Liana" (0.67 every try). Now a heard word with character similarity ≥ 0.6 to a name from `german/names.txt` that appears in the target line counts as that name. Every other word still has to match exactly (tests in `NameMatch`). 00005/00006 are retried by the restarted run. English lines get the same names list, which is fine since the names are the same.
8. **Reruns are deterministic, so fix this in finalize.** Seeds are `1000 + try`, so a rerun of a failed word gets the identical takes (`00005 er` gave the same 12 "Ja"s in both pilot runs). Proposal: offset the seed by 100 × the number of earlier `failed.jsonl` records for that word, so each rerun samples new takes. Not applied mid-pilot, to avoid a third restart; it only affects words that already failed.
9. **`00007 es` failed (12/12), and it's real hallucination.** Unlike `er`, every take differs ("das", "Tschüss", "Das ist es", invented sentences, one empty). Proposal for finalize: the headword's last resort (or default) is a **carrier phrase**, e.g. "Das Wort: es.": Whisper must hear the whole phrase, then the clip is cut to the last word's span. Tradeoff: relies on Whisper's word timestamps for the cut (clipping risk, see 1) and gives sentence-final intonation. Not applied mid-pilot; it needs the human's ear first.
- Pilot so far (17:04): 5 mp3s (00001–00004, 00006), failed 00005 er, 00007 es. 00006 sie (17 lines) took 24 min / 34 attempts. Also seen: an English take "He doesn't like her." was rejected 3× with ratio 1.00 by the non-speech rule, then try 4 had 8 s of babble. The rule is earning its keep on full sentences.
10. **Repeat rule (decided with human, 2026-11-29; pilot restarted 19:38).** Short lines often come out doubled ("I'm here. I'm here.", 7/8 tries for 00010). `first_copy_words`: if Whisper hears the target exactly, followed only by whole further copies, the clip is cut at the end of the first copy's last word. This replaces the old one-word-only rule. Anything else after the first copy still fails. Listen for a leaked onset of the second copy.
11. **Bug I introduced with the name match (fixed in the same restart).** Ordinary heard words were rewritten into similar names ("and"→"ann", "I'm"→"rima", "thats"→"thomas"), so 00012, 00017, 00019 and 00021 failed on perfect transcripts. Now a heard word that is an exact word of the line is never rewritten (test `test_ordinary_words_are_not_rewritten_into_names`).
- Failures before this restart: 00005 er, 00007 es, 00016 die, 00020 ihr (headword hallucination, see 6/9: still open), plus 00010, 00012, 00015, 00017, 00019, 00021 (doubling or name bug, which the restart should fix). All of them are pending again, and the restarted run retries them in order.
12. **Human on the `er` takes (2026-11-29):** take 1 says "er er", take 2 says "er". So the model was right and Whisper misheard ("ja"). Human: apply the carrier fix now.
13. **Carrier headwords (applied, restart 19:45).** Headword spellings rotate `Das Wort: X.` → `x, x.` → `X.` over 12 tries. With the carrier, Whisper must hear the whole phrase, and its last word must equal the form; the clip keeps only that word (−0.08 s / +0.25 s). Also applied: **seed offset** (point 8), where a rerun uses seeds from 1000 + 100 × earlier failures of that word; and `status` now lists each failed word once.
   - Results: `00005 er` **passed** on try 7 ("Das Wort er."; the other tries were heard as "ihr"/"air"). 18 attempts over 9 lines. → Listen to the start of `00005 er.mp3` for a leaked "-t" from "Wort" or a clipped "er".
   - `00007 es` **failed again**. All 12 tries were heard as "Das Wort ist". This may be Whisper's language model preferring "ist". Listen to `/tmp/claude-1005/-home-ehsmeng-TowerOfLLM/51d7af02-c6c7-4ca7-b82b-3e9a3f26d4e6/scratchpad/es/try4 Das Wort es.wav` and `try7 Das Wort es.wav` (full phrase, uncut): if they say "es", the fix is on the check side. Options: Whisper `initial_prompt`, or a different carrier that doesn't invite "ist", e.g. "Das Wort lautet: es." or "Wort: es".
   - `00010 hier` carrier passed on try 1.
- Push: not yet exercised for real (first checkpoint after 25 new mp3s from this run, roughly 6 h out). `check-push` passed (auth'd dry-run). Review: confirm `CHECKPOINT pushed` in `~/TowerOfLLM-audio-logs/run.log` and the commits on GitHub `main`.

### Handoff to review (agent, 2026-11-29 20:10)
- Pilot keeps running detached (PID above). Check it with `.../tools/audio.py status --repo ~/TowerOfLLM-audio --range 1-100`.
- **Don't edit `tools/audio.py` while the pilot runs** (it's loaded in memory, so edits don't apply until a restart; a restart costs only the word in progress). The code is uncommitted in the main checkout: `tools/audio.py`, `tools/test_audio.py` (19 tests), `tools/ref_de.wav`, `tools/audio-requirements.txt`. Finalize commits it.
- Review checklist: points 1–3 (clipping, headword prosody, short English lines), 10 (repeat cut leaks), 13 (`er` cut, `es` verdict), the first checkpoint push, and the overall listen.

### Review feedback (owner, 2026-11-30, recorded in a coga chat)
Owner listened to the first pilot files. Decisions for finalize, **all applied before any re-run**:
1. **German volume +3 dB.** Both languages are RMS-normalised to −20 dBFS (`tidy()`), but the lower German voice sounds quieter. Use a fixed per-language offset (German −17 dBFS, English −20), tune by ear. LUFS normalisation was considered and not chosen.
2. **Checkpoint every 10 new mp3s** (was 25).
3. **Exact Whisper match required (1.00), not ≥ 0.85.** Root cause of the garbage the owner heard: one extra word on a short line still scores 0.86–0.89, and the trim keeps every heard word. Examples from run.log: 'Ich bin nicht Anna.' heard 'Ich bin nicht Anna, Schüle.'; "It's not him." heard "It's not him. Wild."; 'Ist er Robert?' heard 'ist er Robert Arbeit.'. 52 of 925 accepted lines scored < 1.00, nearly all with junk or a dropped word (e.g. 'Er ist sehr gut.' heard 'ist sehr gut.'). Keep: case/punctuation ignored, the name tolerance, the doubled-copy cut. Cost: more retries (~6% of lines).
4. **Carrier cut leaks "Wort":** 00005 starts like "0tt er". Whisper's word start is imprecise, so −0.08 s lands inside "Wort". Cut at the lowest-energy point between the end of "Wort" and the start of the headword instead of trusting the timestamp. Listen afterwards.
5. **"nicht" spoken as "nich"** (00009 line 1): Whisper normalises it to "nicht", so the check can't catch it. Accepted as a known limit for now; the owner spot-checks.
6. **Regenerate the whole pilot** (00001–00100) with these fixes: most existing files are affected by point 3. Old versions stay in git history.
7. **Pilot stopped** (2026-11-30 ~09:48, owner's request; PID 1128306 killed). State: 43 mp3s in ~/TowerOfLLM-audio, 36 pushed (b96d40f), 7 untracked there (00045–00053, not pushed, to be regenerated anyway). No .partial files left.
8. **Second listen before the full run** (owner, 2026-11-30): finalize applies 1–6, regenerates 00001–00100 only (detached, as before), and stops there. Record the run's PID, log and status command here and end the session without starting 00101–01000. The owner listens to the new pilot, then tells a later session to start the full run.

### Finalize, part 1: feedback applied, pilot v2 running (agent, 2026-11-30)
- Code (commit 81f1027, pushed): `MIN_RATIO = 1.0`; `TARGET_DBFS = {"de": -17, "en": -20}`; `BATCH = 10`; carrier cut via `pause_cut`. 22 unit tests pass (`python3 -m unittest tools.test_audio`). Every try's log line now shows `cut a-b`.
- **Carrier cut (point 4), measured.** Whisper's word start is badly off: on real takes it put "er" at 0.56 s, but the energy onset is at ~0.88 s. A "lowest energy near Whisper's start" rule landed in the *"t" closure* of "Wort", which explains the "0tt er" leak. New rule: in [end of "Wort" − 0.1 s, end of headword], the pause is the longest run of 20 ms frames ≥ 35 dB below the window's peak, and the cut is 40 ms before the pause ends. On er/ich/du takes the cut lands at 0.86/0.81/0.83 s, 20–50 ms before onset and after the burst. Listening samples (scratchpad, may vanish): `/tmp/claude-1005/-home-ehsmeng-TowerOfLLM/e0bd9e53-99e4-4d5d-ba88-ac0e8f1ad55a/scratchpad/cut/er cut-new.wav` (also `ich cut-new.wav`, `du cut-new.wav`; `* uncut.wav` = full phrase). The pilot files are the real test.
- **`00005 er` vs `00007 es`:** with the exact match, `es` still fails all 12 tries in a test ("Das Wort ist", "Das ist", "Tschüss"). Expect 00007 in `failed.jsonl` again. This is still open: a different carrier ("Das Wort lautet: es.") or a Whisper `initial_prompt` is the next thing to try; that needs the owner's say.
- Pilot v1 removed: commit 499e4e4 (pushed) deletes the 36 tracked mp3s; the 7 untracked ones were deleted. v1 logs moved to `~/TowerOfLLM-audio-logs/pilot-v1/`, so the seed offset starts fresh and `status` averages only v2.
- **Pilot v2 running** since 2026-11-30 13:09, PID **2524702**: `setsid nohup .venv/bin/python tools/audio.py run --repo ~/TowerOfLLM-audio --range 1-100 --push` (UTF-8 env). Range 1–100 only; **00101–01000 not started**, per point 8.
  - Status: `/home/ehsmeng/TowerOfLLM/.venv/bin/python /home/ehsmeng/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio --range 1-100`. Alive: `pgrep -af "tools/audio.py run --repo"`. Live: `tail -f ~/TowerOfLLM-audio-logs/run.log`; stdout `~/TowerOfLLM-audio-logs/pilot.out`.
  - Expect more retries (exact match), so it will take longer than v1's ~4 min/word.
- **Next (owner):** listen to the v2 pilot (German level, headword cuts, no junk words). Then tell a session to start the full run (`--range 1-1000`, or no range; it skips what exists), or give more feedback. `coga mark done` only after the full run and the final push.

### Finalize, part 2: owner feedback on pilot v2 (2026-11-30)
- Owner: "nicht" is fixed, and German +3 dB is perfect. Wants the same boost on the **headword** and a **1.5 s pause after the headword**.
- Measured v2 before changing anything: the headword was already ~−16 dBFS RMS (German sentences −17), but a single word still sounds quieter. So the headword now gets its own level: `TARGET_DBFS["head"] = -14` (+3 dB over German; the peak cap at 0.95 still applies) and `PAUSE["head"] = 1.5`. Commit 22eeea3, pushed.
- v2 stopped at 15:2x (13 files; 00006 sie, 00007 es and 00012 nein failed). Its files were removed in cedb03a (pushed), and its logs are in `~/TowerOfLLM-audio-logs/pilot-v2/`.
- **Pilot v3 running**, PID **594987**, range 1–100, same command, status and log paths as in part 1. Check on 00001: headword −14.1 dBFS, then a 1.53 s gap.
- Still open: `es` (see part 1). Also `nein`: the authored line "Nein, nein, nein!" failed in v2 under the exact match, most likely from repeat/merge handling. Look at `pilot-v2/run.log` if it fails again.
- **Next (owner):** listen to v3, then start the full run or give more feedback.

### Finalize, part 3: gaps in pilot v3 (2026-12-01)
- Owner on v3 (00001–00039): all good. "nicht" is fixed, and a small glitch on the first word of "ich" is accepted. Asked why mp3s are missing: 9 words failed (00006 sie, 00007 es, 00012 nein, 00021 Sie, 00023 wie, 00026 hat, 00029 haben, 00032 bist, 00036 gut), and v3 averaged 20 min/word.
- Causes, from `pilot-v3/run.log`: (1) a **partial repeat** of the line's end ("have it. Have it.", "Yeah, okay. Okay.", "Wie sind die? Wie sind…", a fourth "nein"), which the exact match rejected; (2) **short headwords** heard as letters or "ist" (sie → "Z"/"C", es → "ist"); (3) the **first sound missing** ("Bist" → "Ist"/"Bis", "Er" → "Wer"/"Ja"/"der").
- Owner chose all three fixes. **v3 stopped 2026-12-01 ~05:46** at 34 files, all pushed (last d750ad0). The list is in `~/TowerOfLLM-audio-logs/pilot-v3/pilot-v3-files.txt`, with v3 logs beside it. **Every mp3 not in that list was made by the new code (v4).**
- Code (fbcbbc5, 8460dd5, pushed; 24 tests):
  - `first_copy_words`: after the exact first copy, any extra words must all be words of the line; the cut goes in the pause before the repeat (`pause_cut`, clamped to [Whisper end, end + 0.25 s]). The v1 junk examples are still rejected (tests).
  - Whisper gets 0.3 s of leading silence (`WHISPER_LEAD`).
  - A failed line's rejected takes are saved as uncut wavs in `~/TowerOfLLM-audio-logs/rejected/<word>/`.
  - Bug fix: `check_push` now rebases the run worktree onto origin/main before the push dry-run. A code push to main had made the first restart exit immediately.
- Smoke with the real models: "Yeah, okay." and "Marcus and Anne have it." now pass on try 1 (repeat cut), and "Er hat es." passed on try 7. **"Bist du es, Johann?" still failed 8/8** ("Ist"/"Bis") even with the padding. So Whisper missing the onset is probably not the cause, and the model may really drop the B. The owner should listen to the saved takes once v4 reaches 00032.
- **Pilot v4 running** since 2026-12-01 06:00, PID **104798**, range 1–100. It retries the 9 gaps first (`failed.jsonl` kept, so they get new seeds), then 00040+. Status, log and alive check are the same as in part 1.

### Owner audit of v4 files (2026-12-01)
- Owner listened to 00006, 00012, 00021, 00023, 00026, 00029, 00036, 00045, 00047 and 00048: **all sound great**. That confirms the partial-repeat cut on real files (00012, 00023, 00029, 00036 failed before for that reason).
- v4 at 11:0x: 47/100 written; failed 00007 es, 00032 bist, 00044 man, 00046 dass, 00051 dir. Their rejected takes are in `~/TowerOfLLM-audio-logs/rejected/<word>/`.
- **Homophones (man, dass):** every take was heard as "Mann"/"das". Whisper can't tell them apart without context, so the model is almost certainly right. Proposal (not applied, needs the owner): a small homophone list for the **headword line only** (man↔Mann, dass↔das, …). Sentences keep the strict check, since there Whisper spells from context.
- **Lost onset (bist, dir):** "Bist du es" was heard as "Ist/Bis", and "Dir auch!" as "Ihr/Ja/Hier auch". The 0.3 s Whisper padding didn't help, so it may be the model. Owner to listen to the rejected takes.

### Fallback instead of gaps (owner decision, 2026-12-01)
- **Replaces "a failed line means no mp3".** Owner: "If we do several retries for a mp3 file and they all fail whisper validation, let's just pick the one with least errors and log this mp3 for review."
- Code 68871b9 (pushed, 27 tests): when no try passes, `take_score` ranks the takes by (plausible duration, heard word count == spoken, character similarity). Homophones (man/Mann, dass/das) and a lost onset (Ist/Bist) therefore rank as near misses, and junk ranks low. Carrier takes are cut to the last word even on a mismatch. The mp3 is written; each fallback line goes to `~/TowerOfLLM-audio-logs/review.jsonl` (word, line no., heard, which try), and its takes are saved in `rejected/<word>/`. `status` lists the lines to review. `failed.jsonl` now only gets unexpected errors.
- Smoke: `dass` headword → all 12 tries heard "das"; the fallback took try 1 ("Das Wort das"), cut to 0.45 s of the headword.
- v4 stopped 11:46 at 47 files (lost only the word in progress, 00052). **Run restarted 11:52, PID 823802**, range 1–100, same paths. It first redoes 00007, 00032, 00044, 00046 and 00051 (these will now get an mp3, plus review entries).
- **Owner review list** = `status` output / `review.jsonl`. Done means every entry has an mp3, and the review lines have been listened to.
- **Crash, 2026-12-01 12:35 → 15:33 idle (~3 h lost).** The first fallback (00032 bist) crashed the run after its mp3 was written: `json.dumps` can't serialise the numpy `bool_` that `duration_ok` returns inside the score. Fixed in 592c241 (plain types in `take_score`; `Log.record` uses `default=str`; test added, 28 in total). The 00032 review record was appended to `review.jsonl` by hand. Before the crash: `00007 es` **passed for real** (try 11), and 00049, 00050 and 00052 were already written by v4 (the "lost 00052" note above is wrong).
- **Restarted 15:33, PID 2465383**, 51 pending in 1–100.
- Fix verified in production: `00044 man` passed for real (try 7). `00046 dass` used the fallback (try 1, "das Wort das", cut 0.91–1.39), and its review record was written with no crash. Review list at 16:10: 00032 line 3, 00046 headword.

### Owner audit 2 (2026-12-01 evening)
- Owner listened to 00007, 00032, 00044, 00046, 00049–00059: **all sound great**. That covers **every fallback line so far** (00032 l.3, 00046 headword, 00051 l.12, 00057 l.16/18/22), so the review list up to 00059 is cleared.
- Pattern from 00057: possessive names fail the name tolerance ("Stefan's" → "Stephans", "Leanna's" → "Lena's", "Ziri's" → "zeroes"), because `norm` makes "stefans", which isn't in `names.txt`. The fallback handles them and the owner heard them as fine. Optional improvement: strip a possessive "s" before the name match, so these pass without a review entry.
- Run at 19:3x: 61/100, ~14 h left, PID 2465383, last push 770db0d.
- **Possessive names (owner: "add to the next restart")**: the name tolerance now also covers name + "s" ("Stefan's" → "stefans"). "Stephans" and "Lena's" pass; "zeroes" for "Ziri's" is still too far off and goes to the fallback. Committed (29 tests), but **not active in the running PID 2465383**: it takes effect at the next restart (e.g. the full run).

### Owner audit 3 (2026-12-02)
- Owner listened to 00060–00079: **all good**. That clears the fallback lines in 00067, 00069 and 00073. Still unreviewed: 00084 (headword "bei" heard as "Bye"; "Bist du bei ihr?"; "We're at Ann's.", which the possessive fix would now pass).
- Run at ~06:0x: 86/100, ~5 h left, PID 2465383.
- **Numbers cost full retry cycles:** Whisper writes number words as digits ("um drei Uhr" → "um 3 Uhr"), so such a line fails all 8 tries and lands on the review list. The course has ~719 lines with a number word (in 210 entries). Worst case that's ~8 wasted tries each, tens of hours over the full run. Proposed fix: map digits to number words (de/en) before the match. Waiting for the owner.
- **Number fix (owner: yes, for the next restart).** `spell_numbers`: a digit token Whisper heard is turned back into the number word the target uses (de/en 0–99, 100, 1000; 1 → ein/eine/einen/…/eins or "one"; 21 → einundzwanzig / twentyone). A wrong number ("2" for "drei") still mismatches; uncovered numbers stay digits. It's applied to the heard side of the ratio, the repeat cut, the fallback score and the carrier last-word check. 32 tests.
- Replay of all logged word-mismatch retries (978, v3 + v4) through the new check: 26 would now pass (~17 min), all number or possessive lines ("um 3 Uhr", "at 2 o'clock", "Stephans", "Lena's", "ANS"). The pilot has few numbers; the full course has ~719 number lines.
- Both fixes are committed but **not active in PID 2465383**; they apply at the next restart (the full run).

## Pilot complete → full run (2026-12-02)
- **Owner (08:1x):** "I consider this test run of the first 100 completed now. We sorted out the major kinks." Continue processing past 100; produce a list of files to check by ear at the end.
- New: the run rewrites **`~/TowerOfLLM-audio-logs/REVIEW.md`** after every word (code 9816f4b, 33 tests). It lists mp3s with fallback lines (from `review.jsonl`), minus the words in `~/TowerOfLLM-audio-logs/reviewed.txt` (seeded with 00001–00079, which the owner has heard), plus any word left without an mp3 by an unexpected error. To drop a word after listening, add its stem (e.g. `00084 bei`) to `reviewed.txt`.
- Pilot stopped at 92/100 mp3s (lost only 00093 in progress). **Full run started 2026-12-02 08:18, PID 374712**, no range (all 1,000 entries; 908 pending, which covers the pilot's last 8). Active fixes: possessive names, digits → number words. Checkpoint push every 10 mp3s.
  - Status: `/home/ehsmeng/TowerOfLLM/.venv/bin/python /home/ehsmeng/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio`. Alive: `ps -p 374712`. Live: `tail -f ~/TowerOfLLM-audio-logs/run.log`.
  - Estimate: ~22 min/word → **~14 days** (around 2026-12-16). Disk: 213 GB free.
  - If it dies: restart with the same command (`setsid nohup … run --repo ~/TowerOfLLM-audio --push`, UTF-8 env, append to `pilot.out`). It skips finished mp3s.
- **Done when:** every entry has an mp3 (`status` shows 1000/1000), the final checkpoint push is on `main`, and the owner has listened to `REVIEW.md`. Then `coga mark done generate-german-audio-files`.

## Follow-up (2026-12-03)
- Owner decided: once German is finished, split into a hub repo (coga, contexts, tools) plus one output repo per language. Draft ticket `split-course-into-hub-per-language-output-repos` holds the plan and the reasons. Nothing changes for this run.

## Move to GPU machine (2026-12-03)
- Owner asked to move the run to `super`. Laptop run stopped 14:13 at 158/1000; the 6 unpushed mp3s went out as 98820f7 (lost only 00159 in progress).
- `super` (ehsmeng@super, SSH key from the laptop works): Ubuntu 26.04, 2× Xeon E5-2687W (16 cores, AVX, no AVX2), 121 GB RAM, 690 GB free, driver 580. **GPU is a GTX 750 (2 GB), not the 1080**: too small for Chatterbox. No uv/ffmpeg yet; system Python 3.14 (the venv needs 3.11); `gh` not logged in; repo cloned at `~/TowerOfLLM`.
- Owner: install the 1080 first. **Laptop run restarted 14:16, PID 2326800**, 842 pending, same command as before.
- When the 1080 is in: torch 2.6.0 cu124 (still supports Pascal), chatterbox + faster-whisper venv, models, `gh auth login`, copy `review.jsonl` and `reviewed.txt` from `~/TowerOfLLM-audio-logs/`, 20-line pilot with `--device cuda` for the owner to hear, then stop the laptop run and continue on super.

## Handoff to super (2026-12-03 ~14:45) — continue from here
- Owner is moving this session to `super`. **Laptop run stopped** at 158/1000 (00159 in progress was lost). The laptop can no longer push (GitHub auth failed at the cutover); don't run anything there.
- `super` setup (done):
  - GPU: **GTX TITAN X 12 GB** (Maxwell sm_52; the owner called it a 1080). Driver 580, `nvidia-smi` OK.
  - venv `~/TowerOfLLM/.venv`: Python 3.11, torch/torchaudio 2.6.0+cu124 (CUDA works), the other packages are the laptop's exact versions. Models are cached in `~/.cache/huggingface`.
  - ffmpeg installed; `gh auth login` + `gh auth setup-git`; git identity set; `check-push` OK.
  - Run worktree `~/TowerOfLLM-audio` (detached, 158 mp3s). Logs `~/TowerOfLLM-audio-logs/`, copied from the laptop (review.jsonl, reviewed.txt, REVIEW.md, rejected/, progress.jsonl, run.log).
- **GPU pilot** (no push): worktree `~/audio-pilot`, logs `~/audio-pilot-logs/`, regenerating `00006 sie` and `00012` (both owner-approved on the laptop) for an A/B listen. **~9 s per try vs ~46 s on the laptop (~5×)**; GPU 32% busy, 3.8 GB used.
- **Next:**
  1. Owner listens to `~/audio-pilot/german/audio/00006*.mp3` and `00012*.mp3` vs the approved versions in `~/TowerOfLLM-audio/german/audio/`.
  2. If OK, start the run:
     `cd ~/TowerOfLLM-audio && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8 setsid nohup ~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py run --repo ~/TowerOfLLM-audio --push --device cuda >> ~/TowerOfLLM-audio-logs/pilot.out 2>&1 < /dev/null &`
     Status: `~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio`.
  3. Then remove the pilot: `git -C ~/TowerOfLLM worktree remove --force ~/audio-pilot`.
  4. Optional speed-ups, measure first: a second job on the same GPU (12 GB fits two), split by `--range` with its own worktree and log dir (REVIEW.md is per log dir, so merge them at the end); Whisper on CUDA (`audio.py` hard-codes `device="cpu"` for WhisperModel; super's 2012 Xeons have no AVX2).

## Full run on super (2026-12-03 14:56)
- Owner approved the GPU A/B (00006 sie, 00012 nein: "sound great"). Timing: ~330–340 s per word on the GPU (laptop ~22 min), all lines passed exactly, no fallback. The pilot worktree `~/audio-pilot` is removed; `~/audio-pilot-logs/` is kept for reference.
- **Full run on super, PID 13350**, started 14:56, 842 pending, pushes every 10 mp3s:
  `cd ~/TowerOfLLM-audio && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8 setsid nohup ~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py run --repo ~/TowerOfLLM-audio --push --device cuda >> ~/TowerOfLLM-audio-logs/pilot.out 2>&1 < /dev/null &`
  - Status: `~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio`. Alive: `ps -p 13350`. Live: `tail -f ~/TowerOfLLM-audio-logs/run.log`. If it dies, rerun the same command (it skips finished mp3s).
  - Estimate: ~5.5 min/word → **~3 days** (around 2026-12-06); later words are longer.
- **Done when:** `status` shows 1000/1000, the final checkpoint push is on `main`, and the owner has listened to `~/TowerOfLLM-audio-logs/REVIEW.md`. Then `coga mark done generate-german-audio-files`.

## Whisper on the GPU + two jobs (2026-12-03 17:37) — current run state
- faster-whisper can't use the TITAN X: CTranslate2 4.9.1 wheels have no Maxwell (sm_52) kernels ("invalid device ordinal"). transformers' Whisper works but holds every attention map for word timestamps (1.9–7 GB per check) — rejected. **openai-whisper 20250625** (plain torch, alignment heads only): 0.87 s/check vs 5.5 s on CPU, ≤0.25 GB extra.
- New flag `--asr torch` (commit 2819c77; requirements updated). Agreement on 148 rejected takes: same pass/fail on 145; A/B of 00159/00160: identical tries per line, cuts within 20 ms, 298/387 s vs 455/621 s. Owner listened: "sounded great".
- PID 13350 stopped 17:36 at 175/1000 (00176 in progress lost). Now **two jobs on the GPU** (~10.2 / 12 GB):
  - **A** PID 85088, words 1–600 (425 pending): `cd ~/TowerOfLLM-audio && LANG=C.UTF-8 LC_ALL=C.UTF-8 PYTHONIOENCODING=utf-8 setsid nohup ~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py run --repo ~/TowerOfLLM-audio --range 1-600 --push --device cuda --asr torch >> ~/TowerOfLLM-audio-logs/pilot.out 2>&1 < /dev/null &`
  - **B** PID 85385, words 601–1000 (400 pending), worktree `~/TowerOfLLM-audio-b`, logs `~/TowerOfLLM-audio-b-logs/`: same command with `--repo ~/TowerOfLLM-audio-b --log-dir ~/TowerOfLLM-audio-b-logs --range 601-1000`, output `>> ~/TowerOfLLM-audio-b-logs/run.out`.
  - Status: `~/TowerOfLLM/.venv/bin/python ~/TowerOfLLM/tools/audio.py status --repo ~/TowerOfLLM-audio --range 1-600` and `... status --repo ~/TowerOfLLM-audio-b --log-dir ~/TowerOfLLM-audio-b-logs --range 601-1000`.
  - Both push to main (fetch → rebase → push); a push that loses the race is retried at the next checkpoint.
- **At the end:** owner listens to both `REVIEW.md` files (`~/TowerOfLLM-audio-logs/` and `~/TowerOfLLM-audio-b-logs/`); check 1000/1000 on `main`; remove worktree B; then `coga mark done`.
- Owner listened to the first files of both jobs (00176 lassen, 00601 Monat): "sound great". Speed with two jobs: ~6.5–7 s per try, GPU ~72% busy; estimated finish ~2026-12-05.

## Hook leak fixed, jobs restarted (2026-12-04 08:35) — current run state
- Overnight each try slowed 7.6 s → 32 s (GPU ~19% busy, each process pinned at 1 CPU core; no OOM). Cause: Chatterbox 0.1.7's `AlignmentStreamAnalyzer` adds 3 forward hooks per `generate()` and never removes them (each a GPU→CPU copy per token). Fix 8690620: `drop_leaked_hooks` removes only those hooks after every generate (transformers' 30 output-capturing hooks stay). Verified on the model: steady 4.3 s per generate, hooks constant. 35 tests.
- Owner asked whether a second GPU would help: no, the slowdown was the leak, not memory.
- Restarted: **A PID 215964** (1–600, 353 pending), **B PID 216215** (601–1000, 334 pending). Commands, status and end steps as in the section above.
- 2026-12-04 11:10 check (2.5 h, ~1,300 tries per job): per try flat at 6.6–7.5 s in every quarter (before the fix it climbed ~1 s per 100 tries). GPU 96% busy. 75 words in 2.5 h (~2 min/word combined), 373 mp3s on main; estimated finish ~2026-12-05 morning. Memory: GPU A 5.4→6.3 GB, B 5.4→5.3 GB; RAM 2.57→2.80 GB per job (allocator caching, not the old leak; recheck if a job slows).
- 2026-12-04 12:10: GPU memory was 12.18/12.29 GB (PyTorch per-process cache: A 5.4→6.6 GB, B 5.3→5.6 GB; no OOM yet). Fix 67c7573: `torch.cuda.empty_cache()` after every word, `expandable_segments:True`; each `WORD` start line logs alloc/reserved/peak GPU memory. Restarted: **A PID 300535** (301 pending), **B PID 300824** (284 pending). At restart: 9.3 GB total; per job alloc 4.06 GB, peak 4.34 GB.
- 2026-12-04 15:35 check: memory fix confirmed over 3.5 h / 94 words: GPU total ~9.6 GB (was 12.18), per job alloc ~4.1 GB, reserved ≤4.81 GB, peak ≤4.58 GB, flat. No OOM. 495 mp3s on main. One B push at 15:30 lost a race with A ("cannot lock ref"); retried at its next checkpoint by design.

## 1000/1000 done; junk-tail regeneration (2026-12-05)
- Both jobs finished (B 09:33, A 10:22); `main` had all 1000 mp3s (eded3e3). Review lists: 312 fallback lines in 221 unreviewed words. Sorted by type in `~/TowerOfLLM-audio-logs/REVIEW-PRIORITY.md`.
- **Defect (owner heard it in 00133, 00138, 00142):** a fallback take = the line + junk ("She comes from Vienna. A, A, A, A."), and the fallback cut kept Whisper's whole span, so the junk was in the mp3. 64 words affected.
- Fix b3fbade (`prefix_words`): such a take is cut in the pause after the line and ranks as a near pass; it still never passes. 37 tests.
- Regenerating the 64 (list: words with a heard-longer fallback line). In each worktree a local, unpushed commit removes them; the runs use `--batch 1000`, so one push at the end replaces them on `main` in one go. Their old review records moved to `review-superseded.jsonl` in each log dir. 5 of them (≤00175) were first made before the GPU switch, so they get fully new takes.
  - **A PID 795977** (30 words), **B PID 796210** (34 words), same commands as before plus `--batch 1000`. ~2.5–3 h.
- **Next:** owner listens to 00133, 00138, 00142 and a few others; then reviews the remaining lists; remove worktree B; `coga mark done`.

### 2026-12-05 — junk-tail regeneration done (+ 00001 ich)

- All 64 fallback-junk words regenerated with b3fbade (prefix_words junk cut) and pushed: A 30 words (3038aec), B 34 words (ca91422). Owner-reported glitch in `00001 ich` regenerated too (ac9fe7e, clean OK, no fallback). Main has 1000 mp3s.
- Fallback lines in the new takes: A 30 (27 junk-cut), B 57 (37 junk-cut); the rest are ordinary near-miss takes. All are in review.jsonl of each log dir; the old records are in review-superseded.jsonl.
- Throughput: 7.8–8.3 s per try with two jobs sharing the GPU (Dec 4 morning: 11.9–12.9 s); 5.9 s per try for B running alone. The memory and hook fixes hold. The hard words took 40–50 tries each, so about 6 min per word per job.
- Owner to listen to: 00001 ich, 00133 sehen, 00138 kommt, 00142 macht, plus a spot check of other regenerated words.
- 2026-12-05: owner listened and confirmed these sound great: 00001 ich, 00133 sehen, 00138 kommt, 00142 macht, 00618 hält, 00630 hört, 00225 lernen. The junk-cut fix is verified by ear.
- 2026-12-05: the check now ignores spacing/compounds plus alright/okay spelling (`joined()` in match_ratio): "wie viel" = "wieviel", "zusammen arbeiten" = "zusammenarbeiten". REVIEW-PRIORITY.md was rebuilt from the latest review records: 302 lines in 215 unreviewed words, of which 29 lines are auto-accepted. The confirmed regenerations were added to reviewed.txt. Worktree B was removed; its log dir ~/TowerOfLLM-audio-b-logs is kept for review.jsonl and the rejected takes.
- 2026-12-05: end-of-line fix (8ecdd4c). Whisper ends soft final syllables early ("gegenüber" by ~0.3 s), so lines were cut mid-sound. Now the cut runs on until the line is 40 dB below its peak, then keeps 200 ms more, stopping before anything that gets loud again. Regenerated 00133, 00138, 00142, 00744 (6713705, same seeded takes, new cuts); owner confirmed they sound great. A scan of the old files puts about 1,450 lines in 677 files ending while still loud (>−20 dB); they can only be fixed by regenerating, and the owner chooses the scope.
- 2026-12-05: owner chose to regenerate only the words they flag while reviewing (no bulk re-run for the end-of-line fix).
- 2026-12-05: owner review batch 1: regenerated 00284 00434 00724 00726 00874 00921 00923 (0a93e36). The repeat and junk cuts now accept a line heard with other spacing ("anymore", "alright", "zusammengemacht") and read "$N" as N dollars (4177543); all five reported tail lines now pass cleanly. 724 and 921 ("stops too fast") got the end-of-line fix. 00825 (junk "That." after a "$5" line) is queued for the next batch. Separately, the per-entry sentence cap of 20 was removed at the owner's request (77d754a); this affects future generation only.
- 2026-12-05: 00825 regenerated (e3a0161); the "$5. That." tail is gone, and the owner confirmed it sounds great. The owner considers the priority review done and found no more problems. Worktree A removed; the log dirs are kept. Main has 1000 mp3s.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: Context: course audio run-host facts, declined German bulk regeneration, French porting lessons
