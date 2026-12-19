# Suggested instructions for the hub-side agent: audio timings

Paste this as the ticket description / prompt on the GPU machine. Edit freely.

---

## Goal

Add **per-line audio timings** for every word's mp3, so the "German 1" app can
highlight the sentence being spoken and play a single sentence on tap. Each
mp3 holds the headword, then each target-language sentence followed by its
English translation (see `lines()` and `Engine.word()` in `tools/audio.py`).
The app needs start/end seconds for each of those lines.

Two parts:

1. **Derive timings for mp3s that already exist** (German 1–1000 now; any
   language later), using the silences between lines. No re-recording.
2. **Make `tools/audio.py` write exact timings** when it builds a new mp3, in
   the same format, so future recordings don't need silence detection at all.

## Background: what we already know (measured on German 1–250 @ be04df3)

- `Engine.word()` joins the line clips with fixed silences, `PAUSE["de"]`:
  1.5 s after the headword, 0.5 s after a target sentence, 0.9 s after an
  English line. The finished mp3 has exactly **2n+1** boundary silences:
  n is the entry's sentence count over all meanings, and the last boundary is
  the trailing silence at end of file.
- With ffmpeg `silencedetect=noise=-45dB:d=0.15`, measured gaps were:
  headword ≥ 1.53 s, target→en 0.52–0.94 s, en→target 0.92–1.33 s.
- Simply taking the gaps ≥ 0.5 s in order gave exactly 2n+1 in 247/250 files.
  The exceptions (22, 96, 168) each have an extra pause inside a two-sentence
  target line ("Was? Er ist nicht hier?"). Telling gaps apart by length alone
  is **not** safe: 139 and 235 each have a target→en gap of 0.94 s.
- A small dynamic program aligned 250/250. It picks 2n+1 candidate gaps
  (≥ 0.3 s) in time order and maximises total gap length minus
  `0.3 * |log(line_duration / expected)|`, where expected = characters ×
  0.075 s (target) or × 0.06 s (en). The headword gap must start before 2 s,
  and the last gap must end at end of file. Reference scripts:
  `silence_probe.py` and `align_dp.py` (copy them over from the app repo task
  dir if useful; they are rough evidence code, not the implementation).
- German is `LEGACY` (generated before the inner-sentence pause existed), so
  pauses inside a line are short there. Other languages use `SENTENCE_PAUSE` =
  0.5 s inside target lines, so the alignment must use the text, not only gap
  lengths.

## Output format

One JSON file per entry, in the language's data repo:
`json/timings/<NNNNN form>.json`, same stem as the mp3 and entry JSON (UTF-8,
NFC, like the other files).

```json
{
  "schema_version": 1,
  "language": "de",
  "order": 22,
  "audio": "00022 was.mp3",
  "audio_sha256": "<sha256 of the mp3 bytes>",
  "duration": 33.150,
  "method": "silence",
  "lines": [
    {"kind": "head", "start": 0.000, "end": 0.390},
    {"kind": "target", "sentence": 0, "start": 1.940, "end": 2.840},
    {"kind": "en", "sentence": 0, "start": 3.550, "end": 4.220}
  ]
}
```

- `method`: `"silence"` (part 1) or `"generator"` (part 2).
- `start` = speech onset (end of the preceding silence), `end` = speech offset
  (start of the following silence), in seconds on the **mp3's** timeline,
  3 decimals. For the headword, `start` may be 0.
- `sentence` = 0-based index of the sentence across all meanings, in the order
  `lines()` speaks them. When stable sentence ids are added to the format
  (separate planned work), add an `id` field next to it; don't block on that.
- `lines` has exactly 1 + 2n entries, in playback order, without overlaps,
  and sorted by start.
- `audio_sha256` ties the timings to the exact mp3. If an mp3 is re-recorded,
  its timings must be regenerated: a stale hash is an error for consumers.
- Document the format in `docs/format.md` and the data repo README's file
  list, and add validation to the existing schema/validator (`tools/schema.py`
  or wherever entries are validated): the file exists for every mp3, the hash
  matches, the line count is 1 + 2n, times are monotonic and inside the
  duration.

## Part 1: `tools/timings.py` (derive from existing mp3s)

- CLI in the style of `tools/audio.py`, e.g.
  `tools/timings.py run german --repo DIR [--range 1-250] [--entries ...] [--push]`
  and `tools/timings.py check german --repo DIR` (verify all hashes and
  structure without writing anything).
- Silence detection with ffmpeg (already a dependency of the audio pipeline),
  then a text-aware alignment that picks exactly 2n+1 boundaries. Use the
  `PAUSE` / `SENTENCE_PAUSE` values from `audio.py` rather than hard-coding
  German numbers, so it also works for fr/he/ko/es.
- **Never write a guess.** If a file can't be aligned with confidence (no
  2n+1 solution, implausible line lengths, a weak margin between the chosen
  and the best rejected gap), write nothing for it. Log it to a review list
  and exit non-zero at the end.
- **Verify by ear, by machine: run Whisper on each cut line** (same model and
  `norm`/`match_ratio`/`same_sounding` helpers as `audio.py`). Each segment
  must transcribe to its own text, and target segments must not contain the
  English (or the reverse). This is the check that matters. The draft was only
  checked structurally, so a shifted boundary that is still structurally
  valid would get through without it. Lines below the match threshold go to
  the review list. Report: files aligned, lines Whisper-verified, lines that
  need review.
- Skip entries whose timings file exists with a matching hash (resumable,
  like audio). `--redo` regenerates.
- Commit and push in batches like the audio run (`checkpoint`), in the data
  repo.
- Tests in `tools/test_timings.py`: synthetic signals (tones + silences of
  known lengths, including a target line with an inner pause) give exact
  boundaries; one aligned real-file fixture if small enough; hash mismatch
  and wrong line count are rejected.

## Part 2: `tools/audio.py` writes timings at generation time

- In `Engine.word()`, the clip lengths are known (`wav.shape[-1]` and the
  pause zeros), so record each line's start/end in samples → seconds while
  building `clips`. After encoding, write the timings file with
  `method: "generator"` and the hash of the **final** mp3, atomically, in the
  same checkpoint as the mp3.
- Speech offsets: use the clip boundaries, and trim leading/trailing silence
  inside each clip (the kept PAD/TAIL) only if that's easy. The app only needs
  boundaries that fall inside the gaps.
- Cross-check: run the Part 1 silence alignment on the freshly encoded mp3 and
  require agreement within 0.1 s per boundary (mp3 encoder delay is about
  50 ms). On disagreement, log it but keep the generator values.
- `--redo` of an mp3 must also replace its timings. A test checks that the
  mp3 and timings are written together.

## Acceptance

- `json/timings/` exists for all German entries 1–1000, `timings.py check`
  passes, and the review list is empty or each item on it has been fixed or
  explained in the ticket.
- Report the numbers: aligned / Whisper-verified / needed review, and the
  smallest gap margin seen.
- `docs/format.md`, the data repo README and the validator are updated.
- Then the app side (a separate ticket in the app repo): the import copies
  `json/timings/` for the range and checks `audio_sha256`.

## Out of scope

- Re-recording any audio.
- Word-level timings (only lines).
- Anything in the app repo.
