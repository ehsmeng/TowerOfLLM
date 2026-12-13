---
title: Halve generate costs with the Batches API and cached retries
status: draft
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
step: 1 (implement)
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

## Evaluator review

**Clarity / done**
- Motivation clear (measured costs, attempt-1/retry/review split useful). Part 1 (Batches) is startable.
- Part 2 premise is shaky. A partial retry does **not** resend attempt 1's prompt: `generate_entries` (tools/generate.py:1068) calls `batch_prompt(words, redo, [*prior, *kept_c], ctx, ...)` — KNOWN FORMS is rebuilt up to `redo[0]-1`, the concepts list gains `kept_c`, OTHER ENTRIES gains the kept entries, and the target lines change. Only the `wrong_entries` path (line 1058) resends the exact attempt-1 prefix. So "the part shared with attempt 1" is small or empty in the common case; real cache hits need reordering/rewriting the retry prompt, which conflicts with "prompt text unchanged apart from block boundaries". Owner decision needed before launch.
- Review prompt uses `known_block(b_hi)` vs attempt 1's `known_block(t0-1)` — nothing shared with attempt 1, so "cache the shared block for review" has no obvious target.
- Done check is partly vacuous: the "Proving" dump explicitly "doesn't cover per-batch user messages", so the block split will never appear there. Done should name a real check, e.g. a unit test asserting `"".join(block texts) == old batch_prompt + retry_prompt` (test_generate.py:120 already exercises `batch_prompt`).
- "and the other users of its Generator: repair, contrib, verbs" vs Done only covering generate — either state what those must support (likely just "don't break `Generator.call`'s signature") or drop it.

**Workflow**
- code/with-review fits (code change + paid pilot; owner gate on PR appropriate).

**Contexts**
- course/new-language: only the "Proving" section matters; fine to keep or cite.
- german/content-generation: mostly editorial rules; the useful bits are `.venv-tools`/resume notes. Cite, don't attach.
- hebrew/content-generation: not relevant. Drop.
- french/content-generation: useful for the pilot (cost baseline). Keep or cite its Cost section.
- Dropping german+hebrew saves ~4k of 18.6k tokens. No layer >40% (largest course/new-language ~19%).
- Missing: nothing material; claude-api skill pointer is present.

**Scope**
- Recommend splitting: Batches is self-contained and is most of the savings (~half of $51); cached retries saves ≤ ~$5 and needs a prompt-design decision first. Alternatively keep one ticket but make part 2 "decide and record" before implementing.

**Assumptions to verify before launch**
- Batches: does it accept `output_format` and the server-side fallback beta? The SDK's pydantic `output_format` helper likely won't serialise inside batch params → raw JSON schema + manual parse. Also adaptive thinking, effort, and no streaming (non-streaming with `max_tokens=64000` may be refused or need batch-specific limits).
- Latency: one-request batches run strictly in sequence; if each takes minutes–an hour, a 4 h French run could take days. Need polling interval and 24 h expiry handling.
- Caching inside batches is best-effort; 5 min TTL may lapse between sequential batches — consider 1 h TTL (2× write cost). Current system-prompt cache hits may drop too.
- Minimum cacheable length per model.
- Cost line: `PRICES` has no batch multiplier; cache-write is hard-coded 1.25×. Both need changing. Read `served` model / fallbacks from batch results.
- Resume: an in-flight batch at interruption is paid for but lost — decide whether to persist batch IDs and re-collect.
