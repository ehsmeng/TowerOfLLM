---
title: Split course into hub + per-language output repos
status: draft
owner: ehsmeng
workflow: build/agent-then-review
---

## Description

Turn this repo into the **hub**: it keeps the name **TowerOfLLM** (no rename) and holds coga, all contexts, tickets, the generator scripts and each language's *inputs*. Each language gets its own **output repo**, named `TowerOfLLM-<Language>` (e.g. `TowerOfLLM-German`, later `TowerOfLLM-Spanish`), holding only generated files: text/json, pdf, mp3 and a learner-facing README. Output repos have no coga.

Prerequisite `generate-german-audio-files` is already done (all 1,000 German mp3s pushed).

### Steps
- Create `TowerOfLLM-German` on GitHub (owner `ehsmeng`, via `gh`) from the outputs under `german/`, keeping their history if practical (`git filter-repo`, not installed yet: `pip install git-filter-repo`). Push it during the build step.
- Give every generator script that writes outputs a `--repo` target, like `tools/audio.py` already has, so it writes, commits and pushes into a language repo.
- Keep per-language knowledge in hub contexts (`german/…`, later `spanish/…`, `french/…`, `korean/…`, `hebrew/…`) beside the shared `course/…` contexts.
- Update READMEs, `docs/format.md`, the repo brief and the affected contexts (paths, `--repo`).
- Only in the finalize step, after the owner's review: remove the moved outputs (mp3s, entry json, PDF) from the hub working tree and commit.

### Done when
`TowerOfLLM-German` exists on GitHub with the 1,000 entries, 1,000 mp3s, the PDF and a README; the hub no longer tracks those outputs; each output-writing generator accepts `--repo` and its tests pass (`python -m unittest discover tools`); and the docs and contexts listed below point at the new layout.

## Context

### Decisions (owner, 2026-12-05)
- Names: hub stays `TowerOfLLM`; output repos are `TowerOfLLM-<Language>`. Do not use the earlier working name "BabelOfLLM".
- **Leave the hub's history alone.** Its `.git` is ~321 MB, almost all mp3s; removing files only going forward is accepted. No history rewrite or force-push on the hub. (filter-repo is only for building the *new* German repo from a throwaway clone.)
- Workflow `build/agent-then-review`: the build step may create and push the German repo; deleting outputs from the hub waits for finalize.

### Inputs vs outputs in `german/` (as of 2026-12-05)
- Inputs, stay in the hub: `language.toml`, `order.txt`, `names.txt`, `wordlist.py`.
- Outputs, move: `audio/` (~382 MB), `json/` entries, `first 1000 german words.pdf`. Decide and record on the blackboard which `json/` files are inputs the generators need (e.g. `words.json`, `verbs.json` are produced by `tools.frequency` / `tools.verbs` and read by later stages) versus learner-facing output; keep the split explicit in `docs/format.md`.
- Scripts that currently reference `german/` paths: `tools/audio.py` (already has `--repo`, but hard-codes `german/audio` inside it), `tools/pdf.py` (`--out`, default `<lang>/<file>.pdf`), `tools/generate.py`, `tools/verbs.py`, `tools/frequency.py`, `tools/schema.py`, `tools/checker.py`.

### Files to edit (read them; deliberately not attached as contexts)
- `coga/contexts/course/audio/SKILL.md`, `coga/contexts/course/book-pdf/SKILL.md`, `coga/contexts/german/content-generation/SKILL.md`, `coga/contexts/german/word-list/SKILL.md`: update paths and `--repo` usage.
- `coga/context.md` (repo brief, composed into every ticket): its paths (`german/json/words.json`, the PDF path) and "Licenses" line need the hub/output split.
- `README.md`, `docs/format.md`.

### Why (owner discussion, 2026-12-03)
- Planned target languages: German, Spanish, French, Korean, Hebrew; the course may grow from 1,000 to 2,000 words.
- Measured: ~355 KB of mp3 per word, so ~0.37 GB per language at 1,000 words and ~0.7 GB at 2,000. All five in one repo would be ~3.6 GB (GitHub recommends < 1 GB, strongly < 5 GB). mp3s don't compress in git, and every regeneration stays in history.
- Split by language, not "audio vs text": each language's word list and sentences are independent, learners download one course, and text and audio stay in the same commit.
- Coga can't share contexts across repos (`[layout] contexts` must be a relative path inside the checkout; symlinks and nested checkouts/submodules are rejected), so coga lives only in the hub.

### Later, per new language (not this ticket)
- Time is the bigger constraint: ~20 min/word on this CPU means ~4 weeks per language at 2,000 words. Consider a GPU or parallel machines.
- Run a 50–100 word pilot per language first. Spanish and French should be close to German. Korean and Hebrew need checker work: number words per language (only de/en exist), the possessive-"s" rule, attached prefixes and particles (Hebrew ו/ה/ב/ל, Korean particles), and probably a larger Whisper model than `small`.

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
- A cold agent can start: goal, naming, history constraint and rationale are clear. "Done when" is mostly checkable (German repo file counts, hub `git ls-files`, unittest).
- Gap: "point at the new layout" and "keeping their history if practical" leave the layout itself undefined. Biggest missing decision: the output repo's internal layout — does it keep `german/json/entries/...` (filter-repo `--subdirectory-filter german` vs `--path german/`) or flatten to root? That choice determines what `--repo DIR` resolves to in every tool. Ask the owner or have the agent decide in build and flag it for review.
- Stale fact: `ehsmeng/TowerOfLLM-German` **already exists** (public, empty, created 2026-12-05T18:06). The ticket says "Create" — the agent should push to it, not fail on `gh repo create`.

**Workflow fit**
- build/agent-then-review fits. Pushing the German repo during build is an irreversible public side effect before review, but the ticket authorizes it explicitly and finalize gates the destructive hub deletion. Good.
- Suggest a finalize verification before hub deletion: German repo file counts match hub, README present.

**Contexts**
- Cite-by-path is right. One worth copying in: `coga/context.md` is composed into every ticket including this one — the agent should know editing it changes its own prompt (in finalize). Not a blocker.

**Scope**
- Borderline large: new repo + 7 tools + 4 contexts + brief + README + docs. A reasonable split: (a) build/push German output repo; (b) tools refactor to `--repo` outputs (+ hub deletion). Keeping together is acceptable since review is shared, but the build blackboard should report both parts separately.

**Assumptions to question**
- Inputs vs outputs is understated: entries and `grammar.json` are outputs **and** inputs to `checker`, `verbs`, `pdf`, `audio`, and `generate` itself (merges `grammar.json`). Once removed from the hub in finalize, read-only tools also need to find the output repo. All paths flow through `LanguagePaths` (`tools/schema.py:282`) — splitting that into input-root/output-root is the natural fix; adding `--repo` only to writers is insufficient.
- `words.json`/`verbs.json` look like hub inputs, but the PDF/learners may need them; that's the blackboard decision.
- Tests will break after finalize: `tools/test_audio.py:77` reads `REPO/german/json/entries/00001 ich.json` from the hub. Done requires tests to pass → needs a fixture (e.g. `docs/example/german`).
- Path nit: the ticket says "json/ entries"; actual is `german/json/entries/`.
- filter-repo feasibility: fine (534 commits, 116 touch `german/audio`). The German repo's history will carry ~the hub's 321 MB of mp3 history; under GitHub's 1 GB guidance. Do it on a fresh `--no-local` clone, then set remote to the new repo.
- `tools/audio.py` hard-codes `german/` (lines 698, 805) — generalizing by language is in scope or should be explicitly ruled out.

**Prompt size**
- Context section 2064/~5284 tokens ≈ 39% — just under the 40% flag. About half is the ticket-guide HTML comment; the "Later, per new language" section is not needed for this work and could move to a follow-up to trim. No layer >40%.
