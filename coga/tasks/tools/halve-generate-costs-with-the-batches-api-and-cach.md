---
title: Halve generate costs with the Batches API and cached retries
status: in_progress
owner: ehsmeng
contexts:
- course/new-language
- french/content-generation
workflow:
  name: code/with-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: peer-review
    skills: []
    assignee: other-agent
  - name: open-pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 3 (open-pr)
agent: claude
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Cut the token cost of tools.generate without changing the content it asks for. tools.repair, tools.contrib and tools.verbs share its `Generator`: they must keep working (same `Generator.call` behaviour unless opted in) but don't need the new modes. Korean content generation is meant to be the first big user.

Measured on the French 1-1000 Opus 5.5 run (cache/generate/french-20261206-084004-claude-opus-5-5.jsonl, about $51): first attempts 1.79M in / 1.22M out (about $31; most output is adaptive thinking at effort high), retries 80 calls 2.09M in / 0.14M out (about $11), review 0.85M in / 0.21M out (about $8). Only the ~4k-token system prompt is cached.

1. **Message Batches API** (about half price on all tokens; most of the saving). Add an opt-in mode, e.g. `--batch-api`, that sends each call as a one-request message batch and waits for it. Batches still run in order: each one needs the grammar and known forms the previous one wrote. First check in the API docs (claude-api skill) that structured outputs (`output_format`; the SDK's pydantic helper may not serialise inside batch params, so a raw JSON schema plus manual parse may be needed), adaptive thinking, effort, non-streaming `max_tokens` limits and the server-side fallback beta work in batch mode, and what the polling, latency and 24 h expiry rules are. Keep the usage/cost line in step with the batch price (`PRICES` has no batch multiplier today, and cache writes are hard-coded at 1.25x input). Prompt caching inside batches is best-effort and sequential batches may outlive the 5-minute TTL; measure and consider the 1 h TTL. A crashed or interrupted run must resume as today (entries that pass are kept); decide and document what happens to a batch still in flight (e.g. persist its id and collect it on resume rather than paying twice).
2. **Cached retries.** A retry today sends about 26k input tokens uncached. A partial retry does *not* resend attempt 1's prompt: `generate_entries` rebuilds it via `batch_prompt(words, redo, [*prior, *kept_c], ctx, ...)` with KNOWN FORMS cut to `redo[0]-1`, the kept entries added to OTHER ENTRIES, kept concepts added and new target lines; only the `wrong_entries` path repeats attempt 1 verbatim. The owner allows reordering the retry prompt (2026-12-13): put a large stable prefix (instructions and whatever is identical to attempt 1, e.g. KNOWN FORMS up to the batch start) in a first content block with `cache_control`, and the retry-specific parts (targets, kept entries/concepts, violations) after it. The content asked for stays the same; the retry wording/order may change, and the PR must show one before/after retry prompt for review. Check the minimum cacheable length for the model. Caching for the review call is optional: its prompt (`known_block(b_hi)`) shares little with attempt 1, so only do it if a measured prefix is worth it.

Done means:
- both are in, behind flags/defaults that leave other callers unchanged;
- the German/French/Hebrew prompt and schema dump from course/new-language "Proving the other courses did not change" shows no differences (it does not cover per-batch user messages, so it proves system prompts and schemas only);
- a unit test pins the attempt-1 user message: its content blocks joined equal today's `batch_prompt` text, so first attempts are unchanged apart from block boundaries;
- the tests pass;
- a short pilot shows cache reads and batch pricing in the usage line. The pilot is a French `--no-commit` trial range of 10-20 entries run with `--batch-api`, which needs at least one retry or review call to show cache reads; leave the French course checkout clean afterwards (owner, 2026-12-13). Korean can't be the pilot: it has no generate hooks yet (`korean/wordlist.py` has no `PROMPT`).

Effort and batch size are not changed here (owner, 2026-12-13); a lower-effort pilot is a separate decision.

### Context

- Environment: run tests and tools with `.venv-tools/bin/python` (built from hub `requirements.txt`); the repo `.venv` is the audio venv and lacks `anthropic`.
- API key: ticket secret `TOWER_ANTHROPIC_KEY`, passed explicitly to the client; never `ANTHROPIC_API_KEY`.
- Model: Opus 5.5 at effort `high` (`DEFAULT_MODEL`). Output is ~85% of cost and ~2/3 of output is adaptive thinking.
- Each run logs every call to `cache/generate/<lang>-<YYYYmmdd-HHMMSS>-<model>.jsonl`; the usage/cost line is computed from `PRICES` in tools/generate.py and the system prompt is already sent with `cache_control: ephemeral` in `Generator.call`.
- Hebrew's `review_texts` needs the nakdan venv even on a re-run; not needed for the French pilot. The Hebrew course still has to be in the prompt dump.
- Contexts cited, not attached (owner, 2026-12-13): `german/content-generation` (coga/contexts/german/content-generation/SKILL.md; "Cost and large runs") and `hebrew/content-generation` (coga/contexts/hebrew/content-generation/SKILL.md; hooks list). The facts above are what this ticket needs from them.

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

## Dev

pr: https://github.com/ehsmeng/TowerOfLLM/pull/44
branch: batch-api-cached-retries

## Plan (agreed with owner 2026-12-13)

- Cached retries (both modes): attempt-1 user message = 2 blocks; block 1 (KNOWN FORMS to batch start, names, prior concepts, original context) with cache_control 5m; block 2 = WRITE THESE. Retry reuses block 1 verbatim, retry-only parts after it. French log: 74/101 batches retry, attempt 1 median 104 s (max 173 s), so 5m TTL suffices in direct mode.
- `--batch-api`: one-request batch per call, schema via SDK `to_json_output_format` (same schema as stream). Batches reject `fallbacks`: a refusal is resent directly (stream + fallbacks, full price). In-flight batch id + request hash persisted under cache/generate/; resume collects instead of resubmitting. System prompt 1h TTL in batch mode.
- Usage: batch x0.5, 1h writes 2x.

## Implement handoff (2026-12-13)

Done on `batch-api-cached-retries` (one commit, pushed). Everything in the plan is in; no deviations.

- `tools/generate.py`: `batch_prompt` split into `batch_prefix` + `targets_block` (`batch_blocks` returns both; joined = old text). `generate_entries` sends `[prefix, ...]`; partial retries use `partial_retry_block` (kept concepts, kept entries, redo lines with forms from the batch start, so the same forms are allowed) + `retry_prompt`; wrong-entries retry = `[prefix, targets + retry_prompt]` (joined = old text). `Generator.call` accepts str (request unchanged) or a block list (`user_content`: cache_control on the second-to-last block). `Generator(batch_api=True)`: `call_batch` / `batch_params` / `_wait`; pending ids in `cache/generate/pending-batches.json` (pruned after 29 days), removed once the result is read; errored (non-invalid) / expired / canceled batches resubmitted up to 3 times; refusal resent via `call_direct`. `Usage` gains `cache_write_1h` (2x) and `batched` (x0.5). `--batch-api` on both `run` and `--fill-ahead`.
- Review-call caching not done (optional): its prompt (`known_block(b_hi)` + content) shares no prefix with attempt 1. The pilot shows its 1h system-prompt cache hits from the second batch on.
- Pilot (French 1001-1020, `--batch-api --no-commit`, log `cache/generate/french-20261213-100553-claude-opus-5-5.jsonl`): $0.47, 0 dropped, 2 batches. Both retries read the whole prefix from cache (32,215 and 31,897 tokens; ~6k uncached instead of ~26-32k). The system prompt (4,004) and review system (1,370) hit the 1h cache in batch 2. Every batch took 107-164 s (no slower than direct). Final line: `in 31657 (+69486 cached, +61478 cache-write, 5374 of it 1h), out 24293, batch price; est. cost $0.47`. The French checkout was cleaned afterwards (entries deleted, grammar.json restored; `git status` empty).
- Before/after retry prompt for the PR (French 101-110, 103 and 107 redone): `cache/pr-batch-api/retry-before.txt`, `retry-after.txt` (script `retry_demo.py` next to them). The only differences are block order and wording: KNOWN FORMS stops at the batch start (100) instead of 102, so redo lines list forms from 101; kept concepts and entries get their own sections after block 1.
- Next steps (review / open-pr): put the retry before/after in the PR body; mention that the 5m user-prefix TTL held in batch mode because batches finished in about 2 min. If batch latency grows past 5 min, retries miss the cache and only pay the 0.25x write.

## Peer review (2026-12-13)

Form: Claude `/code-review` at default effort (forked skill; not `ultra`), run 4 times on branch vs `main`. Each **returned**. Reviewer: Claude Opus 5.5. This was **not independent**: same model family as the implementer, in a session that also applied the fixes. The owner was present and decided each design point.

- Review 1 (head 70ac909): 6 findings. Owner chose a saved-answer cache. `pending-batches.json` replaced by `cache/generate/batches/<request hash>.json` (gitignored): one file per request, atomic per-pid temp writes, which fixes the parallel-run race. The answer is kept, so a resume at any attempt rebuilds the same retries. `--reroll` (implied by `--force`) asks again. A batch whose results are gone is resubmitted. Not fixed: the Ctrl-C gap between `batches.create` and the record write (tiny window).
- Review 2 (head c1b9586): an answer is kept only after it validates; max_tokens or invalid answers are dropped. A refused batch's direct resend is stored. A batch that fails on content drops the answers it used (`forget_failed_batch`). No reuse within the run that stored an answer. Polling survives connection errors, 429 and 5xx.
- Review 3 (head f528991): answers survive API errors (only SystemExit / RuntimeError / ValueError forget them). Direct resends are restored as `BetaMessage`.
- Review 4 (head b2a2cad): a reused answer is used at most once per run. Fixed in f78111f with a test; not reviewed again (a 10-line follow-up).
- Raised by all four reviews, kept: the user prefix stays at the 5m TTL in batch mode. A 1h write costs +0.75x prefix on every attempt 1, while a miss costs ~1.15x prefix only on the 74% of batches that retry. 1h only wins if more than ~88% of retries miss. Pilot batches took 107-164 s and every retry hit the cache. The PR must state this.
- No human-facing surface beyond stderr lines; tests cover the logic. The new record and resume code has not run against the real API: the pilot predates it, and the batch create/wait/results calls are unchanged.

## PR

```yaml
title: "generate: --batch-api and cached retry prefix"
author: claude
author_evidence: Implement session and peer-review fixes both ran as Claude Opus 5.5 (claude-opus-5-5) under coga launch.
head: f78111f8e6af83b3a035bddbebc9b097dbd7c922
base: 766165a7fd259581d4a3cdac7a2fa28defce65b3
depth: deep
rationale: Changes the prompts and request shape of paid content generation; retry wording changed (owner-allowed); adds a batch path with an on-disk answer cache that decides when paid answers are reused.
implementation: Attempt-1 user message split into a cached prefix block and the target list (joined text unchanged). Retries reuse the prefix and append kept concepts/entries, redo targets and problems. Opt-in --batch-api sends each call as a one-request Message Batch, with batch and 1h prices in Usage and a direct resend on refusal. Each request is recorded in cache/generate/batches/<hash>.json, first with its batch id and then with its validated answer. Resume collects running batches and reuses answers, so no attempt is paid for twice. --reroll (implied by --force) asks again. A batch that fails on content forgets its answers.
deviations: The plan's pending-id file became a saved-answer cache (owner decision in peer review, 2026-12-13). Review-call caching skipped (optional; no shared prefix).
limitations: The user prefix keeps the 5m TTL in batch mode, which assumes batches finish in under ~5 min (pilot 107-164 s); the cost argument is in the Peer review notes. The answer cache and resume path are unit-tested only; the paid pilot ran before them. A Ctrl-C between batch create and the record write can orphan one batch. The prompt dump does not cover per-batch user messages; the attempt-1 pin test and the before/after retry sample (cache/pr-batch-api/retry-before.txt, retry-after.txt) cover those and go in the PR body.
files:
  tools/generate.py: Prompt blocks, cached retries, Generator batch mode, answer cache and resume, transient-error polling, Usage pricing, --batch-api/--reroll flags and docstring.
  tools/test_generate.py: Pin attempt-1 text, retry prefix reuse, user_content, Usage prices, batch params, answer cache (store, reuse, reroll, per-run reuse, unusable answers, refusal resend, forget on failure, keep on API error, BetaMessage restore, pruning), resubmit on expiry/missing results, transient poll errors, CLI flags.
review:
  reviewer: claude
  tool: /code-review at default effort, Claude Opus 5.5
  kind: self
  independence: same model family as the implementer; not independent
  status: failed
  head: b2a2cad38d9a41411c9b4ab8e1c6e7af0ed2e3da
  base: 766165a7fd259581d4a3cdac7a2fa28defce65b3
  detail: Four review rounds returned; every finding was fixed or answered (see Peer review). Round 4 at this head found one bug (a stored answer could be reused twice in one run), fixed in f78111f with a test; no review has read f78111f.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: f78111f8e6af83b3a035bddbebc9b097dbd7c922
    base: 766165a7fd259581d4a3cdac7a2fa28defce65b3
    detail: Ran 373 tests, OK.
  - command: course/new-language prompt and schema dump (german french hebrew), main vs branch
    status: passed
    head: f78111f8e6af83b3a035bddbebc9b097dbd7c922
    base: 766165a7fd259581d4a3cdac7a2fa28defce65b3
    detail: diff -r printed nothing ("unchanged"); order.txt diff empty; course checkouts clean.
  - command: .venv-tools/bin/python -m tools.generate french --repo ../TowerOfLLM-French --from 1001 --to 1020 --no-commit --batch-api
    status: passed
    head: 7ff2e9406cdefc56776a997cc0673f66a08b9bad
    base: aa01a11d8a66b3e34d0fcd96a757dd49d462b8af
    detail: Paid pilot on the pre-review code, $0.47, 0 dropped. Retries read 32,215 and 31,897 cached tokens; the usage line shows "batch price" and 1h writes. The review fixes changed resume and storage only, not the request, prompt or pricing code.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/halve-generate-costs-with-the-batches-api-and-cach`
Recorded: 2026-12-13T09:56:03+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/halve-generate-costs-with-the-batches-api-and-cach`
Recorded: 2026-12-13T09:56:15+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `tools/halve-generate-costs-with-the-batches-api-and-cach`
Recorded: 2026-12-13T09:56:33+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: depth must be merge, skim, or deep.
