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
