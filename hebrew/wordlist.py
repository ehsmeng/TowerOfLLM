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


# ---------------------------------------------------------------------------
# Verb appendix (tools/verbs.py: the ``VERBS`` hook dict, fields of VerbLang).
#
# Owner decisions (2026-12-11): the top 20 verbs; past, present, future and
# imperative plus the infinitive; ten person rows, each gendered person on its
# own row, the same in every finite tense. The present tense (a participle)
# has only four forms, repeated under every person; אֲנִי and אֲנַחְנוּ show both
# genders in one cell, masculine first ("רוֹצֶה / רוֹצָה"). Feminine plural
# future and imperative use the modern masculine-plural form (תִּהְיוּ, הֱיוּ);
# the formal -נָה form is only in the notes. The infinitive is stored as
# participles["infinitive"] and the binyan in each verb's notes (no schema
# change); verb forms get no transliteration.
#
# kaikki (English Wiktionary) points its tables in defective spelling (ktiv
# haser: דִּבֵּר, לִכְתֹּב) where the course writes plene (דִּיבֵּר, לִכְתּוֹב), so
# forms are looked up and compared under ``verb_key``, which drops that
# difference. Its page titles are unpointed and one page can hold two verbs
# (רצה: רָצָה "want", רִצָּה "satisfy"), so a verb is indexed by the key of its
# pointed canonical form.
# ---------------------------------------------------------------------------

from tools.verbs import GenTense  # noqa: E402  (pydantic model of one generated tense)
from pydantic import BaseModel  # noqa: E402

HOLAM_VAV = "ֺ"            # holam haser for vav (kaikki's הוֹוֺת)
_HOLAM_MALE = re.compile(f"([{LETTERS}][{POINTS}]*)ו{HOLAM}")
_SHURUK = re.compile(f"([{LETTERS}][{POINTS}]*)ו{DAGESH}(?![{POINTS}])")
_MATER = re.compile(f"[וי](?![{POINTS}])(?=[{LETTERS}])")


def verb_key(form: str) -> str:
    """Comparison key for verb forms across defective and plene pointed spelling:
    ``form_key``, holam male and shuruk written on the letter before (וֹ -> ֹ,
    וּ -> ֻ), and unpointed ו/י inside a word (matres, a doubled consonantal yod)
    dropped. דִּיבֵּר, לִכְתּוֹב, הָיְיתָה -> דִּבֵּר, לִכְתֹּב, הָיְתָה, as kaikki spells them."""
    k = form_key(form).replace(HOLAM_VAV, HOLAM)
    k = _HOLAM_MALE.sub(lambda m: m.group(1) + HOLAM, k)
    k = _SHURUK.sub(lambda m: m.group(1) + QUBUTS, k)
    k = _MATER.sub("", k)
    return unicodedata.normalize("NFC", k)


def verb_index_form(form: str) -> str | None:
    """A kaikki word as the index stores it: its key, if it is one Hebrew word."""
    return verb_key(form) if TOKEN_RE.fullmatch(form) else None


_VERB_PERSONS = {   # label -> English, display order
    "אֲנִי": "I",
    "אַתָּה": "you (to a man)",
    "אַתְּ": "you (to a woman)",
    "הוּא": "he / it",
    "הִיא": "she / it",
    "אֲנַחְנוּ": "we",
    "אַתֶּם": "you (to men or a mixed group)",
    "אַתֶּן": "you (to women)",
    "הֵם": "they (men or mixed)",
    "הֵן": "they (women)",
}
_VERB_FINITE = list(_VERB_PERSONS)
_VERB_IMPERATIVE = ["אַתָּה", "אַתְּ", "אַתֶּם", "אַתֶּן"]
_VERB_TENSES = [
    ("past", "עָבָר (past)"),
    ("present", "הוֹוֶה (present)"),
    ("future", "עָתִיד (future)"),
    ("imperative", "צִיוּוּי (imperative)"),
]
# Present-tense persons by the participle form they take; the index stores the
# present under these four kaikki cells (it has no persons there).
_PRESENT_CELLS = {"ms": ["אַתָּה", "הוּא"], "fs": ["אַתְּ", "הִיא"],
                  "mp": ["אַתֶּם", "הֵם"], "fp": ["אַתֶּן", "הֵן"]}
_BOTH_GENDERS = {"אֲנִי": ("ms", "fs"), "אֲנַחְנוּ": ("mp", "fp")}
_SKIP_TAGS = {"romanization", "table-tags", "inflection-template", "noun-from-verb", "passive",
              "participle", "Biblical-Hebrew", "pausal", "possessed-form", "negative"}
# Verbs whose present tense is left out of the appendix (none now: הָיָה's present is
# printed as literary, see _VERB_EXCEPTIONS; owner, 2026-12-11).
_NO_PRESENT: set[str] = set()
# Per-verb exceptions (owner, 2026-12-11), keyed by course spelling, matched by verb_key:
# "labels" replace printed tense labels, "hint" is added to the verb's prompts, and
# "persons" (if set) are the only persons of the finite tenses; the rest and the
# imperative are dropped from the kaikki table and marked absent, as for French falloir.
# - רָצָה: the imperative (רְצֵה) is not used for "want" in modern Hebrew, but it is the
#   biblical imperative "be pleased with, accept" (Ps 119:108, the Amidah's רְצֵה); kept,
#   labelled and exemplified in that sense, for learners heading for older texts.
# - קָרָה "happen": only 3rd person, in the corpus (all 1,551 counted forms) and, in the
#   qal, in biblical texts too (גַּם אֲנִי יִקְרֵנִי Eccl 2:15; the 1st person נִקְרֵיתִי of
#   2 Sam 1:6 is nif'al). The biblical sense "meet, befall" (אֲשֶׁר קָרְךָ, Deut 25:18) is
#   named in the past label.
# - Normative pointing over colloquial (owner, 2026-12-11): past אַתֶּם/אַתֶּן of יָכוֹל is
#   יְכׇולְתֶּם (qamats qatan, written with a vav in plene spelling), not the mixed יְכוֹלְתֶּם;
#   past אַתְּ of a verb ending in a guttural takes a furtive-style patach: יָדַעַתְּ, הִגַּעַתְּ.
_THIRD = ["הוּא", "הִיא", "הֵם", "הֵן"]
_VERB_EXCEPTIONS: dict[str, dict] = {
    "הָיָה": {
        "labels": {"present": 'הוֹוֶה (present; literary: "is, exists")'},
        "hint": (
            "Include the present tense. Modern Hebrew expresses present 'to be' without a verb "
            "(אֲנִי מוֹרֶה), but the qal participle exists in biblical (rare) and later literary Hebrew in the "
            "sense 'is, exists, is present' (וְהוּא הָיָה וְהוּא הֹוֶה וְהוּא יִהְיֶה, Adon Olam; יַד ה׳ "
            "הוֹיָה בְּמִקְנְךָ, Exodus 9:3), and the printed table labels it so. Forms in plene "
            "spelling: הוֹוֶה, הוֹוָה, הוֹוִים, הוֹווֹת (אֲנִי: הוֹוֶה / הוֹוָה; אֲנַחְנוּ: הוֹוִים / "
            "הוֹווֹת). Write each present example as a new sentence in that literary sense, often "
            "beside the past and future of the same verb (e.g. הָיִיתִי, הוֹוֶה וְאֶהְיֶה כָּאן, 'I was, "
            "I am and I will be here'; מָה שֶׁהָיָה הוּא הוֹוֶה, 'what was, is'), with an English "
            "translation using 'is', 'exists' or 'is present'. Never use it for 'constitutes': that "
            "is the pi'el מְהַוֶּה, a different verb (הוּא מְהַוֶּה סַכָּנָה). Do not quote a verse or "
            "the liturgy. Do not flag or drop the present as unused, and do not judge these "
            "examples by everyday speech."),
    },
    "יָכוֹל": {"hint": (
        "Past אַתֶּם / אַתֶּן are יְכׇולְתֶּם / יְכׇולְתֶּן: the first syllable is reduced (shva) and the "
        "second has a qamats qatan, written with a vav in plene spelling. Not יְכוֹלְתֶּם (a holam "
        "after a reduced first vowel) and not the colloquial יָכוֹלְתֶּם. Use it in the form cell and "
        "in its example.")},
    "יָדַע": {"hint": "The past אַתְּ form takes the normative pointing with a patach under the final guttural before the tav: יָדַעַתְּ (not the colloquial יָדַעְתְּ), in the form cell and in its example."},
    "הִגִּיעַ": {"hint": "The past אַתְּ form takes the normative pointing with a patach under the final guttural before the tav: הִגַּעַתְּ (not the colloquial הִגַּעְתְּ), in the form cell and in its example."},
    "רָצָה": {
        "labels": {"imperative": 'צִיוּוּי (imperative; biblical: "be pleased with, accept")'},
        "hint": (
            "Keep the imperative. Modern Hebrew does not use it for 'want', but it is the "
            "biblical imperative in the sense 'be pleased with, accept' (נִדְבוֹת פִּי רְצֵה נָא, "
            "Psalms 119:108; רְצֵה in the Amidah), and the printed table labels it so. Write each "
            "imperative example as a new sentence in that biblical sense, liturgical in style, addressed to "
            "God or a person (e.g. רְצֵה נָא אֶת תְּפִלָּתֵנוּ, 'Please accept our prayer'), with an "
            "English translation using 'accept' or 'be pleased with', not 'want'; do not quote a "
            "verse. Do not flag or drop the imperative as unused, and do not judge these examples "
            "by modern usage."),
    },
    "קָרָה": {
        "labels": {
            "past": 'עָבָר (past; 3rd person only; biblical also "meet, befall": אֲשֶׁר קָרְךָ)',
            "present": "הוֹוֶה (present; 3rd person only)",
            "future": "עָתִיד (future; 3rd person only)",
        },
        "persons": _THIRD,
        "hint": (
            "This verb ('happen') is used only in the 3rd person, so the table has only the "
            "rows הוּא, הִיא, הֵם, הֵן in past, present and future, and no imperative: omit the "
            "imperative tense and every other person. The subject of each example is an event "
            "or thing (מָה קָרָה?, זֶה קָרָה לִי אֶתְמוֹל, הַדְּבָרִים הָאֵלֶּה קוֹרִים), never a "
            "person who 'happens'; the person it happens to follows לְ. Natural modern Hebrew."),
    },
}


def _exception(base: str) -> dict:
    return next((v for k, v in _VERB_EXCEPTIONS.items() if verb_key(k) == verb_key(base)), {})


def verb_tense_label(base: str, tense: str) -> str | None:
    return _exception(base).get("labels", {}).get(tense)


def verb_hint(base: str) -> str:
    return _exception(base).get("hint", "")


def _restrict_persons(p: dict, keep: list[str]) -> None:
    """Drop every finite person but `keep`, and the imperative, from `p`'s table; mark them absent."""
    table = p["table"]
    absent = {t: [x for x in _VERB_FINITE if x not in keep] for t in ("past", "present", "future")}
    absent["imperative"] = list(_VERB_IMPERATIVE)
    for t in ("past", "future"):
        if t in table:
            table[t] = {x: v for x, v in table[t].items() if x in keep}
    table.pop("imperative", None)
    p["absent"] = absent
BINYANIM = ("pa'al", "nif'al", "pi'el", "pu'al", "hif'il", "huf'al", "hitpa'el")


def _gn(tags: set[str]) -> str | None:
    g = "f" if "feminine" in tags and "masculine" not in tags else "m" if "masculine" in tags else None
    n = "s" if "singular" in tags else "p" if "plural" in tags else None
    return g + n if g and n else None


def verb_cells(tags: set[str]) -> list[tuple[str, str]]:
    """(tense, person) cells of one kaikki form; present cells are "ms" "fs" "mp" "fp"."""
    if "imperative" in tags:
        gn = _gn(tags)
        return [("imperative", {"ms": "אַתָּה", "fs": "אַתְּ", "mp": "אַתֶּם", "fp": "אַתֶּן"}[gn])] if gn else []
    if "present" in tags:
        return [("present", gn)] if (gn := _gn(tags)) else []
    tense = "past" if "past" in tags else "future" if "future" in tags else None
    if tense is None:
        return []
    number = "s" if "singular" in tags else "p" if "plural" in tags else None
    if number is None:
        return []
    if "first-person" in tags:
        return [(tense, "אֲנִי" if number == "s" else "אֲנַחְנוּ")]
    genders = [g for g in ("m", "f") if {"m": "masculine", "f": "feminine"}[g] in tags]
    table = {"second-person": {"ms": "אַתָּה", "fs": "אַתְּ", "mp": "אַתֶּם", "fp": "אַתֶּן"},
             "third-person": {"ms": "הוּא", "fs": "הִיא", "mp": "הֵם", "fp": "הֵן"}}
    for person, cells in table.items():
        if person in tags:
            return [(tense, cells[g + number]) for g in genders]
    return []


def verb_paradigm(word: str, forms: list[dict]) -> dict:
    """kaikki forms -> index paradigm: "forms" as ``verb_key`` keys (for the word-list
    lookup), the table and the infinitive in kaikki's own spelling, and "headword",
    the key of the pointed canonical form (the verb's index id)."""
    keys: set[str] = set()
    table: dict[str, dict[str, list[str]]] = {}
    inf: list[str] = []
    canonical = None
    for f in forms:
        form, tags = unicodedata.normalize("NFC", (f.get("form") or "").strip()), set(f.get("tags") or [])
        form = form.split(" \\ ")[-1]                   # a few tables: "יכולתי \ יָכֹלְתִּי" (unpointed \ pointed)
        if not re.search(f"[{LETTERS}]", form) or tags & _SKIP_TAGS:
            continue                                     # kaikki writes "-" for a missing form
        if "canonical" in tags:
            canonical = canonical or form
        elif "infinitive" in tags or ("error-unrecognized-form" in tags and form.startswith("ל")):
            if form not in inf:
                inf.append(form)
        else:
            for tense, person in verb_cells(tags):
                cell = table.setdefault(tense, {}).setdefault(person, [])
                if form not in cell:
                    cell.append(form)
        if (k := verb_index_form(form)) is not None:
            keys.add(k)
    head = verb_key(canonical) if canonical else None
    if head and TOKEN_RE.fullmatch(canonical):
        keys.add(head)
    p = {"forms": sorted(keys), "table": table, "participles": {"infinitive": inf} if inf else {}}
    if head:
        p["headword"] = head
        keep = next((v.get("persons") for k, v in _VERB_EXCEPTIONS.items() if verb_key(k) == head), None)
        if keep:
            _restrict_persons(p, keep)
    return p


# Past אַתְּ of a verb ending in ע / ח: kaikki has only the colloquial shva (יָדַעְתְּ); the
# normative form has a patach (יָדַעַתְּ). Groups: the guttural (with any dagesh), then תְּ.
_GUTTURAL_2FS = re.compile("([עח])\u05b0(ת[\u05b0\u05bc]{2})$")


def verb_expected_cells(p: dict, verbs: dict | None = None) -> dict[str, dict[str, list[str]]]:
    """kaikki's table in the appendix's persons: the four present forms spread over
    every person (אֲנִי, אֲנַחְנוּ: "masculine / feminine"), and the modern
    masculine-plural form also accepted for feminine plural future and imperative."""
    t = p.get("table", {})
    out = {tense: {k: list(v) for k, v in cells.items()} for tense, cells in t.items() if tense != "present"}
    for tense, fem, masc in (("future", "אַתֶּן", "אַתֶּם"), ("future", "הֵן", "הֵם"),
                             ("imperative", "אַתֶּן", "אַתֶּם")):
        extra = out.get(tense, {}).get(masc, [])
        if extra:
            cell = out[tense].setdefault(fem, [])
            cell += [v for v in extra if v not in cell]
    for v in list(out.get("past", {}).get("אַתְּ", [])):   # normative יָדַעַתְּ beside colloquial יָדַעְתְּ
        if (m := _GUTTURAL_2FS.search(v)):
            alt = v[:m.start()] + m.group(1) + "\u05b7" + m.group(2)
            if alt not in out["past"]["אַתְּ"]:
                out["past"]["אַתְּ"].append(alt)
    pres = t.get("present", {})
    if pres and p.get("headword") not in {verb_key(v) for v in _NO_PRESENT}:
        cells: dict[str, list[str]] = {}
        for person in _VERB_FINITE:
            if person in _BOTH_GENDERS:
                m, f = (pres.get(c, []) for c in _BOTH_GENDERS[person])
                vs = [f"{a} / {b}" for a in m for b in f]
            else:
                vs = next((pres.get(c, []) for c, ps in _PRESENT_CELLS.items() if person in ps), [])
            if vs:
                cells[person] = vs
        out["present"] = cells
    for tense, persons in p.get("absent", {}).items():   # a verb restricted to some persons
        for x in persons:
            out.get(tense, {}).pop(x, None)
    return {t: c for t, c in out.items() if c}


_BINYAN_HEAD = re.compile(r"\b(?:pa'al|nif'al|pi'el|pu'al|hif'il|huf'al|hitpa'el|hitpu'al) construction")


def verb_keep(rec: dict, p: dict) -> bool:
    """Index a verb page with a conjugation table or a headword line naming its binyan
    ("nif'al construction": נִרְאָה has no table). kaikki also has verb pages for single
    forms with neither and without a form-of tag ("לדבר": "To-infinitive of דיבר",
    "יכלה" = she could), which would compete with their own verb for the form's count."""
    head = " ".join(h.get("expansion", "") for h in rec.get("head_templates") or [])
    return bool(p["table"]) or bool(_BINYAN_HEAD.search(head))


def verb_lemmatizer(verbs: dict):
    """simplemma has no Hebrew: a form's lemma is the one kaikki verb whose paradigm
    has its key; a form with none, or several, is its own lemma (stays ambiguous)."""
    by_key: dict[str, set[str]] = {}
    for v, p in verbs.items():
        for f in p["forms"]:
            by_key.setdefault(f, set()).add(v)

    def lemmatize(form: str) -> str:
        vs = by_key.get(verb_key(form), set())
        return next(iter(vs)) if len(vs) == 1 else form
    return lemmatize


def verb_text_tokens(text: str) -> list[str]:
    return [form_key(t.replace(SEG, "")) for t in TOKEN_RE.findall(text)]


def verb_form_words(form: str) -> list[set[str]]:
    """A cell "רוֹצֶה / רוֹצָה" is one word in either gender; otherwise every word."""
    alts = [a.strip() for a in form.split("/")]
    if len(alts) > 1:
        return [{form_key(a) for a in alts}]
    return [{form_key(w)} for w in TOKEN_RE.findall(form)]


def verb_check_example(text: str, form: str, tense: str) -> list[str]:
    return [f"'{tok}': {why}" for tok, why in check_text(text)]


def _form_problems(where: str, form: str) -> list[str]:
    out = []
    if _LATIN_RE.search(form) or not TOKEN_RE.search(form):
        out.append(f"{where}: '{form}' is not Hebrew")
    for w in TOKEN_RE.findall(form):
        if len(re.findall(f"[{LETTERS}]", w)) > 1 and not POINTS_RE.search(w):
            out.append(f"{where}: '{w}' has no niqqud")
    if ACCENTS_RE.search(form) or _BIDI_RE.search(form):
        out.append(f"{where}: '{form}' has cantillation, meteg or bidi marks")
    return out


def verb_check_forms(g) -> list[str]:
    """Pointed forms, the present's two-gender cells, the binyan and the infinitive."""
    errs = _form_problems("infinitive", g.infinitive)
    if not strip_points(g.infinitive).startswith("ל"):
        errs.append(f"infinitive: '{g.infinitive}' should start with ל")
    if g.binyan not in BINYANIM:
        errs.append(f"binyan: '{g.binyan}' must be one of {list(BINYANIM)}")
    for t in g.tenses:
        for f in t.forms:
            where = f"{t.tense}.{f.person}"
            errs += _form_problems(where, f.form)
            two = t.tense == "present" and f.person in _BOTH_GENDERS
            parts = [x.strip() for x in f.form.split("/")]
            if two and (len(parts) != 2 or not all(parts)):
                errs.append(f"{where}: write both genders, masculine first: 'רוֹצֶה / רוֹצָה'")
            if not two and len(parts) > 1:
                errs.append(f"{where}: one form only (no '/')")
    return errs


class HebrewGenVerb(BaseModel):
    base: str
    translation: str
    binyan: str
    infinitive: str
    tenses: list[GenTense]


# This module is loaded from its file path (not sys.modules) with postponed
# annotations, so pydantic must be told what "GenTense" is.
HebrewGenVerb.model_rebuild(_types_namespace={"GenTense": GenTense})


_VERB_SHARES = """\
You estimate how a Hebrew word form's corpus count splits between its readings.
The corpus is Tatoeba: short everyday sentences (many questions, dialogue, first
and second person). Forms are pointed (niqqud) as an automatic vocalizer pointed
each occurrence in context, after splitting off the prefixes ו ה ב ל מ כ ש; a
count is per exact pointed form.

For each form you get its count and the readings to split between: one or more
verbs, named by their third person masculine singular past (the form is a form
of that verb), and "other" (every non-verb use: noun, adjective, preposition,
particle, ..., and any verb not offered). Present-tense forms are participles
and are often also nouns or adjectives (אוֹהֵב "lover", שׁוֹמֵר "guard"): give
those uses to "other". Give a share per offered reading, summing to 1.
Estimate realistically from your knowledge of modern Israeli Hebrew; a reading
that is technically possible but archaic, biblical or very rare gets ~0.
Auxiliary uses count for the verb (הָיָה with a present-tense verb, "would" or
"used to"). Give a one-line reason."""

_VERB_GEN = """\
You write conjugation tables for a modern Hebrew vocabulary book for English
speakers. Every Hebrew word is fully pointed (niqqud) in plene spelling (ktiv
male), the course's house style: the letters ו and י of plene spelling stay and
are pointed as plene pointing writes them (דִּיבֵּר, לִכְתּוֹב, הָיְיתָה, סִיפַּרְתִּי).
No cantillation, no meteg.

For the given verb (named by its third person masculine singular past, exactly
as given) produce:
- `base`: the verb exactly as given.
- `translation`: English infinitive gloss, e.g. "to be", "to want"; for a verb
  with several senses, the main one(s) in a few words.
- `binyan`: one of pa'al, nif'al, pi'el, pu'al, hif'il, huf'al, hitpa'el.
- `infinitive`: the infinitive with ל (לִהְיוֹת, לְדַבֵּר).
- `tenses`, in this order, with these ids: past, present, future, imperative.
  Persons for past, present and future, in order: אֲנִי, אַתָּה, אַתְּ, הוּא,
  הִיא, אֲנַחְנוּ, אַתֶּם, אַתֶּן, הֵם, הֵן. Imperative persons: אַתָּה, אַתְּ,
  אַתֶּם, אַתֶּן. If the verb has no imperative in use, omit the imperative
  tense; omit any person the verb lacks.
- Forms are standard modern Israeli Hebrew, one form per cell (the common one),
  without the pronoun and without any prefix:
  - present: the four participle forms, repeated under every person (אַתָּה and
    הוּא take the masculine singular, אַתְּ and הִיא the feminine singular,
    אַתֶּם and הֵם the masculine plural, אַתֶּן and הֵן the feminine plural).
    אֲנִי and אֲנַחְנוּ show both genders, masculine first, separated by " / ":
    אֲנִי "רוֹצֶה / רוֹצָה", אֲנַחְנוּ "רוֹצִים / רוֹצוֹת".
  - future and imperative אַתֶּן, הֵן: the modern form, the same as the
    masculine plural (תִּהְיוּ, יִהְיוּ, הֱיוּ), not the formal -נָה form.
  - imperative: the form used in speech (דַּבֵּר, לֵךְ, תֵּן).
- `examples`: for every tense and person, exactly one minimal, natural modern
  Hebrew example sentence using exactly that form, plus its English
  translation. Short (3-8 words), everyday words. Use the person's pronoun as
  the subject where Hebrew uses one (always in the present; in past and future
  it may be dropped for אֲנִי, אַתָּה, אַתְּ, אֲנַחְנוּ, אַתֶּם, אַתֶּן as usual).
  The form appears in the sentence exactly as in the table, as its own word:
  no prefix joined to it (write "וְאָז הוּא דִּיבֵּר", not "וְדִיבֵּר"). For אֲנִי
  and אֲנַחְנוּ in the present use one of the two forms, and make the English
  show which when it matters ("I (a woman) want"). Imperative examples are
  commands to the person of their row. Make the English show the gender of
  "you" where it matters ("you (to a woman)"). Every word fully pointed, names
  too; only these names: יוֹסִי, דָּנִי, עִידּוֹ, רוֹנִית, מָאיָה, לִיאַת and the
  cities יְרוּשָׁלַיִם, חֵיפָה, אֵילַת, נְתַנְיָה, טְבֶרְיָה, עַכּוֹ. Numbers as
  words, no digits, no Latin letters. Your pointing is checked word by word
  against an automatic vocalizer, so point carefully: dagesh, shin/sin dot,
  shva, hataf vowels, and the vowel a prefix takes. Vary the sentences; don't
  repeat the same frame across persons. English translations natural, not
  word-for-word."""

_VERB_REVIEW = """\
You review a modern Hebrew conjugation table and its example sentences for a
book for English speakers. Flag only real problems: a wrong or non-standard
form, wrong pointing (a wrong vowel, a missing or extra dagesh, shin/sin dot,
a prefix with the wrong vowel), an example that does not use the form of its
row, a gender or number agreement error, a Hebrew sentence that is
ungrammatical or unnatural, or an English translation that is wrong. Severity
"error" for wrong, "warning" for doubtful. `comment` is one short sentence
saying what to change. No issues -> empty list. Never praise.

Do not flag (these are settled decisions for this book):
- plene spelling with full pointing (דִּיבֵּר, לִכְתּוֹב, הָיְיתָה); qamats and
  qamats qatan (כָּל / כׇּל) are both fine;
- the present tense repeated under every person, and אֲנִי / אֲנַחְנוּ showing
  both genders "masculine / feminine" in one cell;
- future and imperative אַתֶּן / הֵן with the masculine-plural form (תִּהְיוּ,
  הֱיוּ) instead of the formal -נָה form;
- a dropped subject pronoun in the past or future (אֲנִי, אַתָּה, אַתְּ, אֲנַחְנוּ,
  אַתֶּם, אַתֶּן);
- no imperative for a verb without one in use;
- "add a note" or a transliteration: the book prints neither on rows."""

_VERB_REPAIR = """\
You repair a modern Hebrew conjugation table for a vocabulary book for English
speakers. You get the verb (binyan, infinitive, forms, one example sentence per
tense and person) and the issues raised on it. Act on every issue:
- If it points to a real error or a clearly unnatural sentence or translation,
  fix it: rewrite that example (Hebrew and/or English) so the problem is gone.
  Keep the rules for examples: short (3-8 words), everyday words, the form of
  the row exactly as in the table as its own word (no prefix joined to it),
  every word fully pointed in plene spelling, no cantillation or meteg, only
  the names יוֹסִי, דָּנִי, עִידּוֹ, רוֹנִית, מָאיָה, לִיאַת and the cities יְרוּשָׁלַיִם,
  חֵיפָה, אֵילַת, נְתַנְיָה, טְבֶרְיָה, עַכּוֹ, and a natural English translation that
  matches the Hebrew exactly. Change a *form* only if it is wrong for standard
  modern Israeli Hebrew; the table is checked against Wiktionary afterwards.
- A comment starting "Niqqud: the nakdan points" compares the sentence's
  pointing with Dicta's automatic vocalizer, word by word. The vocalizer is
  usually but not always right (it often confuses רוֹצֶה/רוֹצָה after אֲנִי,
  אַתְּ/אֶת, לְךָ/לֵךְ, שָׁם/שֵׁם, עִם/עַם): fix the pointing when it is right
  (change only the points), dismiss the comment when the text's pointing is
  the correct one in context.
- If it is not a real error (plene spelling, both genders in a present cell
  of אֲנִי / אֲנַחְנוּ, the modern feminine plural, a dropped pronoun, a request
  to add a note, a matter of taste), dismiss it and leave the text unchanged.
Return only what changes, as patches to the table: one patch per changed cell
(its tense and person as in the table, with only the new form, example text
and/or English translation; leave out what stays the same), a field patch for
a changed top-level field, and one action per issue: "fixed" or "dismissed"
with a short reason. A dismissed issue needs no patch. Cells and tenses cannot
be added or removed."""

VERBS = {
    "kaikki_url": "https://kaikki.org/dictionary/Hebrew/kaikki.org-dictionary-Hebrew.jsonl",
    "persons": _VERB_PERSONS,
    "finite_persons": _VERB_FINITE,
    "imperative": "imperative",
    "imperative_persons": _VERB_IMPERATIVE,
    "tenses": _VERB_TENSES,
    "optional_tenses": {"imperative", "present"},   # יָכוֹל has no imperative
    "paradigm": verb_paradigm,
    "keep_verb": verb_keep,
    "expected_cells": verb_expected_cells,
    "index_key": verb_key,
    "index_form": verb_index_form,
    "entry_base": verb_key,                     # entry bases are matched to kaikki ids by key
    "kaikki_only": True,                        # entry "verbs" יֵשׁ, צָרִיךְ have no paradigm (owner, 2026-12-11)
    "lemmatizer": verb_lemmatizer,
    "lemmatizer_name": ("kaikki (the one verb paradigm containing the form under a key that "
                        "ignores defective/plene spelling; several or none: ambiguous)"),
    "form_words": verb_form_words,
    "text_tokens": verb_text_tokens,
    "check_forms": verb_check_forms,
    "check_example": verb_check_example,
    "normalize_text": normalize_text,
    "bind_words": bind_words,
    "review_texts": review_texts,
    "check_ready": check_ready,
    "gen_model": HebrewGenVerb,
    "participles": lambda g: {"infinitive": unicodedata.normalize("NFC", g.infinitive)},
    "verb_note": lambda g: f"binyan: {g.binyan}",
    "tense_label": verb_tense_label,
    "verb_hint": verb_hint,
    "nonverb_example": "'אוֹהֵב' = lover",
    "prompts": {"shares": _VERB_SHARES, "gen": _VERB_GEN, "review": _VERB_REVIEW,
                "repair": _VERB_REPAIR},
    "notes": (
        "Hebrew (owner, 2026-12-11): forms and examples are fully pointed in plene spelling "
        "(ktiv male), like the word list; verbs are named by the third person masculine "
        "singular past. Tenses: past, present, future, imperative; `participles.infinitive` is "
        "the infinitive and each verb's notes start with its binyan. The present tense is a "
        "participle with four forms (masculine/feminine, singular/plural), repeated under every "
        "person (for הָיָה it is literary, 'is, exists': modern Hebrew expresses present 'to be' "
        "without a verb); אֲנִי and אֲנַחְנוּ show both genders, masculine first (רוֹצֶה / רוֹצָה). Future "
        "and imperative אַתֶּן / הֵן use the modern masculine-plural form (תִּהְיוּ, הֱיוּ); the "
        "formal -נָה form (תִּהְיֶינָה) is accepted by the cross-check but not printed. The "
        "imperative of רָצָה is the biblical one ('be pleased with, accept'), labelled and "
        "exemplified in that sense; modern Hebrew does not use it for 'want'. kaikki "
        "points its tables in defective spelling, so forms are compared ignoring the "
        "defective/plene difference. Every example was pointed again by Dicta's nakdan and each "
        "disagreement acted on by the repair pass (pointing fixed, or the nakdan overruled)."),
}
