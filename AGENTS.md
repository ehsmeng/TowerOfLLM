# Agent guide

This repo uses [coga](https://github.com/FastJVM/coga) to coordinate shared
task and context state between humans and agents. Most coordinated files live
under `coga/`; contexts live in the configured contexts directory —
`coga/contexts/` by default, or `[layout] contexts` in `coga/coga.toml`.

## Start here

Run `coga launch bootstrap/orient` to drop into a coga-aware session — the
orient ticket lists the canonical contexts under its own `contexts:`, so they
are composed into that prompt. For ticket-bound work, prefer
`coga launch <slug>`: a ticket loads only the contexts its own `contexts:`
list names, plus its current workflow step.

## Common commands

- `coga status` — triage view of all tasks
- `coga ticket "<title>"` — guided task authoring
- `coga create "<title>"` — raw draft create
- `coga dream` — run the Coga cleanup pass now
- `coga mark active <slug>` — activate a draft without launching it (launch activates inline on its own)
- `coga launch <slug>` — start or resume a task (any unique prefix works)
- `coga show <slug>` — read a task's ticket / blackboard / log
- `coga bump <slug>` — advance one workflow step
- `coga mark done <slug>` — finish active or in-progress work
- `coga mark canceled <slug> --message "<reason>"` — abandon work explicitly
- `coga block --task <slug> --reason "..."` — stop for a concrete answer
- `coga unblock <slug> --answer "..."` — record the answer and resume
- `coga --help` — full CLI surface

## Mental model

Coga's own contexts are package-backed; a repo can override one by adding a
local file at the same ref under `<contexts-dir>/` (by default,
`coga/contexts/`). The orientation set:

- `coga/architecture` — overview of the primitives, the correction loop, and
  a map of the focused topic refs (tickets, lifecycle, launch, sync, ...)
- `coga/cli` — command index pointing at each command's owning topic

`bootstrap/orient` attaches these contexts. No context is composed into
every ticket: a launched ticket composes only the refs in its own `contexts:`
list, and a link inside a context never loads the linked page. Attach the
focused topic a task needs rather than a broad overview.

## Don't

- Don't hand-edit `status` / `step` / `workflow` in ticket frontmatter — the
  CLI manages them. Use `coga bump` / `coga block` instead.
- Don't write to the repo-global `coga/log.md` — also CLI-managed.
  Working notes go in the blackboard region of `ticket.md`.
- Don't commit secrets. Use `coga.local.toml` (gitignored) for machine-local
  values, and `env:VAR_NAME` references in `coga.toml` for shared ones.
