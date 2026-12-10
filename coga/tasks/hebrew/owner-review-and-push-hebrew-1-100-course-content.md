---
title: Owner review and push Hebrew 1-100 course content
status: in_progress
owner: ehsmeng
contexts:
- hebrew/word-list
workflow:
  name: autonomy/assist-only
  steps:
  - name: agent-produces
    skills: []
    assignee: agent
  - name: human-owns-and-finishes
    skills: []
    assignee: owner
  - name: report-to-coga
    skills: []
    assignee: agent
step: 1 (agent-produces)
agent: claude
---

## Description

Follow-up from hebrew/generate-hebrew-content-for-entries-1-100, whose merge closes that ticket without these. The owner reviews the generated entries 1-100 (100 entries, 917 sentences, 73 concepts, translit on all) in ../TowerOfLLM-Hebrew, which holds 32 local commits not yet pushed (HEAD 6301f06 at handoff), then pushes them (git -C ../TowerOfLLM-Hebrew push). Must happen before the book (hebrew/render-the-hebrew-1-100-book-pdf-right-to-left) and audio (hebrew/record-hebrew-audio-for-entries-1-100) tickets start. Points to read: entry 60 (כְּ) glosses after 11 sentences were dropped for using כָּזֶה / כַּיּוֹם; the 20 nakdan disagreements the repair pass rejected (רוֹצֶה/רוֹצָה etc.). Owner decisions: the Israeli cast is decided (see Context, Cast decision); still to take here are whether to change the Western places, and whether to add the next-letter prefix rule (option b: dagesh/guttural after a hidden article) so legal-but-wrong prefix vowels (הָבַּיִת, בָּשָׂר) stop splitting.

## Context

### How the steps split

- **agent-produces** (agent, read-only on the course repo): write a review brief on the blackboard, covering (1) the entry 60 (כְּ) glosses that remain after 11 sentences were dropped for using כָּזֶה / כַּיּוֹם; (2) the 20 nakdan disagreements the repair pass rejected (רוֹצֶה/רוֹצָה etc.), each with a recommendation; (3) a plan to switch to the Israeli cast decided below: which entries and sentences use the old names, the `names.txt` / `CAST` / `NOT_CAST` changes, and whether the Western places (`PLACES`) should change too (still open for the owner); (4) the prefix rule, option b, with what it fixes (הָבַּיִת, בָּשָׂר) and what it costs. Do not push, and do not edit course content or `names.txt`.
- **human-owns-and-finishes** (owner): review the entries, decide the cast and prefix rule, then `git -C ../TowerOfLLM-Hebrew push`.
- **report-to-coga** (agent): confirm the push landed (`git -C ../TowerOfLLM-Hebrew status -sb` shows no "ahead"), record the decisions on the blackboard and in the `hebrew/word-list` context where they are durable, and create follow-up tickets for any implementation work the owner decided on.

### Cast decision (owner, 2026-12-10)

"Cast" means the recurring people in example sentences (`CAST` in `hebrew/wordlist.py`, drawn from the person names in `hebrew/names.txt`). Today they are Tatoeba's Western stock characters (תום, מרי, סאמי, יאני, זירי, פאדיל …). The owner decided to switch to Israeli names that are **not ordinary Hebrew words**. Every name in `names.txt` is excluded from the word list, so a name that is also a word would drop real vocabulary.

- Cast: יוֹסִי, דָּנִי, עִידּוֹ (male); רוֹנִית, מָאיָה, לִיאַת (female).
- Spare clean names if more are needed: יוֹנָתָן, גִּלְעָד, שִׁמְעוֹן, אֲבִיגַיִל, אֶפְרָת, דּוֹרִית.
- Rejected because they are words. In `words.json`: איתי, אבי, אור, גיל, שירה, שרה, שחר. Rare words that are outside the 5,000 forms: דנה, אסף, חנה, מיכל, איתן, טל, תמר, יעל, אלון, עדי, אורי, הדס, רותם, ניר, יובל, עומר. Absence from `words.json` alone does not prove a name is safe.

Implementing the switch (names.txt/CAST changes, regenerating sentences that use the old names) is a follow-up ticket, so the book and audio tickets wait for it (see Scope).

### Where the review material lives

- Entry 60: `../TowerOfLLM-Hebrew/json/entries/00060 כְּ.json`. The 11 dropped sentences were never committed. If they are needed, they are only in the generation logs `cache/generate/hebrew-20261210-*.jsonl`.
- Nakdan disagreements: no list exists on disk. Regenerate it by running `review_texts` / `niqqud_diffs` (`hebrew/wordlist.py`) over the committed Hebrew texts. This needs `cache/nakdan-venv`, plus the GPU wherever the nakdan cache misses. Running the nakdan is allowed in agent-produces, because it writes nothing to the course repo. The source ticket gives two counts: "20 flags" over 1,129 texts, and "15 after names skipped". Report what the rerun actually gives and explain any difference.
- Provenance (cited, not attached): the blackboard of `coga/tasks/hebrew/generate-hebrew-content-for-entries-1-100.md`, sections Handoff and Peer review, which record the known limitations (lexicon split, legal-but-wrong prefix vowels, names matching any pointing).
- Cast and prefix code: `hebrew/names.txt`; `PREFIX_VOWELS` and `NOT_CAST` in `hebrew/wordlist.py`.

### Scope

- Small fixes to entries are allowed before the push. The owner makes them, alone or in an assist session (`coga launch <slug> --agent claude`), and commits them in the course repo. Run `python -m tools.checker hebrew --repo ../TowerOfLLM-Hebrew` before pushing.
- Anything that needs regeneration goes to a follow-up ticket, along with any implementation of the decisions (rewriting `names.txt`, adding the prefix rule).
- Order: push now. Because the cast is changing, the book (`hebrew/render-the-hebrew-1-100-book-pdf-right-to-left`) and audio (`hebrew/record-hebrew-audio-for-entries-1-100`) tickets wait until the cast follow-up lands, because a new cast means new sentences and new audio. report-to-coga records this dependency on the follow-up ticket and on the blackboards of the book and audio tickets.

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
