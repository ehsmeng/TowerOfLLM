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
