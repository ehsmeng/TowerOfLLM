# Recurring sweep — 2026-11-30 18:40:46

- repo: coga
- mode: bare sweep
- templates scanned: 3
- tasks run: 3
- problems: 1

## Scan

```
autoclose-merged     ready (Mon 08:00)          launch
dream                ready (Mon 09:00)          launch
skill-update         ready (Mon 09:00)          launch
```

## Template errors

- `digest`: Workflow not found: /home/ehsmeng/TowerOfLLM/coga/workflows/digest/post.md

## Task outcomes

### recurring/autoclose-merged — completed

- template: `autoclose-merged`
- ticket status after the run: done

What the run wrote to its blackboard:

```


The blackboard is a notepad to be written to often as the human and agent works through a task.

## Run 2026-11-30

- `coga run autoclose` from `main`: `[autoclose] no tickets bumped.` No checkouts touched, no worklist output.
- No cross-run state to write back (template declares none).
```

### recurring/skill-update — completed

- template: `skill-update`
- ticket status after the run: done

What the run wrote to its blackboard:

```


The blackboard is a notepad to be written to often as the human and agent works through a task.

## Skill Update

Generated: 2026-11-30T17:41:30+00:00
Command: `/home/ehsmeng/.local/share/uv/tools/coga/bin/python3 -m coga.cli skill update --all --json --pr --pr-title 'Update Coga-managed skills'`
Task: `recurring/skill-update`

Result: no managed update results.

PR: none opened — nothing to update.
```

### recurring/dream — completed

- template: `dream`
- ticket status after the run: done

What the run wrote to its blackboard:

```
[... truncated ...]
ets paste a drifting project paragraph (5k vs 1k target)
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
```

## Sweep notes

- launching 3 due task(s) sequentially
