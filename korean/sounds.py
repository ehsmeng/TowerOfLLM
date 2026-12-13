"""Korean sound-change detectors for the book's "Sound" boxes.

``korean/sounds.toml`` has the rules' titles and explanations (hand-written,
checked by the owner); this module finds which rules a written text shows, so
``tools.pdf`` can put each rule's box on the first entry that has it (owner,
2026-12-13). Detection is by spelling alone, on jamo, inside one written word:
no sound change across a space, and nothing spelling can't see (tensing after
the future modifier, 할 수 = hal ssu, is placed by hand in sounds.toml).

``rules(text)`` returns ``(rule id, word)`` pairs in text order. ``RULES`` is
every id it can return; sounds.toml rules without a hand placement must be
among them.
"""

from __future__ import annotations

import re

LEADS = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
TAILS = ("", *"ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ")
VOWEL_I = 20                                   # ㅣ, the 21st medial vowel
VOWEL_YEO = 6                                  # ㅕ: 혀 is 히 + 어 (닫혀 da-chyeo)

# Final consonants by how they sound before another consonant or at the end
# of a word: k, t or p. ㅎ is left out; it aspirates the next consonant.
K_FINALS = set("ㄱㄲㅋㄳㄺ")
T_FINALS = set("ㄷㅅㅆㅈㅊㅌ")
P_FINALS = set("ㅂㅍㅄㄿ")
STOPS = K_FINALS | T_FINALS | P_FINALS
H_FINALS = set("ㅎㄶㅀ")
DOUBLE_FINALS = set("ㄳㄵㄶㄺㄻㄼㄽㄾㄿㅀㅄ")
# Finals pronounced differently from their letter's own sound (ㅅ = t, ㅋ = k).
CHANGED_FINALS = set("ㄲㅋㅅㅆㅈㅊㅌㅍ")
PLAIN = set("ㄱㄷㅂㅈ")
TENSABLE = set("ㄱㄷㅂㅅㅈ")

RULES = frozenset({"voicing", "linking", "final-stops", "double-finals", "silent-h",
                   "aspiration", "tensing", "nasalisation", "r-to-n", "double-l",
                   "palatalisation"})

_WORD_RE = re.compile(r"[가-힣]+")


def syllables(word: str) -> list[tuple[str, int, str]]:
    """Each Hangul syllable as (initial consonant, vowel index, final consonant
    or "")."""
    out = []
    for ch in word:
        n = ord(ch) - 0xAC00
        out.append((LEADS[n // 588], n % 588 // 28, TAILS[n % 28]))
    return out


def pair_rules(a: tuple[str, int, str], b: tuple[str, int, str]) -> set[str]:
    """Rules shown where syllable ``a`` meets the next syllable ``b`` in a word."""
    tail, lead = a[2], b[0]
    out: set[str] = set()
    # not after ㄹ: the -ㄹ endings tense instead (할게 hal-kke), and spelling
    # can't tell them from a voiced ㄹ + consonant (갈비 gal-bi)
    if lead in PLAIN and (not tail or tail in "ㄴㅁㅇ"):
        out.add("voicing")                     # 여기 yeo-gi, 친구 chin-gu
    if ((tail in ("ㄷ", "ㅌ", "ㄾ") and b[:2] == ("ㅇ", VOWEL_I))
            or (tail == "ㄷ" and lead == "ㅎ" and b[1] in (VOWEL_I, VOWEL_YEO))):
        out.add("palatalisation")              # 같이 ga-chi, 굳이 gu-ji, 닫혀 da-chyeo
    elif lead == "ㅇ" and tail and tail != "ㅇ" and tail not in H_FINALS:
        out.add("linking")                     # 있어 i-sseo, 집에 ji-be
    if lead == "ㅇ" and tail in H_FINALS:
        out.add("silent-h")                    # 좋아 jo-a, 괜찮아 gwaen-cha-na
    if tail in DOUBLE_FINALS:
        out.add("double-finals")               # 없어 eop-seo, 괜찮아
    # not before a vowel (linking), ㅎ (aspiration) or ㄴ ㅁ ㄹ (nasalisation)
    if tail in CHANGED_FINALS and lead not in "ㅇㅎㄴㅁㄹ":
        out.add("final-stops")                 # 있다 it-tta, 못 해
    if (tail in STOPS and lead == "ㅎ") or (tail in H_FINALS and lead in "ㄱㄷㅈ"):
        out.add("aspiration")                  # 못해 mo-tae, 좋다 jo-ta
    if (tail in STOPS | set("ㄵㄻㄼㄾ") and lead in TENSABLE) or (tail in H_FINALS and lead == "ㅅ"):
        out.add("tensing")                     # 있다 it-tta, 학교 hak-kkyo
    if tail in STOPS | {"ㅎ"} and lead in "ㄴㅁ":
        out.add("nasalisation")                # 합니다 ham-ni-da, 있는 in-neun
    if lead == "ㄹ" and (tail in ("ㅁ", "ㅇ") or tail in STOPS):
        out.add("r-to-n")                      # 강릉 gang-neung
        if tail in STOPS:
            out.add("nasalisation")            # 국립 gung-nip
    if (tail == "ㄴ" and lead == "ㄹ") or (tail in ("ㄹ", "ㅀ", "ㄾ") and lead == "ㄴ"):
        out.add("double-l")                    # 연락 yeol-lak, 설날 seol-lal
    return out


def word_rules(word: str) -> set[str]:
    """Rules one written word (Hangul syllables only) shows."""
    s = syllables(word)
    out: set[str] = set()
    for a, b in zip(s, s[1:]):
        out |= pair_rules(a, b)
    if s and s[-1][2] in DOUBLE_FINALS:
        out.add("double-finals")               # 없 at a word's end: eop
    if s and s[-1][2] in CHANGED_FINALS:
        out.add("final-stops")                 # 것 geot, 밖 bak
    return out


def rules(text: str) -> list[tuple[str, str]]:
    """(rule id, word) for every rule a word of ``text`` shows, in text order;
    a word showing several rules gives one pair each, in ``RULES``-sorted order."""
    return [(r, w) for w in _WORD_RE.findall(text) for r in sorted(word_rules(w))]
