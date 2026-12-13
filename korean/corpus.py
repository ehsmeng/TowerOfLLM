"""Read the OpenSubtitles v2024 Korean release (OPUS ``raw/ko.zip``) as lines.

Members are ``OpenSubtitles/raw/ko/<year>/<title>/<subtitle id>.xml``. Only
titles from ``FIRST_YEAR`` on are read (contemporary Korean; owner,
2026-12-12), and one subtitle per title (the largest file), so a film with six
versions counts once. From each ``<s>`` the text is kept without markup, sound
descriptions in brackets, music signs, invisible characters and leading
dialogue dashes. Lines without Hangul and subtitle credits are dropped.

The subtitle text is copyrighted film dialogue: it stays in ``cache/``
(gitignored), only word counts are published, and the owner wants the local
copy deleted once the word list is final.
"""

from __future__ import annotations

import html
import re
import unicodedata
import zipfile
from multiprocessing import Pool
from pathlib import Path
from typing import Iterator

FIRST_YEAR = 2010

SENTENCE_RE = re.compile(r"<s id=[^>]*>(.*?)</s>", re.S)
TAG_RE = re.compile(r"<[^>]*>")
INVISIBLE_RE = re.compile("[­​-‏‪-‮⁠-⁩﻿]")
ASIDE_RE = re.compile(r"\([^()]*\)|\[[^\[\]]*\]|\{[^{}]*\}|<[^<>]*>|（[^）]*）|[♪♬#]+")
CREDIT_RE = re.compile(r"자막|번역|싱크|씽크|https?:|www\.|\.com|\.net|\.kr|@|blog|제공|배급"
                       r"|수정:|감독:|릴리즈|영상 ?편집", re.I)
HANGUL_RE = re.compile(r"[가-힣]")


def clean(text: str) -> str:
    """One subtitle line as plain text; "" if it is a credit or has no Hangul."""
    text = INVISIBLE_RE.sub("", html.unescape(TAG_RE.sub(" ", text)))
    text = ASIDE_RE.sub(" ", unicodedata.normalize("NFC", text))
    text = " ".join(text.split()).lstrip("- ")
    return text if HANGUL_RE.search(text) and not CREDIT_RE.search(text) else ""


def members(infos: list[tuple[str, int]]) -> list[str]:
    """The files to read, from (name, size) pairs: year >= FIRST_YEAR, the
    largest file per title (ties: the last name), in name order."""
    best: dict[tuple[str, str], tuple[int, str]] = {}
    for name, size in infos:
        parts = name.split("/")
        if name.endswith(".xml") and len(parts) == 6 and parts[3].isdigit() and int(parts[3]) >= FIRST_YEAR:
            key = (parts[3], parts[4])
            best[key] = max(best.get(key, (-1, "")), (size, name))
    return sorted(name for _, name in best.values())


_zip: zipfile.ZipFile | None = None


def _open(path: Path) -> None:
    global _zip
    _zip = zipfile.ZipFile(path)


def _lines(name: str) -> list[str]:
    data = _zip.read(name).decode("utf-8", "replace")
    return [t for m in SENTENCE_RE.finditer(data) if (t := clean(m.group(1)))]


def read_corpus(path: Path) -> Iterator[tuple[int, str]]:
    with zipfile.ZipFile(path) as z:
        names = members([(i.filename, i.file_size) for i in z.infolist()])
    n = 0
    with Pool(initializer=_open, initargs=(path,)) as pool:
        for lines in pool.imap(_lines, names, 50):
            for text in lines:
                n += 1
                yield n, text
