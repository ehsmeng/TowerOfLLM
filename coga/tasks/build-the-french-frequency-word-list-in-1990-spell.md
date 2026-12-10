---
title: Build the French frequency word list in 1990 spelling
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

## Dev
branch: french-word-list
pr: https://github.com/ehsmeng/TowerOfLLM/pull/12

## Build (2026-12-05) — what exists

- Hub (on branch french-word-list, see Dev): `french/language.toml`, `french/wordlist.py`,
  `french/names.txt`, `french/spelling.txt` (new: the 1990 map as data),
  `tools/test_frequency.py` (new), `tools/frequency.py` (two opt-in hooks).
- Course repo `../TowerOfLLM-French` (cloned; was empty): one local commit
  `d0ae89e Word list: 5000 forms` (`json/words.json`), pushed to origin/main
  2026-12-06 (owner asked) with `git push -u origin main`.
  `tools.repo.push` does `fetch origin main` first, which fails on an empty
  remote, so the first push must be `git -C ../TowerOfLLM-French push -u origin main`.
  The repo has no README/LICENSE (German has both); not in this ticket.
- Tests: 121 run, all pass except `test_generate` (pre-existing: `anthropic`
  not installed here; same on main).
- Export: fra_sentences 2026-12-05, sha256 4a6898c8…; 723,340 sentences
  counted, 5.73M tokens, 79,653 candidate forms; rank 1000 = count 478,
  rank 5000 = count 64.

## Decisions (with reasons)

- **Tool change (missing hooks, opt-in, German output byte-identical with
  cached export):** `SHORT_WORDS` (one-letter words `a à y ô`; the 2-letter
  minimum dropped `à` #10 and `a` #12) and `SHARED` (placeholder split in
  proportion after case folding — needed for `l'`). Owner confirmed 2026-12-06: keep all four short words (a, à, y, ô). One-letter capitals
  (`À`, `A`) now count as case-ambiguous. Notes in words.json record the split.
- **l' → le/la** by unelided counts after folding: le +41,058, la +44,541.
- **Elision** folds to full form; elided heads emitted lowercase. `s'` = `si`
  before il/ils (also in the typo `s'il-vous-plaît`), else `se`. `l'on` → `on`
  (euphonic l' dropped, not counted to le/la).
- **Hyphens:** trailing pronouns peeled (incl. `-t-` dropped, `va-t'en` →
  va te en); `-ci`/`-là` split off nouns (`jour-là` → jour + là; so `ci` is a
  form, #667) but `celui/celle/ceux/celles-ci/-là` kept whole. Whole list:
  aujourd'hui, quelqu'un, c'est-à-dire, rendez-vous, chef-d'œuvre, …
  `moi-même` etc. stay whole (tail not a pronoun). Numbers made only of
  number words split into parts (`vingt-et-un`).
- **1990 map** (`french/spelling.txt`, 662 lines, ~630 pairs): corpus forms
  (count ≥ 2, after splitting) accepted by Dicollecte hunspell "classique"
  v7.7 and rejected by "réforme 1990" v7.7 (Debian hunspell-fr-classical /
  -revised 1:7.7-1, MPL 2.0), paired with a rule-generated candidate the
  1990 dictionary accepts; plus 74 welded compounds valid both ways
  traditionally but welded-only in 1990 (portemonnaie, piquenique,
  passetemps, entretemps). Hand fixes: designer → designeur (generator said
  désigner); added allô, serpillière, yiddish; dropped en-soi. Separate small
  section maps `coeur` → `cœur` etc. (typography, not 1990).
- **Exceptions follow the reference:** circumflex kept on `sûr`, `mûr`
  (masc. sing. only), `dû`, `crû`, `jeûne`, passé simple / subjunctive
  (`fût`, `eût`). So `sûre → sure`, `sûrement → surement`, `mûrs → murs`.
- **Names** (`names.txt`): capitals screened to rank 6,500. Countries and
  continents kept (as German); demonyms kept (Français, Japonais, Kabyles,
  Palestiniens). Excluded: persons (incl. `Mayas` — a Kabyle first name
  here, 1 of 486 uses is "les Mayas"; `Jésus` as German), cities, ~50 Kabyle
  villages, planets, brands, toki/pona, `Ait/Aït/At/Dda/El` name particles,
  `Mme`, zodiac `Capricornes/Scorpion(s)`. German course-cast names added.
- **FOLD_LOWER** in modernize: `Je Il A La Le` and title-case nouns
  (Monsieur, Madame, Terre, Lune, Soleil, Internet, Président, État, …) fold
  to lowercase; `Dieu` stays capitalized (usual form, #337).
- **No order.txt**: nothing clearly needed it. `oui` is #391 and `merci`
  #353, so the owner may want an opening order like German's (`oui`/`non`
  are reorder_exempt).

## Lexique 3 cross-check (sanity only; Lexique not used for the list)

Lexique383 freqfilms2 by form, put through the same split/modernize: 751 of
the top 1,000 overlap; none of our top 100 is below Lexique rank 500.
Lexique top 300 missing from our top 1,000 are spoken-register words:
oh (Lex 130 / ours 1142), ah 180/1194, eh 252/1274, ouais 193/5465,
hein 227/2717, ok 261/13338, salut 213/1881, merde 228/1749, tuer 278/1003,
dieu 134 (ours `Dieu` 337). `oui` 51/391, `merci` 98/353. Expected for a
written-sentence corpus; no errors found.

## For the owner to judge

1. Pushed. README/LICENSE for TowerOfLLM-French still missing (not this ticket).
2. Opening order.txt for French (oui #391, merci #353, bonjour #993)?
3. 1990 merges that make homographs: `mûrs → murs` (+10 to "walls"),
   `sûre → sure`, `boîte → boite`, `paraît → parait`. Per the reference.
4. Loanword respellings from the reference (leadeur, scooteur, designeur,
   égo, diésel) — all below rank 5,000; harmless to counts.
5. Kept: `tamazight` #1819 (language name, Tatoeba bias), `clef` #3370 next
   to `clé` #736 (both valid, not a 1990 change), `saoul`, `IA`, `CD`.
6. `ci` as its own form (#667) from `fois-ci`/`jours-ci`.

## Review (owner, 2026-12-06)
1. Use the same License/Readme at in TowerOfLLM-German but change
what's needs to be changed.
2. The order should not be in a separate file. It is in the "order"
field of words.json.
The opening order should try to be according to frequency. "our",
"merci", and "bonjour" are too far down. In the german version we
allowed shuffle up to 50 positions to maximize the number of sentences
we could create on each step, and at the end of the file we don't care
to create 50 extra word because the corpus is by then big enough.
3. ok
4. ok
5. I do not want "IA" and "CD" in the list of words.

### Review clarifications (owner in chat, 2026-12-06; recorded by agent)
- No reorder exceptions for French: `reorder_exempt = []` in
  `french/language.toml` (overrides the ticket's `["oui", "non"]` and the
  "ja/nein exempt in every language" rule, for French). Every form moves at
  most 50 positions from its frequency rank.
- Point 6 (`ci` as its own form): no comment from owner; treated as ok.
- Order mechanism: use `french/order.txt`, as German does (the tool writes it
  into the `order` field of words.json).
- Design an opening order for early sentences (like German's first 56 pins),
  every move within ±50 of frequency rank. No special treatment for `oui`,
  `merci` or `bonjour`: they move only if the opening design wants them.

## Finalize (2026-12-06) — review applied
- 1 README/LICENSE: course repo commit d8728b1. LICENSE = German's CC BY 4.0
  text verbatim; README adapted (French examples, elision and 1990 spelling
  bullets, "Status: in progress" note since only words.json exists yet).
- 2 Order: `french/order.txt`, 51 forms placed (opening: il est elle ce je
  suis avec moi lui ne pas → "C'est moi.", "Il est avec moi.", "Je ne suis pas
  avec lui."; then articles/subjects, questions/avoir/possessives, first nouns
  maison chose monde temps; sommes @61, là @65). Max move: 41 later (de → 42),
  50 earlier (ici, maison, sommes, là). `reorder_exempt = []`.
- 5 IA, CD → `names.txt` as `other`. They were the only all-caps forms.
- Rebuilt words.json (course commit 8d29fd2, same cached export). Schema
  validate: 0 errors. Tests: 121 run, only the known `test_generate` error
  (`anthropic` not installed). Course repo pushed to origin/main.
- Hub changes on branch french-word-list, PR #12 (not merged by agent).
- Not changed: context `german/word-list` still says ja/nein-style
  exemption is "every language"; French overrides it (owner, 2026-12-06).


## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: New context: French word-list owner decisions (no reorder exemptions, Lexique cross-check only)
