---
title: Generate French verbs.json for the verb appendix
status: done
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

## Build (agent, 2026-12-06)

Decisions confirmed by the owner at the start of build:
- Form column: bare verb form (like German), except the je-row shows elision (`j'ai`, `j'étais allé(e)`) and subjonctif présent cells carry que + pronoun (`que je sois`, `qu'il soit`, `que j'aie`).
- German unchanged: re-download the German extract, run old code (HEAD worktree) and new code on the same inputs with fixed shares → identical ranking; then one real `--rank-only` run (~$0.5) compared with German verbs.json.
- Budget: up to ~$15 for the French run (expected $8–10); ask if it heads past $15.

Setup: `pip install simplemma` (was missing); kaikki extracts in `cache/kaikki/french/` (593 MB) and `cache/kaikki/german/` (1.1 GB), downloaded 2026-12-06 (kaikki files dated 2026-10-30).

kaikki French findings: simple tenses are single forms; compound tenses are only "present indicative of être + past participle" (gives the auxiliary, so compound cells are derived from the aux table + participle); "-" marks a missing person (falloir); pronominal sub-tables (`me suis`, `s'en faut`) sit in the same record and are skipped.

### German unchanged (verified 2026-12-06)
- German kaikki index built by old code (HEAD worktree) and new code: byte-identical (10,756 verbs).
- Old vs new `readings`/`candidates`/`rank` on German with deterministic fake shares: identical output (1,856 readings, 25 candidates, same top 25).
- German prompts pinned by sha256 in `tools/test_verbs.py` (equal to the pre-refactor strings).
- Real `python -m tools.verbs german --repo ../TowerOfLLM-German --rank-only` ($0.10): the same 20 verbs as German verbs.json; order differs only sehen 12→14, geben 13→12, tun 14→13 because inputs changed (entries now 1–1,000, not 1–100, so sehen's forms became ambiguous, and fresh share estimates). German verbs.json not regenerated.

### French ranking (rank-only, $0.34)
être 271417, avoir 211983, faire 48354, pouvoir 32405, aller 31228, vouloir 25572, dire 22681, devoir 18676, savoir 17572, aimer 15585, voir 14098, parler 11888, penser 11594, prendre 11086, venir 10419, manger 8343, trouver 7742, arriver 7283, passer 6953, donner 6766. **Next 5:** falloir 6329, laisser 5838, mettre 5744, demander 5555, partir 5512 (so falloir, the ticket's impersonal example, is #21 and not in the file; the impersonal handling is tested only).
- 2,414 forms with a verb reading, 37 candidates, 155 ambiguous forms shared. Key shares: suis être 97.5% / suivre 2.5%; est 99.8% (east 0.2%); été 91% (summer 9%); fait 90%; avoir 99.5% (→ counted in full); sommes 98.3%; faut falloir 100%.
- Method additions for French (hooks, German unaffected): `entry_kaikki_readings` (an entry form is also ambiguous when kaikki has another verb or a non-verb homograph: needed for suis/suivre, since the entry omits suivre); `entry_base` (pronominal entry bases fold into the verb: se passer → passer); `keep_verb` (drop kaikki pages without a table, alt-of spellings like `estre`, pronominal headwords like `s'en faire`); `headword` (kaikki `connaître` indexed as 1990 `connaitre`); agreed participles (allée, faits) count for the verb.
- simplemma vs entries: 69 disagreements, all simplemma returning a noun/adjective lemma (sommes→somme, porte→porte, mort→mort); entries win.

### What was built
- `tools/verbs.py` is now language-neutral: a `VerbLang` loaded from the `VERBS` hook dict in `<lang>/wordlist.py` (tables, kaikki mapping, prompts, form/example checks, normalization), the same pattern as `PROMPT` for tools.generate. Caches are per language: `cache/kaikki/<lang>/`, `cache/verbs/<lang>/`. New generic behaviour: a finite person may be omitted only where kaikki marks it `-`; an example word can be given as alternatives (`allé(e)(s)`); the Ersatzinfinitiv shortcut is German-only (`ersatz_infinitive`).
- `german/wordlist.py`: German tables, kaikki tag mapping, imperative-Sie derivation and the 4 prompts moved there verbatim.
- `french/wordlist.py`: the French tables, kaikki paradigm (sub-table skip, `-` = absent, auxiliaries incl. dual avoir/être), compound-cell derivation, form-column layout check, 1990-spelling and elision checks on examples, the 4 French prompts, notes text.
- Tests: `tools/test_verbs.py` 31 tests (German pinned prompts and tables, neutral split options, French tables/paradigm/presentation/agreement/impersonal/cross-check). `python -m unittest discover tools`: 185 OK.
- `docs/format.md` § Verbs made language-neutral (French tense ids, form-column rules); French decisions added to `french/content-generation` (§ Verb appendix).
- **TowerOfLLM-French `json/verbs.json` committed** (`e5bfa98 Verbs: conjugation tables`, not pushed): 20 verbs, 10 tenses each (pouvoir 9: no imperative in kaikki), participles, 1 example per form, `count_splits`, `persons`. `python -m tools.schema validate french` → 0 errors; German still 0 errors.
- Hub changes are uncommitted (commit in finalize). `simplemma` installed (was in requirements.txt but missing).

### Cross-check, review, cost
- kaikki: **0 mismatches**, every cell checked on all 20 verbs (59 each; pouvoir 56). The first pass left passer's 18 compound cells unchecked: kaikki words dual-auxiliary verbs differently. Fixed (both auxiliaries accepted), and re-checked from cache at no cost.
- Reviewer: 16 flags (devoir 6, vouloir 3, avoir, faire, dire, penser, voir, passer 1 each), **16 fixed, 0 dismissed, 0 open**. Mostly "en juin" → "d'ici juin" for the futur antérieur, devoir futur antérieur doubled conjecture → obligation, and translation fixes. No `review` text in verbs.json.
- Cost: French ranking $0.34 + generation/review/repair $4.58 = **$4.92**; German rank-only check $0.10. Log in `cache/verbs/french/run.log`, report in `cache/verbs/french/report.md`.

### Points for the owner to judge
1. **Marginal imperatives kept**: devoir `dois / devons / devez` ("Ne dois rien à personne.", "Ne devez rien à ce voleur.") and vouloir `veuillons` ("Veuillons rester calmes."). kaikki lists them, so the cross-check forces them in. Keep them, or drop devoir's imperative (and vouloir nous)? Dropping needs a small per-verb exception.
2. **Agreement notation** in être compounds: `suis allé(e)`, `sommes allé(e)s`, `êtes allé(e)(s)`. OK, or masculine only?
3. **Passé composé of être** is `j'ai été` (avoir aux, per kaikki), and examples use it for passives ("J'ai été surpris par la nouvelle."). Fine?
4. **Ranking**: falloir is #21 (6,329 vs donner 6,766), so the appendix has no impersonal verb. The ranking folds pronominal entry bases into the verb (se passer → passer) and lets kaikki mark entry forms as ambiguous (suis/suivre 2.5%). Agree? Share estimates to eyeball: été 91% être / 9% summer, voir's vit 12% / vis 10% (rest vivre), pensée 5% for penser.
5. Labels: "Passé simple (simple past, written)", "Conditionnel présent (conditional)", "Subjonctif présent (present subjunctive)". OK?
6. Translation `persons`: il/elle/on → "he / she / it / one", vous → "you (formal or several)", ils/elles → "they", as in the ticket.

### Owner review (2026-12-06)
1. keep
2. ok like this.
3. yes
4. agree
5. ok
6. ok

### Finalize (agent, 2026-12-06)
- Owner approved all six points as built; no changes to `verbs.json`, the tools or the docs.
- Re-run: `python -m unittest discover tools` 185 OK; `tools.schema validate` french 0 errors, german 0 errors; `tools.checker french` 0 problems; no `review` text in verbs.json.
- Hub work was already committed and pushed (`751be9e`). TowerOfLLM-French `e5bfa98 Verbs: conjugation tables` pushed to origin/main.

## Retro

status: processed
skill: retro/done-ticket
result: knowledge-pr
title: Context: content-generation run gotchas (push preflight, mid-run code, audit unreviewed) and French verb approvals
