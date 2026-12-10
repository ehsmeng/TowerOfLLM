---
title: Dream
status: done
owner: ehsmeng
agent: claude
contexts:
- coga/period-task
period_generation: 9ddf661e-779f-4096-9949-5abbdb556062
workflow:
  name: direct/body
  steps:
  - name: execute
    skills:
    - direct/body
    assignee: agent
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

Generated: 2026-12-10T10:16:55+00:00
Command: `/home/ehsmeng/.local/share/uv/tools/coga/bin/python -m coga.validate --json --fix`
Task: `recurring/dream`

Result: 1 issue(s): 0 direct fix, 1 PR proposal, 0 human-needed.

### PR Proposal

- `generate-german-audio-files`: `large-blackboard` (warn) - blackboard region is 38.9 KiB (warning threshold 32.0 KiB); it is included in launch prompts. Consider summarizing old notes.
  Remediation: Propose the `coga/blackboard` bloated-blackboard remedy: promote a file-form task to directory form (a task that already has `<slug>/ticket.md` keeps its directory), move dated evidence into sibling attachments, move abandoned designs into the single `## Superseded designs` section (it does not count toward the size), move material several tickets cite into an unattached context, and leave the current handoff, worklist and verification on the blackboard with a pointer to each. Keep `## Dev` and `## Blockers` in place under the `coga/blackboard` contract; CLI readers do not follow attachment links for that state. Move, do not delete.

## Findings

Phase 2 (knowledge scan): shards k1, k2, k3 complete → `reported`. Phase 3
(contract audit): shard c1 complete → `reported`. 21 shard findings, 19 after
de-dup (k1+c1 french typography; k1+c1 german/word-list reorder_exempt). Full
text: `coga/.coga/dream-scans/dream-2026-12-10/*/findings.md` (gitignored, removed after merge).

Extract (Phase 4, all `source: done`):
- E1 build-the-french-frequency-word-list-in-1990-spell → new `french/word-list` context
- E2 generate-french-course-content-for-forms-1-1000 → german/content-generation (push preflight, repair-vs-generate concurrency, audit additions unreviewed, venv split)
- E3 generate-french-verbs-json-for-the-verb-appendix → french/content-generation (falloir #21, pouvoir no imperative, owner label approvals)
- E4 generate-german-audio-files → course/audio (declined bulk regen, --asr torch reasons, launch facts, Whisper normalisation limit)
- E5 generate-french-audio-files → course/audio (carrier comparison, reference-voice licences, porting gotchas)
- E6 render-the-french-book-pdf → course/book-pdf (unit tests overwrite cached German book model)
- E7 split-course-into-hub-per-language-output-repos → new `course/repos` context

Stale / drift:
- S1 (k1 stale + c1 drift) french/content-generation §Typography says PDF spacing is a "later ticket" → overlaps Phase 4 (fold into French content retro PR)
- S2 (k1 stale + c1 drift) german/word-list says ja/nein exemption applies in every language; French has `reorder_exempt = []` → overlaps Phase 4 (fold into french/word-list retro PR)
- S3 (k2 stale) course/audio: homophones also accepted on sentence lines since 2026-12-07 → context part overlaps Phase 4 audio PR; `tools/audio.py` load_homophones docstring + `french/homophones.txt` header go to a Phase 6 PR
- S4 (k3 stale) coga/context.md describes a German-only repo
- S5 (k3 stale) autonomy workflows' report step posts to a notification channel this repo doesn't configure
- D3 (c1) README Repos section lists only German (+ typo "creatomg")
- D4 (c1) docs/format.md: French "later", reorder_exempt "any language", German spelling as universal
- D5 (c1) docs/format.md layout omits tools/repair.py, en_spelling.txt; cites retired `write-sentence-checker`
- X1 (k3 gap, reclassified drift: unshipped scope of the done digest autofix) `.gitattributes` still has `**/spool.md merge=union`

Gap (Phase 6 → draft tickets):
- G1 no documented Python environment for the full test suite (.venv is audio-only, lacks anthropic)
- G2 no home for the "add a language behind hooks, prove German unchanged" procedure (course/new-language)

owner: coga:
- U1 coga/upstream-coga.md entries need follow-up: onboarding twin path is `templates/coga/workflows/...`, digest removed locally (d846001) but packaged autoclose-merged still says "spool into the daily digest"

Phase 1 note: the `large-blackboard` warning on generate-german-audio-files is resolved by its Phase 4 deletion.

## Dream Skill: cleanup-orphan-markers

Generated: 2026-12-10T10:26:51+00:00
Task: `recurring/dream`

Result: no-op. No cleanup-eligible processed done tickets still have task directories.

## Dream Run Summary

Generated: 2026-12-10 (~10:35 UTC). Client repo (`repo-identity: client`, 8 Coga-owned paths excluded).

| Phase | Result | Notes |
| --- | --- | --- |
| 1 validate-drift | reported | 1 warn: large-blackboard on generate-german-audio-files, resolved by its Phase 4 deletion (PR #21) |
| 2 knowledge scan | reported | shards k1–k3 complete; 16 findings (7 extract, 5 stale, 3 gap, 1 owner: coga) |
| 3 contract audit | reported | shard c1 complete; 5 drift (2 duplicate k1's stale) |
| 4 retro/done-ticket | pr-opened | 15 done tickets: 7 into 5 knowledge PRs, 8 direct-deleted |
| 5 cleanup-orphan-markers | no-op | no orphaned markers |
| 6 disposition | pr-opened | 4 stale/drift PRs, 2 gap drafts, 1 upstream entry; S1/S2/S3-context folded into Retro PRs |

Knowledge PRs (Phase 4; each deletes its source tickets):
- #20 new `french/word-list` + german/word-list ja/nein fix (S2) — https://github.com/ehsmeng/TowerOfLLM/pull/20
- #21 course/audio: German/French run facts, declined bulk regen, homophone sentence fix (S3), Kabyle leftovers in 19 French entries (unresolved, owner not asked) — https://github.com/ehsmeng/TowerOfLLM/pull/21
- #22 content-generation gotchas + French verb approvals + typography pointer (S1) — https://github.com/ehsmeng/TowerOfLLM/pull/22
- #23 course/book-pdf: unit tests overwrite cached German model — https://github.com/ehsmeng/TowerOfLLM/pull/23
- #24 new `course/repos` (not yet linked from coga/context.md; #16 edits that file) — https://github.com/ehsmeng/TowerOfLLM/pull/24
- Direct-deleted: autofix/fix-or-remove-the-digest-…, clear-the-reviewer-flags-in-french-notes, fill-the-repo-base-context-…, let-build-workflow-…, point-generator-scripts-…, recurring/autoclose-merged, recurring/skill-update, support-user-contributed-example-sentences

Phase 6 proposal PRs (`pr-required`, never auto-merged):
- #16 French as second course in README, docs/format.md, coga/context.md (S4, D3, D4, D5) — https://github.com/ehsmeng/TowerOfLLM/pull/16
- #17 homophone docstring + french/homophones.txt header (S3 code part) — https://github.com/ehsmeng/TowerOfLLM/pull/17
- #18 drop `**/spool.md merge=union` from coga/.gitattributes (X1, unshipped digest-autofix scope) — https://github.com/ehsmeng/TowerOfLLM/pull/18
- #19 autonomy report steps record on blackboard when no channel (S5). **Owner choice:** close it if you'd rather configure a channel — https://github.com/ehsmeng/TowerOfLLM/pull/19

Gap drafts (`code/with-review`): `document-the-python-environment-the-full-test-suit` (G1), `capture-the-add-a-language-procedure-in-a-new-lang` (G2).

Upstream: 1 follow-up entry appended to `coga/upstream-coga.md` (U1).

Human-needed / review gates:
- Review and merge PRs #16–#24. After #16 and #24 merge, add `course/repos` (and `french/word-list`) to coga/context.md's focused-context list.
- PR #21 records that "Kabyle" survives in 19 French entries and grammar.json examples. That needs an owner decision.
- Slack: no notification channel configured; the summary line was recorded locally only.
