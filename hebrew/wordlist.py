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


def split_clitics(token: str) -> list[str]:
    if SEG not in token:
        return [token]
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


def modernize(token: str) -> str:
    return MODERN.get(token, token)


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
