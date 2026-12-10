---
title: Build the Hebrew word list with niqqud
status: in_progress
owner: ehsmeng
contexts:
- german/word-list
- french/word-list
- course/repos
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
step: 1 (implement)
agent: claude
---

## Description

Proof of concept for a right-to-left course: Hebrew (code he), book 1 covers forms 1-100 only (a 1-1000 book may follow). Build json/words.json (word_count 5000) in a new course repo TowerOfLLM-Hebrew, next to the hub as ../TowerOfLLM-Hebrew. The owner already created github.com/ehsmeng/TowerOfLLM-Hebrew and cloned it at /home/ehsmeng/TowerOfLLM-Hebrew (empty, no commits as of 2026-12-10). The tools' push runs git fetch origin main, which fails on an empty remote: make the first push a plain git push (see french/word-list Gotchas).

### Requirements
- Every course form must carry niqqud (vowel points). Corpus: Tatoeba heb export (CC BY 2.0 FR), counts only, as for German/French. Tatoeba Hebrew is almost entirely unpointed, so the pipeline vocalizes each corpus sentence with an automatic nakdan before counting, and ranks pointed forms. This splits homographs (ספר: sefer / safar / siper) into separate forms, matching 'each inflected form is its own word'.
- Nakdan: default is Dicta's open model (dictabert-large-char-menaked on Hugging Face), run locally (GPU if available). First verify its license permits this use and that it runs here; record the result. Fallback: Nakdimon. Do not use an LLM for corpus vocalization (cost and accuracy). Cache the vocalized corpus under cache/.
- Prefix clitics (ו ה ב ל מ כ ש) are split off, like French split_clitics; pronominal suffixes (ספרי, לי, שלי) stay forms of their own. Use the model's segmentation if it offers one.
- Spelling convention (default, owner to confirm): modern plene spelling (ktiv male) with niqqud, which bridges to unpointed reading. Document how unpointed corpus tokens map to entries.
- Transliteration (default, owner to confirm): a romanization on each headword only, not on sentences. Decide where it lives in the schema.
- Language-neutral code: frequency.py assumes Latin script (tokenizer, dedup key). Make script, niqqud handling and RTL behaviour hooks in hebrew/wordlist.py with neutral defaults; prove German and French words.json unchanged (rebuild from the cached exports and diff).
- hebrew/language.toml: word_count 5000, max_reorder 50, [[books]] id 1-100 (first 1, last 100). The learning order is final before content exists, so get owner sign-off on order.txt for 1-100.
- Sanity check: a random half of the corpus should give roughly the same top 100-1000 as the full corpus; report the overlap.

### Related
Draft ticket capture-the-add-a-language-procedure-in-a-new-lang: Hebrew is its first real test; note porting lessons on the blackboard for it. Follow-ups: hebrew content, book PDF and audio tickets.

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
branch: hebrew-word-list

## Owner decisions (2026-12-10, attended session)
- Spelling: ktiv male + niqqud. The nakdan keeps corpus letters (matres kept, unpointed), so entry minus niqqud == corpus token.
- Prefixes ו ה ב ל מ כ ש split off; each counts toward one canonical pointed form (וְ הַ בְּ לְ מִ כְּ שֶׁ); multi-letter כְּשֶׁ / מִשֶּׁ (and the model's other multi-letter classes) stay one form.
- Transliteration: optional `translit` field on the entry, filled by content generation (content ticket); words.json unchanged here.
- reorder_exempt = [כֵּן, לֹא].

## Findings
- Nakdan dicta-il/dictabert-large-char-menaked and segmenter dicta-il/dictabert-seg: both CC BY 4.0 (HF card + LICENSE) -> use permitted with attribution. Remote code read: harmless.
- Both break on current HF code (2026-09-15 "Sync modeling code" commits): garbled output under transformers 5.2, seg weights unloaded under 4.46. Work with transformers 4.46.3 + pinned revisions menaked d311fbf7c403e50b040440e4859ac78064d025d0, seg 6eb0bfefafd7f1addba10d922c2d637fb7fd4167. Separate venv cache/nakdan-venv (audio .venv has transformers 5.2).
- Runs on the GTX TITAN X: ~100 sent/s menaked, ~700/s seg. Corpus heb export 2026-12-10: 213,054 sentences, 1,570 near-dupes.
- Model puts holam on the letter before a mater vav (תֹּום); use mark_matres_lectionis marker and move it (תּוֹם).
