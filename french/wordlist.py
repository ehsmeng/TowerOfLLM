"""French hooks for tools/frequency.py (see its docstring for the contract).

Owner decisions (2026-12-05) behind these hooks: forms are counted in 1990
rectified spelling, elided forms fold into their full form, inversion and
imperative pronouns are split off, and compound numbers split into their parts.
"""

from __future__ import annotations

from pathlib import Path

EXPORT_URL = "https://downloads.tatoeba.org/exports/per_language/fra/fra_sentences.tsv.bz2"

HERE = Path(__file__).resolve().parent

# One-letter forms that are words. "o" and the like are not.
SHORT_WORDS = {"a", "à", "y", "ô"}

# ---------------------------------------------------------------------------
# Elision: j'ai -> je + ai. The elided word counts toward its full form.
# "l'" is le or la; its count is split between them in proportion to their
# unelided counts (SHARED, applied by tools/frequency.py after case folding).
# "s'" is si before il/ils, otherwise se. "l'on" is euphonic: the l' is dropped.
# Elided heads are returned lowercase: they are function words, never names.
# ---------------------------------------------------------------------------

ELISION = {
    "j": "je", "d": "de", "n": "ne", "qu": "que", "c": "ce", "ç": "ce",
    "m": "me", "t": "te", "s": "se", "l": "l'",
    "jusqu": "jusque", "lorsqu": "lorsque", "puisqu": "puisque", "quoiqu": "quoique",
}

SHARED = {"l'": ("le", "la")}

# Words whose apostrophe or hyphen is part of the word: never split.
WHOLE = {
    "aujourd'hui", "quelqu'un", "quelqu'une", "presqu'île", "presqu'ile", "prud'homme",
    "chef-d'œuvre", "chefs-d'œuvre", "main-d'œuvre", "hors-d'œuvre",
    "c'est-à-dire", "rendez-vous", "qu'en-dira-t-on", "m'as-tu-vu", "va-t-en-guerre",
}

# Common misspellings hyphenated throughout: split every part.
SPLIT_ALL = {"il-vous-plaît", "il-vous-plait", "il-te-plaît", "il-te-plait"}

# Pronouns split off the end of a hyphenated verb (a-t-il, donne-moi, allez-vous-en).
PRONOUNS = {
    "je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles", "ce",
    "moi", "toi", "le", "la", "les", "lui", "leur", "en", "y",
}
EUPHONIC = {"t"}  # a-t-il: dropped

# "-ci" / "-là" split off a noun (ce jour-là -> jour + là), except in the
# demonstrative pronouns, which are words of their own.
DEICTIC = {"ci", "là"}
DEMONSTRATIVES = {"celui", "celle", "ceux", "celles"}

# 1990 spelling hyphenates every compound number (vingt-et-un, deux-cents).
# A hyphenated token made only of these splits into its parts.
NUMBERS = {
    "un", "une", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf",
    "dix", "onze", "douze", "treize", "quatorze", "quinze", "seize", "vingt", "vingts",
    "trente", "quarante", "cinquante", "soixante", "septante", "huitante", "octante",
    "nonante", "cent", "cents", "mille", "million", "millions", "milliard", "milliards", "et",
}


def _elide(head: str, rest: str) -> list[str]:
    h = head.lower()
    if h == "s" and rest.lower().split("-")[0] in ("il", "ils"):
        return ["si"]
    if h == "l" and rest.lower() == "on":
        return []
    return [ELISION[h]]


def _is_pronoun(part: str) -> bool:
    """A trailing pronoun, also in elided form (va-t'en, donne-m'en)."""
    p = part.lower()
    if p in PRONOUNS or p in EUPHONIC:
        return True
    if "'" in p:
        head, rest = p.split("'", 1)
        return head in ("m", "t", "l") and rest in PRONOUNS
    return False


def _pronoun_parts(part: str) -> list[str]:
    p = part.lower()
    if p in EUPHONIC:
        return []
    if "'" in p:
        head, rest = p.split("'", 1)
        return _elide(head, rest) + [rest]
    return [part]


def split_clitics(token: str) -> list[str]:
    tok = token.replace("’", "'")
    low = tok.lower()
    if low in WHOLE:
        return [tok]
    if "'" in tok:
        head, rest = tok.split("'", 1)
        if head.lower() in ELISION and rest:
            return _elide(head, rest) + split_clitics(rest)
        if "-" not in tok:
            return [tok]
    if "-" not in tok:
        return [tok]
    parts = tok.split("-")
    if low in SPLIT_ALL or all(p.lower() in NUMBERS for p in parts):
        return parts
    tail: list[str] = []
    while len(parts) > 1 and _is_pronoun(parts[-1]):
        tail = _pronoun_parts(parts.pop()) + tail
    if (len(parts) > 1 and parts[-1].lower() in DEICTIC
            and parts[-2].lower() not in DEMONSTRATIVES):
        tail = [parts.pop()] + tail
    return ["-".join(parts)] + tail


# ---------------------------------------------------------------------------
# Spelling: traditional -> 1990 rectified spelling (rectifications
# orthographiques), so both spellings count as one form. french/spelling.txt
# is an explicit reviewed list of "<traditional> <rectified>" pairs. It was
# built from every corpus form (count >= 2, after splitting) that the
# Dicollecte/Grammalecte hunspell dictionary "classique" v7.7 accepts and the
# "réforme 1990" v7.7 dictionary rejects (MPL 2.0; Debian packages
# hunspell-fr-classical / hunspell-fr-revised 1:7.7-1), paired with a
# rule-generated rectified candidate the 1990 dictionary accepts, then checked
# by hand. Keys have a lowercase first letter; the token's capital is kept.
# Following that reference, the circumflex stays only on the masculine
# singular of sûr / mûr (sûre -> sure, sûrement -> surement), on dû, crû,
# jeûne, and on passé simple / subjunctive forms (fût, eût, fîmes).
# ---------------------------------------------------------------------------


def _load_spelling() -> dict[str, str]:
    out: dict[str, str] = {}
    for n, line in enumerate((HERE / "spelling.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        old, new = line.split()
        if old in out:
            raise ValueError(f"spelling.txt:{n}: duplicate '{old}'")
        out[old] = new
    return out


MODERN = _load_spelling()


# Capitals that carry no meaning: pronouns/articles capitalized after a
# boundary the tokenizer did not see as sentence start, and common nouns
# capitalized as titles or proper uses (Monsieur, la Terre, Internet, le
# Président). Dieu stays capitalized: it is the usual form, not a title.
FOLD_LOWER = {
    "Je", "Il", "A", "La", "Le",
    "Monsieur", "Madame", "Papa", "Père", "Homme", "Histoire", "Guerre", "Président",
    "État", "États", "Premier", "Coupe", "Seigneur", "Union", "République", "Nations",
    "Nord", "Sud", "Ouest", "Terre", "Lune", "Soleil", "Internet",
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
# Exclusions: french/names.txt, one "<form> <category>" per line, # comments.
# Categories: person, place, brand, foreign, other, country. Countries are kept
# as vocabulary; the rest is excluded. (French has no genitive -s.)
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
    return form in EXCLUDED


# ---------------------------------------------------------------------------
# Checker hooks (tools/checker.py). Course sentences must be written in 1990
# spelling: a token modernize would respell is a violation, not silently
# accepted. check_text adds the elision rule the token checks can't see.
# ---------------------------------------------------------------------------

import re  # noqa: E402

STRICT_SPELLING = True

# Words that must elide before a vowel or mute h (je ai -> j'ai, le homme ->
# l'homme). Every h-initial form in words.json (5,000) was classified by hand;
# these have h aspiré (le héros, je hais) and take no elision. A new h-form
# not listed here is treated as mute h: add it if it is aspirated.
H_ASPIRE = {
    "haut", "haute", "hauts", "hautes", "hauteur", "huit", "hors", "honte", "hasard",
    "héros", "haine", "hein", "hongrois", "hé", "haricots", "hache", "hais", "hait",
    "heurté", "hâte", "hélas",
}
_ELIDING = "je|me|te|se|le|la|de|ne|que|ce|jusque|lorsque|puisque|quoique"
_VOWEL = "aàâäæeéèêëiîïoôöœuùûü"
# Not preceded by a letter, apostrophe or hyphen (donne-le à Marie, est-ce à toi).
_MISSING_ELISION = re.compile(
    rf"(?<![\w'’-])({_ELIDING})\s+([{_VOWEL}h][\w'’-]*|y\b)", re.IGNORECASE)
_SI_IL = re.compile(r"(?<![\w'’-])(si)\s+(ils?)\b", re.IGNORECASE)
# Vowel-initial words that don't take elision (le onze, le oui).
NO_ELISION_BEFORE = {"onze", "onzième", "oui", "ouistiti", "ouate"}


def check_text(text: str) -> list[tuple[str, str]]:
    out = []
    for m in _MISSING_ELISION.finditer(text):
        nxt = m.group(2)
        if nxt.lower() in NO_ELISION_BEFORE or nxt.lower() in H_ASPIRE:
            continue
        out.append((f"{m.group(1)} {nxt}", f"missing elision (write {m.group(1)[:-1]}'{nxt})"))
    for m in _SI_IL.finditer(text):
        out.append((f"{m.group(1)} {m.group(2)}", f"missing elision (write {m.group(1)[0]}'{m.group(2)})"))
    return out


# ---------------------------------------------------------------------------
# Generation hooks (tools/generate.py; keys in its PROMPT_DEFAULTS).
# normalize_text fixes typography in every generated sentence, so the model
# need not: straight apostrophes, one plain space before ? ! : ; and inside
# « » (owner, 2026-12-06: plain space in the data; the PDF makes it non-breaking).
# ---------------------------------------------------------------------------


def normalize_text(text: str) -> str:
    t = text.replace("’", "'")
    t = re.sub(r"[ \t  ]*([?!:;]+)", r" \1", t)
    t = re.sub(r"«[ \t  ]*", "« ", t)
    t = re.sub(r"[ \t  ]*»", " »", t)
    return t.strip()


# Book typography (tools.pdf): the data keeps a plain space before ? ! : ; and
# inside « » (normalize_text above); in print these must not break. Owner,
# 2026-12-06: narrow no-break space before ? ! ; and a no-break space before :
# and inside « ».
_NARROW, _NBSP = "\u202f", "\u00a0"
_SPACE_NARROW = re.compile(r" (?=[?!;])")


def typeset_text(text: str) -> str:
    text = _SPACE_NARROW.sub(_NARROW, text)
    return text.replace(" :", _NBSP + ":").replace("« ", "«" + _NBSP).replace(" »", _NBSP + "»")


PLACES = "Paris, Londres, Rome, Berlin, Tokyo, Moscou"

# `person` forms that are surnames or famous people, not a sentence's cast.
NOT_CAST = {"Brown", "César", "Colomb", "Énée", "Hitler", "Jackson", "Jésus", "Jones",
            "Lagarde", "Poutine", "Shakespeare", "Smith", "Trump", "Vladimir"}

PROMPT = {
    "forms_rule": (
        'Every inflected form and every contraction (au, du, aux, des) counts as its '
        'own form: "suis" being known does not make "sont" known. An elided word counts '
        'as its full form: "j\'ai" uses je + ai, "c\'est" ce + est, "qu\'il" que + il, '
        '"n\'est" ne + est, "s\'il" si + il; "l\'" is known once "le" or "la" is. A '
        'sentence for the entry "le" or "la" must contain that full word, not only "l\'".'),
    "case_example": (
        '. French capitalizes only sentence starts and names: mid-sentence write '
        'monsieur, madame, days, months and languages in lowercase.'),
    "clitic_rule": (
        "- Elision is obligatory, as in standard French: j'ai, l'homme, c'est, qu'il, "
        "n'est, d'accord, jusqu'à, s'il (never \"je ai\", \"le homme\", \"si il\"). Never "
        "write the euphonic \"l'on\" (write \"on\") and no spoken shortenings (t'es, "
        "t'as, j'sais, y a)."),
    "homograph_example": '"la" = article and object pronoun; "son" = "his/her" and "sound"',
    "empty_meaning_example": '"le" as the article before any noun is known',
    "spelling": "1990 rectified spelling",
    "concept_id_examples": ('"verb.etre.present", "article.definite", "elision", '
                            '"negation.ne_pas", "question.est_ce_que"'),
    "extra_rules": """
FRENCH RULES:
- Spelling: the 1990 rectified spelling (rectifications orthographiques), as \
the allowed forms are spelled: no circumflex on i and u (connait, parait, \
plait, diner, ile, boite, gout, coute, sure), except sûr and mûr (masculine \
singular), dû, crû, jeûne, and passé simple / imperfect subjunctive forms \
(fût, eût). If a form is not in the allowed list in that spelling, don't use it.
- Numbers as words, hyphenated throughout in the 1990 way: vingt-et-un, \
trente-deux, deux-cents. Each part must be a known form.
- Negation always keeps ne / n' (Je ne sais pas), never the spoken drop.
- Questions: rising intonation (Tu es là ?) and est-ce que are the everyday \
forms; use inversion (Où est-il ? A-t-il faim ?) where it is natural, with \
hyphens and the -t- where needed.
- Register: standard, neutral French. Use tu between friends and family, \
vous for polite address and for several people; make the translation show \
which (e.g. "you (formal)") when it matters.
- Typography: straight apostrophe ', and a space before ? ! : ; and inside « ».
""",
    "review_rules": """
House style (deliberate; do not flag): the 1990 rectified spelling (connait, \
plait, diner, ile, gout; but sûr, dû, and passé simple forms keep the \
circumflex), numbers hyphenated throughout (vingt-et-un, deux-cents), a \
space before ? ! : ; and inside « », and "on" instead of "l'on". Do flag \
missing elision, a dropped "ne", and contractions that are not made \
("de le livre" -> "du livre").
""",
    "ahead_case": "only names",
    "ahead_clitic_rule": (
        "- No digits. Elide as usual (j'ai, l'homme, qu'il, s'il): an elided word counts "
        "as its full form, and \"l'\" as le / la. Never \"l'on\"; always keep ne."),
}


# ---------------------------------------------------------------------------
# Verb appendix hooks (tools/verbs.py; the VerbLang fields). Owner decisions
# 2026-12-06: tenses and persons below; the form column is the bare verb form
# (like German) except that the je-row shows elision (j'ai, j'étais allé(e))
# and subjonctif présent cells carry que + pronoun (que je sois, qu'il soit).
# Compound tenses with être show the participle's agreement as (e)/(e)s/(e)(s).
# Passé simple forms keep the traditional spelling (nous fûmes); every other
# form and every example sentence is in the 1990 rectified spelling.
# ---------------------------------------------------------------------------

import unicodedata  # noqa: E402

_VERB_PERSONS = {
    "je": "I",
    "tu": "you (informal, one person)",
    "il/elle/on": "he / she / it / one",
    "nous": "we",
    "vous": "you (formal or several)",
    "ils/elles": "they",
}
_FINITE = ["je", "tu", "il/elle/on", "nous", "vous", "ils/elles"]
_VERB_TENSES = [
    ("present", "Présent (present)"),
    ("imparfait", "Imparfait (imperfect)"),
    ("passe_compose", "Passé composé (perfect)"),
    ("plus_que_parfait", "Plus-que-parfait (past perfect)"),
    ("passe_simple", "Passé simple (simple past, written)"),
    ("futur_simple", "Futur simple (future)"),
    ("futur_anterieur", "Futur antérieur (future perfect)"),
    ("conditionnel_present", "Conditionnel présent (conditional)"),
    ("subjonctif_present", "Subjonctif présent (present subjunctive)"),
    ("imperatif", "Impératif (command)"),
]
# compound tense -> the auxiliary's simple tense
_COMPOUND = {"passe_compose": "present", "plus_que_parfait": "imparfait",
             "futur_anterieur": "futur_simple"}
_PERSON_TAGS = {("first-person", "singular"): "je", ("second-person", "singular"): "tu",
                ("third-person", "singular"): "il/elle/on", ("first-person", "plural"): "nous",
                ("second-person", "plural"): "vous", ("third-person", "plural"): "ils/elles"}
_IMPERATIVE_TAGS = {("second-person", "singular"): "tu", ("first-person", "plural"): "nous",
                    ("second-person", "plural"): "vous"}
_VERB_WORD = re.compile(r"^[^\W\d_]+$")
# "present indicative of être + past participle"; a verb with both auxiliaries
# (passer) has "present indicative of avoir" and a bare "être + past participle".
_AUX = re.compile(r"(?:\bof |^)(?:s'en |se |s')?(être|avoir)(?: \+ past participle|$)")


def _verb_cell(tags: set[str]) -> tuple[str, str] | None:
    """A simple-tense kaikki form's (tense id, person), or None."""
    if tags & {"multiword-construction", "participle", "infinitive"}:
        return None
    if "imperative" in tags:
        p = next((p for (a, b), p in _IMPERATIVE_TAGS.items() if a in tags and b in tags), None)
        return ("imperatif", p) if p else None
    person = next((p for (a, b), p in _PERSON_TAGS.items() if a in tags and b in tags), None)
    if person is None:
        return None
    if "subjunctive" in tags:
        return ("subjonctif_present", person) if "present" in tags and "imperfect" not in tags else None
    if "conditional" in tags:
        return ("conditionnel_present", person) if "perfect" not in tags else None
    if "indicative" in tags:
        if "historic" in tags:
            return "passe_simple", person
        if "imperfect" in tags:
            return "imparfait", person
        if "future" in tags:
            return "futur_simple", person
        if "present" in tags:
            return "present", person
    return None


def _compound_tense(tags: set[str]) -> str | None:
    if "indicative" not in tags:
        return None
    if {"perfect", "present"} <= tags:
        return "passe_compose"
    if "pluperfect" in tags:
        return "plus_que_parfait"
    if {"future", "perfect"} <= tags:
        return "futur_anterieur"
    return None


def _agreed(pp: str) -> list[str]:
    """Inflected past participles: allé -> allée, allés, allées (pris -> prise, prises)."""
    if pp.endswith("s"):
        return [pp + "e", pp + "es"]
    return [pp + "e", pp + "s", pp + "es"]


def verb_paradigm(word: str, forms: list[dict]) -> dict:
    """The verb's own conjugation table from a kaikki record. Pronominal and
    "s'en" sub-tables (me suis, s'en faut) are skipped: a table belongs to the
    infinitive that opens it. "-" marks a person the verb lacks (falloir).
    Compound tenses give only their auxiliary ("aux"). Agreed past participles
    (allée, faits) are added to the forms that may count for the verb."""
    single: set[str] = set()
    table: dict[str, dict[str, list[str]]] = {}
    parts: dict[str, list[str]] = {}
    aux: dict[str, list[str]] = {}
    dash: dict[str, list[str]] = {}
    active = True
    for f in forms:
        form, tags = unicodedata.normalize("NFC", (f.get("form") or "").strip()), set(f.get("tags") or [])
        if not form or tags & {"table-tags", "inflection-template", "romanization", "alternative"}:
            continue
        if "infinitive" in tags and "multiword-construction" not in tags:
            active = form == word
            continue
        if not active:
            continue
        if "multiword-construction" in tags:
            m, tid = _AUX.search(form), _compound_tense(tags)
            if m and tid and "participle" not in tags and m.group(1) not in aux.setdefault(tid, []):
                aux[tid].append(m.group(1))
            continue
        if "participle" in tags:
            kind = "present" if "present" in tags else "past" if "past" in tags else None
            if kind and _VERB_WORD.match(form) and form not in parts.setdefault(kind, []):
                parts[kind].append(form)
                single.add(form)
            continue
        cell = _verb_cell(tags)
        if form == "-":
            if cell:
                dash.setdefault(cell[0], []).append(cell[1])
            continue
        if _VERB_WORD.match(form):
            single.add(form)
        if cell:
            variants = table.setdefault(cell[0], {}).setdefault(cell[1], [])
            if form not in variants:
                variants.append(form)
    for pp in parts.get("past", []):
        single.update(_agreed(pp))
    single |= {modernize(w) for w in single}        # words.json counts 1990 spellings (connait)
    absent = {t: [p for p in ps if p not in table.get(t, {})] for t, ps in dash.items()}
    return {"forms": sorted(single), "table": table, "participles": parts, "aux": aux,
            "absent": {t: ps for t, ps in absent.items() if ps}}


def verb_keep(rec: dict, p: dict) -> bool:
    """Index only real verbs with their own conjugation table: not form-of pages
    without a table (soit, dit), not archaic or alternative spellings (estre),
    not pronominal headwords (s'en faire, se passer: their forms are the verb's)."""
    word = rec.get("word", "")
    if " " in word or "'" in word or not p["table"]:
        return False
    senses = rec.get("senses") or []
    return not senses or not all(s.get("alt_of") or "alt-of" in (s.get("tags") or []) for s in senses)


def verb_entry_base(base: str) -> str:
    """A pronominal entry base counts for its verb: se passer -> passer, s'appeler -> appeler."""
    return re.sub(r"^(?:se |s')", "", base)


def _spelled(form: str) -> list[str]:
    """kaikki may spell a form the old way (connaît): accept its 1990 respelling too."""
    new = " ".join(modernize(w) for w in form.split())
    return [form] if new == form else [form, new]


_AGREEMENT = {"je": "(e)", "tu": "(e)", "il/elle/on": "(e)", "nous": "(e)s", "vous": "(e)(s)",
              "ils/elles": "(e)s"}


def verb_expected_cells(p: dict, verbs: dict) -> dict[str, dict[str, list[str]]]:
    """Simple tenses from kaikki (plus 1990 respellings, not for the passé simple);
    compound tenses built from kaikki's auxiliary (avoir / être) and the past participle,
    with the (e)/(e)s/(e)(s) agreement for être. Cells are bare forms (see verb_cell_key)."""
    out: dict[str, dict[str, list[str]]] = {}
    for t, cells in p.get("table", {}).items():
        out[t] = {pers: [x for v in vs for x in (_spelled(v) if t != "passe_simple" else [v])]
                  for pers, vs in cells.items()}
    pps = p.get("participles", {}).get("past", [])
    for t, auxes in p.get("aux", {}).items():
        for a in [auxes] if isinstance(auxes, str) else auxes:     # passer: avoir and être
            aux_table = verbs.get(a, {}).get("table", {}).get(_COMPOUND[t], {})
            for pers, avs in aux_table.items():
                if pers in p.get("absent", {}).get(t, []) or pers in p.get("absent", {}).get(_COMPOUND[t], []):
                    continue
                agree = _AGREEMENT[pers] if a == "être" else ""
                out.setdefault(t, {}).setdefault(pers, []).extend(
                    f"{av} {pp}{agree}" for av in avs for pp in pps)
    return out


_SUBJ_PRONOUN = {"je": "je", "tu": "tu", "il/elle/on": "il", "nous": "nous", "vous": "vous",
                 "ils/elles": "ils"}


def _elides(word: str) -> bool:
    w = word.lower()
    return bool(w) and (w[0] in _VOWEL or (w[0] == "h" and w.split()[0] not in H_ASPIRE))


def verb_cell(tense: str, person: str, bare: str) -> str:
    """The form column's spelling of a bare form: je elides (j'ai), the subjonctif
    takes que + pronoun (que je sois, qu'il soit, que j'aie)."""
    if tense == "subjonctif_present":
        pron = _SUBJ_PRONOUN[person]
        s = f"j'{bare}" if pron == "je" and _elides(bare) else f"{pron} {bare}"
        return f"qu'{s}" if _elides(s) else f"que {s}"
    if person == "je" and _elides(bare):
        return f"j'{bare}"
    return bare


_CELL_PREFIX = re.compile(r"^(?:(?:que |qu')(?:je |j'|tu |il |ils |nous |vous )|j')")


def verb_cell_key(tense: str, person: str, form: str) -> str:
    """The bare form kaikki lists: strip "j'" and "que je" / "qu'il"."""
    return _CELL_PREFIX.sub("", form.strip())


def _alternatives(word: str) -> set[str]:
    """allé(e)(s) -> {allé, allée, allés, allées}."""
    out = {""}
    for part in re.split(r"(\([^)]*\))", word):
        if part.startswith("("):
            out = {o + x for o in out for x in ("", part[1:-1])}
        else:
            out = {o + part for o in out}
    return out


_SUBJECTS = {"que", "qu", "j", "je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles"}


def verb_form_words(form: str) -> list[set[str]]:
    """Verb words an example must contain: the form without que and subject pronouns;
    an agreement notation allows every agreed participle."""
    out = []
    for piece in form.lower().split():
        for w in re.split(r"'", piece):
            if w and w not in _SUBJECTS:
                out.append(_alternatives(w))
    return out


def verb_text_tokens(text: str) -> list[str]:
    """Lowercase words, split at apostrophes and hyphens (Est-elle allée ? A-t-il ?)."""
    return [w for t in re.findall(r"[^\W\d_]+(?:-[^\W\d_]+)*", text.lower()) for w in t.split("-")]


_PRONOUN_HEADS = {"je", "tu", "il", "elle", "on", "nous", "vous", "ils", "elles"}


def verb_check_forms(g) -> list[str]:
    """Form column: verb_cell's presentation; 1990 spelling except the passé simple."""
    errs = []
    for t in g.tenses:
        for f in t.forms:
            bare = verb_cell_key(t.tense, f.person, f.form)
            if (head := bare.split(" ", 1))[0] in _PRONOUN_HEADS and len(head) == 2:
                bare = head[1]                       # "je vais": the pronoun goes
            if f.form != (want := verb_cell(t.tense, f.person, bare)):
                errs.append(f"{t.tense}.{f.person}: write the form as '{want}', not '{f.form}' "
                            "(no subject pronoun; je elides to j'; subjonctif with que + pronoun)")
            if t.tense != "passe_simple":
                for w in re.findall(r"[^\W\d_]+", bare):
                    if modernize(w) != w:
                        errs.append(f"{t.tense}.{f.person}: '{w}' is old spelling (1990: '{modernize(w)}')")
    for kind, pp in (("present", g.present_participle), ("past", g.past_participle)):
        if modernize(pp) != pp:
            errs.append(f"participle.{kind}: '{pp}' is old spelling (1990: '{modernize(pp)}')")
    return errs


_L_ON = re.compile(r"(?<![\w'])l'on\b", re.IGNORECASE)


def verb_check_example(text: str, form: str, tense: str) -> list[str]:
    """French course rules for an example sentence: no digits, elision, no "l'on",
    1990 spelling (a passé simple form may keep its circumflex)."""
    errs = []
    if re.search(r"\d", text):
        errs.append(f"'{text}': digits (write numbers as words)")
    errs += [f"'{text}': {why}" for _, why in check_text(text)]
    if _L_ON.search(text):
        errs.append(f"'{text}': write \"on\", not \"l'on\"")
    own = {w for alts in verb_form_words(form) for w in alts} if tense == "passe_simple" else set()
    for w in re.findall(r"[^\W\d_]+", text):
        if w.lower() in own:
            continue
        if (new := modernize(w)).lower() != w.lower():
            errs.append(f"'{text}': old spelling '{w}' (1990: '{new}')")
    return errs


_VERB_SHARES = """\
You estimate how a French word form's corpus count splits between its readings.
The corpus is Tatoeba: short everyday sentences (many questions, dialogue, first
and second person). Counts are per exact token, case-sensitive; elided forms
were counted as their full form (j'ai -> je + ai).

For each form you get its count and the readings to split between: one or more
verb infinitives (the form is a form of that verb, including its past
participle in any agreement) and "other" (every non-verb use: noun, adjective,
adverb, preposition, pronoun, interjection, ..., and any verb not offered).
Give a share per offered reading, summing to 1. Estimate realistically from
your knowledge of French usage; a reading that is technically possible but
rare gets ~0 (e.g. "est" = the noun "east" next to être). Auxiliary uses count
for the verb ("a" in "il a mangé" counts for avoir, "va" in "il va partir" for
aller). Give a one-line reason."""

_VERB_GEN = """\
You write conjugation tables for a French vocabulary book for English speakers.

For the given verb produce:
- `translation`: English infinitive gloss, e.g. "to be", "to have"; for a verb
  with several senses, the main one(s) in a few words.
- `present_participle` ("étant"), `past_participle` (masculine singular: "été",
  "allé").
- `tenses`, in this order, with these ids: present, imparfait, passe_compose,
  plus_que_parfait, passe_simple, futur_simple, futur_anterieur,
  conditionnel_present, subjonctif_present, imperatif. Persons for all but
  imperatif, in order: je, tu, il/elle/on, nous, vous, ils/elles. Imperatif
  persons: tu, nous, vous. If the verb has no imperative (e.g. falloir), omit
  the imperatif tense; omit any person the verb lacks (an impersonal verb
  like falloir has only il/elle/on).
- Forms are standard modern French, written WITHOUT the subject pronoun
  ("suis", "es", "est", "sommes"), with two exceptions:
  - the je form is elided before a vowel or mute h and then written with
    "j'": "j'ai", "j'étais", "j'ai été", "j'aurai eu" (but "suis", "serai");
  - subjonctif_present forms are written with que and the pronoun: "que je
    sois", "que tu sois", "qu'il soit", "que nous soyons", "que vous soyez",
    "qu'ils soient", "que j'aie".
  Compound tenses (passe_compose, plus_que_parfait, futur_anterieur) give the
  full phrase with the correct auxiliary, avoir or être: "ai eu", "avais fait",
  "suis allé(e)". With être, show the participle's agreement: je, tu and
  il/elle/on "allé(e)", nous and ils/elles "allé(e)s", vous "allé(e)(s)".
  With avoir the participle stays unchanged ("ai fait"). Imperatif: "sois",
  "soyons", "soyez"; "va", "allons", "allez". One form per cell, the most
  common variant ("peux", not "puis").
- Spelling: the 1990 rectified spelling (rectifications orthographiques): no
  circumflex on i and u (connait, parait, plait, diner, boite, gout, coute),
  except sûr and mûr (masculine singular), dû, crû, jeûne. Passé simple forms
  keep the traditional spelling ("nous fûmes", "vous fûtes", "nous fîmes",
  "vous fîtes").
- `examples`: for every tense and person, exactly one minimal, natural French
  example sentence using exactly that form, plus its English translation.
  Short (3-8 words), everyday words, with the subject of that person (for
  il/elle/on any of il, elle, on or a noun; for ils/elles either; for vous
  formal or several people, and let the English show which, e.g. "you (all)",
  when it matters). Each sentence must contain every verb word of the form
  (compound tenses may split around ne ... pas or an adverb; inversion is
  fine: "Est-elle partie ?"). With être the participle agrees with the
  sentence's actual subject ("Elle est allée à Paris.", "Nous sommes
  arrivés."). Subjonctif examples contain que + subject + form ("Il faut que
  je sois là."); conditionnel examples are polite requests, wishes or
  conditions; passé simple examples are short written-narrative sentences
  ("Il fut roi pendant dix ans."). Vary the sentences; don't repeat the same
  frame across persons. English translations natural, not word-for-word.
- Rules for every sentence: the 1990 spelling (as above), numbers as words,
  never digits (vingt-et-un, deux-cents: hyphenated throughout); obligatory
  elision (j'ai, l'homme, c'est, qu'il, n'est, s'il); negation always keeps
  ne / n'; no "l'on" (write "on") and no spoken shortenings (t'es, t'as, y a);
  straight apostrophe ' and a space before ? ! : ;."""

_VERB_REVIEW = """\
You review a French conjugation table and its example sentences for a book
for English speakers. Flag only real problems: a wrong or non-standard form,
wrong auxiliary (avoir/être), wrong participle agreement in an example, an
example that does not use the form of its row, a French sentence that is
ungrammatical or unnatural (including missing elision, a dropped "ne", or a
contraction not made: "de le" -> "du"), or an English translation that is
wrong. Severity "error" for wrong, "warning" for doubtful. `comment` is one
short sentence saying what to change. No issues -> empty list. Never praise.

Do not flag (these are settled decisions for this book):
- a correct form only because it is rare, bookish or literary in speech (the
  passé simple is in the table on purpose, with written-narrative examples);
- the table layout: forms without the subject pronoun, the je form elided
  ("j'ai"), subjonctif cells with que + pronoun ("que je sois", "qu'il
  soit"), and the agreement notation "allé(e)", "allé(e)s", "allé(e)(s)";
- the 1990 rectified spelling (connait, plait, diner, gout; but sûr, dû) and
  the traditional circumflex in passé simple forms ("nous fûmes");
- numbers written as words and hyphenated throughout (vingt-et-un), a space
  before ? ! : ;, "on" instead of "l'on";
- an auxiliary use of the verb (avoir or être in a compound tense, aller +
  infinitive, a modal with a dependent infinitive): it is a use of that form;
- "add a note": the book prints no notes on rows."""

_VERB_REPAIR = """\
You repair a French conjugation table for a vocabulary book for English
speakers. You get the verb (forms, participles, one example sentence per
tense and person) and a reviewer's issues. Act on every issue:
- If it points to a real error or a clearly unnatural sentence or translation,
  fix it: rewrite that example (French and/or English) so the problem is gone.
  Keep the rules for examples: short (3-8 words), everyday words, the subject
  of that person, every verb word of the row's form in the sentence (compound
  tenses may split around ne ... pas; inversion is fine), participle agreement
  with the actual subject after être, subjonctif after que, the 1990 spelling
  (passé simple forms keep their circumflex), numbers as words, obligatory
  elision, ne always kept, no "l'on", and a natural English translation that
  matches the French exactly.
  Change a *form* only if it is wrong for standard modern French; the table is
  checked against Wiktionary afterwards. Keep the form column's layout: no
  subject pronoun, except "j'" for an elided je and que + pronoun in the
  subjonctif ("que je sois", "qu'il soit"); être agreement as "allé(e)",
  "allé(e)s", "allé(e)(s)".
- If it is not a real error (a correct but literary form, the table layout,
  the 1990 spelling, a request to add a note, a matter of taste), dismiss it
  and leave the text unchanged.
Return only what changes, as patches to the table: one patch per changed cell
(its tense and person as in the table, with only the new form, example text
and/or English translation; leave out what stays the same), a field patch for
a changed top-level field, and one action per issue: "fixed" or "dismissed"
with a short reason. A dismissed issue needs no patch. Cells and tenses cannot
be added or removed."""

VERBS = {
    "kaikki_url": "https://kaikki.org/dictionary/French/kaikki.org-dictionary-French.jsonl",
    "persons": _VERB_PERSONS,
    "finite_persons": _FINITE,
    "imperative": "imperatif",
    "imperative_persons": ["tu", "nous", "vous"],
    "tenses": _VERB_TENSES,
    "optional_tenses": {"imperatif"},           # falloir has no imperative
    "paradigm": verb_paradigm,
    "expected_cells": verb_expected_cells,
    "cell_key": verb_cell_key,
    "form_words": verb_form_words,
    "text_tokens": verb_text_tokens,
    "check_forms": verb_check_forms,
    "check_example": verb_check_example,
    "normalize_text": normalize_text,
    "entry_kaikki_readings": True,               # suis = être (entry) or suivre (kaikki)
    "headword": modernize,                       # kaikki "connaître" -> entries' "connaitre"
    "keep_verb": verb_keep,
    "entry_base": verb_entry_base,
    "nonverb_example": "'est' = east, 'été' = summer, 'fait' = fact",
    "prompts": {"shares": _VERB_SHARES, "gen": _VERB_GEN, "review": _VERB_REVIEW,
                "repair": _VERB_REPAIR},
    "notes": (
        "Form column (owner, 2026-12-06): the bare verb form without subject pronoun, except "
        "that je elides before a vowel or mute h (j'ai, j'étais allé(e)) and subjonctif présent "
        "forms carry que + pronoun (que je sois, qu'il soit, que j'aie); compound tenses with "
        "être show the participle's agreement as allé(e), allé(e)s (nous, ils/elles), "
        "allé(e)(s) (vous). Passé simple forms keep the traditional spelling (nous fûmes); "
        "all other forms and every example use the 1990 rectified spelling. Elided words "
        "(j', n', the shared l') are not verb forms and count for nothing. kaikki gives "
        "compound tenses only as 'auxiliary + past participle', so they are checked against "
        "the auxiliary's table and the participle."),
}
