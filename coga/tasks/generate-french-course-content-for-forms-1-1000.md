---
title: Generate French course content for forms 1-1000
status: done
owner: ehsmeng
agent: claude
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
contexts:
- german/content-generation
- french/content-generation
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Generate French entries and grammar.json for learning-order forms 1–1,000 in TowerOfLLM-French: pilot 1–100 for owner review, then the full run.

The French word list and learning order are final (PR #12, merged 2026-12-06): `french/` in the hub, `json/words.json` in `../TowerOfLLM-French`. Use the same tools as German (`tools.generate`, `tools.checker`) with `french --repo ../TowerOfLLM-French`. `german/content-generation` is attached for the shared setup (model, effort, cost, reviewer limits, learning-order rule). Its German-specific editorial points do not apply to French unless this ticket says so.

### Steps under `build/agent-then-review`
- **build**: do the deliverables below, then generate the pilot (forms 1–100) and commit it in the course repo. On the blackboard, list the points for the owner to judge: 1990 spelling, elision handling, quality of the early ahead sentences, grammar concepts, and cost per 10 words.
- **review**: the owner reads the pilot and approves it or writes feedback.
- **finalize**: apply the feedback (regenerate 1–100 if needed), then generate 101–1,000 in batches. This is a long, resumable run: commit and push in the course repo after each batch, and add a progress line per batch to the blackboard. Then run the review pass and the checker on 1–1,000.

### Deliverables
- **New context `french/content-generation`** (`coga/contexts/french/content-generation/SKILL.md`), modeled on the German one. It holds the French editorial policy:
  - Every generated sentence uses the 1990 rectified spelling (`french/spelling.txt` is the corpus-derived map; forms in `words.json` are already rectified), with the same exceptions the word list kept (`sûr`, `mûr`, `dû`, `crû`, `jeûne`, passé simple / imperfect subjunctive).
  - Numbers are written as words, hyphenated in the 1990 form (`vingt-et-un`), never as digits.
  - How elision, `l'`, and inversion are written and taught.
  Add the new context to this ticket's `contexts:` once it exists.
- **Checker and generator fit for French.** `tools/checker.py` tokenizes through the language's `split_clitics`, so `j'ai` → `je` + `ai` should already work. Verify it, and fix the case that probably breaks: `l'` is a `SHARED` placeholder (split between `le`/`la` in the counts), so the known-words rule needs a rule such as "`l'` is known once `le` or `la` is". Check that the generator's prompts and parsing work for French, not just German (names via `french/names.txt`; `NOT_CAST` is German-specific). Keep changes language-neutral or behind opt-in hooks in `french/wordlist.py`, and keep German output unchanged.
- **Tests**: French fixture tests for any checker or hook change. `python -m unittest discover tools` stays green.
- **Content**: entries `json/entries/00001 ….json` … `01000 ….json` and `json/grammar.json` in TowerOfLLM-French, passing `python -m tools.schema validate french --repo ../TowerOfLLM-French` and `python -m tools.checker french --repo ../TowerOfLLM-French`.

### Out of scope
- Verb tables (`tools/verbs.py` is German-only), audio, and the book PDF. Each is a later ticket.

## Context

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

## Build (2026-12-06)

Tooling (hub, uncommitted until the step closes; tests 157 OK):
- `tools/checker.py`: `Vocabulary.for_language` (names + SHARED). `l'` known from min(le, la) = 14, `later` reports `le`.
  Opt-in `STRICT_SPELLING` (French): a token `modernize` would respell is flagged "old spelling". German keeps silent mapping (its test expects `daß` to pass).
  Opt-in `check_text(text)` hook: French flags missing elision (je ai, le homme, si il), with `H_ASPIRE` = every aspirated h-form in words.json, classified by hand.
- `tools/generate.py`: prompts take language slots from `PROMPT` in `<lang>/wordlist.py` (defaults: `PROMPT_DEFAULTS`); `PLACES`/`NOT_CAST` moved into the language modules; `normalize_text` hook runs on every generated text.
  German prompts render byte-identical to before (diffed, 73 KB incl. vocab and cast). German checker: still 0 problems.
- `french/wordlist.py`: STRICT_SPELLING, check_text, H_ASPIRE, normalize_text, PLACES, NOT_CAST (Trump, Poutine, Hitler, Jésus, surnames...), PROMPT (French rules section; reviewer told the 1990 house style).
- Context `french/content-generation` written and attached.
- Env: installed `anthropic` (2.17.0) into miniconda python and upgraded Brotli 1.0.9 -> 1.2.1 (httpx2 passes `output_buffer_limit`; the old Brotli crashed the first pilot attempt before any write). `.venv` is the audio env; don't use it for generate.

Owner decisions (2026-12-06, in session): plain space before ? ! : ; and inside « » (PDF makes it non-breaking); `l'on` forbidden, write `on`.

### Pilot 1–100 progress

- 2026-12-06: batches 1–10 … 91–100 done, one commit each in TowerOfLLM-French (4916388 … 49a74c6), not pushed. 0 drops; retries only in 81–90 and 91–100. Schema: 0 errors. Checker 1..100: 0 problems.
  Log: cache/generate/french-20261206-*-claude-opus-5-5.jsonl (last run), console log cache/pilot-fr-1-100.log.
  Totals: 942 sentences (65 ahead), 84 grammar concepts, 24 sentences carry a reviewer `review`. Cost $4.84 = **$0.48 per 10 words** (German was $0.55–0.60). Estimate for 101–1,000: ~$45–55 plus a review pass.
  Hub tooling changes are **uncommitted** in the hub working tree (build step: don't commit). Hub main == origin/main at handoff.

### Points for the owner to judge (review step)
1. **1990 spelling**: enforced by the checker (STRICT_SPELLING), so no traditional spelling can be in 1–100. Check that the kept-circumflex exceptions read right to you.
2. **Elision**: obligatory and checked (missing elision is a violation, h aspiré listed). `l'` = le/la works (50 uses, e.g. 2 "Berlin est à l'est de Paris."). The `elision` concept comes first, at entry 4 (C'est). Open question: should `l'` show up in "later words" as `le`, as it does now, or as `le/la`?
3. **Early ahead sentences**: 65, mostly 1–60 (no nouns before ~41 maison). E.g. 1 "Il pleut.", 6 "Je te suis." (suivre), 10 "Elle n'est pas avec moi." Same acceptance as German 1–100?
4. **Grammar concepts**: 84 in 100 entries (German grain policy not applied). Looks fine-grained: question.inversion / .t / .complex; determiner.possessive / .son / .agreement / .votre / .leur. Should the German merge/delete policy apply before finalize, or only at the review pass?
5. **Cost**: $0.48 / 10 words with Opus 5.5 / high.
6. **New known gap, homographs across meanings**: the checker passes "J'aime l'été." (été = summer) because the participle été is known. The reviewer caught it (entries 87, 90); the known-words rule can't. Same class as German. Fix sentences in the review pass, or accept?
7. Reviewer flags (24, all printed as `review` in the data): the usual mix of fair ones (Mais si ≠ "of course", "Est-ce Maria ?" stilted, avoir *du* temps) and debatable ones. The repair policy from German applies in finalize.
8. `suis` = follow (suivre) is taught as a meaning of entry 6, so 14/20 use "Je le suis" / "Je ne vous suis pas" as object-pronoun examples. Reviewer finds that confusing. Keep?


### Owner review (2026-12-06)
1. looks good
2. good as it is
3. yes same
4. German grain policy applies; clean up 1-100 before generating 101-1,000.
5. ok
6. as in german - fix in review pass.
7. ok
8. No, remove if it is confusing.

## Finalize (2026-12-06)

Course-repo commit dd65aec applies the owner feedback to 1–100 (schema 0 errors, checker 0 problems):
- Item 8: the suivre meaning is gone from 6, along with all 21 follow sentences (14–20). No transitive verb exists before 28, and grammar examples can't be ahead, so `pronoun.object.direct` moved to 28 ("Elle l'a.") and `address.tu` to 19 ("Tu es avec lui ?"). The object meanings of le/la/les/vous and tu's subject meaning got 2 ahead sentences each.
- Item 4 (owner approved the list): 84 → 77 concepts.
  - Merged: `word.si` (59), `word.tout` (63), `word.leur` (94).
  - Deleted: `determiner.demonstrative.cette`, `determiner.possessive.agreement`, `question.quand`, `verb.avoir.imperfect`.

Review pass tool (owner: commit to hub): `tools/repair.py` (grain / flags / audit), PR #14, merged and pulled into main. 170 tests OK. Trial on a copy of 1–100 cost ~$0.95 and worked.
Plan after generation: `grain --from 101 --to 1000` (read the proposal, then `--apply`), `flags 1..1000`, `audit 1..1000`, then schema + checker. Don't run repair while generate writes the repo.

### 101–1,000 progress
Run: `python -m tools.generate french --repo ../TowerOfLLM-French --from 101 --to 1000 --model claude-opus-5-5 --effort high --push`, console log cache/run-fr-101-1000.log. Each batch is pushed; the first push also published the pilot and cleanup.
- 08:40 started. 101–120 pushed ($1.22).
- 11:31: 101–730 pushed, 63 batches at $37.12, about $0.59 per 10 words. Drops: only entries 125 (aujourd'hui) and 184 (quelqu'un), both left with empty meanings. The cause is a checker bug: whole words with an apostrophe were treated as elided. Fix in PR #15, merged. The running process keeps the old code, so later batches just avoid those words.
- 12:30 run done: 101–1,000 for **$52.29** (~$0.58 per 10 words). Every batch was pushed; the per-batch log is cache/run-fr-101-1000.log. 8 drops, all in 125/184.
- 12:35 regenerated 125 aujourd'hui (13 sentences) and 184 quelqu'un (10 sentences, concept `expression.quelqu_un`) with the fixed checker ($0.25). Pushed.
  Note: `--push` refuses while deletions are unstaged (its pre-check rebases), so I ran without it and pushed by hand.
  Note: the 1–100 cleanup deleted `verb.avoir.imperfect` at 98; the generator introduced it again, fuller, at 168. Fine.

### Review pass
- grain 101–1,000 ($1.19, owner approved): merged `question.quel` (140) and `expression.tant_que` (389, 3 tant phrases); deleted `verb.devoir.probability` and `verb.porter`. 622 → 617 concepts. Pushed (382675f). A spot check of 14 verb/adverb concepts showed they all teach a pattern, so the low count is right.
- flags 1–1,000 ($2.34): 162 flags → 134 fixed, 25 rejected, 2 dropped (4 "Est-ce Maria ?", 725 "Ne parle jamais à un étranger."), 1 kept. Pushed, 79 commits. Log cache/repair-flags-fr.log.
  The kept flag (249 "Il doit venir de manger." showed venir de + infinitive with no concept) is resolved by hand: `verb.venir` now explains it and links `verb.venir_de` (308; it can't move earlier because its examples need viens). **0 review comments remain.**
- audit 1–1,000 ($2.55): 118 entries audited, 102 additions, including 15 missing core meanings (de "about" / after quantities, à + time, sur "on top of", par "via" / "by means of", vers + time, tomber amoureux, faire + infinitive, ...). Pushed. Log cache/repair-audit-fr.log.

### Final state (2026-12-06)
TowerOfLLM-French main == origin/main. 1,000 entries, 10,587 sentences (99 ahead), 617 concepts, 0 review comments, no empty meanings. `tools.schema validate`: 0 errors. `tools.checker`: 0 problems. Hub tests OK.
Total cost about $64: pilot $4.84, 101–1,000 $52.29, regenerating 125/184 $0.25, repair runs $6.08, trials ~$1.
Hub PRs: #14 (tools/repair.py) and #15 (checker fix for whole apostrophe words), both merged. Context `french/content-generation` updated with the costs and the owner's editorial decisions.
Follow-ups for later tickets: verb tables, audio, book PDF (out of scope). Audit additions were not themselves reviewed by the reviewer pass.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: Context: content-generation run gotchas (push preflight, mid-run code, audit unreviewed) and French verb approvals
