"""Spanish hooks for tools/frequency.py (see its docstring for the contract) and,
in the last section, for the course content: tools.checker, tools.generate, tools.repair.

Owner decisions (2026-12-14/15) behind these hooks: the course teaches Peninsular
Spanish, and attached pronouns stay whole (dámelo, decirte and hacerlo are
forms of their own). `al` and `del` are whole forms too, so nothing is split.
"""

from __future__ import annotations

from pathlib import Path

EXPORT_URL = "https://downloads.tatoeba.org/exports/per_language/spa/spa_sentences.tsv.bz2"

HERE = Path(__file__).resolve().parent

# The book (tools/pdf.py), owner decisions 2026-12-15: ñ is a letter after n in
# the indexes (antes, año), and no word in a sentence is split at a line end.
INDEX_LETTERS = {"ñ": "n"}
HYPHENATE = False

# One-letter forms that are words; "e" and "u" are "y" and "o" before i- / o-.
SHORT_WORDS = {"a", "e", "o", "u", "y"}


def split_clitics(token: str) -> list[str]:
    return [token.replace("’", "'")]


# ---------------------------------------------------------------------------
# Spelling: variant -> the spelling the course counts and teaches. The RAE's
# 2010 Ortografía writes solo, the demonstrative pronouns, guion and truhan
# without an accent, and "o" without one between digits. fué, vió, dió, tí and
# váis were never right or lost their accent in 1959. Where both spellings are
# valid, the one usual in Spain counts (vídeo, fútbol, periodo).
# Pairs whose two spellings are different words (tu/tú, si/sí, aun/aún,
# cual/cuál) are never merged. A missing accent there cannot be told from the
# other word and stays miscounted, a small share of the frequent pairs.
# Keys are lowercase; a token's capital is kept.
# ---------------------------------------------------------------------------

MODERN = {
    "sólo": "solo",
    "éste": "este", "ésta": "esta", "éstos": "estos", "éstas": "estas",
    "ése": "ese", "ésa": "esa", "ésos": "esos", "ésas": "esas",
    "aquél": "aquel", "aquélla": "aquella", "aquéllos": "aquellos", "aquéllas": "aquellas",
    "guión": "guion", "truhán": "truhan", "ó": "o",
    "fué": "fue", "fuí": "fui", "vió": "vio", "dió": "dio", "tí": "ti", "váis": "vais",
    "mas": "más",       # nearly always a misspelling here; literary "mas" (but) is rare
    "video": "vídeo", "videos": "vídeos", "futbol": "fútbol", "período": "periodo",
    "períodos": "periodos",
    "navidad": "Navidad",
}

# Capitals that carry no meaning: words capitalized after a boundary the
# tokenizer did not see as sentence start, and common nouns capitalized as
# titles or in names (Estados Unidos, la Tierra, Internet, el Papa). Dios,
# Navidad and Biblia stay capitalized: that is their usual form.
FOLD_LOWER = {
    "A", "De", "El", "Él", "En", "Es", "Este", "La", "Las", "Lo", "Los", "No", "Qué", "Que", "Y", "Yo", "Ay",
    "Estados", "Unidos", "Unidas", "Reino", "Unido", "Unión", "Europea", "Naciones", "República",
    "Estado", "Gobierno", "Presidente", "Ministro", "Policía", "Universidad", "Iglesia", "Imperio",
    "Tierra", "Luna", "Sol", "Mundo", "Norte", "Sur", "Río", "Mar", "Monte", "Torre", "Ciudad", "Países",
    "Guerra", "Mundial", "Segunda", "Edad", "Media", "Día", "Año", "Copa", "Premio", "Central",
    "Nacional", "Internacional", "Real", "Rey", "Reyes", "Señor", "Padre", "Papa", "Papá",
    "Santa", "Santo", "Espíritu", "Vía", "Láctea", "Bajos", "Inteligencia", "Revolución", "Parque",
    "Internet", "Esperanto", "Islam",
}


def modernize(token: str) -> str:
    if token in FOLD_LOWER:
        token = token.lower()
    low = token[:1].lower() + token[1:]
    new = MODERN.get(low)
    if new is None:
        return token
    return new[:1].upper() + new[1:] if token[:1].isupper() else new


# ---------------------------------------------------------------------------
# Exclusions: spanish/names.txt, one "<form> <category>" per line, # comments.
# Categories: person, place, brand, foreign, other, country, and american:
# forms not used in Spain (voseo verbs, regional words). Countries are kept as
# vocabulary; the rest is excluded. (Spanish has no genitive -s.)
# ---------------------------------------------------------------------------

EXCLUDED_CATEGORIES = {"person", "place", "brand", "foreign", "other", "american"}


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

# Capitals that are parts of names (Nueva York, Año Nuevo, Gran Bretaña, Buenos Aires)
# but whose lowercase form is a common word of the course. Not in names.txt: the audio
# check lowercases that file and would accept a near miss ("nueva" for "nuevo"). Not a
# `place` either: the checker would then pass "Buenos días" before buenos is taught.
NAME_PARTS = {"Nueva", "Nuevo", "Gran", "Buenos"}
EXCLUDED = {f for f, c in NAMES.items() if c in EXCLUDED_CATEGORIES} | NAME_PARTS


def is_excluded(form: str) -> bool:
    return form in EXCLUDED


# ---------------------------------------------------------------------------
# Course content (tools/checker.py, tools/generate.py, tools/repair.py).
# Owner decisions 2026-12-15: RAE 2010 spelling enforced; ¿ and ¡ always
# written; « » if quotation marks can't be avoided; a fixed cast. Hunspell's
# es_ES dictionary checks the spelling as a review flag that ``tools.repair
# flags`` can overrule (``review_texts``): it knows typos the word list can't
# catch in ``ahead`` text, but accepts "sólo", which STRICT_SPELLING flags.
# ---------------------------------------------------------------------------

import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import unicodedata  # noqa: E402

STRICT_SPELLING = True

# The course cast, then Spanish given names. The other names.txt people still
# pass the checker but are never suggested. Dan, Linda, Lucía, Marco and Julio
# must stay out: they are also course words (dan, linda, ...), and as names the
# checker passes them at a sentence start before the word is taught.
PEOPLE = ("Marcus", "Zach", "Sandra", "Elsa", "Erik", "Nico", "Norah", "Charlie", "Leanna",
          "Ana", "Pablo", "Pedro", "Carlos", "María", "Juan", "Miguel", "Marta", "Elena",
          "Luis", "Laura", "Jorge", "Carmen", "Antonio", "Nuria")
CITIES = ("Madrid", "Barcelona", "Sevilla", "Londres", "París", "Roma")
PLACES = ", ".join(CITIES)
NOT_CAST = {f for f, c in NAMES.items() if c == "person"} - set(PEOPLE)

# Lowercase "el" only: "a él" is correct, and a capital El can open a name.
_UNCONTRACTED = re.compile(r"\b([Aa]|[Dd]e)\s+el\b")
_AND_OR = re.compile(r"(¿\s*)?\b([YyEeOoUu])\s+([^\W\d_]+)")
# The vowel sound, not the letter: "y hielo", "y hierba" start with a y sound.
# Before i + vowel (ion, Ian) usage varies, so neither y nor e is flagged.
_I_SOUND = re.compile(r"h?[ií](?![aeoáéó])", re.IGNORECASE)
_I_GLIDE = re.compile(r"i[aeoáéó]", re.IGNORECASE)
_O_SOUND = re.compile(r"h?[oó]", re.IGNORECASE)


def _marks(text: str) -> list[tuple[str, str]]:
    """? and ! without their opening mark, and opening marks never closed."""
    out = []
    for opening, closing in ("¿?", "¡!"):
        is_open = False
        prev = ""
        for c in text:
            if c == opening and prev != opening:        # "¡¡" opens once
                if is_open:
                    out.append((opening, f"missing closing {closing}"))
                is_open = True
            elif c == closing and prev != closing:      # "!!" closes once
                if not is_open:
                    out.append((closing, f"missing opening {opening}"))
                is_open = False
            prev = c
        if is_open:
            out.append((opening, f"missing closing {closing}"))
    return out


def check_text(text: str) -> list[tuple[str, str]]:
    """Hook for tools.checker: (token, reason) for what the token rules can't see."""
    out = _marks(text)
    for m in _UNCONTRACTED.finditer(text):
        out.append((m.group(), f"not contracted (write '{m.group(1)}l')"))      # al, del
    for m in _AND_OR.finditer(text):
        asks, conj, nxt = m.groups()
        low = conj.lower()
        want = low
        if low in "ye" and not _I_GLIDE.match(nxt):
            want = "e" if _I_SOUND.match(nxt) else "y"
            if asks and low == "y":                     # "¿Y Inés?": a stressed y stays
                want = "y"
        elif low in "ou":
            want = "u" if _O_SOUND.match(nxt) else "o"
        if want != low:
            out.append((f"{conj} {nxt}", f"write '{want}' before '{nxt}'"))
    return out


def normalize_text(text: str) -> str:
    """Hook for generated text: typography, so the model need not get it right."""
    t = unicodedata.normalize("NFC", text).replace("’", "'")
    # Matching pairs first, so nested “a "b" c” keeps its nesting; then mixed “a".
    for pair in (r"“([^“”]*)”", r'"([^"]*)"', r"[“\"]([^“”\"]*)[”\"]"):
        t = re.sub(pair, r"«\1»", t)
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"([¿¡«]) ", r"\1", t)
    t = re.sub(r" ([?!»,;:.])", r"\1", t)
    return t.strip()


# --- hunspell (review flag) -------------------------------------------------

HUNSPELL_DICT = "es_ES"            # Debian hunspell-es, /usr/share/hunspell/
SPELLING_REVIEW = "Spelling: hunspell (es_ES) does not accept"
_WORD_RE = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")


def check_ready() -> str | None:
    """Hook for tools.generate and tools.repair, run before any API call: why
    the spelling check can't run here, or None."""
    if not shutil.which("hunspell"):
        return "Spanish spelling check: no hunspell binary (apt install hunspell hunspell-es)"
    r = subprocess.run(["hunspell", "-d", HUNSPELL_DICT, "-i", "utf-8", "-l"], input="mañana\n",
                       text=True, capture_output=True)
    if r.returncode or r.stdout.strip() or "Can't open" in r.stderr:
        return f"Spanish spelling check: hunspell has no {HUNSPELL_DICT} dictionary ({r.stderr.strip()})"
    return None


def hunspell(words: list[str]) -> dict[str, list[str]]:
    """Words hunspell rejects -> its suggestions (pipe mode, one word a line)."""
    if not words:
        return {}
    r = subprocess.run(["hunspell", "-d", HUNSPELL_DICT, "-i", "utf-8", "-a"],
                       input="".join(f"^{w}\n" for w in words), text=True,
                       capture_output=True, check=True)
    out: dict[str, list[str]] = {}
    for line in r.stdout.splitlines():
        if line[:1] == "&":                     # & word n offset: sugg, sugg
            head, sugg = line.split(":", 1)
            out[head.split()[1]] = [s.strip() for s in sugg.split(",")][:3]
        elif line[:1] == "#":                   # # word offset
            out[line.split()[1]] = []
    return out


def review_texts(texts: list[str]) -> list[list[str]]:
    """Hook: one list of review comments per text (empty: hunspell accepts every
    word). Names are skipped. Flags, not violations: ``tools.repair flags``
    fixes the spelling or rejects the comment."""
    # Hunspell reports the parts of a hyphenated word, so split what isn't a name.
    per_text = [[p for w in _WORD_RE.findall(t) if w not in NAMES
                 for p in w.split("-") if p not in NAMES] for t in texts]
    bad = hunspell(sorted({w for ws in per_text for w in ws}))
    out = []
    for ws in per_text:
        hits = list(dict.fromkeys(w for w in ws if w in bad))
        out.append([f"{SPELLING_REVIEW} " + ", ".join(
            w + (f" (suggests {' / '.join(bad[w])})" if bad[w] else "") for w in hits) + "."]
                   if hits else [])
    return out


# --- prompts (tools/generate.py PROMPT_DEFAULTS keys) -----------------------

PROMPT = {
    "forms_rule": (
        'Every inflected form counts as its own form: "es" being known does not make "son" '
        'known, nor "un" "una". The contractions "al" and "del" are forms of their own, and so '
        'is a verb with attached pronouns: "dámelo", "decirte" and "hacerlo" each must be '
        'allowed as a whole. An accent makes a different form: él/el, tú/tu, sí/si, qué/que, '
        'está/esta, sé/se, mí/mi, más, cómo/como.'),
    "case_example": (
        '. Spanish capitalizes only sentence starts and names: mid-sentence, also after ¿ or ¡ '
        'inside a sentence (Pero ¿qué es?), write lowercase, including señor, days, months, '
        'languages and nationalities.'),
    "clitic_rule": (
        '- Always contract a + el to "al" and de + el to "del" (but "a él", "de él"). '
        'Write "e" for "y" before an i sound (padre e hijo, but "y hielo") and "u" for "o" '
        'before an o sound (uno u otro); if "e" or "u" is not an allowed form, avoid the '
        'combination. No spoken shortenings (pa\', \'tá).'),
    "homograph_example": '"la" = article and object pronoun; "como" = "like/as" and "I eat"',
    "empty_meaning_example": '"el" as the article before any masculine noun is known',
    "spelling": "Peninsular Spanish in the RAE's 2010 spelling",
    "concept_id_examples": ('"verb.estar.present", "article.definite", "subject_pronoun.dropped", '
                            '"negation.no", "question.marks"'),
    "extra_rules": """
SPANISH RULES:
- Variety: the Spanish of Spain, with its vocabulary (coche, ordenador, móvil, \
zumo, patata, coger) and vosotros for several friends. No voseo, no Latin \
American words; a word also used in Spain gets its Spain meaning.
- Spelling: the RAE's 2010 rules: solo, este, ese, aquel and guion never take \
an accent, also as adverb or pronoun (Solo quiero este).
- Subject pronouns: leave them out where Spanish normally does (Estoy en \
casa), once the verb form alone is clear. Use them for contrast, for clarity, \
or when the entry is the pronoun itself.
- Register: tú with friends and family, vosotros for several; usted / ustedes \
(with third-person verbs) for polite address. Make the translation show which \
when it matters, e.g. "you (formal)", "you all".
- Past: the perfect for today and for a period that isn't over (Hoy he comido \
bien), the preterite for finished time (Ayer comí bien).
- Direct objects: lo for a male person (Lo vi ayer) and la for a female one, \
never le. Keep le / les for indirect objects. The grammar concept for the \
entry "le" says that "le vi" for a man is also common and accepted in Spain.
- Use the personal a before a person as direct object (Quiero a Ana).
- Typography: every question opens with ¿ and every exclamation with ¡, with \
no space inside; the marks go around the question itself (Ana, ¿estás aquí?). \
Avoid quotation marks; if one is unavoidable use «».
""",
    "review_rules": """
House style (deliberate; do not flag): Peninsular Spanish with vosotros; the \
RAE's 2010 spelling without accents on solo, este, ese, aquel and guion, also \
as pronouns; numbers written as words; lo, not le, for a male person as \
direct object. Do flag: le or les as a direct object (leísmo); a missing \
personal a; Latin American words or usage; a simple past used for today where \
Spain uses the perfect (or the reverse with ayer); a subject pronoun that \
sounds redundant, unless the entry is that pronoun; an accent that makes it \
the wrong word (tu/tú, si/sí, el/él, que/qué, como/cómo, se/sé, mi/mí); and a \
translation of "you" that hides a formal or plural address that matters.
""",
    "ahead_case": "only names",
    "ahead_clitic_rule": (
        '- No digits. Contract a + el to "al" and de + el to "del"; a verb with attached '
        'pronouns (dámelo) must be listed as a whole; "e" for "y" before an i sound and "u" '
        'for "o" before an o sound.'),
}

# ---------------------------------------------------------------------------
# Verb appendix (tools/verbs.py). Owner decisions 2026-12-15: 20 verbs, eight
# tenses, six person rows with vosotros; bare forms without pronoun or "que";
# the affirmative imperative only; gerund and past participle above the table.
# Rows without a natural use are left out (``_VERB_EXCEPTIONS``).
# kaikki marks voseo ("vos-form", "with-vos") and forms with attached pronouns
# ("combined-form"); neither may fill a cell. A reflexive table (me voy, vete)
# follows its own infinitive (irse) inside the verb's record. There is no
# compound tense in kaikki: the perfect is checked as haber + participle.
# ---------------------------------------------------------------------------

from pydantic import BaseModel  # noqa: E402

from tools.verbs import GenTense  # noqa: E402

_VERB_PERSONS = {
    "yo": "I",
    "tú": "you (informal, one person)",
    "él/ella/usted": "he / she / you (formal)",
    "nosotros/nosotras": "we",
    "vosotros/vosotras": "you (informal, several)",
    "ellos/ellas/ustedes": "they / you (formal, several)",
    "usted": "you (formal, one person)",          # imperative rows
    "ustedes": "you (formal, several)",
}
_FINITE = ["yo", "tú", "él/ella/usted", "nosotros/nosotras", "vosotros/vosotras", "ellos/ellas/ustedes"]
_IMPERATIVE = ["tú", "usted", "nosotros/nosotras", "vosotros/vosotras", "ustedes"]
_VERB_TENSES = [
    ("presente", "Presente (present)"),
    ("preterito_perfecto", "Pretérito perfecto (present perfect)"),
    ("preterito_indefinido", "Pretérito indefinido (simple past)"),
    ("imperfecto", "Imperfecto (imperfect)"),
    ("futuro", "Futuro (future)"),
    ("condicional", "Condicional (conditional)"),
    ("subjuntivo_presente", "Presente de subjuntivo (present subjunctive)"),
    ("imperativo", "Imperativo (command)"),
]
_NUMBER_PERSON = {("first-person", "singular"): 0, ("second-person", "singular"): 1,
                  ("third-person", "singular"): 2, ("first-person", "plural"): 3,
                  ("second-person", "plural"): 4, ("third-person", "plural"): 5}
_IMPERATIVE_OF = {1: "tú", 2: "usted", 3: "nosotros/nosotras", 4: "vosotros/vosotras", 5: "ustedes"}
_INDICATIVE = {"present": "presente", "preterite": "preterito_indefinido",
               "imperfect": "imperfecto", "future": "futuro"}
_SKIP_TAGS = {"table-tags", "inflection-template", "class", "romanization", "vos-form", "with-vos",
              "alternative", "archaic", "obsolete", "dialectal", "colloquial", "error-unrecognized-form"}
# kaikki also puts this tag on good forms with a pronoun (dame, dale), which count for the verb.
_UNRECOGNIZED = "error-unrecognized-form"
_VERB_WORD = re.compile(r"^[^\W\d_]+$")
_REFLEXIVE = re.compile(r"(?<=[aeií]r)se$")

_NO_IMPERATIVE = "Leave out the imperativo tense: its forms have no natural use."
# Per verb: "only" = the only persons a tense keeps, "cells" = a cell's own
# notation, "imperative" False = no imperative; "hint" goes into the verb's prompts.
_VERB_EXCEPTIONS = {
    "haber": {
        "imperative": False,
        "only": {"preterito_perfecto": ["él/ella/usted"], "preterito_indefinido": ["él/ella/usted"]},
        "cells": {("presente", "él/ella/usted"): "ha / hay"},
        "hint": (
            "haber is the auxiliary of the perfect tenses and, only in the third person "
            "singular, \"there is / there are\". " + _NO_IMPERATIVE + " preterito_perfecto and "
            "preterito_indefinido have ONLY the person él/ella/usted (ha habido, hubo), with an "
            "impersonal example (Hubo una fiesta en casa.). The presente form for él/ella/usted "
            "is written \"ha / hay\"; its example uses hay. All other rows are the auxiliary with "
            "the past participle of another verb (He comido bien. Cuando llegué, ya habías "
            "salido.); their translation says what the whole phrase means. The impersonal verb is "
            "always singular: hay, había, habrá dos coches."),
    },
    "estar": {
        "cells": {("imperativo", "tú"): "está / estate"},
        "hint": (
            "The imperativo form for tú is written \"está / estate\": Spain says estate, with the "
            "pronoun, and its example uses estate (Estate quieto, Pablo, por favor.). This is the "
            "only form with an attached pronoun."),
    },
    "saber": {
        "only": {"imperativo": ["usted", "nosotros/nosotras", "vosotros/vosotras", "ustedes"]},
        "hint": "Leave out the person tú in imperativo: its form (sabe) has no natural use.",
    },
    "poder": {"imperative": False, "hint": _NO_IMPERATIVE},
    "deber": {"imperative": False, "hint": _NO_IMPERATIVE},
    "gustar": {
        "imperative": False,
        "hint": _NO_IMPERATIVE + (
            " The subject is the person or thing that is liked, and the row is the person of that "
            "subject: yo \"¿Te gusto?\" (Do you like me?), tú \"Me gustas mucho.\" (I like you a "
            "lot.), él/ella/usted \"Me gusta el café.\", ellos \"Me gustan los gatos.\" Never use "
            "the personal a construction as if the liker were the subject."),
    },
}


def _verb_cell(tags: set[str]) -> tuple[str, str] | None:
    """A kaikki form's (tense id, person), or None for a form no table row shows."""
    if tags & {"combined-form", "participle", "gerund", "infinitive", "negative"}:
        return None
    n = next((i for (a, b), i in _NUMBER_PERSON.items() if a in tags and b in tags), None)
    if n is None:
        return None
    if "imperative" in tags:
        return ("imperativo", _IMPERATIVE_OF[n]) if n in _IMPERATIVE_OF else None
    if "subjunctive" in tags:
        return ("subjuntivo_presente", _FINITE[n]) if "present" in tags else None
    if "conditional" in tags:
        return "condicional", _FINITE[n]
    if "indicative" in tags:
        tense = next((t for tag, t in _INDICATIVE.items() if tag in tags), None)
        return (tense, _FINITE[n]) if tense else None
    return None


def verb_paradigm(word: str, forms: list[dict]) -> dict:
    """The verb's own table from a kaikki record. Reflexive tables fill no cell, but
    their single words (vete, irse) count for the verb, as do forms with attached
    pronouns (decirte), which are words of their own in words.json."""
    single: set[str] = set()
    table: dict[str, dict[str, list[str]]] = {}
    parts: dict[str, list[str]] = {}
    active = True
    for f in forms:
        form, tags = unicodedata.normalize("NFC", (f.get("form") or "").strip()), set(f.get("tags") or [])
        skip = tags & _SKIP_TAGS - ({_UNRECOGNIZED} if "combined-form" in tags else set())
        if not form or form == "-" or skip or {"future", "subjunctive"} <= tags:
            continue
        if "infinitive" in tags and "combined-form" not in tags:
            active = form == word
        if _VERB_WORD.match(form):
            single.add(form)
        if not active or "combined-form" in tags:
            continue
        kind = ("gerund" if "gerund" in tags else
                "past" if {"participle", "past"} <= tags and not tags & {"feminine", "plural"} else None)
        if kind and form not in parts.setdefault(kind, []):
            parts[kind].append(form)
        if cell := _verb_cell(tags):
            variants = table.setdefault(cell[0], {}).setdefault(cell[1], [])
            if form not in variants:
                variants.append(form)
    return _with_exceptions(word, {"forms": sorted(single), "table": table, "participles": parts})


def _with_exceptions(word: str, p: dict) -> dict:
    """Drop the cells _VERB_EXCEPTIONS leaves out and mark them absent."""
    exc, table = _VERB_EXCEPTIONS.get(word), p["table"]
    if not exc or not table:
        return p
    absent = {t: [x for x in (_IMPERATIVE if t == "imperativo" else _FINITE) if x not in keep]
              for t, keep in exc.get("only", {}).items()}
    if not exc.get("imperative", True):
        table.pop("imperativo", None)
        absent["imperativo"] = list(_IMPERATIVE)
    for t, persons in absent.items():
        for x in persons:
            table.get(t, {}).pop(x, None)
    for (t, x), form in exc.get("cells", {}).items():
        if x in table.get(t, {}):
            table[t][x] = [form]
    return {**p, "absent": absent}


def verb_keep(rec: dict, p: dict) -> bool:
    """Index only verbs with their own table that modern Spanish has: no reflexive
    headword (quejarse) and no old, alternative or misspelt page (her, seer, hechar),
    whose forms would compete with haber, ser and hacer in the ranking."""
    word = rec.get("word", "")
    if " " in word or _REFLEXIVE.search(word) or not p["table"]:
        return False
    stale = {"alt-of", "archaic", "obsolete", "misspelling"}
    senses = rec.get("senses") or []
    return not senses or not all(s.get("alt_of") or set(s.get("tags") or []) & stale for s in senses)


def verb_entry_base(base: str) -> str:
    """A reflexive entry base counts for its verb: parecerse -> parecer."""
    return _REFLEXIVE.sub("", base)


def verb_expected_cells(p: dict, verbs: dict) -> dict[str, dict[str, list[str]]]:
    """kaikki's table plus the perfect, built from haber's present and the participle."""
    out = {t: dict(cells) for t, cells in p.get("table", {}).items()}
    gone = p.get("absent", {}).get("preterito_perfecto", [])
    haber = verbs.get("haber", {}).get("table", {}).get("presente", {})
    for person, auxes in haber.items():
        if person not in gone and (pps := p.get("participles", {}).get("past")):
            out.setdefault("preterito_perfecto", {})[person] = [
                f"{a.split(' / ')[0]} {pp}" for a in auxes for pp in pps]      # "ha / hay" -> ha
    return out


def verb_form_words(form: str) -> list[set[str]]:
    """Words an example must contain; of "ha / hay" and "está / estate" the last one
    (hay, estate), as _VERB_EXCEPTIONS asks."""
    return [{w.lower()} for w in form.split(" / ")[-1].split()]


_NOT_IN_CELL = {"que", "yo", "tú", "él", "ella", "usted", "nosotros", "nosotras", "vosotros",
                "vosotras", "ellos", "ellas", "ustedes", "me", "te", "se", "nos", "os"}


def verb_check_forms(g) -> list[str]:
    """Form column: the bare form in the 2010 spelling."""
    errs = []
    for t in g.tenses:
        for f in t.forms:
            words = f.form.split()
            if extra := [w for w in words if w.lower() in _NOT_IN_CELL]:
                errs.append(f"{t.tense}.{f.person}: write the bare form, without '{' '.join(extra)}'")
            for w in words:
                if modernize(w) != w:
                    errs.append(f"{t.tense}.{f.person}: '{w}' is old spelling (write '{modernize(w)}')")
    return errs


def verb_check_example(text: str, form: str, tense: str) -> list[str]:
    """Course rules for an example: no digits, ¿ and ¡, al/del, y/e, 2010 spelling."""
    errs = [f"'{text}': digits (write numbers as words)"] if re.search(r"\d", text) else []
    errs += [f"'{text}': '{token}' {why}" for token, why in check_text(text)]
    for w in _WORD_RE.findall(text):
        if (new := modernize(w)).lower() != w.lower():
            errs.append(f"'{text}': spelling '{w}' (write '{new}')")
    return errs


class SpanishGenVerb(BaseModel):
    base: str
    translation: str
    gerund: str
    past_participle: str
    tenses: list[GenTense]


# Loaded from its file path, so pydantic must be told what "GenTense" is.
SpanishGenVerb.model_rebuild(_types_namespace={"GenTense": GenTense})


_VERB_SHARES = """\
You estimate how a Spanish word form's corpus count splits between its readings.
The corpus is Tatoeba: short everyday sentences (many questions, dialogue, first
and second person). Counts are per exact token, case-sensitive; a verb with an
attached pronoun (dime, hacerlo) is a token of its own.

For each form you get its count and the readings to split between: one or more
verb infinitives (the form is a form of that verb, including its past
participle in any agreement) and "other" (every non-verb use: noun, adjective,
adverb, conjunction, preposition, pronoun, interjection, ..., and any verb not
offered). Give a share per offered reading, summing to 1. Estimate
realistically from your knowledge of Spanish usage; a reading that is
technically possible but rare gets ~0 (e.g. "como" is nearly always "like, as"
and seldom "I eat"; "sé" is nearly always saber, not ser). Split a form that two
verbs share by how often each is meant ("fue" = ser or ir). Auxiliary uses count
for the verb ("he" in "he comido" counts for haber, "voy" in "voy a salir" for
ir). Give a one-line reason."""

_VERB_GEN = """\
You write conjugation tables for a Spanish vocabulary book for English speakers.
The Spanish is that of Spain.

For the given verb produce:
- `translation`: English infinitive gloss, e.g. "to be", "to have"; for a verb
  with several senses, the main one(s) in a few words.
- `gerund` ("hablando"), `past_participle` (masculine singular: "hablado",
  "hecho").
- `tenses`, in this order, with these ids: presente, preterito_perfecto,
  preterito_indefinido, imperfecto, futuro, condicional, subjuntivo_presente,
  imperativo. Persons for all but imperativo, in order: yo, tú, él/ella/usted,
  nosotros/nosotras, vosotros/vosotras, ellos/ellas/ustedes. Imperativo persons,
  in order: tú, usted, nosotros/nosotras, vosotros/vosotras, ustedes. A note for
  the verb may tell you to leave out persons or a tense.
- Forms are the bare verb form: no subject pronoun, no object or reflexive
  pronoun, no "que" ("hablo", "he hablado", "hable"). preterito_perfecto is
  haber plus participle ("he hecho"). Imperativo is affirmative, without
  attached pronouns ("habla", "hable", "hablemos", "hablad", "hablen"); for ir:
  ve, vaya, vamos, id, vayan. One form per cell. Never voseo.
- `examples`: for every tense and person, exactly one minimal, natural Spanish
  example sentence using exactly that form, plus its English translation.
  Short (3-8 words), everyday words. Each sentence must contain every word of
  the form as a word of its own: a form with an attached pronoun (dime,
  háblame) does not count, so write commands that need none ("Di la verdad.").
  In preterito_perfecto nothing stands between haber and the participle.
- The subject of each sentence is the person of its row. For él/ella/usted use
  any of él, ella, usted, a name or a noun, and for ellos/ellas/ustedes
  likewise: mostly "he/she/they", with usted or ustedes now and then. Leave
  subject pronouns out where Spanish normally does, but the sentence must show
  whose form it is when the form is shared: yo and él have the same form in
  imperfecto, condicional and subjuntivo_presente ("Yo hablaba, él
  escuchaba."), and for many verbs nosotros has the same form in presente and
  preterito_indefinido, so add a time word ("Ayer hablamos con Ana.").
- preterito_perfecto is for today or a period that isn't over ("Hoy he hablado
  con Ana."), preterito_indefinido for finished time ("Ayer hablé con Ana.").
  subjuntivo_presente stands after que or another trigger ("Quiero que hables
  con él.", "Cuando llegue, te llamo."). condicional: polite requests, wishes,
  advice or conditions.
- Vary the sentences; don't repeat the same frame across persons. English
  translations natural, not word-for-word; show the formal or plural "you"
  when it matters: "you (formal)" for usted, "you all" for vosotros, "you all
  (formal)" for ustedes.
- Rules for every sentence: vocabulary of Spain (coche, móvil, ordenador);
  vosotros for several friends, usted / ustedes for polite address; the RAE's
  2010 spelling (solo, este, guion without accent); numbers as words, never
  digits; lo for a male person as direct object, never le; the personal a
  before a person as direct object; al and del contracted; e for y before an i
  sound and u for o before an o sound; ¿ and ¡ always; no quotation marks. For
  names use only these people: PEOPLE; and these places: PLACES."""

_VERB_REVIEW = """\
You review a Spanish conjugation table and its example sentences for a book for
English speakers. The Spanish is that of Spain. Flag only real problems: a wrong
or non-standard form; an example that does not use the form of its row, or whose
subject is another person than the row's; an example that leaves open whose form
it is when yo and él share it, or which tense it is when nosotros has the same
form in the present and the past; a Spanish sentence that is ungrammatical or
that a native speaker from Spain would not say; Latin American words or usage;
le or les as a direct object; a missing personal a; a tense that does not fit
(the perfect with ayer, the simple past with hoy); or an English translation
that is wrong or hides a formal or plural "you" that matters. Severity "error"
for wrong, "warning" for doubtful. `comment` is one short sentence saying what
to change. No issues -> empty list. Never praise.

Do not flag (these are settled decisions for this book):
- the table layout: bare forms without subject pronoun, object pronoun or
  "que"; only the affirmative imperative; persons or tenses that the table
  leaves out; "ha / hay" in haber's present;
- the 2010 spelling without accents on solo, este, ese, aquel and guion;
- a correct form only because it is rare;
- a subject pronoun that shows whose form it is;
- an auxiliary or modal use of the verb (he comido, voy a salir, puedo ir): it
  is a use of that form;
- "add a note": the book prints no notes on rows."""

_VERB_REPAIR = """\
You repair a Spanish conjugation table for a vocabulary book for English
speakers. The Spanish is that of Spain. You get the verb (forms, gerund and
participle, one example sentence per tense and person) and a reviewer's issues.
Act on every issue:
- If it points to a real error or a clearly unnatural sentence or translation,
  fix it: rewrite that example (Spanish and/or English) so the problem is gone.
  Keep the rules for examples: short (3-8 words), everyday words of Spain, the
  subject of that person and clear as such, every word of the row's form in the
  sentence as a word of its own (no attached pronoun; nothing between haber and
  the participle), the perfect for today and the simple past for finished time,
  the 2010 spelling, numbers as words, lo for a male person as direct object,
  the personal a, al and del contracted, ¿ and ¡, no quotation marks, and a
  natural English translation that matches the Spanish exactly, with "you
  (formal)" for usted, "you all" for vosotros and "you all (formal)" for ustedes
  when it matters. For names use only these people: PEOPLE; and these places:
  PLACES.
  Change a *form* only if it is wrong for standard modern Spanish; the table is
  checked against Wiktionary afterwards. Forms stay bare: no pronoun, no "que".
- If it is not a real error (a correct but rare form, the table layout, the
  2010 spelling, a request to add a note, a matter of taste), dismiss it and
  leave the text unchanged.
Return only what changes, as patches to the table: one patch per changed cell
(its tense and person as in the table, with only the new form, example text
and/or English translation; leave out what stays the same), a field patch for
a changed top-level field, and one action per issue: "fixed" or "dismissed"
with a short reason. A dismissed issue needs no patch. Cells and tenses cannot
be added or removed."""

VERBS = {
    "kaikki_url": "https://kaikki.org/dictionary/Spanish/kaikki.org-dictionary-Spanish.jsonl",
    "persons": _VERB_PERSONS,
    "finite_persons": _FINITE,
    "imperative": "imperativo",
    "imperative_persons": _IMPERATIVE,
    "tenses": _VERB_TENSES,
    "optional_tenses": {"imperativo"},           # _VERB_EXCEPTIONS
    "paradigm": verb_paradigm,
    "expected_cells": verb_expected_cells,
    "form_words": verb_form_words,
    "check_forms": verb_check_forms,
    "check_example": verb_check_example,
    "normalize_text": normalize_text,
    "review_texts": review_texts,
    "check_ready": check_ready,
    "entry_kaikki_readings": True,               # fue = ser (entry) and ir; como = comer
    "keep_verb": verb_keep,
    "entry_base": verb_entry_base,
    "verb_hint": lambda base: _VERB_EXCEPTIONS.get(base, {}).get("hint", ""),
    "gen_model": SpanishGenVerb,
    "participles": lambda g: {"gerund": g.gerund, "past": g.past_participle},
    "nonverb_example": "'como' = like, 'trabajo' = work, 'poder' = power",
    "prompts": {"shares": _VERB_SHARES,
                "gen": _VERB_GEN.replace("PEOPLE", ", ".join(PEOPLE)).replace("PLACES", PLACES),
                "review": _VERB_REVIEW,
                "repair": _VERB_REPAIR.replace("PEOPLE", ", ".join(PEOPLE)).replace("PLACES", PLACES)},
    "notes": (
        "Spanish (owner, 2026-12-15): Peninsular, with vosotros and without voseo. The form "
        "column has the bare verb form (hablo, he hablado, hable), without subject pronoun or "
        "que; the imperative is affirmative only. `participles` holds the gerund and the past "
        "participle. Rows without a natural use are left out: poder, deber and gustar have "
        "no imperative; haber has none either, has only the third person singular in the perfect "
        "(ha habido) and the simple past (hubo), and shows 'ha / hay' in the present; saber has no tú "
        "imperative, and estar shows 'está / estate' there. kaikki "
        "has no compound tenses, so the perfect is checked against haber's present plus the "
        "participle."),
}
