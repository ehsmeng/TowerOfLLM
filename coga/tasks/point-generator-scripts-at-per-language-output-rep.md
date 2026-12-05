---
title: Point generator scripts at per-language output repos
status: in_progress
owner: ehsmeng
workflow:
  name: build/agent-then-review
  steps:
  - name: build
    skills: []
    assignee: agent
  - name: review
    skills: []
    assignee: owner
  - name: finalize
    skills: []
    assignee: agent
step: 3 (finalize)
agent: claude
---

## Description

Start only after `split-course-into-hub-per-language-output-repos` is done (`TowerOfLLM-German` pushed, flattened, with history).

Repoint the hub's tools at per-language output repos (`TowerOfLLM-<Language>`, outputs at the repo root), then remove the German outputs from the hub. The hub keeps the name TowerOfLLM, coga, contexts, tools and each language's inputs.

### Steps
- Split `LanguagePaths` (`tools/schema.py`) into an input root (hub `<lang>/`) and an output root (the language repo's root). Every path flows through it.
- Give every tool that reads or writes outputs a `--repo` target: `generate`, `verbs`, `checker`, `pdf`, `audio` (and `frequency` if its output moves). Readers count too: the entries and `grammar.json` are inputs to `checker`, `verbs`, `pdf`, `audio` and `generate` itself. Writers commit and push into the language repo, as `tools/audio.py` already does.
- Make `tools/audio.py` work for any language: it hard-codes `german/` paths throughout (docstring, `untracked_mp3s`, the run and status commands, `german/names.txt`).
- Tests: give them a small fixture (e.g. `docs/example/german`) instead of reading hub outputs. `tools/test_audio.py` currently reads `german/json/entries/00001 ich.json` from the hub.
- Then remove the moved outputs from the hub working tree (no history rewrite) and update `README.md`, `docs/format.md`, the repo brief `coga/context.md`, and contexts `course/audio`, `course/book-pdf`, `german/content-generation`, `german/word-list` (paths, `--repo`).

### Done when
The hub no longer tracks German outputs; each tool runs against a `TowerOfLLM-German` checkout via `--repo`; `python -m unittest discover tools` passes without hub outputs; the docs and contexts above describe the new layout.

## Context

- `coga/context.md` is composed into every ticket, including this one; editing it changes later steps' prompts.
- `words.json` and `verbs.json` were copied to the German repo too (owner, 2026-12-05); decide whether the hub keeps them as tool inputs or the tools read them from `--repo`.
- Leave the hub's history alone (owner, 2026-12-05).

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

## Decisions (owner, 2026-12-05)
- All of `json/` (incl. words.json, verbs.json) lives only in the language repo; hub `<lang>/` keeps inputs: language.toml, order.txt, wordlist.py, names.txt. `frequency` writes words.json into `--repo`.
- `--repo` is required on every tool (no sibling default).
- Writers commit their outputs into `--repo` (generate per batch); push only with `--push` (as audio.py).

## Dev
branch: point-generator-scripts-at-per-language-output-rep
pr: https://github.com/ehsmeng/TowerOfLLM/pull/11
Code, tests, docs/format.md, README and the hub output removal are in the PR. coga/context.md and the four contexts already landed on main via Coga's sync commit bc8cdac.

## Built (on the PR branch, for review)
- `tools/schema.py`: `LanguagePaths(root, out=None)`. `root` = hub inputs (language.toml, order.txt, names.txt, wordlist.py); `out` = course repo root (json/, audio/, `book_pdf`). `out` defaults to `root`, so `docs/example/german` stays a one-dir fixture. `validate_language(root, repo)`; `schema validate german --repo DIR`.
- `tools/repo.py` (new): `git`, `add_repo_args` (`--repo` required, `--push` for writers), `require_repo` (writers: must be the top of a git checkout), `check_push`, `commit` (stages + commits only the named paths, incl. deletions; no-op when unchanged), `push` (fetch, rebase, push; never raises).
- `--repo` on all tools: `checker`, `schema validate` (read only); `frequency` (commits words.json, but only if validation passes), `verbs` (commits verbs.json; `--rank-only` writes nothing), `generate` (commits entries+grammar after each batch and after a `--force` clear; `--push` pushes per batch, failed push retried next batch), `pdf` (commits the full book at its default path; pilots `--to` / `--out` are not committed; Typst root stays the hub since it reads the book model from `cache/pdf`), `audio.py run|status|check-push <lang> --repo`.
- `tools/audio.py` language-generic: lang dir positional; code from language.toml; voice `tools/ref_<code>.wav` (exits if missing); level/pause keys `head`/`target`/`en` (values unchanged); `lines(entry, code)`; `untracked_mp3s(repo, audio_dir)`; commit msg `Audio: <name> …`; imports `tools.repo`/`tools.schema` (stdlib-only) via sys.path so the audio venv still runs it as a script. Speech and number words (`number_words`) still cover only de/en.
- Tests: `test_audio` reads `docs/example/german` (+ status test, fr line test); `test_checker` LanguageLevel now runs on a split hub/repo copy of the fixture; `test_pdf` split test; new `test_repo` (paths, commit only named paths, deletions, no-op, require_repo).
- Hub outputs removed with `git rm` (german/json, german/audio, PDF: 2,004 files); history untouched. Hub `german/` = language.toml, names.txt, order.txt, wordlist.py.
- Docs: README (Repos section, license wording), docs/format.md (two-repo layout), coga/context.md (repo brief), contexts course/audio, course/book-pdf, german/content-generation, german/word-list; language.toml comments.

## Verification
- `python -m unittest discover tools`: 127 OK in a scratch venv with requirements.txt. The system python lacks `anthropic`, so test_generate fails to import there both before and after this change; the other test modules pass on it too. All pass with hub outputs removed.
- Against `../TowerOfLLM-German` (read only): schema validate 0 errors; checker 0 problems 1..end; `audio.py status` 1000/1000; pdf pilot `--to 20 --out` OK.
- Writers on a scratch clone of TowerOfLLM-German: `pdf` full book rendered + committed ("Book: The First 1000 German Words (1000 entries)"); `frequency` ran (fresh Tatoeba download, since cache/ had no export), counts drifted, and validation failed on verbs.json count_splits, so it correctly did not commit; `untracked_mp3s` OK. `generate`/`verbs` not run (API credit); their commit path is the same `commit()` covered by test_repo.
- Sample output: `/tmp/claude-1000/s/335591777164/scratchpad/pilot.pdf` (pilot 1–20 rendered from the German repo).

## Owner answers (2026-12-05, review)
1. `generate` commit after each batch: wanted a flag to turn it off. Added `--no-commit` (d7a0e9f on the PR branch): it writes files without committing, refuses `--push`, and needs no git checkout; 3 tests in test_generate. 130 tests OK.
2. `frequency` count drift on a fresh Tatoeba download: accepted. The frequency list is not expected to be rebuilt.
3. `--repo` always explicit: owner's choice from build.

## Finalize (2026-12-05)
- All review feedback was already applied on the PR branch; PR #11 merged (12df04c). No further changes.
- Re-ran `python -m unittest discover tools` on main in a fresh venv: 130 OK. Hub `german/` tracks only the four input files.
