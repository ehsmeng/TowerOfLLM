"""Spanish hooks for tools/frequency.py (see its docstring for the contract).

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
