---
title: Generate French verbs.json for the verb appendix
status: in_progress
owner: ehsmeng
agent: claude
contexts:
- german/content-generation
- french/content-generation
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
secrets:
- TOWER_ANTHROPIC_KEY: env:TOWER_ANTHROPIC_KEY
---

## Description

Generate json/verbs.json in TowerOfLLM-French: the 20 most common French verbs with full conjugation tables and one minimal example sentence per form, built the same way as the German verbs.json (tools/verbs.py, made language-neutral).

French entries and grammar.json for forms 1–1,000 are done (generate-french-course-content-for-forms-1-1000). The German verbs ticket (`generate-german-verbs-json-for-the-verb-appendix`, deleted after done; read it from git history) is the model: same pipeline, same owner decisions, same shape of output. `german/content-generation` is attached for the verb-appendix decisions and the shared cost/reviewer setup; `french/content-generation` for the French editorial policy (1990 spelling, numbers as words, elision).

### Steps under `build/agent-then-review`
- **build**: make `tools/verbs.py` language-neutral, rank, generate, cross-check, review and repair the French top 20; commit `json/verbs.json` in the course repo. On the blackboard: the ranking (with the next 5), the count splits, kaikki mismatches, open reviewer flags, cost, and the points below for the owner to judge.
- **review**: the owner reads verbs.json (no PDF) and approves it or writes feedback.
- **finalize**: apply the feedback, re-run validation and tests, commit and push.

### Deliverables
- **`tools/verbs.py` for any language.** Today it is German-only: `PERSONS`, `FINITE_PERSONS`, `IMPERATIVE_PERSONS`, `TENSES`, `OPTIONAL_TENSES`, the kaikki URL/paths and tag→cell mapping, and the German wording in the prompts. Move the language-specific tables behind the language (e.g. `french/wordlist.py` hooks or `language.toml`, consistent with how `tools.generate`/`tools.checker` already do it), keep per-language kaikki caches under `cache/kaikki/<lang>/`, and keep German output unchanged (`python -m tools.verbs german --repo ../TowerOfLLM-German --rank-only` must still give the same ranking; don't regenerate German verbs.json).
- **French tables** (owner decision 2026-12-06):
  - Tenses: présent, imparfait, passé composé, plus-que-parfait, passé simple, futur simple, futur antérieur, conditionnel présent, subjonctif présent, impératif (tu/nous/vous), plus participles (présent, passé). Ids lowercase ASCII (`present`, `passe_compose`, …); labels in French with accents.
  - Persons with English in top-level `persons`: je → I, tu → you (informal, one person), il/elle/on → he / she / it / one, nous → we, vous → you (formal or several), ils/elles → they. Decide how elided `j'` and the subjonctif `que` show in the form column (e.g. `j'ai`, `que je sois`) and record it in the file's `notes` and the French context.
  - Passé simple forms keep their traditional spelling (circumflex in `nous fûmes`, `vous fîtes`), as the word list did; everything else and every example sentence follows the 1990 rectified spelling (`french/spelling.txt`).
  - Auxiliary être/avoir and agreement of the past participle must be correct in the compound tenses; pronominal verbs and impersonal verbs (`falloir`: only il) get no special rule beyond correct forms — omit persons that don't exist, as German did for modal imperatives.
- **Selection** as in German: rank by summed `count` of each verb's forms in `words.json`; bases from the entries' VERB/AUX `meanings[].base` (entries now cover 1–1,000), else simplemma (French) constrained to the kaikki paradigm. Split shared counts with model-estimated shares (e.g. `est` = être vs. east, `suis` = être vs. suivre, `fait` noun/verb, `été` = summer, `avoir` noun) and store `count_splits`; record the sources in `notes`. Note that `l'`-style SHARED placeholders and elided forms (`j'`, `n'`) aren't verb forms.
- **Cross-check** every form against the kaikki.org French extract (English Wiktionary, downloaded once into gitignored `cache/`). Mismatches go on the blackboard.
- **Examples**: one minimal French example per form with English translation, exempt from the known-words rule, short and common words, 1990 spelling, numbers as words. Reviewer + repair loop as in German; no `review` text ends up in verbs.json.
- **Tests** for the language-neutral split and the French tables; `python -m unittest discover tools` stays green.
- **Validate**: `python -m tools.schema validate french --repo ../TowerOfLLM-French` passes; update `docs/format.md` § Verbs if the format text is German-only, and add the French verb decisions to `french/content-generation`.

### Out of scope
- Rendering the French book PDF (later ticket); verbs beyond the top 20; regenerating German verbs.json; schema or appendix-layout changes (raise any need on the blackboard).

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
