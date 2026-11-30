---
title: Dream
status: in_progress
owner: ehsmeng
agent: claude
contexts:
- coga/period-task
period_generation: ae3ec0f2-7caa-4d36-a420-8bbf79c37201
workflow:
  name: direct/body
  steps:
  - name: execute
    skills:
    - direct/body
    assignee: agent
    checkout: manual
step: 1 (execute)
---

## Description

Run the Dream cleanup pass for this Coga repo.

Dream is Coga's generic cleanup pass. It runs in two halves. The **decide**
half reads the whole repo while it is still intact and classifies every
housekeeping repair and knowledge change worth making. The **execute** half
turns those decisions into reviewable PRs, tracked draft tickets, and safe
repairs. Every Dream finding ends in a durable artifact — a PR, a draft
ticket, or a recorded marker — never only in this task's blackboard, which a
later Dream run retires along with the task.

Dream is not REM. Repo/user-specific recurring maintenance belongs in a
separate REM task under `coga/recurring/`, with its own cadence, skill
order, and output conventions.

### Console Progress

Write short progress updates to the console before and after each phase:
validate-drift, knowledge scan, contract audit, Retro pass,
cleanup-orphan-markers, disposition, and the final status mark. Include the
command or file path being
acted on and the result count when available. If a phase is skipped, say why.
The blackboard remains the durable record; console progress is for the human
watching the run.

### Run order

Dream runs six phases in order. Phases 1–3 **decide** — they read the repo and
record what to change. Phases 4–6 **execute** — they make the changes. Deciding
before executing is deliberate: the knowledge scan and contract audit read the
corpus while every done ticket still exists (Phase 4 deletes them all), so
nothing is missed, and their findings steer the Retro pass.

1. **validate-drift** — deterministic repo hygiene (script worker).
2. **knowledge scan** — one full-corpus read; classifies every finding.
3. **contract audit** — checks the contract surface against code reality.
4. **retro/done-ticket** — extracts durable knowledge from every eligible done
   ticket in one pass.
5. **cleanup-orphan-markers** — delete-only orphan cleanup (script worker).
6. **disposition + run summary** — routes every finding to a durable home.

This body is the dispatch contract. Do not auto-discover skills, scan a plugin
folder, or invent another maintenance phase during the run. Adding or removing
a Dream phase is a normal change to this template. A phase failing does not
permit a replacement: record the result and continue only with later phases
whose inputs do not depend on the blocked one. If a repo wants a different
maintenance loop, make another task with its own body and ordered phase list.

The two script workers (Phases 1 and 5) each run as a child script
task whose one workflow step references the worker skill — Dream-owned scripts
are skills attached to Coga tasks, never standalone execution units. Before
launching a worker, read its `## Known Skill Contract`, keep its reads and
writes inside its declared scope, let it write its own `## Dream Skill: <name>`
section to the child task blackboard, then summarize that child result here.

### Phase 1 — validate-drift

Launch a child script task whose current workflow step references
`bootstrap/dream/tasks/validate-drift`. The skill runs the same deterministic
surface as `coga validate --json`, classifies every issue, and appends
`## Dream Skill: validate-drift` to the child task's blackboard.

The skill's default safe-repair pass applies only deterministic repairs
currently supported by `coga validate --fix`: create missing `blackboard.md`
from the standard template and create missing `log.md` as an empty append-only
file. It does not rewrite existing files, synthesize `ticket.md`, freeze
workflows, or change lifecycle/assignee state.

### Phase 2 — knowledge scan

Delegate this phase to a subagent using the
`bootstrap/dream/scan/knowledge-scan` skill. This decide-half scan happens
before Phase 4 so done-ticket evidence is still available.

Write the returned findings to this task's blackboard under `## Findings`;
Phase 4 reads that section when batching knowledge PRs.

### Phase 3 — contract audit

Delegate this phase to a subagent using the
`bootstrap/dream/scan/contract-audit` skill. This decide-half audit complements
Phase 1's deterministic repo-hygiene check.

Write the returned findings to this task's blackboard under `## Findings`,
alongside the Phase 2 findings; Phase 6 reads that section when routing
proposal PRs.

### Phase 4 — retro/done-ticket

Extract durable knowledge from done tickets, then delete every one of them.
This pass processes **every eligible done ticket in a single run** — there is
no per-run ticket cap and nothing is deferred to a later run. One corpus read
with one running delta across all tickets is both cheaper than repeated capped
runs and better at de-duplicating repeated facts.

A done ticket is eligible when:

- its resolved task directory under `coga/tasks/` still exists; and
- no open PR is adding its `## Retro` marker or deleting that resolved task
  directory.

A ticket whose directory is already gone is not a candidate; git history holds
its record. A processed `## Retro` marker on a still-present directory does not
settle the ticket — its deletion PR has not merged, so it stays eligible. Do
not infer completion from branch names, stale comments, or old Dream notes —
only the on-disk directory and open-PR state count.

Run `retro/done-ticket <slug> [<slug> ...]` in one subagent, passing every
eligible slug. The skill loads the context/skill corpus once, reads each
ticket, carries one running delta across the whole run, and partitions the
tickets into coherent PR batches — each PR within its hard limits (≤5 source
tickets, ≤3 knowledge files, ≤1 new context/skill file, one theme). Every
processed done ticket is deleted: a ticket that contributed durable knowledge
is deleted in its theme's knowledge PR, which also records its `## Retro`
marker; a ticket carrying nothing durable is direct-deleted with
`coga delete <slug>` (a working-tree `git rm` plus a direct
`Ticket: <slug> — deleted` commit), with no PR and no marker. Recovery is via
`git restore`. Retro never leaves a processed done ticket on disk and never
opens a marker-only PR.

A done `recurring/<name>` ticket is an eligible done ticket like any other —
this is how recurring period tickets get cleaned up. The recurring command does
not delete real done period tasks; a finished period task sits on disk as
`status: done` until a Dream run sweeps it here. Period tickets carry nothing
durable (their output is the notification post or PR they already produced),
so Retro finds no new knowledge in them and **direct-deletes** them via `coga
delete recurring/<name>` — no PR, no marker — leaving the recurring template's
`last_serviced_period` line in `coga/recurring/<name>/blackboard.md`
untouched so the period is not re-created. This includes the **previous
Dream run's own** `recurring/dream` ticket: Dream does not delete itself
mid-run, so the last finished Dream period ticket is one of the done tickets
this pass deletes.

Summarize each knowledge PR — and the directly-deleted no-knowledge tickets —
in this run's blackboard.

### Phase 5 — cleanup-orphan-markers

Recovery path for done tickets whose blackboard carries a processed Retro
marker from a knowledge PR but whose task directory was not deleted by that
PR. Phase 4 knowledge PRs delete the source directory in the same PR, so this
pass should usually find nothing. A no-durable-knowledge ticket is direct-deleted
by Phase 4 in the run and never carries a `## Retro` marker, so it can never be a
candidate here; the gate still excludes any `result: no-new-durable-knowledge`
marker left behind by an older run.

Launch a child script task whose current workflow step references
`bootstrap/dream/tasks/cleanup-orphan-markers`. The skill detects cleanup
candidates and gates deletion through `bootstrap/delete-task`. That delete
skill ships, but until its cleanup PR-dispatch wiring is finished the worker
reports `human-needed` and deletes nothing.

For each candidate, cleanup must open a PR that deletes only the resolved task
directory under `coga/tasks/`. The deletion goes in the PR, not the working
tree, so a human can review it before merge. Cleanup gate:

- the marker is present in the task directory's `blackboard.md`;
- the marker does not have `result: no-new-durable-knowledge`;
- no open PR is currently editing that task directory;
- the exact task slug is known; do not use prefix matching for deletion;
- the PR deletes only that resolved task directory;
- the PR body states that git history is the audit trail.

Result line: `pr-opened` when the PR is opened. If any gate is unclear, write
`human-needed` instead of opening the PR. Do not auto-merge.

### Phase 6 — disposition + run summary

Every Phase 2 and Phase 3 finding gets a durable home. The `## Findings`
blackboard section is an index of what Dream saw, not where decisions go to
rest — this task is retired and its blackboard with it.

Route each finding by class:

- `extract` — already handled by Phase 4 (a knowledge PR, or — when the ticket
  carried nothing durable — a direct `coga delete`).
- `stale` — open a proposal PR that edits the named context or skill to match
  reality. The PR is `pr-required`: a human reviews and merges it; Dream never
  auto-merges and never edits a context or skill directly on `main`. If a
  stale fix would touch a context or skill that a Phase 4 PR already edits, do
  not open a conflicting PR — note the overlap on the finding and leave it for
  that PR's review.
- `drift` — open a proposal PR that fixes the named contract: correct the doc
  to match code, repoint or remove a dead reference, or resync a diverged
  packaged/live copy pair. Like `stale`, the PR is `pr-required` and Dream
  never auto-merges. If the fix overlaps a context or skill a Phase 4
  knowledge PR already edits, note the overlap and defer to that PR's review.
- `gap` — create a tracked draft ticket with
  `coga create "<title>" --workflow code/with-review`. A gap needs human
  design judgment about whether and how to add the context, skill, or
  workflow; a draft ticket is where that judgment happens, and unlike a
  blackboard note it survives this task's retirement.

Then append one top-level `## Dream Run Summary` section to this task's
blackboard: the generation time, a phase result table using the vocabulary
`no-op`, `reported`, `proposed`, `direct-fixed`, `pr-opened`, `human-needed`,
the finding counts with one-line summaries, links to every PR opened and draft
ticket created, and any `human-needed` decisions or review gates. Keep it short
enough for a human to scan.

### Slack

Child script tasks write their durable result to their own blackboard; the
parent Dream run sends the broader one-line summary. Call:

`coga slack --task <this-dream-task> --message "<summary>"`

Keep the message to one line, for example:
`Dream: validate-drift clean, 2 knowledge PRs, 1 stale-fix PR, 1 gap ticket.`

Run `coga mark done <this-dream-task>` once the blackboard is up to date and
the Slack summary is posted. That is the last action — **do not delete this
task.** The run's durable artifacts — every PR, draft ticket, and the Slack
summary — carry the findings, so this `done` task and its blackboard are
disposable, but Dream does not delete itself mid-run. It sits on disk as a
done `recurring/dream` ticket and is cleaned up by the **next** Dream run's
Phase 4 retro pass, exactly like every other done recurring period ticket.
Dream is the single deleter of done recurring tickets; it just never turns that
deleter on itself in the same run.

## Context

<!-- coga:blackboard -->

The blackboard is a notepad to be written to often as the human and agent works through a task.

## Dream Skill: validate-drift

Generated: 2026-11-30T17:42:16+00:00
Command: `/home/ehsmeng/.local/share/uv/tools/coga/bin/python3 -m coga.validate --json --fix`
Task: `recurring/dream`

Result: no remaining validation drift found.

## Findings

Phase 2 (knowledge scan): shards k1, k2 complete → `reported`. Phase 3 (contract
audit): shard c1 complete → `reported`. 18 shard findings, 17 after de-dup
(k1/k2 `coga/context.md` gap merged). Full text, including draft content:
`coga/tasks/recurring/dream/findings.md` (attachment).

Extract (Phase 4 input, all `source: done`):
- E1 build-german-frequency-list-from-zauberberg → area german/word-list (new context draft)
- E2 review-german-word-list → german/word-list (learning-order rules, sign-off lessons)
- E3 generate-german-content-for-words-1-100 → german/content-generation (generator usage, model/key, content rules)
- E4 generate-german-content-for-words-101-400 → german/content-generation (batched runs, cost, resume, reviewer limits)
- E5 generate-german-verbs-json-for-the-verb-appendix → german/content-generation (verb appendix method)
- E6 review-pass-over-german-words-1-1000 → german/content-generation (review-comment policy, grammar grain)
- E7 build-pdf-generator-and-render-pilot → course/book-pdf (owner design decisions, declined options)
- E8 select-tts-service → course/audio (Chatterbox, CC BY licence criterion, rejected candidates)

Stale / drift (Phase 6 → proposal PRs):
- S1 (stale, local) + D1 (drift, local) `coga/recurring/digest/` — leftover template: owner `nick`, workflow `digest/post` and skill `coga/digest/flush` exist nowhere, never ran
- D2+D3 (drift) `docs/format.md` — layout block omits tools/{generate,checker,verbs,audio}.py, audio-requirements.txt, german/order.txt; example language.toml called a "copy" but lacks reorder_exempt
- D4 (drift) `CLAUDE.md`/`AGENTS.md` — stale agent guide: `coga/contexts/coga/` absent, `principles` context and `coga panic` command don't exist

Gap (Phase 6 → draft tickets):
- G1 `coga/context.md` still the placeholder while 14 tickets paste a drifting project paragraph (5k vs 1k target)
- G2 `coga/workflows/build/agent-then-review.md` "Don't commit yet" overridden by 5 batched tickets (commit-per-batch pattern)

owner: coga (Phase 6 → `coga/upstream-coga.md`):
- U1 (stale) `coga/workflows/build/onboarding.md` — outdated local copy of packaged workflow (note: Rule A excluded it; it reached k2 through a Dream manifest error)
- U2 (drift) `coga/recurring/digest/` describes a `coga digest` command the installed CLI lacks

## Dream Skill: cleanup-orphan-markers

Generated: 2026-11-30T17:56:10+00:00
Task: `recurring/dream`

Result: no-op. No cleanup-eligible processed done tickets still have task directories.

## Dream Run Summary

Generated: 2026-11-30 (~18:00 UTC). Client repo (`repo-identity: client`, 8 Coga-owned paths excluded).

| Phase | Result | Notes |
| --- | --- | --- |
| 1 validate-drift | no-op | 0 issues, nothing to fix |
| 2 knowledge scan | reported | shards k1, k2 complete; 13 findings (8 extract, 2 gap, 2 stale, 1 dup-merged) |
| 3 contract audit | reported | shard c1 complete; 5 drift findings |
| 4 retro/done-ticket | pr-opened | 15 done tickets: 9 into 4 knowledge PRs, 6 direct-deleted |
| 5 cleanup-orphan-markers | no-op | no orphaned markers |
| 6 disposition | pr-opened | 3 drift/stale PRs, 2 gap drafts, 2 upstream-captured |

Knowledge PRs (Phase 4, each adds one new context and deletes its source tickets):
- #5 german/word-list — https://github.com/ehsmeng/TowerOfLLM/pull/5 (build-german-frequency-list-from-zauberberg, review-german-word-list)
- #6 german/content-generation — https://github.com/ehsmeng/TowerOfLLM/pull/6 (generate-…-1-100, -101-400, verbs-json, review-pass-1-1000). Also preserves adjacent bugs: concurrent `tools/generate.py` runs in the same second share one log file; the docstring says Sonnet is the default but `DEFAULT_MODEL` is Opus; run drivers live only in gitignored `cache/`
- #7 course/book-pdf — https://github.com/ehsmeng/TowerOfLLM/pull/7 (build-pdf-generator-and-render-pilot, produce-first-1000-german-words-pdf)
- #8 course/audio — https://github.com/ehsmeng/TowerOfLLM/pull/8 (select-tts-service)
- Direct-deleted (no new durable knowledge): define-language-neutral-json-format-and-repo-layou, write-sentence-checker, generate-german-content-for-words-401-700, -701-1000, recurring/autoclose-merged, recurring/skill-update

Phase 6 proposal PRs (`pr-required`, never auto-merged):
- #2 docs/format.md layout + example language.toml (D2, D3) — https://github.com/ehsmeng/TowerOfLLM/pull/2
- #3 CLAUDE.md/AGENTS.md refreshed from the current `coga init` guide (D4) — https://github.com/ehsmeng/TowerOfLLM/pull/3
- #4 remove the unrunnable `coga/recurring/digest/` (S1, D1). **Owner decision:** close the PR to keep a digest instead — https://github.com/ehsmeng/TowerOfLLM/pull/4

Gap drafts (`code/with-review`):
- G1 `fill-the-repo-base-context-with-the-project-brief`
- G2 `let-build-workflow-allow-commit-per-batch-for-long`

Upstream-captured (2, in `coga/upstream-coga.md`, new file): U1 build/onboarding.md stale shadow; U2 missing `coga digest` command.

Human-needed / review gates:
- Review and merge PRs #2–#8. The knowledge PRs don't conflict with one another or with the Phase 6 PRs: they touch only new context files plus their own source tickets.
- This repo's local `coga/recurring/dream/ticket.md` (and other Coga-owned local copies, 8 in total) is an outdated copy that shadows the packaged template. This run executed the local body. Consider migrating it per Coga's package-definitions migration guidance (noted in U1).
- Retro left plain-text mentions of deleted ticket slugs in `docs/format.md:167`, `tools/schema.py:407` and `german/names.txt:120`. They are names, not links, so nothing breaks.

Notes: Dream manifest error — I placed the Rule-A-excluded `coga/workflows/build/onboarding.md` into shard k2; its finding was routed upstream. Scan dirs under `coga/.coga/dream-scans/dream-2026-11-30/` are removed after merge.
