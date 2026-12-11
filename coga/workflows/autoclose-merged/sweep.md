---
name: autoclose-merged/sweep
description: One-step agent workflow that runs `coga run autoclose` to close final-step Coga tickets whose linked PR has merged.
steps:
  - name: sweep
    skills:
      - coga/autoclose/sweep
    assignee: agent
---

## sweep

Agent step. Run the sweep from the repo root with `coga run autoclose`. It is
the `coga/autoclose/sweep` recipe: scan active and in-progress tickets, read
their `## Dev` `pr:` link, check GitHub merge state with `gh pr view`, and mark
only final-step or workflow-less tickets done when the linked PR has merged.
Do not close tickets by hand or reimplement the sweep.

- **Exit 0** (including a quiet day with nothing to close): write one line on
  the period blackboard naming what was closed, or "nothing to close", then
  `coga bump` the period task.
- **Non-zero exit**: before escalating, write a `## Sweep failure` section on
  the period blackboard with the exact command, its exit code, and its stderr
  (trimmed to the relevant lines). This makes the failure diagnosable from the
  run record. Do not bump; escalate per the session conduct.

This template has no `ticket.py`, so it needs an agent and therefore a terminal:
run `coga recurring` by hand, not from cron.
