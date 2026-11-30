# Dream 2026-11-30 — full findings (Phase 2 knowledge scan + Phase 3 contract audit)

Scratch attachment for this run; merged from the shard findings files.

### Word-list build method and porting rules (frequency list)

- shard: k1
- class: extract
- target: build-german-frequency-list-from-zauberberg
- area: german/word-list
- owner: local
- source: done

The done ticket (status done, no `## Dev` section, no branch recorded) holds the durable method behind `german/json/words.json` that no context carries: `docs/format.md` documents the file shape, `order.txt` and `reorder_exempt`, but not how the list is built, why, or the rules to keep when the list grows or a new language is added. Propose a new client context `coga/contexts/german/word-list/SKILL.md` (draft below; facts checked against `german/language.toml` and `.gitignore`). The review-german-word-list extract adds to the same file.

```markdown
---
name: german/word-list
description: How the ranked German word-form list (german/json/words.json) is built, the filters and case rules behind it, and what to keep when it grows or is ported to another language.
---

# German word list

`german/json/words.json` orders the whole course. Never hand-edit it: change
the pipeline inputs and rebuild with `python -m tools.frequency german`
(`--refresh` re-downloads), which also runs `python -m tools.schema validate german`.

## Pipeline
- Shared code: `tools/frequency.py` (download → dedupe → tokenize → case-fold →
  exclude → rank → reorder → words.json). German hooks: `german/wordlist.py`
  (`EXPORT_URL`, `modernize`, `split_clitics`, `is_excluded`).
- Source: Tatoeba per-language export (`deu_sentences.tsv.bz2`), counts only,
  never the sentences. The export changes daily, so the raw download is cached
  under gitignored `/cache/` and the download date + sha256 go in words.json `notes`.
- `german/language.toml`: `word_count = 5000` sizes words.json (the course covers
  the first 1,000), `max_reorder = 50`, `reorder_exempt = ["ja", "nein"]`.

## Decisions (and why)
- Count word forms, not lemmas. `base` stays null in words.json.
- Dedupe sentences whose lowercased letters match an earlier sentence.
- Tokens: Latin-script letter runs of ≥2 letters, internal `-`/apostrophe allowed;
  no digits. `geht's` → host + `es`.
- Case: a capital at sentence start / after `. ! ? : ;`, a quote or a dash is
  ambiguous and is split between `Xyz`/`xyz` by the mid-sentence ratio (so
  `Sie`/`sie`, `Essen`/`essen` stay separate). Letter-style `Du/Dir…` and
  `Ich/Nein/Ja/Danke/Hallo/Ach` always fold.
- Old spelling is common in Tatoeba (`daß` 8.6k vs `dass` 40k): an explicit,
  hand-checked ß→ss list in `modernize`; no rule can decide it (`Fuß` stays,
  `Buße` ≠ `Busse`). Swiss `ss` spellings are not mapped.
- Ties: alphabetical (casefold, then exact form), never export order.

## Exclusions (`german/names.txt`, one form + category per line)
- No NLP/dictionary is installed and German nouns are capitalised, so names are
  a hand-curated list. Persons, cities, brands, planets excluded; countries kept
  (category `country`); dual-use words (Gott, Koch, Bauer, Rose, Ernst, Bach,
  Weiß, Fischer) kept.
- Genitive-s forms of excluded words (`Toms`) are excluded automatically, but
  only for capitalized excluded forms (otherwise excluding `de` drops `des`).
- Abbreviations/units (Dr, ca, km) and foreign fragments (de) were caught by hand
  in review; the pipeline has no filter for them yet.
- Names are screened only down to rank ~5,800. Before raising `word_count`
  (e.g. to 10k), screen the capitalized forms below that and extend names.txt.
- `names.txt` `person` names also feed the generator's random cast; adding a
  name there affects content generation.

## Porting to a new language
Mirror `<lang>/wordlist.py`, `<lang>/names.txt`, `<lang>/order.txt`, and set
`reorder_exempt` (the yes/no words) in `<lang>/language.toml`. Keep the
capitalized-only genitive-s rule where it applies.
```

### Learning-order rules and word-list sign-off lessons

- shard: k1
- class: extract
- target: review-german-word-list
- area: german/word-list
- owner: local
- source: done

The done ticket (no `## Dev`, no branch) records the learning-order decisions and the "for the upstream pipeline" lessons from sign-off. `docs/format.md` describes the `order.txt` syntax and the ±50 check, but not the rationale or the final state. Add to the proposed `german/word-list` context: the order is final and sets the content filenames (`NNNNN form.json`), so reordering after content exists means renaming every entry and audio file; `german/order.txt` pins 56 forms (opening ich · bin · du · ist · er · sie · es · das · nicht · hier · ja · nein …), everything after follows frequency order; the ±50 limit lives only in `tools/schema.py`, the build fails on unknown/duplicate forms in order.txt; yes/no words are `reorder_exempt` in every language (may move earlier without limit, later still capped at 50); reorders go through `order.txt`, exclusions through `names.txt` — never hand-edit `words.json`; the next pipeline improvements wanted are an abbreviation/unit stoplist and foreign-fragment detection (the `review/word-list` workflow's finalize step asks for exactly this hand-off, so a context is where it should land rather than a done ticket).

### Content generator: how to run it, model/key rules, content rules

- shard: k1
- class: extract
- target: generate-german-content-for-words-1-100
- area: german/content-generation
- owner: local
- source: done

The pilot ticket (status done, no `## Dev`, no branch) settled how course content is generated, and every later content/review/verbs ticket re-pasted these facts into its own Context because no context carries them (`docs/format.md` covers only the data shape, e.g. `review` vs `notes`, `ahead`). Propose a new client context `coga/contexts/german/content-generation/SKILL.md`; draft below (verified against `tools/generate.py`: `KEY_ENV`, `DEFAULT_MODEL = "claude-opus-5-5"`, `--effort` default `high`, `NAMES_PER_BATCH = 6`, `NOT_CAST`; and `tools/checker.py` digit rule). The 101-400, verbs and review-pass extracts add sections to the same file.

```markdown
---
name: german/content-generation
description: How German course content (entries, grammar.json, verbs.json) is generated with the Anthropic API, checked, reviewed, and repaired — commands, rules, costs, and known reviewer limits.
---

# German content generation

## Running the generator
- `python -m tools.generate german --to N [--from M] [--model ...] [--effort high] [--force]`.
  Batches of 10 entries in learning order; each batch depends on all earlier
  vocabulary, so always generate in order.
- API key: read from `TOWER_ANTHROPIC_KEY` (ticket secret) and passed explicitly
  to `anthropic.Anthropic(api_key=...)`. Never use `ANTHROPIC_API_KEY`, so Coga's
  own `claude` sessions stay on the subscription. Same rule for `tools/verbs.py`
  and any ad-hoc script.
- Model: Opus 5.5 (`DEFAULT_MODEL`), effort `high`. Sonnet was cheaper but
  stiffer; effort `medium` saved ~23% output tokens but gave fewer sentences
  and concepts. Local models were rejected (4 GB GPU, poor German).
- `--force` clears the range's entries and concepts first and refuses if later
  entries exist. Without it, runs resume: entries that already pass
  (`entry_ok`) are skipped, only missing/failing orders are regenerated.
- Logs and raw responses: `cache/generate/*.jsonl` and `run-*.out` (gitignored).
  Cost: ~$0.55–0.60 per 10 words on Opus/high (1–1,000 cost ≈ $55 plus ~$18 review).

## Content rules (enforced by `python -m tools.checker german --from A --to B`)
- Known-words rule: a sentence in entry N uses only forms with order ≤ N, except
  `ahead: true` sentences for meanings the known words can't show yet.
- Every sentence contains the entry's form. No digits: numbers are written as
  already-known words.
- ≤10 sentences per meaning, ≤20 per entry; 3 `examples[]` per new grammar
  concept, using only forms with order ≤ its `first_entry`.
- Always list a form's main meanings, even with 0 sentences if they can't be
  illustrated yet (early words 1–100 contain no nouns).
- Names: each batch prompt gets 6 person names drawn at random (seeded by
  language + batch start) from `person` entries in `german/names.txt`, minus
  `NOT_CAST` (surnames, famous people). Add cast names to names.txt.
- Every generated entry/concept carries `notes: "generated by <model> ..."`.

## Reviewer pass
- A second call per batch flags problems; it never edits. Sentence/example
  issues go to `review` (printed in the PDF); entry/meaning/concept flags go to
  `notes` as `REVIEW <severity>: …`. `notes` is never rendered.
```

### Batched generation runs: cost profile, per-batch driver, resume, reviewer limits

- shard: k1
- class: extract
- target: generate-german-content-for-words-101-400
- area: german/content-generation
- owner: local
- source: done

The 101-400 ticket (done, no `## Dev`, no branch; 401-700 and 701-1000 repeated its method unchanged and confirmed the numbers, $17.00 and $16.34 per 300 words) holds durable operating knowledge for any future range (e.g. words 1,001–2,000): output tokens are ~85% of cost and ~2/3 of output is adaptive thinking, so the effective savings were per-entry retries (`split_batch`/`merge_retry` retry only failing orders, ~770 vs ~14k tokens) and precomputed per-entry allowed vocab, not JSON compaction; the run pattern is a driver script (`cache/run-<lo>-<hi>.sh`, gitignored — so not reproducible from git) that per batch runs `tools.generate`, then the checker over `1..hi`, appends a "batch lo-hi done, checker clean, $X" line to the blackboard, and commits `Content: german entries lo-hi`; concurrent runs share one log filename (seconds timestamp), so don't run two at once. Reviewer limits worth keeping: it checks one sentence at a time and misses meanings that are entirely absent (check small contraction/preposition entries — beim, zum, im, am — for missing core uses), and some of its flags are simply wrong (e.g. 372 "zwei ganz andere Dinge"), so any repair pass must be allowed to reject a flag. Add these as "Large runs" and "Reviewer limits" sections in the proposed `german/content-generation` context, and consider committing the driver as `tools/` code rather than leaving it in `cache/`.

### Verb appendix generator: selection method, cross-check sources, repair pass, no printed review

- shard: k1
- class: extract
- target: generate-german-verbs-json-for-the-verb-appendix
- area: german/content-generation
- owner: local
- source: done

The done verbs ticket (no `## Dev`, no branch) records how `german/json/verbs.json` is produced and maintained; `docs/format.md` § Verbs has the data shape (incl. `count_splits` and "verb examples carry no review") but not the procedure. Add a "Verb appendix" section to the proposed `german/content-generation` context: run `python -m tools.verbs german [--rank-only] [--force --only a,b] [--reshare] [--reindex] [--repair-rounds N]`; top-20 selection sums form counts per verb base using entry `meanings[].base`, else a `simplemma` lemma accepted only if the form is in that verb's paradigm, plus every kaikki paradigm containing the form; forms with verb and non-verb meanings get model-estimated `count_splits` (stored in data, not printed — the human said "nobody cares about the statistics"); forms are cross-checked against the kaikki.org English-Wiktionary German extract (1.1 GB, downloaded once into gitignored `cache/kaikki/`, form-of records skipped when indexing); modals and separable verbs get no special rule; the reviewer's flags are acted on by a repair loop (fix or dismiss, re-checked against kaikki) and never printed in the appendix — the reviewer prompt must not flag Konjunktiv I forms identical to the indicative, correct-but-bookish forms, or "add a note"; render check with `python -m tools.pdf german --to 100`.

### Review-comment policy and grammar-concept grain rules from the 1-1000 review pass

- shard: k1
- class: extract
- target: review-pass-over-german-words-1-1000
- area: german/content-generation
- owner: local
- source: done

The done review-pass ticket (no `## Dev`, no branch) settled editorial policy that any future range or language must follow, and none of it has a home: (1) **no review comments in the PDF** — handle each flag in order: resolve (apply a fix, delete the comment) → drop the sentence if the meaning keeps another unflagged sentence → reject a wrong comment (keep sentence, no trace in data) → keep printed only as a last resort; after any drop re-check that concepts keep ≥3 examples and the word keeps an example; a "resolve" that only adds an unprinted note is not a fix; (2) thin-entry audit: every ADP/contraction entry and every meaning with ≤1 sentence, backfilling with `ahead: true` sentences where the known words can't show it (many ahead sentences in 1–100 are accepted); (3) concept grain: merge concepts only when same word and same `first_entry` (Tier A), never families across entries (a merged concept would be explained before its later forms are taught), and delete a concept only when it adds nothing beyond the entry gloss — keep anything teaching a pattern, an English contrast, or a usage/register note (e.g. `expression.hunger_haben`); merges must redirect `related` refs and entries' `grammar_notes`; narrow early examples (e.g. `noun.gender@106` all with "die Zeit") are accepted rather than moving `first_entry`. Also note the tooling gap: the pass's scripts (`cache/review-pass/review_pass.py`, `finalize.py`, reusing `tools.generate.Generator`) live only in gitignored `cache/`, so the pass cannot be re-run from git. Add as a "Review and repair pass" section in the proposed `german/content-generation` context.

### build/agent-then-review's "Don't commit yet" is overridden by every batched ticket

- shard: k1
- class: gap
- target: coga/workflows/build/agent-then-review.md
- area: workflows/build

The client-owned workflow's build step says "Don't commit yet", but five tickets had to override it in their own Context or blackboard: generate-german-content-for-words-101-400 ("commit per batch (ticket rule overrides build step's 'don't commit')"), -401-700 and -701-1000 ("Commits per batch per the ticket's resumability rule (overrides the build step's 'don't commit yet', as in earlier tickets)"), review-pass-over-german-words-1-1000 ("commit per range ... overriding the build step's 'don't commit yet'"), and the open generate-german-audio-files ("overrides the workflow's 'don't commit"). The repeated pattern is long, resumable, API-spending runs that must checkpoint because credits/usage limits can stop them mid-step. Either add a sentence to the build step ("Long resumable runs may commit per batch/checkpoint when the ticket says so; record each checkpoint on the blackboard") or add a sibling workflow (e.g. `build/batched-run`: build in checkpointed batches → review → finalize) that carries the resume/skip-finished/commit-per-batch/blackboard-progress-line rules now pasted into each ticket. Owner search: grepped all `coga/tasks/**` for "don't commit yet", "commit per batch", "commit after each batch", the workflow path; no open ticket owns this (the audio ticket only overrides it locally).

### Shared project Context paragraph is copy-pasted into 14 tickets while coga/context.md is still a placeholder

- shard: k1
- class: gap
- target: coga/context.md
- area: project-context

Every German ticket (14 files under `coga/tasks/`, incl. all eight in this shard) starts its Context with the same "Project: German vocabulary course for English speakers, …" paragraph, and the copies have already drifted: build-german-frequency-list-from-zauberberg and review-german-word-list still say "Target: 5,000 word forms … PDF `german/first 5k german words.pdf`", while the later tickets say 1,000 words and `first 1000 german words.pdf` after the 2026-11-28 scope change (whose finalize had to hand-edit the Context of every live ticket). Meanwhile `coga/context.md` — composed into every launch — is still the unfilled template. Fill it with the current project facts so tickets can stop repeating them. Draft:

```markdown
# Context

TowerOfLLM generates language courses with an LLM. Current course: German
vocabulary for English speakers.

- Word frequencies from Tatoeba's German sentences (tatoeba.org, CC BY 2.0 FR);
  counts only, all course sentences are newly written. Content CC BY 4.0, code MIT.
- `german/json/words.json` keeps 5,000 ranked forms (`word_count` in
  `german/language.toml`); the course covers the first 1,000 in learning order
  (frequency order adjusted by at most 50 positions; see `german/order.txt`).
  A second 1,000 may follow, possibly as its own PDF.
- Layout: shared Python in `tools/`; per-language data in `<lang>/json/`
  (`words.json`, `entries/NNNNN <form>.json`, `grammar.json`, `verbs.json`),
  audio in `<lang>/audio/`, PDF `german/first 1000 german words.pdf`. Later
  languages (e.g. `french/`) mirror the layout. Data format: `docs/format.md`.
- Checks: `python -m tools.schema validate german`, `python -m tools.checker german --from A --to B`.
- LLM calls use the ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly —
  never `ANTHROPIC_API_KEY`.
- Large gitignored state (downloads, generation logs, run drivers) lives under `/cache/`.
```

Owner search: grepped `coga/tasks/**` for "context.md" and the Project paragraph; no open ticket owns filling it.

### Local build/onboarding.md is an outdated shadow of the packaged workflow

- shard: k2
- class: stale
- target: coga/workflows/build/onboarding.md
- area: workflows/build
- owner: coga

`coga/workflows/build/onboarding.md` maps to the packaged `templates/coga/bootstrap/workflows/build/onboarding.md` under Rule A's `bootstrap/workflows/<rel>` -> `coga/workflows/<rel>` mapping, so it is a Coga-owned leftover from an older install and should have been excluded from the index (excluded-coga-owned: 8 missed it). Its content is behind the installed package: it hard-codes `coga/contexts/product/vision/SKILL.md` instead of resolving `[layout] contexts`, still says to create "bare drafts" via `create_task` / the `marketing/coga-ticket-creates` ticket, omits the required explicit `--workflow` per starter ticket (`code/design-then-implement` / `draft-for-human`), and ends with `coga mark done` instead of the `coga run publish-state` publish-and-confirm handoff. Every claim is about Coga's implementation, so no local edit is proposed here; upstream should check why the Rule A derivation did not subtract this path and whether stale local copies of packaged workflows shadow the package version on launch.

### recurring/digest is an unconfigured leftover with a foreign owner and a missing workflow

- shard: k2
- class: stale
- target: coga/recurring/digest/ticket.md
- area: recurring
- owner: local

`coga/recurring/digest/ticket.md` schedules a daily 9am Slack digest with `owner: nick` (this repo's only owner is `ehsmeng`) and `workflow: digest/post`, but no `coga/workflows/digest/` exists in the repo, the installed package ships no `recurring/digest` template or `digest/*` workflow, `coga/coga.toml` has Slack notification only as commented-out examples, and `coga/log.md` has zero `digest` lines (it has never run; there is no `coga/tasks/recurring/digest/`). The `autoclose-merged` period ticket also says done events spool "when `recurring/digest/` is installed", which this half-installed directory makes misleading. Proposed local change: delete `coga/recurring/digest/` (ticket.md + spool.md), or, if the owner wants a digest, re-own it to `ehsmeng` and configure Slack and a resolvable workflow — an owner decision, so a draft ticket rather than a silent removal.

### Project brief is pasted into every ticket while coga/context.md is still the placeholder

- shard: k2
- class: gap
- target: coga/context.md
- area: context (repo base)

`coga/context.md` — the base context composed into every launch — is still the unfilled `coga init` placeholder ("Describe what this repo is..."), and the repo has no project context at all (the only client context is `autonomy/triage`). Instead, 14 tickets under `coga/tasks/` open their `## Context` with the same hand-copied "Project: German vocabulary course for English speakers..." paragraph, and the copies have drifted: 4 say "Target: 5,000 word forms" and PDF `first 5k german words.pdf` (format, sentence-checker tickets, written before the target dropped), 8 say 1,000 and `first 1000 german words.pdf`. The audio ticket also copies the TTS recipe "since that ticket may be archived" — the same no-home workaround. Durable reference material already exists in the repo (`docs/format.md` for format/layout/learning order, module docstrings of `tools/*.py` for each CLI) but nothing tells a launched agent to read it. No open ticket owns this (grep of all task files for `context.md` / a project context returned none). Proposed: fill `coga/context.md` with the brief below so new tickets can drop the pasted paragraph.

```markdown
# Context

TowerOfLLM uses an LLM to build language courses for English speakers. The
first course is German (`german/`); later languages (e.g. `french/`) mirror
the same layout and reuse the language-neutral code in `tools/`.
Owner: ehsmeng. Code is MIT, course content (JSON, audio, PDFs) CC BY 4.0.

## The German course

- Word frequencies come from Tatoeba's German sentences (CC BY 2.0 FR,
  credited in README and the PDF colophon); only counts are used, every
  course sentence is newly written.
- `german/json/words.json` keeps 5,000 ranked forms (`word_count`); the
  course and the first book cover 1–1,000 (`[[books]]` in
  `german/language.toml`). A second book (1,001–2,000) may follow.
- Learning order = frequency order, moved at most `max_reorder` (50)
  positions so early sentences can be formed (`reorder_exempt`: ja, nein).
  The order must be final before content and audio exist: it drives the
  filenames `json/entries/NNNNN <form>.json` and `audio/NNNNN <form>.mp3`.
- Core rule: a sentence in entry N uses only forms 1..N (except `ahead`
  sentences, which are flagged). Modern standard spelling only.

## Where things are

- Format, layout and limits: `docs/format.md` (read before touching data).
- Each tool's usage is in its module docstring; run with `.venv/bin/python`:
  `tools.frequency` (word list), `tools.generate` (entry content, Anthropic
  API), `tools.verbs` (verb appendix), `tools.schema validate <lang>`
  (structure), `tools.checker <lang>` (known-words rule), `tools.pdf <lang>`
  (Typst book), `tools/audio.py` (Chatterbox TTS, pinned venv in
  `tools/audio-requirements.txt`).
- Tests: `python -m unittest discover tools`.
- Every content batch must pass `tools.schema` then `tools.checker` before
  it is committed.
```

### Book PDF: owner design decisions and declined options

- shard: k2
- class: extract
- target: build-pdf-generator-and-render-pilot
- area: course/book-pdf
- source: done

`build-pdf-generator-and-render-pilot` (done; no `## Dev` section, only remote branch is `origin/generate-german-audio-files-tool`, unrelated) holds owner decisions that the code does not explain and a second book (1,001–2,000) or another language would need: Typst chosen over LaTeX/HTML/ReportLab for typography and scale; one word per page (owner declined two short words per page); all fine-grained grammar concepts kept and each printed once on its `first_entry` page (owner declined merging; the hook is `build_model`'s `in_range`); German words inside English explanations are deliberately not italicised (declined: would need markup in grammar.json); reviewer remarks are always printed, labelled "NOTE" (owner found "REVIEWER" confusing); indexes and cross-references use word numbers, not page numbers, so they survive layout changes; fonts (EB Garamond + Source Sans 3, OFL) are vendored in git because the project is open source; empty meanings are filled by `ahead` sentences rather than a "no sentences yet" line. `produce-first-1000-german-words-pdf` (done, no Dev) adds the measured scale: 1,000 entries -> 1,142 pages, 11.8 MB, 5.7 s, 0.8 GB peak RAM, so build time is not a constraint. Proposed new context:

```markdown
---
name: course/book-pdf
description: Owner decisions for the course PDF (tools/pdf.py + tools/book.typ) — what is fixed, what was declined, and why.
---

# Course book PDF

Usage and what gets printed: module docstring of `tools/pdf.py`; books are
`[[books]]` in `<lang>/language.toml` (id, title, file, first, last).

## Decided by the owner (don't relitigate without asking)
- Toolchain: Typst (pip `typst`, no system deps); Python builds a JSON book
  model, `tools/book.typ` lays it out. Language-neutral: names/titles from config.
- One word per page, always — even when a word fills less than half a page.
- Keep every fine-grained grammar concept; print each once on the page of its
  `first_entry`. No merging (code hook if that changes: `build_model` `in_range`).
- German words inside English explanations are not italicised.
- Reviewer remarks (`review`, and `REVIEW …` flags in `notes`) are always
  printed, labelled "NOTE"; other `notes` are never printed.
- Meanings the known words can't illustrate get `ahead` sentences
  (tools/generate.py `--fill-ahead`), printed with a NOTE listing the borrowed
  words and their numbers.
- Indexes and cross-references use word numbers, not page numbers.
- Fonts (EB Garamond, Source Sans 3, OFL) are vendored in `fonts/` (open source).
- Colophon names the model and says sentences were checked by program.

## Measured
- Full 1–1,000 book: 1,142 pages, 11.8 MB, ~6 s, 0.8 GB RAM (2026-11-29).
```

### TTS choice: Chatterbox, the CC BY licence criterion, and the rejected candidates

- shard: k2
- class: extract
- target: select-tts-service
- area: course/audio
- source: done

`select-tts-service` (done; no `## Dev` section, no live branch of its own) recorded a decision and rationale that exist nowhere else in durable form: the recipe was copied into `generate-german-audio-files` (in_progress, working state) and into `tools/audio.py` constants, but not the *why*. Durable points: the selection criterion is that the service's terms must allow republishing generated audio under CC BY 4.0; cost does not decide (even word + sentences + English, ~565k chars for 1,000 words, is under ~$100 on every paid service); Apple `say` is ruled out (macOS licence reportedly limits system voices to personal, non-commercial use); Chatterbox Multilingual (MIT incl. weights, free, local CPU) was chosen with paid services (ElevenLabs etc.) as fallback, and the per-service licence notes (OpenAI/ElevenLabs grant output ownership; Google's ownership clause may not cover TTS; Azure unaddressed) are the starting point if the fallback is needed; output carries Resemble's always-on Perth watermark; the German reference voice comes from Piper `de_DE-thorsten-high`, whose base "lessac" voice may restrict commercial use — fine as a prompt-only reference, recheck before using Piper itself; a Whisper check per line is mandatory (a GPU trial produced profanity); throughput ~37 s/line CPU vs ~13 s/line GPU. Proposed new context (the tool's own docstring stays the usage reference):

```markdown
---
name: course/audio
description: Why the course audio uses Chatterbox Multilingual, the licence rule any TTS must meet, and the non-negotiables of the audio recipe.
---

# Course audio (TTS)

Usage: module docstring of `tools/audio.py`; pinned env in
`tools/audio-requirements.txt`. mp3 per word: the word, then each sentence in
the target language followed by its English translation.

## Licence rule
Course content is CC BY 4.0, so a TTS service is usable only if its terms let
us republish the generated audio under that licence. Check terms before cost —
cost was never decisive (< ~$100 for 1,000 words on every paid service).

## Decision (owner, 2026-11-29)
- Chatterbox Multilingual (Resemble AI, MIT incl. weights), local CPU, free.
  Output carries Resemble's always-on Perth watermark.
- Ruled out: Apple `say` (licence reportedly personal/non-commercial only).
- Fallback if Chatterbox fails: paid services. Licence notes from the trial:
  OpenAI and ElevenLabs (paid plan) assign output to the customer; Google's
  output clause may not cover TTS; Azure terms unread.
- German reference voice: `tools/ref_de.wav`, made with Piper
  `de_DE-thorsten-high`. Piper's base "lessac" voice may restrict commercial
  use: fine as a prompt-only reference, recheck before using Piper directly.

## Non-negotiables
- Every line is checked by Whisper and retried; never ship unchecked takes
  (a trial take contained profanity). A word with a line that never passes
  gets no mp3.
- Throughput: ~37 s/line on 8 CPU cores, ~13 s/line on GPU; the full course is
  ~22,000 lines, so runs take days and must be detached and resumable.
```


### digest recurring template names a workflow that exists nowhere

- shard: c1
- class: drift
- target: coga/recurring/digest/ticket.md
- area: recurring/digest
- owner: local

`coga/recurring/digest/ticket.md` line 10 sets `workflow: digest/post`, and lines 5-7 say that workflow's one step references the `coga/digest/flush` skill. Neither artifact exists: there is no `coga/workflows/digest/` in the repo, the installed package's `templates/coga/bootstrap/workflows/` has no `digest/` (only autoclose-merged, blocker-reminders, branch-sweep, build, code, direct, docs, phone-home, skill-update, trim-log), and no `coga/digest/flush` skill exists under `coga/skills/` or the package's `bootstrap/skills/coga/`. The installed package also no longer ships a `recurring/digest/` template at all, so this is a leftover from an older install whose job can no longer resolve. Source of truth: the on-disk `coga/workflows/` tree and the installed package's workflow/skill/recurring trees. Proposed change: retire the stale `coga/recurring/digest/` template (and its `spool.md`), or replace it with a workflow/skill that actually exists.

### digest template describes a `coga digest` command the installed Coga does not have

- shard: c1
- class: drift
- target: coga/recurring/digest/ticket.md
- area: recurring/digest
- owner: coga

`coga/recurring/digest/ticket.md` lines 6-7, 22-34 and 49-52 (and the sibling `coga/recurring/digest/spool.md`) describe a `coga digest` consumer command and a Done-ticket spool fed by `coga.notification.notify`. The installed CLI has no `digest` subcommand (`coga digest --help` errors "No such command"; `coga --help` lists none), and the installed package ships no digest recurring template or spool code. Whether the digest feature was removed or renamed upstream is settled only by Coga's implementation; reported upstream so Coga can confirm the retirement path for clients that still carry this template (the local consequence is the separate missing-workflow finding).

### docs/format.md layout block omits files that exist in tools/ and german/

- shard: c1
- class: drift
- target: docs/format.md
- area: docs/format
- owner: local

`docs/format.md` lines 15-36 present the Layout tree as the repo layout, but it no longer matches the tree: `tools/` also holds `generate.py`, `checker.py`, `verbs.py`, `audio.py` and `audio-requirements.txt` (plus `test_*.py`), none listed, and `german/order.txt` (the reorder list the same page describes at lines 53-56) is missing from the `german/` subtree. The prose elsewhere names `tools/generate.py` (line 117), `tools/verbs.py` (line 190) and `order.txt`, so the layout block is the stale part. Source of truth: `ls tools german`. Proposed change: add those entries to the layout block (one line each, e.g. `generate.py` content generation, `checker.py` known-words checker, `verbs.py` verb appendix, `audio.py` + `audio-requirements.txt` audio, `order.txt` learning-order reorders).

### docs/format.md says the example language.toml is a copy of German's, but it lacks reorder_exempt

- shard: c1
- class: drift
- target: docs/format.md
- area: docs/format
- owner: local

`docs/format.md` line 216 describes `docs/example/german/language.toml` as a "copy of German's", and lines 25 and 48-51 make `reorder_exempt` part of every `language.toml`. `german/language.toml` sets `reorder_exempt = ["ja", "nein"]`; `docs/example/german/language.toml` has no `reorder_exempt` line (and a different `word_count` comment). The example still validates (`python -m tools.schema validate docs/example/german` → 0 errors, since `LanguageConfig.reorder_exempt` defaults to `[]` in `tools/schema.py` line 331), so the effect is only that the illustrative copy does not illustrate the field. Source of truth: the two `language.toml` files. Proposed change: add `reorder_exempt = ["ja", "nein"]` to the example file, or say "abridged copy" in the doc.

### CLAUDE.md / AGENTS.md are a stale agent guide: missing context dir, nonexistent `principles` context and `coga panic` command

- shard: c1
- class: drift
- target: CLAUDE.md, AGENTS.md
- area: agent-guide
- owner: local

`CLAUDE.md` and `AGENTS.md` (identical) are an older copy of `coga init`'s agent guide, which only writes them when missing and never refreshes them. Concrete contradictions: line 30 says "The canonical contexts live in `coga/contexts/coga/`" but that directory does not exist in this repo (`coga/contexts/` holds only `autonomy/`; Coga's contexts are package-backed); line 32 names `principles/SKILL.md`, which exists neither locally nor in the installed package's `bootstrap/contexts/coga/` (architecture, cli, ... but no principles); lines 25 and 42 cite `coga panic`, which the installed CLI rejects ("No such command 'panic'") — the current guide uses `coga block` / `coga unblock`; and lines 36-37 claim these contexts "are composed into every launched ticket", whereas the current guide says no context is composed into every ticket, only each ticket's own `contexts:` list. Source of truth: the on-disk `coga/contexts/` tree, and `AGENT_GUIDE_TEMPLATE` in the installed `coga/commands/init.py` (lines 339-395). Proposed change: replace both files with the current `AGENT_GUIDE_TEMPLATE` text (keeping any deliberate local additions — there are none today).
