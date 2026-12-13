"""Korean hooks for tools/frequency.py (see its docstring for the contract).

Owner decisions (2026-12-12/13) behind these hooks are in the context
korean/word-list. In short: particles, the copula and plural 들 are forms of
their own, verb and adjective forms stay whole, contractions stay whole, both
casual and polite forms are in the list. How a line is split is in
``korean/kiwi.py``; which subtitles are read in ``korean/corpus.py``.

``preprocess`` hands tools.frequency each line as its forms with spaces
between, so the default tokenizer sees one form per token. The Kiwi analysis is
cached in ``cache/korean/`` under the version and a hash of the corpus lines.

The content hooks (tools.checker, generate, repair, contrib) are at the end:
``split_text`` (a sentence's forms, by Kiwi), ``text_register`` (casual or
polite, from the endings), ``check_text``, ``normalize_text``, the hunspell
spelling flag (``review_texts``, ``check_ready``), ``PROMPT`` and the headword
romanization (``TRANSLIT``, ``check_translit``), and the cast (``PEOPLE``,
``PLACES``, ``NOT_CAST``).

For the book (tools.pdf): ``sound_rules`` and ``SOUND_RULES``, the sound-change
detectors of ``korean/sounds.py`` behind the "Sound" boxes.
"""

from __future__ import annotations

import hashlib
import sys
from collections import Counter
from multiprocessing import Pool
from pathlib import Path
from typing import Iterable, Iterator

from korean import kiwi, sounds
from korean.corpus import read_corpus  # noqa: F401  (hook)

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / "cache" / "korean"

EXPORT_URL = "https://object.pouta.csc.fi/OPUS-OpenSubtitles/v2024/raw/ko.zip"
SCRIPT = "HANGUL SYLLABLE"                             # no lone jamo (ㅋㅋ)
SHORT_WORDS = frozenset(map(chr, range(0xAC00, 0xD7A4)))   # one-syllable forms are words (나, 가, 네)
DEDUPE = False                                         # else everyday formulas (감사합니다) drop out
NOTES = (
    "Corpus: OpenSubtitles v2024 from OPUS (https://opus.nlpl.eu, subtitles from "
    "http://www.opensubtitles.org/), titles from 2010 on, one subtitle per title, credits and sound "
    "descriptions removed; word counts only. Split into forms with Kiwi (kiwipiepy "
    f"{kiwi.VERSION}): particles, the copula and plural 들 are forms of their own; verb forms and "
    "contractions stay whole. `register` marks forms that are casual or polite by themselves."
)

# A form gets a register when this share of its occurrences has it and
# almost none has the other.
MIN_SHARE, MAX_OTHER = 0.5, 0.05


def _load_names() -> dict[str, str]:
    """names.txt lines: `<form> <category>`. `#` starts a comment."""
    out: dict[str, str] = {}
    path = HERE / "names.txt"
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise ValueError(f"{path}:{n}: expected '<form> <category>'")
        if parts[0] in out:
            raise ValueError(f"{path}:{n}: {parts[0]!r} listed twice")
        out[parts[0]] = parts[1]
    return out


NAMES = _load_names()
_registers: dict[str, Counter] = {"casual": Counter(), "polite": Counter()}   # filled by preprocess


def preprocess(texts: Iterable[str]) -> Iterator[str]:
    counts: Counter = Counter()
    digest = hashlib.sha256()
    for t in texts:
        counts[t] += 1
        digest.update(t.encode() + b"\n")
    path = CACHE / f"kiwi-{kiwi.VERSION}-{digest.hexdigest()[:12]}.tsv"
    if not path.exists():
        print(f"analyzing {len(counts)} distinct lines with Kiwi -> {path}", file=sys.stderr)
        kiwi.write_cache(counts, path)
    del counts
    for c in _registers.values():
        c.clear()
    with path.open(encoding="utf-8") as fh, Pool() as pool:
        for count, text, marked in pool.imap(kiwi.segment, fh, 5000):
            for form, reg in marked:
                _registers[reg][form] += count
            for _ in range(count):
                yield text


def registers(counts: dict[str, int]) -> dict[str, str]:
    out = {}
    for form, n in counts.items():
        share = {reg: c[form] / n for reg, c in _registers.items()}
        for reg, other in (("casual", "polite"), ("polite", "casual")):
            if share[reg] >= MIN_SHARE and share[other] <= MAX_OTHER:
                out[form] = reg
    return out


def modernize(token: str) -> str:
    return token                                       # spelling is fixed in kiwi._spelling, by tag


def split_clitics(token: str) -> list[str]:
    return [token]                                     # already split by preprocess


def is_excluded(form: str) -> bool:
    return form in NAMES


# ---------------------------------------------------------------------------
# Content hooks: tools.checker, tools.generate, tools.repair, tools.contrib.
#
# Owner decisions (2026-12-13, korean/add-korean-register-and-word-splitting-
# support-to): a sentence is split into forms by Kiwi, the whole sentence at a
# time, with the rules that counted the corpus (``split_text``); its register
# is read from its endings by the same rules that marked the word list
# (``text_register``), and a sentence that mixes casual and polite is a
# violation; hunspell's ko_KR dictionary checks the spelling as a review flag
# that ``tools.repair flags`` can overrule (``review_texts``); headwords are
# romanized in the Revised Romanization as pronounced (``TRANSLIT``).
# ---------------------------------------------------------------------------

import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import unicodedata  # noqa: E402
from functools import lru_cache  # noqa: E402

_KIWI = None

# The course cast (owner, 2026-12-13): vowel-final given names, so no suffix 이
# (지민이가), and six cities. All are names.txt person/place lines; the other
# names.txt people and places (mostly foreign film characters) stay there so
# they never become word-list forms, but check_text flags them.
PEOPLE = ("민수", "준호", "현우",                 # male
          "유나", "지수", "미나")                 # female
CITIES = ("서울", "부산", "제주", "대구", "인천", "강릉")
PLACES = ", ".join(CITIES)
# Every names.txt person but the cast: never suggested to the model.
NOT_CAST = {f for f, c in NAMES.items() if c == "person"} - set(PEOPLE)

_NOT_HANGUL_RE = re.compile(r"[^\W\d_가-힣]+")      # letters outside Hangul syllables
_HANGUL_RE = re.compile(r"[가-힣]+")
_SPACES_RE = re.compile(r"\s+")


@lru_cache(maxsize=None)
def analyze(text: str) -> tuple[kiwi.Unit, ...]:
    """The text's forms as Kiwi and ``kiwi.units`` give them, with spellings
    fixed (``kiwi._spelling``) and their spans as written."""
    global _KIWI
    if _KIWI is None:
        _KIWI = kiwi.load()
        for name in PEOPLE + CITIES:          # kept whole before any particle
            _KIWI.add_user_word(name, "NNP")
    return tuple(kiwi.units(text, kiwi.morphs(_KIWI.tokenize(text))))


def split_text(text: str) -> list[str]:
    """Hook for tools.checker.tokenize: the forms of a sentence. A misspelled
    form counts as its fixed spelling here; ``check_text`` reports it."""
    return [u.form for u in analyze(text)]


def _person(form: str) -> bool:
    return NAMES.get(form) in ("person", "place")


def _register(u: kiwi.Unit) -> str | None:
    """``kiwi.register``, plus the formal propositive -ㅂ시다/-읍시다 (갑시다,
    시작합시다) as polite: the word-list rules (left as they were, the list is
    final) count it as casual."""
    if u.tags[-1] == "EF" and u.morphs[-1] in ("ᆸ시다", "읍시다"):
        return "polite"
    return kiwi.register(u)


def text_register(text: str) -> str | None:
    """Hook for the content tools: ``"polite"`` when a form in the text is
    polite (an ending in -요, -죠, -ㅂ니다, -ㅂ시다 ..., or 저/제가, 네 "yes"), ``"casual"``
    otherwise: a Korean sentence without a polite marker is casual (여기?,
    밥 먹었어?). None when it mixes both (``check_text`` reports it)."""
    regs = {r for u in analyze(text) if (r := _register(u))}
    if len(regs) > 1:
        return None
    return "polite" if regs == {"polite"} else "casual"


def check_text(text: str) -> list[tuple[str, str]]:
    """Hook for tools.checker: problems the known-words rule can't see."""
    out: list[tuple[str, str]] = []
    for m in _NOT_HANGUL_RE.finditer(text):
        out.append((m.group(), "not Hangul (write Korean words in Hangul, no Latin letters or Hanja)"))
    units = analyze(text)
    covered = [False] * len(text)
    for u in units:
        covered[u.start:u.end] = [True] * (u.end - u.start)
        written = text[u.start:u.end]
        if written != u.form:
            out.append((written, f"misspelled (write {u.form!r})"))
    for m in _HANGUL_RE.finditer(text):
        if not all(covered[m.start():m.end()]):
            out.append((m.group(), "not analyzed as Korean words (check the spelling and spacing)"))
    for u in units:
        if _person(u.form) and u.form not in PEOPLE and u.form not in CITIES:
            out.append((u.form, "name outside the cast (names: "
                        + " ".join(PEOPLE + CITIES) + ")"))
    marked = {}
    for u in units:
        if r := _register(u):
            marked.setdefault(r, []).append(u.form)
    if len(marked) > 1:
        out.append(("register", "mixes casual and polite ("
                    + "; ".join(f"{r}: {', '.join(fs)}" for r, fs in sorted(marked.items()))
                    + "); write the whole text in one register"))
    return out


def normalize_text(text: str) -> str:
    """NFC, single spaces, no space before . , ? ! …"""
    text = _SPACES_RE.sub(" ", unicodedata.normalize("NFC", text)).strip()
    return re.sub(r" +([.,?!…])", r"\1", text)


# --- hunspell (review flag) -------------------------------------------------

HUNSPELL_DICT = "ko_KR"            # Debian hunspell-ko, /usr/share/hunspell/
SPELLING_REVIEW = "Spelling: hunspell (ko_KR) does not accept"
_EDGE_RE = re.compile(r"^[^\w]+|[^\w]+$")


def check_ready() -> str | None:
    """Hook for tools.generate and tools.repair, run before any API call: why
    the checks can't run here (no Kiwi, no hunspell ko_KR), or None."""
    try:
        analyze("나는 학생이에요.")
    except (ImportError, RuntimeError) as e:
        return f"Korean needs kiwipiepy {kiwi.VERSION} (requirements.txt): {e}"
    if not shutil.which("hunspell"):
        return "Korean spelling check: no hunspell binary (apt install hunspell hunspell-ko)"
    r = subprocess.run(["hunspell", "-d", HUNSPELL_DICT, "-l"], input="학교\n", text=True,
                       capture_output=True)
    if r.returncode or r.stdout.strip() or "Can't open" in r.stderr:
        return f"Korean spelling check: hunspell has no {HUNSPELL_DICT} dictionary ({r.stderr.strip()})"
    return None


def _words(text: str) -> list[str]:
    """Space-separated words with the punctuation around them stripped; words
    holding a name (민수야, 서울에서) are skipped, hunspell doesn't know the cast."""
    names = {text[u.start:u.end] for u in analyze(text) if _person(u.form)}
    out = []
    for w in text.split():
        w = _EDGE_RE.sub("", w)
        if w and _HANGUL_RE.search(w) and not any(n in w for n in names):
            out.append(w)
    return out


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
    """Hook: one list of review comments per text (empty: hunspell accepts
    every word). Flags, not violations: ``tools.repair flags`` fixes the
    spelling or rejects the comment."""
    per_text = [_words(t) for t in texts]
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
        'Every inflected form counts as its own form: "있어요" being known does not make '
        '"있어" or "있었어요" known. Particles, the copula and plural 들 are forms of their own '
        'and are written joined to the word before them as usual: "학교에" uses 학교 + 에, '
        '"학생이에요" uses 학생 + 이에요, "친구들한테" uses 친구 + 들 + 한테, and each part must '
        'be allowed. Contractions are single forms (난, 그건, 뭘, 내가, 제가). Code splits '
        'every sentence with a morphological analyzer (Kiwi), so write standard spacing: '
        '"할 수 있어요" uses 할 + 수 + 있어요 whether spaced or not.'),
    "case_example": ". Korean has no capital letters, so in practice this never applies.",
    "clitic_rule": (
        "- Hangul only: no Latin letters, no Hanja, no digits. Standard spelling and "
        "spacing (띄어쓰기): particles and the copula joined to their word, dependent "
        "nouns and auxiliary verbs spaced (할 수 있어요, 먹고 싶어요)."),
    "homograph_example": '"이" = the subject particle, "this" and "two"; "네" = "yes" and "your"',
    "empty_meaning_example": '"는" as the topic particle before any noun is known',
    "spelling": "standard Seoul Korean in current standard spelling and spacing",
    "concept_id_examples": ('"particle.topic", "copula.polite", "register.casual_polite", '
                            '"verb.ending.yo", "negation.an"'),
    "extra_rules": """
KOREAN RULES:
- Register: the course teaches casual (반말) and polite (해요체, and -ㅂ니다 \
where natural) side by side. Each sentence and example is in ONE register \
from start to end; code reads it from the endings (any polite ending such as \
-요, -죠, -ㅂ니다, or 저/제가 makes it polite; none makes it casual) and \
rejects a sentence that mixes them (저는 ... 갈게, 너 ... 가요, 응 ... 고마워요). \
Mix the registers across an entry's sentences, roughly half each, and use \
the one the situation calls for: casual among friends, family and children; \
polite to strangers, at work, in shops. 너/넌/네가 are casual only, 저/제가 \
polite only; polite speech usually drops "you" or uses a name or title.
- The English shows the register only when it matters for the meaning; \
don't add "(polite)" or "(casual)" to every translation.
- Topic and subject: drop them where Korean naturally would; don't force \
나는/저는 into every sentence.
- Numbers as words (하나, 둘, 일, 이), never digits.
- Punctuation: . , ? ! as in English; no quotation marks around speech.
""",
    "review_rules": """
House style (deliberate; do not flag): casual (반말) and polite (해요체, \
-ㅂ니다) sentences are mixed on purpose; each one is consistent within \
itself, which code has checked. Dropped subjects and topics are fine. Do \
flag a register that doesn't fit the situation the sentence describes, \
wrong particles (은/는, 이/가, 을/를 after a consonant or vowel), wrong \
spacing, and nonstandard spelling.
A comment starting "Spelling: hunspell (ko_KR) does not accept" comes from \
a spelling dictionary. It is usually right about misspellings and spacing, \
but it doesn't know names or some colloquial forms (그치, 뭐래): fix the \
word when it is wrong, reject the comment when the text is correct.
""",
    "ahead_case": "every token (Korean has no case)",
    "ahead_clitic_rule": (
        "- Hangul only, no digits. Particles, the copula and plural 들 are joined to "
        "their word and count as forms of their own (학교에 = 학교 + 에); each part must be "
        "a listed form. Each sentence in one register (casual or polite), never mixed."),
}


# --- headword romanization (owner, 2026-12-13) ------------------------------

TRANSLIT = """\
You romanize Korean headwords for a vocabulary course for English speakers. \
For each form, write how it is pronounced, in the official Revised \
Romanization of Korean (South Korea, 2000):
- Romanize the pronunciation, not the letters: apply the sound changes \
inside the word (감사합니다 = gamsahamnida, 있어요 = isseoyo, 좋아 = joa, \
같이 = gachi, 없어 = eopseo, 몰라 = molla, 먹는 = meongneun).
- Letters: g k kk n d t tt r l m b p pp s ss j ch jj h ng; vowels a eo o \
u eu i ae e oe wi ya yeo yo yu yae ye wa wae wo we ui. A final ㄱ ㄷ ㅂ is \
k t p; ㄹ is r before a vowel and l elsewhere (ll for ㄹㄹ). Tense \
consonants are not written double unless the spelling has ㄲ ㄸ ㅃ ㅆ ㅉ.
- A hyphen only where a syllable break would otherwise be misread \
(jung-ang), and one at the start of a form that is written joined to the \
word before it: particles (-eun, -i, -ga, -e, -hante), the copula \
(-ieyo, -yeyo, -ya) and plural -deul. If a form is both (이 = the subject \
particle and "this"), follow the meaning listed first.
- Lowercase only, no accents, no spaces.
Return one item per headword: order and translit.
"""

_TRANSLIT_RE = re.compile(r"^-?[a-z]+(?:-[a-z]+)*$")
_NOT_RR_RE = re.compile(r"[cfqvxz]")


def check_translit(form: str, translit: str) -> list[str]:
    """Problems with one headword romanization (letters only; the sound
    changes are the model's and the owner's to check)."""
    if not _TRANSLIT_RE.match(translit):
        return ["use lowercase a-z with - only (a leading - for a joined form)"]
    if m := _NOT_RR_RE.search(translit.replace("ch", "")):
        return [f"{m.group()!r} is not a Revised Romanization letter"]
    return []


# --- sound-change boxes (tools.pdf, owner 2026-12-13) ------------------------

sound_rules = sounds.rules          # text -> [(rule id, word)], see korean/sounds.py
SOUND_RULES = sounds.RULES          # every id sound_rules can return
