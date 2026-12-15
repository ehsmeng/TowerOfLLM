---
title: Build the Spanish word list
status: in_progress
owner: ehsmeng
contexts:
- german/word-list
- french/word-list
- course/repos
- course/new-language
workflow:
  name: code/with-review
  steps:
  - name: implement
    skills:
    - code/implement
    assignee: agent
    requires: branch
  - name: peer-review
    skills: []
    assignee: other-agent
  - name: open-pr
    skills:
    - code/open-pr
    assignee: agent
    requires: pr
  - name: review
    skills:
    - code/address-pr-comments
    assignee: owner
step: 3 (open-pr)
agent: claude
---

## Description

Build the Spanish word list (code es): json/words.json with 5,000 ranked forms, the same size as French and German, in the course repo TowerOfLLM-Spanish next to the hub. Book 1 covers forms 1-200 (`[[books]]` id `1-200`), but the course is expected to grow, so nothing may be built for 200 words only.

Spanish has much more in common with French than with Hebrew or Korean (owner, 2026-12-14): Latin script, Tatoeba corpus, inflected forms written as separate words. Model `spanish/` on `french/` (`language.toml`, `wordlist.py`, `names.txt`, `order.txt`), not on the Hebrew or Korean machinery. No new hooks or `tools/` changes should be needed; if one is, it gets a neutral default and the proof in `course/new-language`.

Done means: the course repo is stood up (stage 1 below); words.json has 5,000 forms and passes `tools.schema validate`; names screened; the owner signed off the learning order of 1-200; German, French, Hebrew and Korean are unchanged, shown by the checks in `course/new-language` § "Proving the other courses did not change" (no diff in published lists or learning order, tests pass; finished lists are never rebuilt, not even in memory); a spanish/word-list context records the decisions and is listed in `coga/context.md`; hub PR merged.

### Stage 1: course repo

The owner created github.com/ehsmeng/TowerOfLLM-Spanish and cloned it to `../TowerOfLLM-Spanish` (empty, no commits, 2026-12-14). Follow the `course/repos` checklist from step 3: README (adapted from German's, "Status: in progress") and verbatim LICENSE, first push with `git -C ../TowerOfLLM-Spanish push -u origin main`, GitHub description/homepage/topics, and the hub `README.md` § Repos and `coga/context.md` mentions (including the Spanish contexts once they exist).

### Owner decisions (2026-12-14)

- Variety: Peninsular (Spain) Spanish. vosotros forms are taught; Spain vocabulary (coche, ordenador, móvil); a Castilian voice later. Do not filter out vosotros forms.
- Enclitic pronouns stay whole: dámelo, decirte, hacerlo are entries of their own, like written Spanish. No clitic splitting of attached pronouns.
- word_count 5000, book 1 = 1-200. Expect expansion.

### Requirements

- Source: Tatoeba `spa` export (CC BY 2.0 FR), counts only, `source` in language.toml as for French. Cross-check the top 1,000 against an independent frequency list (sanity only, never a source if its licence is not compatible) and report the misses.
- Tokenizing: inverted marks ¿ ¡, «», and accented letters (á é í ó ú ü ñ) must tokenize cleanly. Case folding of sentence-initial capitals as in French.
- Bring to the owner, with corpus examples and counts, before the order is final:
  - contractions `al` and `del`: whole forms (proposed) or split into a + el, de + el;
  - accent-only pairs where Tatoeba has missing-accent misspellings (esta/está, el/él, tu/tú, si/sí, que/qué, como/cómo, solo/sólo): what is genuine homography and what is noise; the RAE 2010 rule drops the accent on solo and demonstratives, so propose which spelling counts;
  - reorder_exempt: German has ja/nein, French none; propose for sí/no;
  - usted/ustedes and Latin American-only forms (voseo vos/tenés, regional vocabulary) that turn up in Tatoeba: kept by frequency or excluded given the Peninsular choice;
  - numbers (veintiún, dieciséis are single words; compound numbers written with y);
  - the opening order of 1-200.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/54
branch: spanish-word-list

## Owner decisions (2026-12-15, in session)

- `al`/`del` whole forms; RAE 2010 spelling (sólo -> solo, éste -> este); real accent pairs (tu/tú, si/sí ...) both kept.
- Misspellings/variants merged: váis, tí, fué, mas -> más, video -> vídeo, futbol -> fútbol, período -> periodo.
- `reorder_exempt = ["sí"]` only. `hola` (#1120) and `gracias` (#302) stay at their frequency rank, outside book 1.
- usted/ustedes kept; voseo forms and computadora/computador/celular/birome/palta/nomás excluded; carro, auto, jugo, papa, enojado, manejar kept.
- Numbers by frequency. Learning order 1-200 signed off: final.

## Handoff (implement, 2026-12-15)

- Course repo is up and public: README (in progress), LICENSE (same file as German), json/words.json (5,000 forms, 0 validation errors), description/homepage/topics set. Commits 365ab1d, 60315c4 pushed to its main. The list is final: don't rerun `tools.frequency spanish`.
- Hub branch: `spanish/` inputs, `spanish/word-list` context, repo mentions, 6 hook tests. No production code under `tools/` changed, so the before/after dump script in `course/new-language` was not run.
- Other courses: no diff in their `words.json` against origin/main, none in `german/ french/ hebrew/ korean/` against main.
- Frequency cross-check: 744 of the top 1,000 in the OpenSubtitles top 1,000 (misses explained in the context).
- Content ticket later needs the stage 3 hooks (PROMPT, STRICT_SPELLING, normalize_text ...); they are deliberately not in this PR.

## Peer review

Completed 2026-12-15 by Claude in a fresh session (self-review: the author was also Claude). Branch rebased on main e7ad3e0, final head ff8e338.

- `/code-review` **returned** twice: on 1e4916b (rebased implement commit) and on 908bad6 (after the fix). ff8e338 adds only context text, read directly.
- Fixed: `Nueva`, `Nuevo`, `Gran`, `Buenos` moved from `names.txt` to `NAME_PARTS` in `spanish/wordlist.py`. The audio check lowercases `names.txt` and would have accepted "nueva" for "nuevo". The excluded set is identical (297 forms), so the final list is unaffected. Test added.
- Not changed, recorded in `spanish/word-list` for the content ticket: Nueva York / Buenos Aires rejected by the checker (making the parts `place` would pass "Buenos días" too early); names that are also words (Dan, Linda ...) pass at sentence start; `STRICT_SPELLING` still to be set.
- Also checked: 437 tests OK; list validates; published list has no excluded, unmerged or duplicate forms, and only `sí` moves more than 50; other languages' inputs and `words.json` have no diff; course repo LICENSE identical to German's.

## PR

```yaml
title: Add the Spanish word list inputs
author: claude
author_evidence: Implement session ran in Claude Code (claude-opus-5-5).
head: ff8e33832a49dec38695a0c5e0274f7dffe8135d
base: e7ad3e0de6b5178f14fc6be9292cd1dc6c83bab8
depth: skim
rationale: New language inputs modelled on French, no production tool code changed; the owner signed off the decisions and order in session. Self-review only, so read the context for the exclusions, merged spellings and known limits.
implementation: Adds spanish/ (config, hooks, name screening, learning order), the spanish/word-list context, hook tests and repo mentions. The 5,000-form words.json is already in TowerOfLLM-Spanish.
deviations: None.
limitations: Missing accents in Tatoeba leave small miscounts between pairs such as el/él; names are screened to rank ~7,600; content-stage hooks (including STRICT_SPELLING) are not included; the checker rejects Nueva York, Buenos Aires and Gran Bretaña, and passes a few names that are also words (Dan, Linda) at sentence start. All are recorded in the context.
files:
  README.md: Lists the Spanish course repo.
  coga/context.md: Mentions the Spanish course, its exemption and context, and the new test count.
  coga/contexts/course/new-language/SKILL.md: Adds Spanish to the reorder_exempt examples.
  coga/contexts/spanish/word-list/SKILL.md: Records the owner decisions and known limits.
  docs/format.md: Adds the Spanish reorder exemption.
  spanish/language.toml: Language config and book 1 (1-200).
  spanish/names.txt: Excluded names and Latin American forms; countries kept.
  spanish/order.txt: Learning order signed off by the owner.
  spanish/wordlist.py: Spelling map, folded capitals and exclusions.
  tools/test_frequency.py: Tests for the Spanish hooks.
review:
  reviewer: claude
  kind: self
  status: passed
  head: ff8e33832a49dec38695a0c5e0274f7dffe8135d
  base: e7ad3e0de6b5178f14fc6be9292cd1dc6c83bab8
  detail: Fresh Claude Code session, same agent type as the author. /code-review returned twice (on 1e4916b and, after the fix, 908bad6); the session read the remaining context-only commit itself. One finding fixed, three recorded as limits for the content stage.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: ff8e33832a49dec38695a0c5e0274f7dffe8135d
    base: e7ad3e0de6b5178f14fc6be9292cd1dc6c83bab8
    detail: 437 tests, OK.
  - command: .venv-tools/bin/python -m tools.schema validate spanish --repo ../TowerOfLLM-Spanish
    status: passed
    head: ff8e33832a49dec38695a0c5e0274f7dffe8135d
    base: e7ad3e0de6b5178f14fc6be9292cd1dc6c83bab8
    detail: 0 errors.
  - command: PYTHONPATH=. python dump.py (course/new-language, before/after comparison)
    status: not-run
    detail: Only needed for changes under tools/; this branch changes only a test file there.
```
