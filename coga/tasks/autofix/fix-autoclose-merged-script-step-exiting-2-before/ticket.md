---
title: Fix autoclose-merged script step exiting 2 before the sweep runs
status: in_progress
owner: ehsmeng
agent: claude
workflow:
  name: code/with-self-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: self-qa
    skills:
    - code/self-qa
    assignee: agent
  - name: pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 4 (review)
---

## Description

### What broke

The on-demand run `coga recurring launch autoclose-merged` on 2026-12-11 13:18 failed with **exit code 2**. The sweep never ran: the period task `recurring/autoclose-merged` is still `active` at step `1 (sweep)`, and its blackboard holds only the default placeholder ("The blackboard is a notepad…"). No tickets were closed and nothing records why it failed.

### Evidence

- Run record: `recurring/autoclose-merged — failed`, exit code 2, status after the run `active`.
- In `coga/log.md`, the 2026-12-11 period has only two lines: `created (status=active)` and `created recurring/autoclose-merged for 2026-12-11`. There is no `started`, `launched`, `task done` or usage line. It failed after the period task was materialized and before any step ran.
- The earlier periods (2026-11-30, 12-05, 12-10) all ran as **agent sessions** (`launched (operator=claude, agent=claude)`, `exit_kind: done`, exit 0). So the template used to work when an agent ran it.
- The template `coga/recurring/autoclose-merged/ticket.md` now says `autonomy: auto` and `workflow: autoclose-merged/sweep`. Its comment says the step is a **script step**: the skill `coga/autoclose/sweep` has a `script:` that calls `coga.autoclose.sweep_merged`, with no agent involved. `coga/workflows/autoclose-merged/sweep.md` says the same and promises that the command "exits successfully when there is nothing to close."
- There is no local copy of the `coga/autoclose/sweep` skill under `coga/skills/`, which holds only `code` and `direct`. It has to come from the installed coga package.

Exit code 2 together with no launch line points at the script-step dispatch, not at the sweep logic. One of these is the likely cause:
1. the `coga/autoclose/sweep` skill or its `script:` entry doesn't resolve from the installed coga package (version drift between this repo's template or workflow and the installed coga);
2. the `script:` command is called with arguments the target CLI doesn't accept (argparse/click usage errors exit with 2);
3. `coga.autoclose.sweep_merged` isn't importable or callable under that name.

### Where to look

- `coga/recurring/autoclose-merged/ticket.md` and `coga/workflows/autoclose-merged/sweep.md`, the local template and workflow.
- The packaged `coga/autoclose/sweep` skill, its `script:` frontmatter, and the `coga.autoclose` module in the installed coga version.
- The recurring runner's code path for `autonomy: auto` script steps: how it resolves a step's skill `script:`, runs it, and handles a non-zero exit.

### What a fix must do

- Reproduce with `coga recurring launch autoclose-merged` and capture the stderr that gave exit 2.
- Make the script step resolve and run `coga.autoclose.sweep_merged`. That means aligning the template and workflow with what the installed coga provides, or fixing the packaged skill's `script:` or arguments. If script steps aren't supported by the installed version, go back to the agent-run form that worked before.
- On a quiet day (no merged final-step tickets) the run must exit 0 and finish the period task, not leave it `active`.
- Make script-step failures leave evidence: write the failing command and its stderr to the task's log or blackboard, so the next failure can be diagnosed from the run record.
- Clean up or re-run the stuck 2026-12-11 period task `recurring/autoclose-merged` once the fix is in.

---

Written by the `coga recurring` autofix loop from the sweep this
ticket's `run-log.md` records. The finding is an agent's
reading of that run, not a verified diagnosis: confirm it against
`run-log.md` before changing anything, and close the ticket
through the workflow's already-satisfied path if the problem was
transient or already fixed.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/36
branch: autoclose-agent-run

## PR step (2026-12-11)

- First `coga open-pr` refused: state sync 6d95ff1 had already put the
  branch's `ticket.md`/`ticket.py` on main byte-identically (overlap). Rebased
  onto origin/main (clean), pushed with force-with-lease. New head e0420b8;
  feature diff is now `.gitattributes` + `sweep.md` (both still == package).
- Re-ran on e0420b8: `coga validate`, cmp vs package, unittest (305 OK).
- Fixed `## PR` YAML for the open-pr schema (quoted colon values; review
  `kind: self`, `status: passed`). Review head stays 2d30bc8, so the PR shows
  it as historical/stale. That is accurate.
- Opened PR #36. Follow-up still owed, not discharged by this merge:
  `autofix/adopt-the-packaged-script-backed-skill-update-temp` (draft).

## Diagnosis (2026-12-11)

- Installed coga 0.4.1 has no `autonomy:` field (removed in #503) and the
  packaged `coga/autoclose/sweep` skill has no `script:` frontmatter. A
  recurring task is deterministic only via a sibling `ticket.py`; the local
  template has none, so the runner treats it as an agent template.
- The 13:18 on-demand run exited 2 before any `launched` line. Most likely
  cause (inferred, not reproduced): no TTY, so the runner refused to spawn the
  agent. Not re-run, to avoid a forced period, Slack posts, and another autofix ticket.
- The stuck 2026-12-11 period task is already `done`: a 13:20 session ran
  `coga run autoclose` by hand (exit 0, nothing to close).

## Decision (revised in self-qa, 2026-12-11)

Adopt coga 0.4.1's packaged script-backed template verbatim (owner ehsmeng
approved in the self-qa session). The earlier agent-run choice (commit
67aad31, formerly 8199bfb) rested on avoiding checkout disposal, but reading
the package showed disposal lives in the recipe itself:
`run_autoclose_recipe` calls `_dispose_checkouts` (`coga/autoclose.py:1742`),
so every `coga run autoclose` (hand runs and the earlier agent periods
included) already disposes under the retire proofs, skipping it off the control
branch. The packaged `ticket.py` is a thin wrapper: `run_recipe(cfg,
"autoclose", [])`, which records a failing recipe's stderr on the period
blackboard, then `coga bump` on success. So it adds no new deletion, needs
no TTY, and covers the failure-evidence requirement.

## Self-QA (2026-12-11)

Review form: `/code-review` (Claude, default effort, forked subagent) — self-review
by the same model family, not independent. Two passes, both **returned**:
1. On 8199bfb (agent-run form): 2 important + 3 nits + 2 pre-existing. Main
   ones: the step text hid the recipe's checkout disposal / `retires.md` /
   control-branch behaviour; an agent-only template still fails every no-TTY
   run. These drove the switch to the packaged template (above), which also
   resolves the nits (conflicting skill contract, duplicate stderr record,
   `--interactive`) and pre-existing items (`run_when_inactive`, stale digest
   prose).
2. On 2d30bc8 (packaged form): **no findings**.

`/simplify` (4 parallel agents: reuse, simplification, efficiency, altitude)
ran on 2d30bc8: no in-diff fixes. All changed files are byte-identical to the
package (`cmp`), `.gitattributes` included. Skipped: the efficiency note about
`ticket.py`'s `coga bump` subprocess (deliberate upstream; once a day).
Out of scope, not changed — same version drift elsewhere (altitude agent):
- `coga/recurring/skill-update/ticket.md` + `coga/workflows/skill-update/run.md`:
  same `autonomy: auto` / no `ticket.py` defect; next fires Mon 2026-12-14
  and would fail the same way unattended. Filed as draft
  `autofix/adopt-the-packaged-script-backed-skill-update-temp` (owner-approved).
- Lower cost prose drift: `coga/recurring/dream/ticket.md`,
  `coga/workflows/build/onboarding.md`, placeholder `coga/recurring/_rem/ticket.md`.

Verification on 2d30bc8: `coga validate` all good (19 tasks); `coga recurring
list` loads the template; coga's interpreter imports `coga.runner.run_recipe`,
`coga.config.load_config`, `coga.cli`; 0.4.1 dispatches a template `ticket.py`
(`recurring.py:473`, `launch_script.py`); `.venv-tools` unittest: 305 OK.
Not run: a live `coga recurring launch autoclose-merged` (forced period, Slack,
possible closures/disposal). The first real test is the scheduled 2026-12-12
08:00 period. Today's stuck period was already closed by hand (done 13:20).
Branch name `autoclose-agent-run` kept despite the change of approach (cosmetic).

## PR

```yaml
title: Adopt the packaged script-backed autoclose-merged template
author: claude
author_evidence: Implement (67aad31) and self-qa (2d30bc8) sessions ran as Claude (claude-opus-5-5), attended by ehsmeng.
head: e0420b8704f9d68119b8b262de6362835f6ae364
base: acdd51a06a6a362ee9dbd37796124fb6930127f2
depth: skim
rationale: Three files copied byte-for-byte from the installed coga 0.4.1 package plus one .gitattributes line the package's operations.md requires; no project code.
implementation: "Replaces the stale local autoclose-merged template (unsupported `autonomy: auto`, no ticket.py, so coga 0.4.1 needed an agent and a TTY and exited 2) with the packaged ticket.md + ticket.py and workflows/autoclose-merged/sweep.md. ticket.py runs the autoclose recipe through run_recipe (records stderr on failure) and bumps on success."
deviations: The implement step chose an agent-run form (67aad31); self-qa replaced it with the packaged template at the owner's direction after confirming disposal is in the recipe either way. The agent-run text from 67aad31 is already on main via state sync 2a05b72, so this PR's ticket.md diff is agent-run -> packaged.
limitations: The original exit-2 stderr was not reproduced; the no-TTY cause is inferred from coga 0.4.1 source. No live recurring run was forced; first real run is the 2026-12-12 08:00 period. skill-update carries the same drift and is not fixed here.
files:
  coga/.gitattributes: Add `**/retires.md merge=union` for the autoclose retire worklist (matches the packaged .gitattributes).
  coga/recurring/autoclose-merged/ticket.md: Packaged template text; adds run_when_inactive and documents checkout disposal and the retires.md worklist.
  coga/recurring/autoclose-merged/ticket.py: New; packaged deterministic half (run_recipe autoclose, then coga bump).
  coga/workflows/autoclose-merged/sweep.md: Packaged script-backed workflow text.
review:
  kind: self
  reviewer: claude
  status: passed
  head: 2d30bc843a3df3fbd498f3d7f3b51fbd9997284a
  base: d045c55263e9d39a38235cb30883e1eb3fcb1248
  detail: /code-review (Claude forked subagent, default effort) returned no findings on 2d30bc8, which differs from the rebased head e0420b8 only by main-side coga state (rebase onto acdd51a; feature diff unchanged). An earlier pass on the superseded agent-run commit returned findings that this head resolves by adopting the package.
checks:
  - command: coga validate
    status: passed
    head: e0420b8704f9d68119b8b262de6362835f6ae364
    base: acdd51a06a6a362ee9dbd37796124fb6930127f2
    detail: All good (19 tasks checked).
  - command: coga recurring list
    status: passed
    head: e0420b8704f9d68119b8b262de6362835f6ae364
    base: acdd51a06a6a362ee9dbd37796124fb6930127f2
    detail: autoclose-merged template loads with its schedule.
  - command: cmp against coga 0.4.1 packaged templates
    status: passed
    head: e0420b8704f9d68119b8b262de6362835f6ae364
    base: acdd51a06a6a362ee9dbd37796124fb6930127f2
    detail: ticket.md, ticket.py, sweep.md and .gitattributes byte-identical.
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: e0420b8704f9d68119b8b262de6362835f6ae364
    base: acdd51a06a6a362ee9dbd37796124fb6930127f2
    detail: Ran 305 tests, OK (no tools/ code touched).
  - command: coga recurring launch autoclose-merged
    status: not-run
    detail: Would force a period with Slack posts and possible closures/disposal; deferred to the scheduled 2026-12-12 08:00 run.
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/fix-autoclose-merged-script-step-exiting-2-before`
Recorded: 2026-12-11T14:16:18+00:00

    Branch 'autoclose-agent-run' is not safe to publish. refs/heads/autoclose-agent-run does not contain latest origin/main. Rebase or merge before opening a PR, e.g. `git fetch origin main` then `git rebase origin/main`. Overlapping paths: coga/recurring/autoclose-merged/ticket.md, coga/recurring/autoclose-merged/ticket.py. Reconcile it and relaunch, or `coga block --task autofix/fix-autoclose-merged-script-step-exiting-2-before`.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/fix-autoclose-merged-script-step-exiting-2-before`
Recorded: 2026-12-11T14:17:03+00:00

    PR presentation: invalid YAML under ## PR: mapping values are not allowed here
      in "<unicode string>", line 8, column 90:
         ...  template (unsupported `autonomy: auto`, no ticket.py, so coga 0 ... 
                                             ^

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `autofix/fix-autoclose-merged-script-step-exiting-2-before`
Recorded: 2026-12-11T14:17:17+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.
