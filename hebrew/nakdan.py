"""Vocalize and prefix-segment Hebrew sentences with Dicta's open models.

Run by ``hebrew/wordlist.py`` (``preprocess``) in its own venv, because the
models need torch and transformers 4.x (the audio venv has transformers 5,
under which both models break):

    uv venv -p 3.11 cache/nakdan-venv
    uv pip install -p cache/nakdan-venv/bin/python --index-strategy unsafe-best-match \\
        --extra-index-url https://download.pytorch.org/whl/cu124 -r hebrew/nakdan-requirements.txt

(use ``/whl/cpu`` on a host without CUDA). Usage, normally only via wordlist.py:

    cache/nakdan-venv/bin/python hebrew/nakdan.py IN.txt OUT.tsv

IN has one unpointed sentence per line. Each line of OUT is
``sentence \\t pointed \\t boundaries``: ``pointed`` is the nakdan's output with
every mater lectionis (silent א ו י it keeps) followed by ``MATRES`` (U+E000);
``boundaries`` is a comma-separated list of character offsets into the
sentence where a prefix (ו ה ב ל מ כ ש, כש …) ends and its word's stem begins.
Raw model output only: hebrew/wordlist.py turns it into course spelling, so
changing that step never needs the GPU again.

Models (both CC BY 4.0, Dicta: the Israel Center for Text Analysis), pinned to
revisions before the 2026-09-15 "Sync modeling code" commits, which break them:

- dicta-il/dictabert-large-char-menaked (niqqud)
- dicta-il/dictabert-seg (prefix segmentation)

Model files go to ``cache/hf`` (``HF_HOME``) unless HF_HOME is set.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
os.environ.setdefault("HF_HOME", str(REPO / "cache" / "hf"))

MENAKED = ("dicta-il/dictabert-large-char-menaked", "d311fbf7c403e50b040440e4859ac78064d025d0")
SEG = ("dicta-il/dictabert-seg", "6eb0bfefafd7f1addba10d922c2d637fb7fd4167")
MATRES = ""
CHUNK = 300      # characters per model call; longer sentences are cut at spaces
BATCH = 64


def chunks(text: str, size: int = CHUNK) -> list[tuple[int, str]]:
    """Cut `text` after spaces into contiguous (offset, piece) pieces of at most
    `size` characters where possible; the pieces concatenated give back `text`."""
    out: list[tuple[int, str]] = []
    start = 0
    while len(text) - start > size:
        cut = text.rfind(" ", start, start + size)
        end = cut + 1 if cut > start else start + size
        out.append((start, text[start:end]))
        start = end
    out.append((start, text[start:]))
    return out


def seg_boundaries(piece: str, words: list[list[str]]) -> list[int]:
    """Offsets in `piece` where a prefix ends, from dictabert-seg's output
    (one list per word: [word] or [prefix, stem])."""
    out: list[int] = []
    pos = 0
    for w in words:
        joined = "".join(w)
        if not joined or joined in ("[CLS]", "[SEP]", "[UNK]"):
            continue
        i = piece.find(joined, pos)
        if i < 0:
            continue
        if len(w) == 2 and w[0] and w[1]:
            out.append(i + len(w[0]))
        pos = i + len(joined)
    return out


def run(sentences: list[str]) -> list[tuple[str, list[int]]]:
    import torch
    from transformers import AutoModel, AutoTokenizer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    mt = AutoTokenizer.from_pretrained(MENAKED[0], revision=MENAKED[1])
    mm = AutoModel.from_pretrained(MENAKED[0], revision=MENAKED[1], trust_remote_code=True).to(dev).eval()
    st = AutoTokenizer.from_pretrained(SEG[0], revision=SEG[1])
    sm = AutoModel.from_pretrained(SEG[0], revision=SEG[1], trust_remote_code=True).to(dev).eval()

    pieces = [(i, off, p) for i, s in enumerate(sentences) for off, p in chunks(s)]
    pieces.sort(key=lambda x: len(x[2]))
    pointed: dict[tuple[int, int], str] = {}
    bounds: dict[int, list[int]] = {i: [] for i in range(len(sentences))}
    with torch.no_grad():
        for b in range(0, len(pieces), BATCH):
            batch = pieces[b:b + BATCH]
            texts = [p for _, _, p in batch]
            for (i, off, _), out in zip(batch, mm.predict(texts, mt, mark_matres_lectionis=MATRES)):
                pointed[i, off] = out
            for (i, off, p), words in zip(batch, sm.predict(texts, st)):
                bounds[i] += [off + k for k in seg_boundaries(p, words)]
            if b // BATCH % 50 == 0:
                print(f"nakdan: {b + len(batch)}/{len(pieces)}", file=sys.stderr, flush=True)
    result = []
    for i, s in enumerate(sentences):
        parts = [pointed[i, off] for off, _ in chunks(s)]
        result.append(("".join(parts), sorted(bounds[i])))
    return result


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    src, dst = (Path(a) for a in argv)
    sentences = src.read_text(encoding="utf-8").split("\n")
    if sentences and sentences[-1] == "":
        sentences.pop()
    with dst.open("w", encoding="utf-8") as fh:
        for s, (p, b) in zip(sentences, run(sentences)):
            fh.write(f"{s}\t{p}\t{','.join(map(str, b))}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
