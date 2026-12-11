"""Hebrew hooks for tools/frequency.py (see its docstring for the contract).

Owner decisions (2026-12-10) behind these hooks:

- Forms are pointed (niqqud) in modern plene spelling (ktiv male): the corpus's
  own letters, matres lectionis included, with niqqud added. So a form with
  its niqqud removed is exactly the unpointed token a reader meets
  (סִיפֵּר ↔ סיפר, תּוֹם ↔ תום). One unpointed token can map to several forms:
  the nakdan points each occurrence in context, which splits homographs
  (ספר: סֵפֶר / סָפַר / סִיפֵּר) as "each inflected form is its own word" asks.
- Prefix clitics (ו ה ב ל מ כ ש) are split off. Each counts toward one
  canonical pointed form (``PREFIXES``), whatever its vowel in context
  (וּ, וַ → וְ; בַּ, בִּ → בְּ). Multi-letter prefixes the segmenter knows
  (כש "when", מש "since", …) stay one form. Pronominal suffixes stay on their
  word (סְפָרִי, לִי, שֶׁלִּי are forms of their own).
- The article hidden in a pointed prefix (בַּבַּיִת = בְּ + הַ + בַּיִת) is not
  written, so it is not counted.

Tatoeba Hebrew is almost entirely unpointed, so ``preprocess`` runs every
sentence through Dicta's nakdan and prefix segmenter (``hebrew/nakdan.py``,
in its own venv) and caches their raw output in
``cache/hebrew-nakdan/<model revisions>.tsv``. With the cache filled, the
word list builds without torch.

Turning raw model output into forms (``combine``, ``split_clitics``):

1. Matres lectionis keep their letter, unpointed. Where the model puts holam
   or qubuts on the letter before a mater ו, the vowel moves onto the ו
   (תֹּו → תּוֹ, קֻו → קוּ), as plene pointing writes it.
2. A prefix boundary is marked inside the token (``SEG``) and split here.
3. A stem that lost a prefix gets the pointing it has standing alone: בגדכפת
   take dagesh lene (בְּפִסּוּל → פִּסּוּל); any other first letter drops the
   dagesh forte the article or מִ put there (הַסֵּפֶר → סֵפֶר); a bare first
   י (the prefix took its vowel, לִילָדִים) gets shva (יְלָדִים).
"""

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

EXPORT_URL = "https://downloads.tatoeba.org/exports/per_language/heb/heb_sentences.tsv.bz2"

HERE = Path(__file__).resolve().parent
REPO = HERE.parent

SCRIPT = "HEBREW"
DIRECTION = "rtl"

MATRES = ""   # after a mater lectionis in raw nakdan output (hebrew/nakdan.py)
SEG = ""      # prefix | stem boundary inside a token, set by combine()

LETTERS = "א-ת"
# Points and accents (niqqud, dagesh, shin/sin dots, cantillation); not the
# punctuation in that block (maqaf 05BE, paseq 05C0, sof pasuq 05C3, 05C6).
POINTS = "֑-ׇֽֿׁׂׅׄ"
POINTS_RE = re.compile(f"[{POINTS}]")
DAGESH, SHVA, HOLAM, QUBUTS = "ּ", "ְ", "ֹ", "ֻ"
BEGADKEFAT = set("בגדכפת")

# Letters with points; geresh/gershayim (ASCII or Hebrew) and the prefix mark
# only between letters (צ'יפס, צה"ל). Maqaf and hyphen split.
TOKEN_RE = re.compile(f"[{LETTERS}][{POINTS}]*(?:['\"׳״{SEG}]?[{LETTERS}][{POINTS}]*)*")

# Unpointed prefix (as the segmenter returns it) -> the form it counts toward.
PREFIXES = {k: unicodedata.normalize("NFC", v) for k, v in {
    "ו": "וְ", "ה": "הַ", "ב": "בְּ", "ל": "לְ", "מ": "מִ", "כ": "כְּ", "ש": "שֶׁ",
    "כש": "כְּשֶׁ", "מש": "מִשֶּׁ", "לכש": "לִכְשֶׁ", "בש": "בְּשֶׁ", "לש": "לְשֶׁ",
}.items()}
SHORT_WORDS = {v for k, v in PREFIXES.items() if len(k) == 1}

# Unpointed tokens never split, though the segmenter finds a prefix: fixed
# expressions a learner meets as one word.
WHOLE = {"בבקשה", "בסדר", "היום", "הלילה", "הערב"}   # please, OK, today, tonight, this evening

NOTES = (
    "Hebrew: every sentence was pointed by dicta-il/dictabert-large-char-menaked "
    "(revision d311fbf7) and prefix-segmented by dicta-il/dictabert-seg (revision 6eb0bfef), "
    "both CC BY 4.0 by Dicta, keeping the corpus's plene spelling (matres lectionis unpointed); "
    "forms are those pointed tokens. Prefixes ו ה ב ל מ כ ש (and כש, מש, לכש, בש, לש) were "
    "split off and each counted under one pointed form (וְ הַ בְּ לְ מִ כְּ שֶׁ …); the stem "
    "keeps its standalone pointing (hebrew/wordlist.py). A form without niqqud is the "
    "corpus token."
)


def strip_points(text: str) -> str:
    return POINTS_RE.sub("", text)


# ---------------------------------------------------------------------------
# Raw nakdan output -> course spelling with prefix marks
# ---------------------------------------------------------------------------

_MATRES_VAV = re.compile(f"([{LETTERS}][{POINTS}]*?)([{HOLAM}{QUBUTS}])([{POINTS}]*)ו{MATRES}")


def _fix_matres(pointed: str) -> str:
    def move(m: re.Match) -> str:
        return m.group(1) + m.group(3) + ("וֹ" if m.group(2) == HOLAM else "וּ")
    return _MATRES_VAV.sub(move, pointed).replace(MATRES, "")


def combine(text: str, pointed: str, bounds: list[int]) -> str:
    """Point `text` with the nakdan's output `pointed`, inserting SEG before
    the characters at offsets `bounds`, then fix matres. The points are taken
    letter by letter, because the model may rewrite other characters (its
    tokenizer expands "…"). Raises if the Hebrew letters differ."""
    marks: list[str] = []
    letters: list[str] = []
    for ch in pointed:
        if re.match(f"[{LETTERS}]", ch):
            letters.append(ch)
            marks.append("")
        elif (ch == MATRES or POINTS_RE.match(ch)) and marks:
            marks[-1] += ch
    if "".join(letters) != "".join(re.findall(f"[{LETTERS}]", text)):
        raise ValueError(f"nakdan output does not match its input: {text!r} -> {pointed!r}")
    cut = set(bounds)
    out: list[str] = []
    k = 0
    for i, ch in enumerate(text):
        if i in cut and i > 0:
            out.append(SEG)
        out.append(ch)
        if re.match(f"[{LETTERS}]", ch):
            out.append(marks[k])
            k += 1
    return unicodedata.normalize("NFC", _fix_matres("".join(out)))


def _stem(stem: str) -> str:
    """The pointing a stem has standing alone (module docstring, step 3)."""
    m = re.match(f"([{LETTERS}])([{POINTS}]*)", stem)
    if not m:
        return stem
    letter, pts = m.group(1), m.group(2)
    nxt = stem[m.end():m.end() + 1]
    if letter in BEGADKEFAT and nxt not in ("'", "׳"):
        pts = pts if DAGESH in pts else pts + DAGESH
    elif not (letter == "ו" and pts == DAGESH):          # keep a shuruk
        pts = pts.replace(DAGESH, "")
    if letter == "י" and not pts and not re.match(f"ו[{DAGESH}{HOLAM}]", stem[m.end():]):
        pts = SHVA                                      # not יוֹם, יוּלִי: the vav has the vowel
    return unicodedata.normalize("NFC", letter + pts + stem[m.end():])


def _prefix_units(prefix: str) -> list[str] | None:
    bare = strip_points(prefix)
    units: list[str] = []
    i = 0
    while i < len(bare):
        for n in (3, 2, 1):
            if bare[i:i + n] in PREFIXES:
                units.append(PREFIXES[bare[i:i + n]])
                i += n
                break
        else:
            return None
    return units


def _load_spelling() -> dict[str, str]:
    out: dict[str, str] = {}
    for n, line in enumerate((HERE / "spelling.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        old, new = (unicodedata.normalize("NFC", w) for w in line.split())
        if old in out:
            raise ValueError(f"spelling.txt:{n}: duplicate '{old}'")
        out[old] = new
    return out


# Defective and plene spellings of one word count as one form: the Academy's
# plene spelling (hebrew/spelling.txt, owner 2026-12-10).
MODERN = _load_spelling()


# ---------------------------------------------------------------------------
# preprocess: point and segment the corpus (cached)
# ---------------------------------------------------------------------------


def _cache_path() -> Path:
    """One cache file per pair of model revisions (pinned in hebrew/nakdan.py)."""
    spec = importlib.util.spec_from_file_location("hebrew_nakdan", HERE / "nakdan.py")
    nakdan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(nakdan)
    return REPO / "cache" / "hebrew-nakdan" / f"{nakdan.MENAKED[1][:12]}-{nakdan.SEG[1][:12]}.tsv"


def _cache_lines(path: Path) -> list[str]:
    """Complete lines only: a last line without its newline (an interrupted
    write) is dropped and recomputed. Split on "\n" alone, since sentences
    may hold other characters str.splitlines() breaks on (U+2028, U+0085)."""
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8").split("\n")[:-1]


def _read_cache(path: Path) -> dict[str, tuple[str, list[int]]]:
    out: dict[str, tuple[str, list[int]]] = {}
    for line in _cache_lines(path):
        text, pointed, bounds = line.split("\t")
        out[text] = (pointed, [int(b) for b in bounds.split(",") if b])
    return out


# Hebrew geresh/gershayim count as the ASCII ' and " the corpus mostly uses.
GERESH = str.maketrans({"׳": "'", "״": '"'})


def _combine_or_skip(text: str, pointed: str, bounds: list[int]) -> str:
    try:
        return combine(text, pointed, bounds).translate(GERESH)
    except ValueError as e:
        print(f"hebrew: skipping sentence: {e}", file=sys.stderr)
        return ""


def nakdan_python() -> str:
    return os.environ.get("HEBREW_NAKDAN_PYTHON", str(REPO / "cache" / "nakdan-venv" / "bin" / "python"))


def preprocess(texts: list[str]) -> list[str]:
    """Point and prefix-segment each sentence; existing points are replaced.
    Sentences missing from the cache are run through hebrew/nakdan.py."""
    clean = [strip_points(t).replace(MATRES, "").replace(SEG, "").replace("\n", " ").replace("\t", " ")
             for t in texts]
    path = _cache_path()
    cache = _read_cache(path)
    missing = sorted(set(clean) - set(cache))
    if missing:
        py = nakdan_python()
        if not Path(py).exists():
            raise FileNotFoundError(f"{py}: no nakdan venv; see hebrew/nakdan.py for setup "
                                    f"(or set HEBREW_NAKDAN_PYTHON)")
        print(f"hebrew: pointing {len(missing)} sentences with {HERE / 'nakdan.py'}", file=sys.stderr)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "in.txt", Path(tmp) / "out.tsv"
            src.write_text("".join(s + "\n" for s in missing), encoding="utf-8")
            subprocess.run([py, str(HERE / "nakdan.py"), str(src), str(dst)], check=True)
            # Rewrite the whole cache and rename it into place, so an
            # interrupted run never leaves a half-written file.
            kept = "".join(line + "\n" for line in _cache_lines(path))
            new = path.with_suffix(".tmp")
            new.write_text(kept + dst.read_text(encoding="utf-8"), encoding="utf-8")
            os.replace(new, path)
        cache = _read_cache(path)
    return [_combine_or_skip(t, *cache[t]) for t in clean]


# ---------------------------------------------------------------------------
# Exclusions: hebrew/names.txt, one "<form> <category>" per line, # comments.
# Forms are written unpointed and match every pointing of that spelling.
# Categories as for German/French: person, place, brand, foreign, other,
# country. Countries are kept as vocabulary; the rest is excluded.
# ---------------------------------------------------------------------------

EXCLUDED_CATEGORIES = {"person", "place", "brand", "foreign", "other"}


def _load_names() -> dict[str, str]:
    out: dict[str, str] = {}
    for n, line in enumerate((HERE / "names.txt").read_text(encoding="utf-8").splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        form, cat = line.split()
        form = strip_points(unicodedata.normalize("NFC", form)).translate(GERESH)
        if cat not in EXCLUDED_CATEGORIES | {"country"}:
            raise ValueError(f"names.txt:{n}: unknown category '{cat}'")
        if form in out:
            raise ValueError(f"names.txt:{n}: duplicate '{form}'")
        out[form] = cat
    return out


NAMES = _load_names()
EXCLUDED = {f for f, c in NAMES.items() if c in EXCLUDED_CATEGORIES}


def is_excluded(form: str) -> bool:
    return strip_points(form).translate(GERESH) in EXCLUDED


# ---------------------------------------------------------------------------
# Course content hooks (tools.checker, tools.generate, tools.repair).
#
# Generated sentences are fully pointed but carry no prefix marks, so the
# checker splits prefixes against the word list itself: ``bind_words`` (called
# by ``Vocabulary.for_language``) hands over the forms, and ``split_clitics``
# then keeps a token whole when it is a form (שֶׁלִּי, הַיּוֹם, בְּבַקָּשָׁה) and
# otherwise peels prefixes off the front (וְ הַ בְּ … as in PREFIXES) as long as
# what is left, pointed as it stands alone (``_stem``), is a form or a name:
# וּבַבַּיִת -> וְ + בְּ + בַּיִת. Tokens are matched under ``form_key``: NFC,
# no cantillation or meteg, qamats qatan read as qamats (כָּל = כׇּל), Hebrew
# geresh as ASCII. ``modernize`` maps a token to the word-list form with that
# key, or a pointed name to its unpointed names.txt entry (names match every
# pointing). Without ``bind_words`` (the corpus build) nothing changes.
# ---------------------------------------------------------------------------

QAMATS, QAMATS_QATAN = "\u05b8", "\u05c7"
# Cantillation, meteg (05BD) and the upper/lower dots (05C4, 05C5): not niqqud.
ACCENTS_RE = re.compile("[\u0591-\u05af\u05bd\u05c4\u05c5]")
_BIDI_RE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_LATIN_RE = re.compile(r"[A-Za-z]+")

_FORMS: dict[str, str] = {}               # form_key -> word-list form (bind_words)
CAST = {f for f, c in NAMES.items() if c in ("person", "place")}

# The course cast (owner, 2026-12-10): Israeli names that are not Hebrew
# words, and single-word Israeli cities (multi-word names such as תל אביב hold
# word-list forms). Keys unpointed as in names.txt, values as written in text.
# The other names.txt people and places (Tatoeba's תום, מרי, לונדון ...) stay
# there so they never become word-list forms, but check_text flags them.
PEOPLE = {"יוסי": "יוֹסִי", "דני": "דָּנִי", "עידו": "עִידּוֹ",          # male
          "רונית": "רוֹנִית", "מאיה": "מָאיָה", "ליאת": "לִיאַת"}       # female
CITIES = {"ירושלים": "יְרוּשָׁלַיִם", "חיפה": "חֵיפָה", "אילת": "אֵילַת",
          "נתניה": "נְתַנְיָה", "טבריה": "טְבֶרְיָה", "עכו": "עַכּוֹ"}


def form_key(token: str) -> str:
    t = ACCENTS_RE.sub("", unicodedata.normalize("NFC", token)).replace(QAMATS_QATAN, QAMATS)
    return unicodedata.normalize("NFC", t.translate(GERESH))


def bind_words(forms) -> None:
    """Hook for tools.checker.Vocabulary.for_language: the word-list forms
    that unmarked tokens are split and matched against."""
    _FORMS.clear()
    for f in forms:
        _FORMS.setdefault(form_key(f), f)


def _name(token: str) -> str | None:
    bare = strip_points(form_key(token))
    return bare if bare in CAST else None


def _known(token: str) -> bool:
    return form_key(token) in _FORMS or _name(token) is not None


_LEAD = re.compile(f"[{LETTERS}][{POINTS}]*")

PATACH, QAMATS_, SEGOL, TSERE, HIRIQ = "\u05b7", "\u05b8", "\u05b6", "\u05b5", "\u05b4"
SHIN_DOT, SIN_DOT = "\u05c1", "\u05c2"
_ARTICLE = {PATACH, QAMATS_, SEGOL}                 # the article, also hidden in ב כ ל
# The vowels a prefix letter can carry (DAGESH alone: the shuruk וּ). A token
# whose leading letters have any other vowel is not split: הִבַּיִת and
# בֻּבַּיִת stay one unknown word.
PREFIX_VOWELS = {
    "ו": {SHVA, DAGESH, PATACH, QAMATS_, HIRIQ, SEGOL},
    "ה": _ARTICLE,
    "ב": {SHVA, HIRIQ, TSERE} | _ARTICLE,
    "כ": {SHVA, HIRIQ, TSERE} | _ARTICLE,
    "ל": {SHVA, HIRIQ, TSERE} | _ARTICLE,
    "מ": {HIRIQ, TSERE},
    "ש": {SEGOL},
}
# Next-letter rule ("b+"): a vowel legal for the letter must also fit the
# letter after it, so הָבַּיִת and בִּבַּיִת stay one unknown word. Patach is
# free: the nakdan drops the article's dagesh itself (בַּדָבָר). On ה ב כ ל,
# qamats goes before the gutturals, or before ז (pretonic בָּזֶה, לָזוֹ), and
# segol before ה ח ע; on ב כ ל ו, hiriq goes before a shva or a yod
# (בִּשְׁבִיל, בִּימֵי). A vowel copying the next letter's hataf is always fine
# (לַעֲבוֹדָה, בֶּאֱלוֹהִים).
HATAF = {"\u05b2": PATACH, "\u05b1": SEGOL, "\u05b3": QAMATS_}
BEFORE = {QAMATS_: set("אערהחז"), SEGOL: set("החע")}


def _vowel(unit: str) -> str:
    """The vowel on a pointed letter (DAGESH for a shuruk וּ)."""
    letter, pts = unit[0], unit[1:]
    if letter == "ו" and pts == DAGESH:
        return DAGESH
    return "".join(c for c in pts if c not in (DAGESH, SHIN_DOT, SIN_DOT))


def _fits_next(letter: str, vowel: str, nxt: str) -> bool:
    """The next-letter rule for one prefix letter; nxt is the pointed letter
    after it (in the prefix or the stem)."""
    if letter not in "והבכל" or not nxt:
        return True
    if any(HATAF.get(c) == vowel for c in nxt[1:]):
        return True
    if vowel == HIRIQ:
        return SHVA in nxt[1:] or nxt[0] == "י"
    if letter == "ו" and vowel == QAMATS_:   # וָ before a stressed syllable (יוֹם וָלַיְלָה)
        return True
    return vowel not in BEFORE or nxt[0] in BEFORE[vowel]


def _prefix_vowels_ok(prefix: str, stem: str = "") -> bool:
    """Each letter of a pointed prefix carries one vowel it can take, and
    (with the stem given) one that fits the letter after it."""
    units = [m.group() for m in _LEAD.finditer(form_key(prefix + stem))]
    n = len(_LEAD.findall(form_key(prefix)))
    for i, unit in enumerate(units[:n]):
        vowel = _vowel(unit)
        if vowel not in PREFIX_VOWELS.get(unit[0], ()):
            return False
        if stem and not _fits_next(unit[0], vowel, units[i + 1] if i + 1 < len(units) else ""):
            return False
    return True


def _split_known(token: str) -> list[str]:
    if _known(token):
        return [token]
    for n in (3, 2, 1):
        pos = 0
        for _ in range(n):
            m = _LEAD.match(token, pos)
            if not m:
                break
            pos = m.end()
        else:
            bare = strip_points(token[:pos])
            # Before a name the next-letter rule is skipped: names have no
            # standard pointing, so neither has the prefix (niqqud_diffs).
            stem = "" if _name(token[pos:]) else token[pos:]
            if bare in PREFIXES and pos < len(token) and _prefix_vowels_ok(token[:pos], stem):
                rest = _split_known(_stem(token[pos:]))
                if _known(rest[-1]):
                    return [PREFIXES[bare]] + rest
    return [token]


def split_clitics(token: str) -> list[str]:
    if SEG not in token:
        return _split_known(token) if _FORMS else [token]
    return _split_segmented(token)


def _split_segmented(token: str) -> list[str]:
    prefix, stem = token.split(SEG, 1)
    stem = stem.replace(SEG, "")
    # A fixed expression stays whole, also behind further prefixes (וְהַיּוֹם
    # -> וְ הַיּוֹם): try each letter of the prefix as the expression's start.
    starts = [m.start() for m in re.finditer(f"[{LETTERS}]", prefix)]
    for k, i in enumerate(starts):
        if strip_points(prefix[i:] + stem) in WHOLE:
            outer = _prefix_units(prefix[:i]) if k else []
            if outer is not None:
                return outer + [_stem(prefix[i:] + stem) if k else prefix + stem]
    units = _prefix_units(prefix)
    if units is None:
        return [prefix + stem]
    return units + [_stem(stem)]


def modernize(token: str) -> str:
    token = MODERN.get(token, token)
    if not _FORMS:
        return token
    k = form_key(token)
    if k in _FORMS:
        return _FORMS[k]
    return _name(token) or token


def normalize_text(text: str) -> str:
    """Generated text: NFC, no cantillation, meteg or bidi controls, ASCII
    geresh/gershayim (as the word list), single spaces."""
    t = _BIDI_RE.sub("", unicodedata.normalize("NFC", text))
    t = ACCENTS_RE.sub("", t).translate(GERESH)
    return unicodedata.normalize("NFC", re.sub(r"\s+", " ", t).strip())


def check_text(text: str) -> list[tuple[str, str]]:
    """Problems the token rules can't name: Latin letters, a Hebrew word left
    without niqqud (every word is pointed, names too), and a person or place
    outside the cast (PEOPLE, CITIES; checked once bind_words has run)."""
    out = [(m.group(), "Latin letters (write it in Hebrew)") for m in _LATIN_RE.finditer(text)]
    for m in TOKEN_RE.finditer(text):
        tok = m.group()
        letters = re.findall(f"[{LETTERS}]", tok)
        if len(letters) > 1 and not POINTS_RE.search(tok) and form_key(tok) not in _FORMS:
            out.append((tok, "no niqqud (point every word, names too)"))
        name = _name(_split_known(tok)[-1]) if _FORMS else None
        if name and name not in PEOPLE and name not in CITIES:
            out.append((tok, "name outside the cast, or a word not in the list (names: "
                        + " ".join(list(PEOPLE.values()) + list(CITIES.values())) + ")"))
    return out


# ---------------------------------------------------------------------------
# Niqqud check (tools.generate, tools.repair: the optional ``review_texts``
# hook). The model's pointing is never trusted alone: every generated
# sentence and example is pointed again by the same nakdan as the corpus
# (``preprocess``; cached, so a re-check needs no GPU), word by word under
# ``form_key``. Where the two differ, the sentence gets a printed ``review``
# comment, which ``tools.repair flags`` resolves (fix the pointing, or reject
# the comment when the nakdan is the one that is wrong).
# ---------------------------------------------------------------------------

NIQQUD_REVIEW = "Niqqud: the nakdan points"


def _words(text: str) -> list[str]:
    return [t.replace(SEG, "") for t in TOKEN_RE.findall(text)]


def _is_name(word: str) -> bool:
    """A cast name, possibly behind prefixes (לְיוֹסִי)."""
    parts = _split_known(word) if _FORMS else [word]
    return _name(parts[-1]) is not None


def niqqud_diffs(text: str, pointed: str) -> list[tuple[str, str]]:
    """(word as written, nakdan's pointing) for each word where they differ.
    Names are skipped, prefixes included: foreign names have no standard
    pointing (the nakdan wrote מַיְיק, אָן for the old cast's מַייק, אַן) and
    match every pointing anyway, and the nakdan's own pointing of the name
    shifts the prefix vowel it expects (לָטוֹנִי, מְמָּארִי on 1-100: all false flags).
    The checker's PREFIX_VOWELS still rejects a vowel no prefix can take."""
    a, b = _words(unicodedata.normalize("NFC", text).translate(GERESH)), _words(pointed)
    if len(a) != len(b):
        return [(text, pointed.replace(SEG, ""))]
    return [(x, y) for x, y in zip(a, b) if form_key(x) != form_key(y) and not _is_name(x)]


def check_ready() -> str | None:
    """Hook for tools.generate and tools.repair, run before any API call:
    why ``review_texts`` can't run here (no nakdan venv), or None."""
    py = nakdan_python()
    if Path(py).exists():
        return None
    return (f"{py}: no nakdan venv, needed for the niqqud check; see hebrew/nakdan.py for "
            f"setup (or set HEBREW_NAKDAN_PYTHON)")


def review_texts(texts: list[str]) -> list[list[str]]:
    """One list of review comments per text (empty: the nakdan agrees)."""
    if not texts:
        return []
    out: list[list[str]] = []
    for text, pointed in zip(texts, preprocess(texts)):
        if not pointed:
            out.append([f"{NIQQUD_REVIEW} nothing here (its letters did not survive the nakdan); "
                        f"check the pointing by hand."])
            continue
        diffs = niqqud_diffs(text, pointed)
        out.append([f"{NIQQUD_REVIEW} " + ", ".join(f"{y} where the text has {x}" for x, y in diffs)
                    + "."] if diffs else [])
    return out


# ---------------------------------------------------------------------------
# Generation prompts (tools/generate.py PROMPT_DEFAULTS keys), cast, and the
# headword transliteration (owner, 2026-12-10).
# ---------------------------------------------------------------------------

PLACES = ", ".join(CITIES.values())

# Every names.txt person but the cast (PEOPLE): never suggested to the model.
NOT_CAST = {f for f, c in NAMES.items() if c == "person"} - set(PEOPLE)

PROMPT = {
    "forms_rule": (
        'Every inflected form counts as its own form: "רוֹצֶה" being known does not make '
        '"רוֹצָה" known. Forms are pointed (niqqud), and a form is matched with its '
        'pointing: copy it exactly as listed. The prefixes וְ הַ בְּ לְ מִ כְּ שֶׁ (and '
        'כְּשֶׁ, מִשֶּׁ) are forms of their own and are written joined to the next word, '
        'with whatever vowel they take there (וּ, בַּ, לִ, מֵ, ...): "וּבַבַּיִת" uses וְ + '
        'בְּ + בַּיִת and needs all three known. The word after a prefix must be a known '
        'form as it is pointed standing alone (a dagesh the prefix or article adds, as '
        'in הַסֵּפֶר, is fine). The article hidden in בַּ / לַ / כַּ needs only the prefix.'),
    "case_example": ". Hebrew has no capital letters, so in practice this never applies.",
    "clitic_rule": (
        "- Prefixes are always joined to their word (וְהוּא, שֶׁאֲנִי, לְיוֹסִי), never "
        "written apart or with a hyphen. No maqaf joins (write words with a space)."),
    "homograph_example": '"זֶה" = "this" (pronoun) and "it" / "that is" (copula use)',
    "empty_meaning_example": '"הַ" as the article before any noun is known',
    "spelling": "fully pointed (niqqud), in plene spelling (ktiv male)",
    "concept_id_examples": ('"present.no_copula", "negation.lo", "article.ha", '
                            '"prefix.ve", "gender.you"'),
    "extra_rules": """
HEBREW RULES:
- Niqqud on every word of every sentence and example, names included \
(יוֹסִי, רוֹנִית). Write plene spelling (ktiv male) with full pointing, the way \
the allowed forms are spelled: the letters ו and י of plene spelling stay \
(מְאוֹד, עֲדַיִין, סִיפֵּר). No cantillation marks and no meteg. Your pointing \
is checked word by word against an automatic vocalizer, so point carefully: \
dagesh, shin/sin dot, shva, hataf vowels, and the vowel a prefix takes \
(בִּ before shva, וּ before בומפ and before shva, הָ / הֶ before gutturals).
- Names: only the batch's person names and the places listed above pass. \
Any other person or place (תּוֹם, תֵּל אָבִיב) is rejected.
- Modern Israeli standard Hebrew, neutral register. Present tense has no \
"to be": "הוּא טוֹב." is a full sentence.
- Gender: use אַתָּה (to a man) and אַתְּ (to a woman), with matching verbs \
and adjectives; make the English show which when it matters, e.g. "you \
(to a woman)".
- Numbers as words, never digits.
- Punctuation: . , ? ! and quotation marks as in English; no Latin letters.
""",
    "review_rules": """
House style (deliberate; do not flag): every word is fully pointed in plene \
spelling (ktiv male with niqqud, e.g. סִיפֵּר, מְאוֹד, עֲדַיִין), names too; \
qamats and qamats qatan (כָּל / כׇּל) are both fine; formal forms such as \
אֵינֶנִּי and אָנוּ are part of the vocabulary. Do flag wrong pointing \
(a wrong vowel, a missing or extra dagesh, shin/sin dot), a prefix with the \
wrong vowel, and gender agreement errors.
A comment starting "Niqqud: the nakdan points" compares the text's pointing \
with Dicta's automatic vocalizer, word by word. The vocalizer is usually but \
not always right: fix the pointing when it is right (change only the points), \
reject the comment when the text's pointing is the correct one in context.
""",
    "ahead_case": "every token (Hebrew has no case)",
    "ahead_clitic_rule": (
        "- No digits. Every word fully pointed. Prefixes (וְ הַ בְּ לְ מִ כְּ שֶׁ) are "
        "joined to their word and count as forms of their own; the word after the prefix "
        "must be a listed form as it is pointed standing alone."),
}

TRANSLIT = """\
You romanize Hebrew headwords for a vocabulary course for English speakers. \
For each pointed form, write how it is pronounced in modern Israeli Hebrew, \
in plain Latin letters (owner's style):
- Consonants as in English; kh for ח and for כ without dagesh (ךְ too); ts \
for צ; v for ב without dagesh and for ו as a consonant; f for פ without dagesh; \
sh for שׁ, s for שׂ; y for י as a consonant; h for ה only where it is pronounced \
(not at a word's end: זֶה = ze).
- Vowels a e i o u. A vocal shva is e (בְּבַקָּשָׁה = be-vakashá); a silent \
shva is nothing. Double consonants (dagesh forte) are written once.
- An apostrophe ' only for a glottal stop between two vowels (ma'á for \
מֵאָה); not at a word's start or end.
- A prefix form alone ends in a hyphen: הַ = ha-, בְּ = be-, וְ = ve-, \
שֶׁ = she-, כְּשֶׁ = kshe-.
- Mark the stressed syllable with an acute accent (á é í ó ú) in every \
word of two or more syllables: aní, éfo, ha-yóm, me'ód. A one-syllable word \
has no accent: ze, lo, tov, ken.
- Lowercase only.
Return one item per headword: order and translit.
"""

_TRANSLIT_RE = re.compile(r"^[a-z'áéíóú]+(?:-[a-z'áéíóú]*)*(?: [a-z'áéíóú]+(?:-[a-z'áéíóú]*)*)*$")
_ACUTE = "áéíóú"


def check_translit(form: str, translit: str) -> list[str]:
    """Problems with one headword transliteration (letters, accents)."""
    if not _TRANSLIT_RE.match(translit):
        return ["use lowercase a-z, ' and - with á é í ó ú only"]
    out = []
    for word in translit.split():
        n = sum(ch in _ACUTE for ch in word)
        # Each vowel letter is a syllable (rúakh, with its furtive patach, has
        # two), except a diphthong ending in an unaccented i before a
        # consonant or the word's end (beit, kdei).
        vowels = len(re.findall(f"[aeiou{_ACUTE}](?:i(?![aeiou{_ACUTE}]))?", word))
        if n > 1:
            out.append(f"{word!r}: more than one stress mark")
        elif n == 0 and vowels > 1:
            out.append(f"{word!r}: mark the stressed syllable (á é í ó ú)")
        elif n == 1 and vowels == 1:
            out.append(f"{word!r}: one syllable, no stress mark")
    return out
