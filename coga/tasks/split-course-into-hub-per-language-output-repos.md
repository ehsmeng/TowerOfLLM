---
title: Split course into hub + per-language output repos
status: done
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
agent: claude
---

## Description

Start the hub/output split: this repo stays the **hub**, named **TowerOfLLM** (no rename), holding coga, all contexts, tickets, the generator scripts and each language's inputs. Each language gets its own **output repo** `TowerOfLLM-<Language>` holding only generated files plus a learner-facing README; output repos have no coga. This ticket builds and pushes the first one, `TowerOfLLM-German`. More languages (Spanish, French, Korean, Hebrew) will follow later in their own tickets, so keep the layout language-neutral.

### Steps
- Push into the existing GitHub repo `ehsmeng/TowerOfLLM-German` (already created, public, empty as of 2026-12-05; do not `gh repo create`).
- Build it from a fresh `git clone --no-local` of the hub with `git filter-repo` (not installed yet: `pip install git-filter-repo`), keeping the outputs' history, **flattened**: all of `json/` (entries, `grammar.json`, `words.json`, `verbs.json`), `audio/` and the PDF sit at the repo root, not under `german/` (owner decision). `--subdirectory-filter german` plus path filtering to keep only outputs is the expected route.
- Write a learner-facing `README.md` for it: what the course is, how files are named (`00001 ich.json`, `00001 ich.mp3`), CC BY 4.0 licence for content, Tatoeba attribution for word frequencies, link back to the hub for the tools.
- **Do not remove anything from the hub.** Tools still read `german/json/` from the hub; the follow-up ticket `point-generator-scripts-at-per-language-output-rep` repoints them and only then removes hub outputs.

### Done when
`TowerOfLLM-German` on GitHub holds, at its root, all 1,000 entry json files, all 1,000 mp3s, the PDF, the other output json, and the README; file counts and contents match the hub's `german/` outputs; its history carries the outputs' past commits; the hub is unchanged apart from the ticket and its blackboard.

## Context

### Decisions (owner, 2026-12-05)
- Names: hub stays `TowerOfLLM`; output repos are `TowerOfLLM-<Language>`. Do not use the earlier working name "BabelOfLLM".
- Flatten the output repo (no `german/` folder): learners see `audio/00001 ich.mp3`.
- Leave the hub's history alone (its `.git` is ~321 MB of mp3 history; no rewrite, no force-push). The German repo's history will carry roughly that much; that is under GitHub's 1 GB guidance and accepted.
- Script changes (`--repo`, input/output roots, tests, docs, contexts) and removing outputs from the hub are the follow-up ticket's job, so the hub's tools never break in between.

### Inputs vs outputs in `german/` (as of 2026-12-05)
- Inputs, stay only in the hub: `language.toml`, `order.txt`, `names.txt`, `wordlist.py`.
- Outputs, go to the German repo: `audio/` (~382 MB), `json/entries/`, `json/grammar.json`, `first 1000 german words.pdf`.
- `json/words.json` and `json/verbs.json` also go to the German repo (owner, 2026-12-05). They are produced by `tools.frequency` / `tools.verbs` and read by later stages, so the hub keeps its copies until the follow-up ticket decides where tools read them from.

### Why the split (owner discussion, 2026-12-03)
- ~355 KB of mp3 per word: ~0.37 GB per language at 1,000 words, ~0.7 GB at 2,000; five languages in one repo would be ~3.6 GB (GitHub recommends < 1 GB). mp3s don't compress in git and every regeneration stays in history.
- Split by language, not "audio vs text": learners download one course, and text and audio stay in the same commit.
- Coga can't share contexts across repos (`[layout] contexts` must be inside the checkout; symlinks and submodules are rejected), so coga lives only in the hub.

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

## Build (2026-12-05)

**Done and pushed:** https://github.com/ehsmeng/TowerOfLLM-German (`main`, 220 commits = 219 filtered output commits + README).
Local working copy: `/home/ehsmeng/TowerOfLLM-German` (sibling of the hub, origin set; handy for the follow-up ticket).

How it was built (reproducible):
```
pip install --user git-filter-repo          # 2.47.0
git clone --no-local TowerOfLLM TowerOfLLM-German
cd TowerOfLLM-German
git filter-repo --path german/audio/ --path german/json/ --path-glob 'german/*.pdf' --path-rename german/:
git branch -D fill-repo-context             # filter-repo turned a hub remote branch into a local one; not pushed
# + README.md commit, then git push -u origin main
```

Verification:
- Root holds `README.md`, `first 1000 german words.pdf`, `audio/` (1,000 mp3), `json/` (1,000 entries + grammar/words/verbs.json).
- Git tree hashes of `audio`, `json` and the PDF on GitHub `main` equal the hub's `HEAD:german/audio`, `HEAD:german/json`, `HEAD:german/first 1000 german words.pdf` → byte-identical contents.
- Largest blob 11.8 MB (the PDF); local `.git` 295 MB.
- Hub: no files changed (only this blackboard edit).

Decisions:
- Used `--path` + `--path-rename german/:` instead of `--subdirectory-filter german` (same result, one pass; keeps only outputs).
- `--path-glob 'german/*.pdf'` also keeps the historical pilot PDF `first 1000 german words (pilot 1-100).pdf` in history (deleted at HEAD) — it is a past output, so its history belongs here.
- `docs/example/german/` (illustrative data in the hub) excluded: not course output.
- No separate LICENSE file; the README states CC BY 4.0 with link and a sample attribution line. GitHub won't auto-detect a licence badge.
- README notes the audio is synthetic (Chatterbox) and that sentences are LLM-written; points corrections to hub issues.

For the human to judge:
- README wording/tone (`TowerOfLLM-German/README.md`), especially the "How it was made" section and whether issues should go to the hub or the German repo.
- Whether to add a full CC BY 4.0 `LICENSE` text file to the German repo (for GitHub licence detection).
- Repo description/topics on GitHub are not set.

Review answers (owner, 2026-12-05):
- Issues go to the hub: README already says so; no change.
- LICENSE file: owner asked whether this meant relicensing the scripts.
  It doesn't: the scripts stay MIT in the hub. Owner then said yes to a
  CC BY 4.0 LICENSE in the German repo: added official legalcode.txt
  as LICENSE + README pointer, pushed (be04df3); GitHub detects cc-by-4.0.
- Review complete; ready to bump to finalize.
- Description/topics: set best-effort (iterate later). Description
  "First 1,000 German words for English speakers: frequency-ordered n+1
  vocabulary book (PDF), example sentences and grammar notes (JSON), and
  audio for every entry. CC BY 4.0."; homepage = hub; topics german,
  vocabulary, language-learning, german-vocabulary, flashcards, audio, cc-by.

Finalize (2026-12-05): all review answers were already applied in review;
nothing further to change. Re-verified: GitHub `main` = be04df3 (local in
sync); `audio`, `json` and the PDF tree hashes equal the hub's `HEAD:german/…`;
1,000 mp3 + 1,000 entries + 3 output json + PDF + README + LICENSE at root;
licence detected as cc-by-4.0, 7 topics set; hub working tree clean.

Next: follow-up ticket `point-generator-scripts-at-per-language-output-rep` (repoint tools, then remove hub outputs).

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: New context: course/repos — why one output repo per language, and the new-course-repo checklist
