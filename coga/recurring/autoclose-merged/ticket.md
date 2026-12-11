---
schedule: "0 8 * * *"
schedule_comment: "Every day at 8am - close merged final-step tickets before the 9am digest"
title: "Autoclose merged tickets"
# Agent-run on purpose: this repo runs `coga recurring` by hand from a
# terminal, and the agent step runs `coga run autoclose`. There is no
# `ticket.py`, so an unattended (no-TTY) sweep cannot run this template;
# adopt the packaged template's `ticket.py` if that changes.
workflow: autoclose-merged/sweep
---

## Description

Close Coga tickets whose linked GitHub PR has already merged and whose Coga
workflow is at its final step.

Tickets can get stuck `in_progress` after the owner merges the PR on GitHub but
forgets to run `coga mark done`. Once a day this recurring task fires before
the daily digest. Its agent step runs the existing merged-ticket sweep
(`coga run autoclose`), which:

1. scans active and in-progress tickets,
2. reads the `pr:` line under each ticket blackboard's `## Dev` section,
3. checks the linked PR state with `gh pr view`,
4. leaves non-final-step tickets alone as suspicious, and
5. marks final-step or workflow-less tickets `done` when the PR is merged.

This sweep is the sole trigger for auto-closing merged tickets — there is
no manual `automerge` command. The recurring task only changes when the
sweep runs; it does not change which tickets are safe to close.

Done events produced by the sweep go through `coga mark done`, so they are
spooled into the daily digest when `recurring/digest/` is installed. Running at
8am keeps those closures visible in the same day's 9am digest. A quiet day with
no merged final-step tickets exits successfully and changes nothing.

<!-- coga:blackboard -->

This blackboard persists across every run of this recurring task. The
`coga run autoclose` sweep keeps no durable state here - every run's output
is the tickets it marks done and the resulting digest spool records.
