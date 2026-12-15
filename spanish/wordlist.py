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
