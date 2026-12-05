---
title: Build the French frequency word list in 1990 spelling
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
step: 1 (build)
contexts:
- german/word-list
agent: claude
---

## Description

Build French's ranked 5,000-form word list (json/words.json in TowerOfLLM-French) from Tatoeba French, with every form normalized to the 1990 rectified spelling. Mirrors the German pipeline: new hub inputs in french/, no changes to language-neutral tools unless a hook is genuinely missing.

### Deliverables
- Hub `french/`: `language.toml` (code `fr`, `word_count = 5000`, `max_reorder = 50`, `reorder_exempt = ["oui", "non"]`, Tatoeba source line, one `[[books]]` entry for forms 1–1,000), `wordlist.py` (the `tools/frequency.py` hooks), `names.txt`; `order.txt` only if a reorder is clearly needed.
- Course repo: `json/words.json` in `github.com/ehsmeng/TowerOfLLM-French`. The owner has already created the repo; it is not cloned locally yet. Clone it next to the hub as `../TowerOfLLM-French`, run `python -m tools.frequency french --repo ../TowerOfLLM-French`, and let the tool commit; push with `--push`.
- Tests stay green (`python -m unittest discover tools`). Add French fixture tests for the new hooks if `wordlist.py` logic is non-trivial (elision, number words, spelling map).

### Owner decisions (2026-12-05)
- **Corpus:** Tatoeba French (`fra`) per-language export, CC BY 2.0 FR, word counts only, same as German. Cross-check the top of the ranking against Lexique 3 film-subtitle frequencies (lexique.org) as a sanity check only. Lexique is CC BY-SA, so it must not feed the list. Report notable disagreements on the blackboard.
- **1990 spelling (rectifications orthographiques):** `modernize()` maps traditional forms to rectified ones, and the counts merge (same mechanism as German `daß → dass`). Use an explicit reviewed list, not a blanket rule:
  - circumflex dropped on i/u (`connaît → connait`, `paraît`, `plaît`, `boîte`, `goût`, `coût`, `août`, `maître`, `île`, `dîner`, `chaîne`, `fraîche`, …), keeping the exceptions `dû`, `mûr`, `sûr`, `jeûne`, `crû` and the passé simple / imperfect subjunctive forms (`fût`, `eût`, `fûmes`, `fît`, …);
  - grave accent (`événement → évènement`, `céderai → cèderai`, `règlementaire`);
  - diaeresis (`aigüe`, `ambigüe`), joined compounds (`weekend`, `portemonnaie`), `ognon`, `-eler/-eter` verbs (`ruissèle`), and other items from the official list that occur in the corpus.
  - Build the map from corpus forms checked against a 1990 reference (e.g. the Grammalecte/Dicollecte "réforme 1990" dictionary, MPL 2.0, or the official 1990 list). Document the source in `wordlist.py`.
- **Number words:** 1990 spelling hyphenates all compound numbers (`vingt-et-un`, `deux-cents`). For counting, split numerals on hyphens into their parts (`vingt`, `et`, `un`). The hyphenation is taught later in grammar notes.
- **Elision: fold.** Elided forms count toward their full form, not as separate entries: `j' → je`, `d' → de`, `n' → ne`, `qu' → que`, `s' → se`/`si` (`s'il` → `si`), `c' → ce`, `m' → me`, `t' → te`, `jusqu' → jusque`, `lorsqu' → lorsque`, `puisqu' → puisque`. `l'` is ambiguous (`le`/`la`). Split its count between `le` and `la` in proportion to their unelided counts, the same way the tool already splits ambiguous capitals, unless a better rule turns up; record the choice.
- **Hyphens and inversion:** split inversion and imperative pronouns (`a-t-il → a`, `il`; `est-ce → est`, `ce`; `donne-moi → donne`, `moi`; drop the euphonic `t`). Keep lexical hyphen/apostrophe words whole (`aujourd'hui`, `quelqu'un`, `peut-être`, `c'est-à-dire`, `est-ce que` stays split).
- **Exclusions:** `names.txt` for proper names (Tatoeba's `Tom`, `Mary`, …), like German.

### Out of scope
- Content generation, grammar notes, audio, and the PDF. The rule that generated French sentences must use 1990 spelling belongs in a later content ticket or a `french/` context.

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
