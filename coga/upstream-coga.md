# Upstream Coga findings

Findings about Coga itself that this repo's Dream runs could not settle
locally. Append-only: entries are added in order and never reordered,
rewritten, or removed. The Coga source repo's `recurring/upstream-coga` job
sweeps this file and files a ticket per entry.

## Local build/onboarding.md is an outdated shadow of the packaged workflow

- id: 2026-11-30-local-build-onboarding-md-is-an-outdated-shadow-of-the-packaged-workflow
- repo: TowerOfLLM
- date: 2026-11-30
- class: stale
- target: coga/workflows/build/onboarding.md
- evidence: coga/workflows/build/onboarding.md:1

`coga/workflows/build/onboarding.md` maps to the packaged `templates/coga/bootstrap/workflows/build/onboarding.md` and is a leftover from an older install. It is behind the installed package: it hard-codes `coga/contexts/product/vision/SKILL.md` instead of resolving `[layout] contexts`, still creates "bare drafts" via `create_task` / the `marketing/coga-ticket-creates` ticket, omits the explicit `--workflow` per starter ticket, and ends with `coga mark done` instead of the `coga run publish-state` handoff. Only Coga can settle whether stale local copies of packaged workflows shadow the package on launch, and how clients should migrate them. The same pattern applies to this repo's local `coga/recurring/dream/ticket.md`, which is far shorter than the packaged Dream template and is what this run executed.

## recurring/digest template describes a coga digest command the installed Coga does not have

- id: 2026-11-30-recurring-digest-template-describes-a-coga-digest-command-the-installed-coga-does-not-have
- repo: TowerOfLLM
- date: 2026-11-30
- class: drift
- target: coga/recurring/digest/ticket.md
- evidence: coga/recurring/digest/ticket.md:6

`coga/recurring/digest/ticket.md` (lines 6-7, 22-34, 49-52) and its sibling `spool.md` describe a `coga digest` consumer command and a Done-ticket spool fed by `coga.notification.notify`. The installed CLI has no `digest` subcommand ("No such command"), and the package ships no digest recurring template or spool code. The packaged `recurring/autoclose-merged` template still says done events spool "when `recurring/digest/` is installed". Only Coga's implementation can say whether digest was removed or renamed and what the retirement path is for clients that still carry the template. Locally, Dream PR #4 proposes removing the template.

## Follow-up to the 2026-11-30 onboarding and digest entries

- id: 2026-12-10-follow-up-to-the-2026-11-30-onboarding-and-digest-entries
- repo: TowerOfLLM
- date: 2026-12-10
- class: stale
- target: coga/upstream-coga.md
- evidence: coga/workflows/build/onboarding.md:1

Corrections to two earlier entries, without rewriting them. (1) The onboarding entry says the local `coga/workflows/build/onboarding.md` maps to the packaged `templates/coga/bootstrap/workflows/build/onboarding.md`. In installed coga 0.4.1 no such bootstrap file exists. The twin is the init-copied `templates/coga/workflows/build/onboarding.md`, so the question is whether `coga init` copies `workflows/` once and never refreshes it, not whether a local copy shadows a bundled one. The substance holds: the local copy still hard-codes `coga/contexts/product/vision/SKILL.md` and carries the `create_task` / `marketing/coga-ticket-creates` bare-draft text. The local `coga/recurring/dream/ticket.md` (12.6 KB) still lags the packaged template (43 KB). (2) The digest entry's "Dream PR #4 proposes removing the template" has landed (d846001), and the installed `coga/internals/spool-merge` context says the digest spool no longer exists. The packaged `recurring/autoclose-merged` template and the seeded `coga/coga.toml` notification comment still say outcome events "spool into the daily digest", so the upstream drift remains.

## Dream Phase 5 cleanup cannot see bare-file or grouped tickets

- id: 2026-12-11-dream-phase-5-cleanup-cannot-see-bare-file-or-grouped-tickets
- repo: TowerOfLLM
- date: 2026-12-11
- class: drift
- target: coga/dream_cleanup_orphan_markers.py
- evidence: coga/recurring/dream/ticket.md:449

Coga supports two ticket shapes, a bare `<slug>.md` file and a `<slug>/ticket.md` directory, and slugs can be grouped (`autofix/<name>`). Dream Phase 5 ("cleanup orphan markers") and its recipe handle only one case: an ungrouped directory ticket. (1) The packaged template's Cleanup gate (`templates/coga/recurring/dream/ticket.md`, "Phase 5", near line 449) is worded entirely around "the task directory's `ticket.md`" and a PR that "deletes only the resolved task directory". (2) `dream_cleanup_orphan_markers.find_candidates` iterates only the direct children of `coga/tasks/`, skips anything that is not a directory, and reads `<dir>/ticket.md`. So a done bare-file ticket (`coga/tasks/foo.md`) is never a candidate, and a grouped ticket (`coga/tasks/autofix/foo.md` or `coga/tasks/autofix/foo/ticket.md`) is never reached, because the group directory has no `ticket.md` of its own. (3) `pr_touches_task` matches only `coga/tasks/<slug>/` or `coga/tasks/<slug>`, never `coga/tasks/<slug>.md`. Context, already documented upstream: `render_report` currently ends every run that has eligible candidates with `Result: human-needed`, so Phase 5 deletes nothing for any ticket shape yet. Once that PR-dispatch wiring lands, (1)-(3) decide what it can reach. In this repo (coga 0.4.1), nearly all tickets are bare files, and every ticket is either a bare file or grouped (`autofix/`, `hebrew/`, `tools/`, `recurring/`). Phase 5 therefore has zero reachable candidates, and done tickets with a `## Retro` marker would accumulate unseen. Suggested fix: build the candidate list from `coga.tasks.list_tasks(cfg)`, which already walks both shapes at any group depth (`find_candidates` already has a `Config` in `run_cleanup_orphan_markers_recipe`), and use `TaskRef.id_slug` / `TaskRef.ticket_path`. Word the gate as "the resolved task path" (the file or the directory), and have the PR-overlap check match `<slug>.md` as well. The local copy of the template was deliberately kept byte-identical to the packaged one, so this has to be fixed upstream. Found by code review during this repo's `autofix/refresh-drifted-dream-onboarding-and-rem-coga-temp`.
