---
title: Owner review and push Hebrew 1-100 course content
status: done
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

## Review brief (agent-produces, 2026-12-10)

Course repo untouched: `../TowerOfLLM-Hebrew` HEAD 6301f06, ahead 32,
checker 0 problems. Scratch scripts (not durable) were in the session
scratchpad: names scan, nakdan rerun, option-b prototype + corpus test.

### Decisions for the owner (summary)

1. Entry 60: drop the כָּזֶה and כַּיּוֹם meanings and add one "like"
   sentence (hand fix, before the push). Recommended.
2. Nakdan flags: keep all 15 as written. One optional change (בַּיָּדַיִים).
   Nothing blocks the push.
3. Cast switch: keep the old names in names.txt, add the six new names and
   put the old names in NOT_CAST. Then substitute names in existing text
   with a script (no API cost) rather than regenerate. Places: open; I
   recommend Israeli single-word cities.
4. Prefix rule: adopt a refined option b ("b+", below), not the literal
   dagesh-after-article version. Zero effect on 1-100, so it does not gate
   the push.

### 1. Entry 60 (כְּ)

Now: translation "like, as"; 4 meanings, 6 sentences (4 ahead):
- m1 "like, as" (כְּ): כְּסֵפֶר, זֶה טוֹב מְאוֹד ("As a book, it's very
  good"); אֲנִי רוֹצֶה אֶת זֶה כְּסֵפֶר ("I want it as a book", added by
  repair audit). Both show "as (in the role of)". **No sentence shows
  "like" (comparison)**, the main meaning. The first is stilted Hebrew.
- m2 "like this, such (כָּזֶה = כְּ + זֶה)", base כָּזֶה, 1 ahead sentence.
- m3 "nowadays, at present (כַּיּוֹם)", base כַּיּוֹם, 1 ahead sentence.
- m4 "about, approximately", 2 ahead sentences (כְּשָׁעָה, כְּשָׁנָה). Fine.

Problem: כָּזֶה (#291) and כַּיּוֹם (#3853) are word-list forms of their
own. The checker treats them that way, which is why 11 sentences were
dropped (generation log `cache/generate/hebrew-20261210-142907-*.jsonl`,
label "51-60 dropped": 9 כָּזֶה sentences, 2 כַּיּוֹם sentences and 2
grammar examples). Meanings 2–3 survive only as one ahead sentence each, and
the gloss "כָּזֶה = כְּ + זֶה" teaches a split that the course itself does
not make. When the 1-1000 book reaches #291, כָּזֶה would be taught twice.
Attempt 3 also tried "כְּכׇל", which is its own form (#2601) and fails the
same way. Everyday "like" is כְּמוֹ (#118).
Recommendation (owner hand fix, then rerun the checker):
- Remove m2 and m3 (and their 2 ahead sentences).
- Add a comparison sentence to m1. Checker-tested at order 60 (passes; not
  nakdan-checked): הַסֵּפֶר הַזֶּה כְּבַיִת לִי. "This book is like a
  home to me."
- Optional: drop or rewrite the stilted כְּסֵפֶר, זֶה טוֹב מְאוֹד, and add a
  gloss note that spoken "like" is usually כְּמוֹ.
- Alternative: keep m2/m3 as "related forms" with a note. I advise against
  it: their base is another entry's headword.

### 2. Nakdan disagreements (rerun)

`niqqud_diffs` over all 1,129 committed texts (917 sentences + 212 grammar
examples). Every text was already in the nakdan cache, so no GPU was needed.
Result: **15 flagged texts**, 1 word each (13 distinct sentences; 2 grammar
examples repeat sentences).
Why the counts differ: the handoff's "15 after names skipped" matches this
run. The peer review's "20 flags" was most likely counted during the
dropped prefix-before-name experiment, which added exactly 5 flags
(לָטוֹנִי, מְמָּארִי, לַסְמִי …): 15 + 5 = 20. I did not reproduce that
run, so this is an inference.

| Where | Text has | Nakdan | Verdict |
|---|---|---|---|
| 36 m1s2, 55 m1s1, 86 m1s7, 88 m1s2, 97 m3s1, grammar infinitive.le | רוֹצֶה | רוֹצָה | Keep: all are "(man speaking)". The nakdan defaults to the feminine after unpointed אני |
| 24 m1s8, 27 m1s8 | אַתְּ | אֶת | Keep: "you (to a woman)"; the nakdan misreads it as the object marker |
| 29 m1s4 | לְךָ | לָךָ | Keep: לָךָ is the pausal form; the course form is לְךָ (#29) |
| 76 m2s2, grammar politeness.bevakasha | לְךָ | לֵךְ | Keep: לֵךְ ("go!") makes no sense here |
| 83 m1s7 | נִרְאֶה | נִרְאָה | Keep: "looks" (present); the nakdan reads the past |
| 96 m1s5 | שָׁם | שֵׁם | Keep: "over there"; the nakdan reads "name" |
| 22 m2s1 | מָה הָיָה | מֶה | Keep: the classical rule gives מֶה before a guttural with qamats, but the course form is מָה (#9) and Israelis say "ma haya"; מֶה would also fail the checker |
| 12 m2s1 | בְּיָדַיִים | בַּיָּדַיִים | Optional change: "אוֹכֵל בַּיָּדַיִים" (with the hands) is the more idiomatic phrase; both are correct. This sentence uses סָמִי, so the cast switch rewrites it anyway |

All 15 rejections by the repair pass hold up. No owner action is needed
before the push.

### 3. Israeli cast switch (plan for the follow-up ticket)

How the cast works now: `tools/generate.py prompts_for` suggests every
`person` in names.txt minus `NOT_CAST`, drawing 6 per batch
(NAMES_PER_BATCH). `wordlist.CAST` is not that list: it holds every person
and place the *checker accepts*. The two names are easy to confuse.

Old-name use in 1-100 (from a token scan via `_split_known` + `_name`):
- **182 of 1,129 texts use a person name; 75 of 100 entries are affected.**
  Most frequent: דן 25, ג'ון 22, מייק 21, סמי 14, תום 14, טוני 14, קייט 12,
  מארי 11, בוב 11, זירי 9, טום 6, מרי 6, לינדה 6, אן 5, מרקו 5; and 1–4 each
  for אמילי, לוסי, ג'ודי, ביל, יאני, פאדיל, בטי, ג'ק, מריה.
- Grammar explanations that name them: present.no_copula,
  question.intonation (מייק); prefix.ve, yesh.possession (ג'ון, מארי);
  possession.shel, reported_speech.tense (דן). The English `en` fields name
  them too ("I'm Mike").
- Hub prompt text: `extra_rules` ("names included (תּוֹם, מֶרִי)"),
  `clitic_rule` ("לְתוֹם"), and the `niqqud_diffs` docstring (מַייק).

names.txt / NOT_CAST changes:
- **Keep every old person name in names.txt.** They are frequent Tatoeba
  tokens, so deleting them would put תום, מרי and others into words.json on
  the next rebuild.
- Add `יוסי דני עידו רונית מאיה ליאת` as `person` (unpointed). Checked: none
  is in words.json; each occurs 0–2 times in the raw corpus, so a rebuild
  should leave words.json unchanged. The follow-up should rebuild and
  confirm.
- Leave the spares (יונתן, גלעד, שמעון, אביגיל, אפרת, דורית) out for now:
  any `person` in names.txt joins the draw unless it is in NOT_CAST.
- Move all old person names into `NOT_CAST`, about 40 names. This touches
  Hebrew code only. A cleaner alternative is an explicit people list hook
  read by `prompts_for`; that touches the shared tools/generate.py and
  needs the German/French prompt-hash check again.
- Add a guard so old names cannot come back. For example, the follow-up's
  scan, or a `check_text` note for a person name that is outside the
  suggested cast.

How to update the 182 texts. Recommendation: **mechanical substitution**
(Hebrew text + `en` + explanations), gender for gender (old male →
יוֹסִי/דָּנִי/עִידּוֹ, old female → רוֹנִית/מָאיָה/לִיאַת), with distinct
old names in one text kept distinct. Then run the checker, the nakdan
review (`repair flags`) and a spot read.
- Cost: no API spend, and the reviewed content is kept.
- Risk: the vowel of a prefix before the name can change (וּ / בִּ rules).
  The prefix-vowel check and the nakdan flags catch those.
- Alternative: regenerate 1-100 (about $11). That gives fresh sentences
  written for the new cast, but discards this review.

Places (owner, still open). Today PLACES = לונדון, פריז, רומא, ברלין,
טוקיו, בוסטון: about 154 mentions (לונדון 50, רומא 46, פריז 22, טוקיו 20,
ברלין 10, בוסטון 6).
- (A) Keep them. No work.
- (B) **Recommended:** Israeli single-word cities, for one consistent
  world: ירושלים, חיפה, אילת, נתניה, טבריה, עכו (also clean: הרצליה,
  אשדוד, צפת, נצרת). None is in words.json or names.txt, so each needs a
  names.txt `place` line. **Avoid multi-word names**: תל אביב, באר שבע and
  רמת גן contain the forms אָבִיב #1047, שֶׁבַע #998, גַּן #867 (and
  בְּאֵר, רָמַת), and a names.txt line would drop that vocabulary.
  Substitution is the same script; cost is the same as for names.
  ירוּשָׁלַיִם adds the irregular ‑ayim pointing.

### 4. Prefix rule, option b

What it targets: a prefix whose vowel is legal for that letter but wrong
before the next letter, so the token splits and passes when it should fail:
- הָבַּיִת: an article qamats before a non-guttural.
- בִּבַּיִת: hiriq not before a shva.
- בָּשָׂר → בְּ + שָׂר: an article qamats before שׂ.

Correction: בָּשָׂר is a word-list form (#673), so the lexicon-first split
already keeps it whole. The real exposure is a wrong prefix vowel on a known
stem, or a word beyond the 5,000 forms.

Measured (prototype in scratch, not committed):
- **1-100: 0 of 4,177 tokens change** under any variant. The committed
  content contains no such error, so the rule is preventive only.
- Corpus test: 175,584 segmenter-split tokens whose parts are all forms, and
  which lexicon-first would not keep whole. The segmenter's split was used as
  the reference.
  - Literal b (article patach needs a dagesh, qamats needs א ע ר, segol
    needs ה ח ע): 2,018 disagreements. Largest groups:
    - בָּזֶה (457): pretonic qamats, a real בְּ + זֶה, and not a form.
    - לַעֲבוֹדָה, בֶּאֱלוֹהִים and similar: the prefix copies a hataf vowel;
      there is no article.
    - בַּדָבָר, לַסֶרֶט: the nakdan itself omits the article's dagesh, so
      generated text agreeing with it would fail.
  - **Refined b+**:
    - Patach is free.
    - Qamats only before א ע ר ה ח, or before ז (בָּזֶה, לָזוֹ).
    - Segol only before ה ח ע.
    - A vowel copying the next letter's hataf is allowed.
    - Hiriq (ב כ ל ו) only before a shva or before י (בִּימֵי).
    - Result: 142 disagreements (0.08%). Spot check: nearly all are
      segmenter or nakdan errors that b+ rightly refuses to split: הֶרְגֵּל
      "habit", הָמוּם "stunned", בָּגִיר "adult", בָּכֵן "well", בִּמָקוֹם.
      It still fixes הָבַּיִת and בִּבַּיִת.
- Cost:
  - About 20 lines in `_split_known` / `_prefix_vowels_ok` (it needs the
    next letter, so it is not just a table), plus tests.
  - A small exception list (pretonic qamats before ז) that may grow.
  - Patach + no dagesh (בָּבַּיִת-like typos with patach) stays uncaught,
    deliberately, because the nakdan drops that dagesh itself.
  - Hub code only. Not German/French. No content regeneration.
- Recommendation: adopt b+ in a follow-up. It does not gate the push.

### Proposed follow-ups (created at report-to-coga only if the owner agrees)

- hebrew/switch-to-the-israeli-cast: names.txt + NOT_CAST (+ PLACES if B),
  prompt examples, substitution script over 1-100, checker + nakdan review,
  word-list rebuild to confirm words.json is unchanged. Book and audio
  tickets wait for it.
- hebrew/prefix-vowel-next-letter-rule: b+ in hebrew/wordlist.py with tests.

## Owner decisions (human-owns-and-finishes, 2026-12-10)

Recorded from an orient chat with the owner (ehsmeng).

1. Entry 60 (כְּ): the owner doesn't read Hebrew well enough to judge it, so
   they defer to the agent's recommendation. Not hand-fixed before the push.
2. Nakdan flags: all 15 are kept as written. No change.
3. Places: switch to Israeli single-word cities (option B): ירושלים, חיפה,
   אילת, נתניה, טבריה, עכו.
4. Prefix rule: adopt b+ in a follow-up (hebrew/prefix-vowel-next-letter-rule).
5. Cast switch: by mechanical substitution over 1-100 (no regeneration),
   as planned in section 3.

Entry 60 fix (owner, agreed): fold the section 1 recommendation into
hebrew/switch-to-the-israeli-cast. Remove m2/m3, add a comparison sentence
such as הַסֵּפֶר הַזֶּה כְּבַיִת לִי, and check it with the nakdan there.

Push done: checker 0 problems; ../TowerOfLLM-Hebrew pushed d689aa1..6301f06,
`status -sb` shows no "ahead".

Follow-ups for report-to-coga to create: hebrew/switch-to-the-israeli-cast
(cast + Israeli places + entry 60 fix; book and audio tickets wait for it) and
hebrew/prefix-vowel-next-letter-rule (b+).

## Report (report-to-coga, 2026-12-10)

- Push verified: `git -C ../TowerOfLLM-Hebrew status -sb` shows
  `main...origin/main`, nothing ahead; HEAD 6301f06.
- Durable decisions (cast, places, substitution, b+, nakdan flags kept)
  added to the `hebrew/word-list` context.
- Follow-ups created (draft, code/with-review), requirements filled in:
  - hebrew/switch-to-the-israeli-cast: cast + Israeli places + entry 60 fix.
  - hebrew/prefix-vowel-next-letter-rule: b+ rule with tests.
- Book and audio tickets have a "Waits for hebrew/switch-to-the-israeli-cast"
  note on their blackboards.
