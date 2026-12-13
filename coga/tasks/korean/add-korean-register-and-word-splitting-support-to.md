---
title: Add Korean register and word-splitting support to the content tools
status: in_progress
owner: ehsmeng
contexts:
- korean/word-list
- hebrew/content-generation
- french/content-generation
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

Tooling prerequisite for korean/generate-korean-content-for-entries-1-100. Close the gaps listed under Known gaps in korean/word-list so tools.generate can run on Korean: register support, a Korean splitter for the known-words rule, and the translit field. No course content is generated here.

### Requirements
- Registers: the content tools write `register` (`casual` / `polite`, from
  `registers` in `korean/language.toml`) on every Korean sentence and example,
  and every `validate_entry` call passes the language's registers. Cover
  `tools.generate`, `tools.repair`, `tools.contrib` and `tools.verbs`.
- Known-words rule: `tools.checker` splits Korean sentences into word-list
  forms (a splitter against the word list, as Hebrew's `bind_words`, or Kiwi
  itself), so entry N's sentences are checked against forms 1..N.
- Headword romanization: `translit` is filled for Korean headwords; decide and
  document the romanization scheme (Revised Romanization is the default).
- Korean hooks go in `korean/wordlist.py` (PROMPT, normalize_text, check_text,
  as Hebrew did); optionally a hunspell `ko_KR` spelling check in check_text.
- German, French and Hebrew prompts and outputs are unchanged
  (course/new-language); all tests pass, with new tests for the Korean paths.
- No Korean course content is written; a tiny smoke run on 2-3 entries is
  allowed but not committed to the course repo.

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

pr: https://github.com/ehsmeng/TowerOfLLM/pull/45
branch: korean-content-tools

## Plan (owner decisions, 2026-12-13, attended session)

- Register: derived by code from the text (Kiwi endings, same rules as the
  word-list marks); a sentence mixing casual and polite is a violation.
- Splitter: Kiwi per whole sentence via a new optional neutral hook in
  tools.checker.tokenize; unanalyzed Hangul, Latin letters, Hanja are violations.
- Hunspell ko_KR: review_texts flag (like Hebrew's nakdan), overrulable by repair flags.
- translit: Revised Romanization as pronounced (in-word sound changes), lowercase;
  particles, copula and plural 들 get a leading hyphen (-eun, -ieyo, -deul).
  Model-written via TRANSLIT, letters checked by check_translit.

## Implement handoff (2026-12-13)

Commit 34b2bc0 on `korean-content-tools`, pushed. No PR yet.

What changed:
- `tools.checker.tokenize`: optional `split_text(text)` hook replaces
  TOKEN_RE/split_clitics/modernize for a language that defines it.
- `tools.generate.set_registers(targets, lang)`: sets `register` from the
  optional `text_register` hook; called by `to_entry`/`to_concept` (new
  `lang` param), `apply_ahead`; repair (`apply_decisions` fixes,
  `apply_note_decisions` examples, `check_additions`, `apply_grain`);
  contrib `add_suggestions`. `VerbLang.text_register` field for verbs
  (`to_verb`). `check_batch`, `entry_ok`, `generate_entries` take
  `registers` and pass them to `validate_entry`.
- `korean/wordlist.py` content section: `analyze` (lru-cached Kiwi),
  `split_text`, `text_register` (polite if any polite marker, else casual,
  None if mixed), `check_text` (mixed register, misspelling via
  `kiwi._spelling`, non-Hangul letters, Hangul Kiwi left out),
  `normalize_text`, hunspell `review_texts` + `check_ready` (also checks
  Kiwi), `PROMPT`, `TRANSLIT`, `check_translit`.
- `korean/kiwi.py`: `Unit` gained `start`/`end` (defaults, so the
  word-list code and cache are unaffected); `load()` and `morphs()` factored out.
- `tools/test_korean.py`: 15 tests, run Kiwi for real; hunspell test skips
  without ko_KR.

Verification: unittest 388 OK; course/new-language dump script on HEAD:
german/french/hebrew unchanged; order.txt / words.json diffs empty;
`tools.checker korean` and `tools.schema validate korean` clean (no entries yet).

Decisions/notes for later steps:
- A mixed sentence gets two messages in check_batch ("mixes casual and
  polite" from check_text, "missing register" from validate_entry); it is
  in bad_sentences, so drop_failing removes it. Accepted as noise.
- Contrib: a reader's mixed sentence keeps register None; validate/checker
  report it at release (never rewritten).
- Not done, for the content ticket (korean/generate-korean-content-for-entries-1-100):
  the cast and places. `PLACES` is empty and `prompts_for` offers all 364
  names.txt persons (mostly foreign film names); Hebrew-style PEOPLE/NOT_CAST
  needed. Hunspell skips only words holding a NAMES person/place, so cast
  names must be in names.txt. Kiwi may cut unknown names into syllables
  (known gap) — pick cast names Kiwi keeps whole, or add them as Kiwi user words.
- No paid smoke run was made (optional per ticket).
- Contexts to update at retro: korean/word-list "Known gaps" (first two
  bullets now closed), course/new-language hook table (`split_text`,
  `text_register`, `VerbLang.text_register`), project brief test count
  (275 is stale; 391 now). A korean/content-generation context should hold
  the decisions above.

## Open-PR handoff (2026-12-13)

Obligations the merge does not discharge (deferred finding 4, cast/places,
context updates) are filed as requirements in the existing draft
korean/generate-korean-content-for-entries-1-100 (commit 357009d), not as a
new ticket.

## Peer review (2026-12-13, attended)

Form: `/code-review` skill (default effort, not ultra), run by Claude Opus 5.5
in this session. Not independent: the same model family as the implementer.
- Run 1 was given `main` as its target by mistake, so it reviewed main's own
  latest code (the `--batch-api` / prompt-caching work in tools/generate.py)
  rather than this branch. It **returned** 3 findings, all outside this diff
  and not fixed here: batch_params caches the user prefix with the default
  5-min TTL (use SYSTEM_TTL_BATCH); a resumed run re-pays for its review and
  ahead calls because the date stamps in notes change the request hash; and
  the import of the private `anthropic.lib._parse._transform` with anthropic
  unpinned in requirements.txt. They are for the owner to ticket if wanted.
- Run 2 was given the target `korean-content-tools` (head 1941c57, rebased onto
  base 7cb4808). It **returned** 4 findings, each checked against Kiwi:
  1. contrib: one mixed reader sentence failed the whole mail on a "missing
     register" error. **Fixed**: refused up front ("mixes casual and polite").
  2. Formal propositive -ㅂ시다/-읍시다 read as casual (갑시다 → casual,
     저도 같이 갑시다 → mixed). **Fixed** in korean/wordlist.py (`_register`).
     kiwi.register stays unchanged because the word list is final.
  3. A stored register was never compared with its text (a hand edit leaves
     a stale label). **Fixed**: tools.checker reports it when the language has
     `text_register`.
  4. Cast names are not Kiwi user words: 지민이가 → 지민이 (NNP+XSN) → "not in
     word list". **Deferred** to korean/generate-korean-content-for-entries-1-100
     along with the cast choice: add the cast as Kiwi user words and decide
     how to handle the name+이 suffix (지민이).
- Fixes in efa082f "peer-review: apply review findings", with 3 new tests. The
  review receipt covers 1941c57; the fixes in efa082f were checked by tests and
  the dump script, not reviewed again.

## PR

```yaml
title: Add Korean register, sentence splitting and romanization to the content tools
author: claude
author_evidence: Implement session and peer-review fixes ran as Claude Opus 5.5 (claude-opus-5-5) in attended coga launches.
head: efa082f664d375616093d164520e0fd4127a9611
base: 7cb4808db6d0fd1933ebd9e89d94d5bba7fa08c3
depth: deep
rationale: Touches shared tool paths (checker tokenizer and register check, generate/repair/contrib/verbs write points) and adds a new language's checking; the review was a self-review by the same model family, and the final fix commit was not re-reviewed.
implementation: Neutral optional hooks split_text (checker) and text_register (via set_registers in every tool that writes sentences/examples, plus a stale-register check in tools.checker); Korean implements them with Kiwi, plus check_text, normalize_text, hunspell review flag, PROMPT and Revised Romanization TRANSLIT.
deviations: None from the owner's decisions recorded under Plan.
limitations: No paid smoke run; Korean cast/places not chosen and not Kiwi user words (content ticket; 지민이 splits as NNP+XSN); romanization sound changes are the model's, code checks letters only.
files:
  korean/kiwi.py: Units carry their written span; Kiwi loading and morph conversion shared with the content hooks.
  korean/wordlist.py: Korean content hooks (split_text, text_register incl. -ㅂ시다 as polite, check_text, normalize_text, hunspell review, PROMPT, TRANSLIT, check_translit).
  tools/checker.py: Optional split_text hook in tokenize; stored register compared with text_register.
  tools/generate.py: set_registers helper; registers set in to_entry/to_concept/apply_ahead and passed to validate_entry.
  tools/repair.py: Registers set on fixed, added, merged and rewritten texts.
  tools/contrib.py: Registers set on added reader sentences; a mixed sentence is refused.
  tools/verbs.py: VerbLang.text_register; example registers set in to_verb.
  tools/test_korean.py: Tests for the Korean hooks, each tool's register path and the review fixes.
review:
  reviewer: claude-opus-5-5
  kind: self
  status: passed
  head: 1941c57778ec7b67e591b551cb2f0cd45bcc1489
  base: 7cb4808db6d0fd1933ebd9e89d94d5bba7fa08c3
  detail: Run via /code-review (default effort), same model family as the implementer, not independent. Returned 4 findings; 3 fixed in efa082f, 1 deferred to the content ticket (cast as Kiwi user words). efa082f not re-reviewed. A first run that targeted main by mistake returned 3 findings on main's existing batch-api code, outside this diff.
checks:
  - command: .venv-tools/bin/python -m unittest discover tools
    status: passed
    head: efa082f664d375616093d164520e0fd4127a9611
    base: 7cb4808db6d0fd1933ebd9e89d94d5bba7fa08c3
    detail: Ran 391 tests, OK.
  - command: course/new-language dump script, main vs working tree, german french hebrew; order.txt and words.json diffs
    status: passed
    head: efa082f664d375616093d164520e0fd4127a9611
    base: 7cb4808db6d0fd1933ebd9e89d94d5bba7fa08c3
    detail: diff -r -x kaikki printed nothing (unchanged); both word-list diffs empty.
  - command: python -m tools.checker korean --repo ../TowerOfLLM-Korean
    status: passed
    head: efa082f664d375616093d164520e0fd4127a9611
    base: 7cb4808db6d0fd1933ebd9e89d94d5bba7fa08c3
    detail: 0 problems (no Korean entries exist yet).
```

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/add-korean-register-and-word-splitting-support-to`
Recorded: 2026-12-13T10:41:12+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: review kind must be independent, self, or none.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/add-korean-register-and-word-splitting-support-to`
Recorded: 2026-12-13T10:41:22+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: reviewer must be a compact identity.

## Recipe Failure

Recipe: `open-pr`
Exit: 2
Task: `korean/add-korean-register-and-word-splitting-support-to`
Recorded: 2026-12-13T10:41:31+00:00

    [open-pr] origin/main advanced only through non-overlapping Coga task/log state; branch is safe to publish
    PR presentation: invalid status 'returned'.
