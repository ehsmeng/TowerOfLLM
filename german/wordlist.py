"""German hooks for tools/frequency.py (see its docstring for the contract)."""

from __future__ import annotations

from pathlib import Path

EXPORT_URL = "https://downloads.tatoeba.org/exports/per_language/deu/deu_sentences.tsv.bz2"

HERE = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# Spelling: pre-1996 ß after a short vowel -> ss. Tatoeba still has many old
# forms (daß ~8.6k vs dass ~40k). ß->ss can't be decided by rule (Fuß stays,
# Fluß -> Fluss), so this is an explicit list built from every ß-form in the
# corpus whose ss-spelling also occurs, minus correct modern ß words (Maße,
# Buße, Weiß, Strauß). Keys have a lowercase first letter; the token's
# initial capital is preserved.
# ---------------------------------------------------------------------------

OLD_SS = """
daß muß mußt müßt mußte mußten mußtest mußtet müßte müßten müßtest müßtet gemußt
wußte wußten wußtest wußtet wüßte wüßten wüßtest wißt gewußt bewußt bewußtsein
unbewußt bewußtlos
laß laßt läßt verläßt verlaßt entläßt hinterläßt zuläßt überläßt überlaßt verlaß
iß ißt eßt eßbar aufißt frißt vergißt vergeßt vergiß vergeßlich
faßt faßte gefaßt verfaßt befaßt angefaßt zusammengefaßt unfaßbar
paßt paßte verpaßt anpaßt aufpaßt aufgepaßt veranlaßt
küß küßt küßte küßten geküßt küßchen kuß abschiedskuß
haß haßt haßte haßten gehaßt verhaßt häßlich häßliche häßlichen
mißt vermißt vermißte vermißten mißtrauen mißtrauisch mißverständnis
mißverstanden mißbrauch mißerfolg mißstände mißfallen
schluß schlußfolgerung abschluß entschluß anschluß beschluß
fluß einfluß beeinflußt überfluß genuß schuß schoß erschoß schloß beschloß
genoß goß floß naß klitschnaß blaß paß reisepaß laufpaß paßwort anlaß
prozeß kompromiß kompaß faß nuß streß gestreßt bißchen biß riß imbißstube
gewiß gewißheit gräßlich verläßlich verdruß tschüß täßchen
eßstörung fitneßstudio obergeschoß rußland gepißt
""".split()


def _ss(w: str) -> str:
    return w.replace("ß", "ss")


MODERN = {w: _ss(w) for w in OLD_SS if "ß" in w}


# Capitals that carry no meaning: the optional letter-style "Du/Dir/Euch",
# and interjections/pronouns capitalized after a dash or inside a quote the
# tokenizer did not see as sentence start.
FOLD_LOWER = {
    "Du", "Dich", "Dir", "Dein", "Deine", "Deinen", "Deinem", "Deiner", "Deines",
    "Euch", "Euer", "Eure", "Euren", "Eurem", "Eurer",
    "Ich", "Nein", "Ja", "Danke", "Hallo", "Ach",
}


def modernize(token: str) -> str:
    if token in FOLD_LOWER:
        return token.lower()
    low = token[:1].lower() + token[1:]
    new = MODERN.get(low)
    if new is None:
        return token
    return new[:1].upper() + new[1:] if token[:1].isupper() else new


# ---------------------------------------------------------------------------
# Clitics: geht's / gibt’s -> geht + es. Other apostrophe parts ('n, hab')
# keep only the host word.
# ---------------------------------------------------------------------------

CLITICS = {"s": "es"}


def split_clitics(token: str) -> list[str]:
    if "'" not in token and "’" not in token:
        return [token]
    head, *rest = token.replace("’", "'").split("'")
    return [head] + [CLITICS[r.lower()] for r in rest if r.lower() in CLITICS]


# ---------------------------------------------------------------------------
# Exclusions: german/names.txt, one "<form> <category>" per line, # comments.
# Categories: person, place, brand, foreign, other, country.
# Countries are kept as vocabulary; the rest is excluded. Genitive -s of an
# excluded name (Toms, Marias) is excluded too -- only for capitalized forms,
# so lowercase junk like "de" does not take "des" with it.
# ---------------------------------------------------------------------------

EXCLUDED_CATEGORIES = {"person", "place", "brand", "foreign", "other"}


def _load_names() -> dict[str, str]:
    out: dict[str, str] = {}
    for n, line in enumerate((HERE / "names.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        form, cat = line.split()
        if cat not in EXCLUDED_CATEGORIES | {"country"}:
            raise ValueError(f"names.txt:{n}: unknown category '{cat}'")
        if form in out:
            raise ValueError(f"names.txt:{n}: duplicate '{form}'")
        out[form] = cat
    return out


NAMES = _load_names()
EXCLUDED = {f for f, c in NAMES.items() if c in EXCLUDED_CATEGORIES}


def is_excluded(form: str) -> bool:
    if form in EXCLUDED:
        return True
    stem = form[:-1]
    return form.endswith("s") and stem[:1].isupper() and stem in EXCLUDED


# ---------------------------------------------------------------------------
# Generation hooks for tools/generate.py (see PROMPT_DEFAULTS there): the
# German wording of its prompts, sentence cast and places.
# ---------------------------------------------------------------------------

PLACES = "Berlin, Wien, München, Paris, London, Rom"

# `person` forms that are surnames or famous people, not first names for a
# sentence's cast. Still accepted by the checker; just never suggested.
NOT_CAST = {"Einstein", "Hansen", "Holmes", "Jackson", "Jesus", "Kolumbus", "Müller",
            "Schmidt", "Shakespeare", "Smith", "Tanaka"}

PROMPT = {
    "forms_rule": 'Every inflected form, contraction (im, zum, am) and separable particle '
                  'counts as its own form: "bin" being known does not make "sind" known.',
    "case_example": ': "sie" (she/they) and "Sie" (formal you) are different forms with '
                    'different orders.',
    "clitic_rule": "- No apostrophe shortenings (geht's, hab'): write words out.",
    "homograph_example": '"die" = article and relative pronoun; "sein" = "to be" and "his"',
    "empty_meaning_example": '"der" as the article before any noun is known',
    "spelling": "reformed spelling",
    "concept_id_examples": '"verb.sein.praesens", "article.definite.fem", "word_order.v2", '
                           '"negation.nicht"',
    "ahead_case": "nouns and Sie",
    "ahead_clitic_rule": "- No digits; no apostrophe shortenings (geht's, hab').",
}


# ---------------------------------------------------------------------------
# Verb appendix hooks (tools/verbs.py; the VerbLang fields). German tables and
# prompts as used for json/verbs.json (2026-11-28); persons from the human
# review of that day. The kaikki tag mapping reads the English-Wiktionary
# German extract.
# ---------------------------------------------------------------------------

_VERB_PERSONS = {  # label -> English, display order (human review 2026-11-28)
    "ich": "I",
    "du": "you (informal, one person)",
    "er/sie/es": "he / she / it",
    "wir": "we",
    "ihr": "you (informal, several)",
    "sie/Sie": "they / you (formal)",
    "Sie": "you (formal)",
}
_VERB_TENSES = [  # id, label (same as the illustrative docs/example verbs.json)
    ("praesens", "Präsens (present)"),
    ("praeteritum", "Präteritum (simple past)"),
    ("perfekt", "Perfekt (present perfect)"),
    ("plusquamperfekt", "Plusquamperfekt (past perfect)"),
    ("futur_i", "Futur I (future)"),
    ("futur_ii", "Futur II (future perfect)"),
    ("konjunktiv_i", "Konjunktiv I (reported speech)"),
    ("konjunktiv_ii", "Konjunktiv II (would be)"),
    ("imperativ", "Imperativ (command)"),
]

_PERSON_TAGS = {("first-person", "singular"): "ich", ("second-person", "singular"): "du",
                ("third-person", "singular"): "er/sie/es", ("first-person", "plural"): "wir",
                ("second-person", "plural"): "ihr", ("third-person", "plural"): "sie/Sie"}


def verb_kaikki_cell(tags: set[str]) -> tuple[str, str] | None:
    """Map one kaikki form's tags to (tense id, person label), or None."""
    multi = "multiword-construction" in tags
    if "imperative" in tags:
        if "second-person" not in tags:
            return None
        return ("imperativ", "du" if "singular" in tags else "ihr" if "plural" in tags else None) \
            if ("singular" in tags or "plural" in tags) else None
    person = next((p for (a, b), p in _PERSON_TAGS.items() if a in tags and b in tags), None)
    if person is None or "infinitive" in tags or "participle" in tags:
        return None
    if "indicative" in tags:
        for tag, tid in (("present", "praesens"), ("preterite", "praeteritum"),
                         ("perfect", "perfekt"), ("pluperfect", "plusquamperfekt"),
                         ("future-i", "futur_i"), ("future-ii", "futur_ii")):
            if tag in tags:
                if tid in ("praesens", "praeteritum") and multi:
                    return None
                return tid, person
        return None
    if "subjunctive" in tags and not multi and not tags & {"perfect", "pluperfect", "future"}:
        if "subjunctive-i" in tags:
            return "konjunktiv_i", person
        if "subjunctive-ii" in tags:
            return "konjunktiv_ii", person
    return None


def verb_expected_cells(p: dict, verbs: dict | None = None) -> dict[str, dict[str, list[str]]]:
    """kaikki table plus a derived imperative Sie, only where kaikki has an imperative.
    Sie takes the 3rd plural present ("tun Sie", "fangen Sie an"), except sein, which
    takes Konjunktiv I ("seien Sie"); both are accepted."""
    table = {t: dict(c) for t, c in p.get("table", {}).items()}
    if not table.get("imperativ"):
        return table
    sie = []
    for f in table.get("praesens", {}).get("sie/Sie", []) + table.get("konjunktiv_i", {}).get("sie/Sie", []):
        head, *rest = f.split()
        if (v := " ".join([head, "Sie", *rest])) not in sie:
            sie.append(v)
    if sie:
        table["imperativ"]["Sie"] = sie
    return table


_VERB_SHARES = """\
You estimate how a German word form's corpus count splits between its readings.
The corpus is Tatoeba: short everyday sentences (many questions, dialogue, first
and second person). Counts are per exact token, case-sensitive.

For each form you get its count and the readings to split between: one or more
verb infinitives (the form is a form of that verb) and "other" (every non-verb
use: article, pronoun, possessive, adjective, noun, adverb, interjection, ...,
and any verb not offered). Give a share per offered reading, summing to 1.
Estimate realistically from your knowledge of German usage; a reading that is
technically possible but archaic or very rare (e.g. "einen" = "to unite",
"mal" = imperative of "malen" next to the particle "mal") gets ~0. Auxiliary
and modal uses count for the verb (e.g. "wird" in the passive or future counts
for "werden"). Give a one-line reason."""

_VERB_GEN = """\
You write conjugation tables for a German vocabulary book for English speakers.

For the given verb produce:
- `translation`: English infinitive gloss, e.g. "to be", "to have"; for a verb
  with several senses, the main one(s) in a few words.
- `present_participle`, `past_participle`.
- `tenses`, in this order, with these ids: praesens, praeteritum, perfekt,
  plusquamperfekt, futur_i, futur_ii, konjunktiv_i, konjunktiv_ii, imperativ.
  Persons for all but imperativ, in order: ich, du, er/sie/es, wir, ihr, sie/Sie.
  Imperativ persons: du, ihr, Sie. If the verb has no proper imperative (e.g.
  modal verbs), omit the imperativ tense; omit any person the verb lacks.
- Forms are standard modern German: the full phrase for compound tenses
  ("bin gewesen", "hatte gemacht", "werde gemacht haben"), the correct
  auxiliary (haben/sein) for Perfekt, Plusquamperfekt and Futur II, separable
  prefixes split off in main-clause word order ("fange an", "fing an", "habe
  angefangen"), the Konjunktiv II as the synthetic one-word form ("wäre",
  "hätte", "machte"), never "würde + infinitive". Imperativ du without -e
  where usual ("komm", "sei"), Sie as "<Konjunktiv I 3rd plural> Sie"
  ("seien Sie", "kommen Sie", "fangen Sie an"). One form per cell (the most
  common variant).
- `examples`: for every tense and person, exactly one minimal, natural German
  example sentence using exactly that form, plus its English translation.
  Short (3-8 words), everyday words, the subject pronoun of that person
  (for sie/Sie choose plural "sie" or formal "Sie"; for er/sie/es any of the
  three). Each sentence must contain every word of the form (compound tenses
  may split around other words, as German word order requires; for modal
  verbs a double infinitive like "habe kommen können" is fine). Konjunktiv I
  examples are reported speech ("Er sagt, ...") and Konjunktiv II examples are
  wishes or conditions. Vary the sentences; don't repeat the same frame across
  persons. English translations natural, not word-for-word."""

_VERB_REVIEW = """\
You review a German conjugation table and its example sentences for a book
for English speakers. Flag only real problems: a wrong or non-standard form,
wrong auxiliary, an example that does not use the form of its row, a German
sentence that is ungrammatical or unnatural, or an English translation that
is wrong. Severity "error" for wrong, "warning" for doubtful. `comment` is one
short sentence saying what to change. No issues -> empty list. Never praise.

Do not flag (these are settled decisions for this book):
- a correct form only because it is rare, bookish or archaic in speech, or
  because a Konjunktiv I form equals the indicative and speakers would switch
  to Konjunktiv II or "würde" (the table shows the standard forms);
- an auxiliary or modal use of the verb (e.g. "würde" + infinitive for
  werden, a modal with a dependent infinitive): it is a use of that form;
- "add a note": the book prints no notes on rows."""

_VERB_REPAIR = """\
You repair a German conjugation table for a vocabulary book for English
speakers. You get the verb (forms, participles, one example sentence per
tense and person) and a reviewer's issues. Act on every issue:
- If it points to a real error or a clearly unnatural sentence or translation,
  fix it: rewrite that example (German and/or English) so the problem is gone.
  Keep the rules for examples: short (3-8 words), everyday words, the subject
  pronoun of that person, every word of the row's form in the sentence
  (compound tenses may split; a modal may use the double infinitive),
  Konjunktiv I in reported speech, Konjunktiv II in wishes or conditions, and
  a natural English translation that matches the German exactly.
  Change a *form* only if it is wrong for standard modern German; the table is
  checked against Wiktionary afterwards.
- If it is not a real error (a correct but bookish form, a Konjunktiv I form
  that equals the indicative, a request to add a note, a matter of taste),
  dismiss it and leave the text unchanged.
Return only what changes, as patches to the table: one patch per changed cell
(its tense and person as in the table, with only the new form, example text
and/or English translation; leave out what stays the same), a field patch for
a changed top-level field, and one action per issue: "fixed" or "dismissed"
with a short reason. A dismissed issue needs no patch. Cells and tenses cannot
be added or removed."""


VERBS = {
    "kaikki_url": "https://kaikki.org/dictionary/German/kaikki.org-dictionary-German.jsonl",
    "persons": _VERB_PERSONS,
    "finite_persons": ["ich", "du", "er/sie/es", "wir", "ihr", "sie/Sie"],
    "imperative": "imperativ",
    "imperative_persons": ["du", "ihr", "Sie"],
    "tenses": _VERB_TENSES,
    "optional_tenses": {"imperativ"},   # e.g. modal verbs have no proper imperative
    "kaikki_cell": verb_kaikki_cell,
    "expected_cells": verb_expected_cells,
    "ersatz_infinitive": True,          # "habe kommen können" uses the form "habe gekonnt"
    "nonverb_example": "possessive 'sein'/'meine'",
    "prompts": {"shares": _VERB_SHARES, "gen": _VERB_GEN, "review": _VERB_REVIEW,
                "repair": _VERB_REPAIR},
}
