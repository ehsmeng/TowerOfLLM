# TowerOfLLM

Using an LLM to generate human language courses by creating a
frequency-ordered n+1 sentence book, and an audio file per new word
and its example sentences.

The basic idea: Take a body of text representing the language, order
the words by frequency, take the most common word and form 10 example
sentences, then take the 2nd common word and form 10 example
sentences. Naturally some order flexibility need to be met to be able
to form sentences for the first words, but this is the essence of it.

We're starting with German. Each verb form is counted as a unique
word. E.g bin, bist, ist etc that are forms of the word "sein" all
have separate entries.

Every time a new grammatic rule/concept is used, there will be an
information section talking about it.

## Repos

This repo (the hub) holds the language-neutral tools (`tools/`), the task
coordination (`coga/`), and each language's inputs in `<lang>/` (e.g.
`german/`, `french/`, `hebrew/`, `korean/`, `spanish/`: `language.toml`, `order.txt`, `wordlist.py`,
`names.txt`, plus optional per-language files). Each course is published in its own
repo, with its outputs at the root (`json/`, `audio/`, the book PDFs):

- German: [TowerOfLLM-German](https://github.com/ehsmeng/TowerOfLLM-German)
- French: [TowerOfLLM-French](https://github.com/ehsmeng/TowerOfLLM-French)
- Hebrew (200 words): [TowerOfLLM-Hebrew](https://github.com/ehsmeng/TowerOfLLM-Hebrew)
- Korean (250 words): [TowerOfLLM-Korean](https://github.com/ehsmeng/TowerOfLLM-Korean)
- Spanish (in progress; first book, 200 words, done; audio follows): [TowerOfLLM-Spanish](https://github.com/ehsmeng/TowerOfLLM-Spanish)

Every tool takes the language's input directory and `--repo`, a checkout of
the course repo, e.g.
`python -m tools.checker german --repo ../TowerOfLLM-German`. Layout and data
format: [`docs/format.md`](docs/format.md).

## License

- **Code** (`tools/` and other source files, except the Coga files, fonts and
  voice clips below): MIT — see [`LICENSE`](LICENSE).
- **Course content** (the JSON data, audio and PDFs in each course repo, and
  the inputs under each language directory here, e.g. `german/`, except the
  file below):
  [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
- **`french/homophones.txt`**:
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). Built from
  pronunciations in [Wiktionary](https://en.wiktionary.org) (by its
  contributors, CC BY-SA 4.0), via [kaikki.org](https://kaikki.org/dictionary/French/).
  Changes: grouped by sound, then edited by hand.
- **Coga files**: the templates that
  [Coga](https://github.com/FastJVM/coga) installs are under the
  [Apache License 2.0](coga/LICENSE-coga.txt), not MIT: `AGENTS.md`,
  `CLAUDE.md` and, under `coga/`, `coga.toml`, `.gitignore`, `.gitattributes`,
  `recurring/`, `skills/`, `contexts/autonomy/` and `workflows/` (except
  `build/agent-then-review.md` and `review/word-list.md`, written here). Files
  changed here say so at the top.
- **Fonts** (`fonts/`, used to typeset the books):
  [SIL Open Font License 1.1](https://openfontlicense.org), not MIT. EB
  Garamond, Source Sans 3, Noto Serif/Sans Hebrew, Noto Serif/Sans KR (cut
  down to Hangul) and Gveret Levin; each family's copyright notice and license
  are in `fonts/OFL-*.txt`.
- **Voice clips** (`tools/ref_*.wav`, the reference clips the course voices
  imitate) are third-party material and are **not** covered by the MIT or
  CC BY 4.0 licenses above:
  - `ref_he.wav`, `ref_ko.wav`, `ref_ko_female.wav`: recordings from
    [Google FLEURS](https://huggingface.co/datasets/google/fleurs),
    [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes:
    silence trimmed, resampled to 24 kHz, volume normalised.
  - `ref_es.wav`: four recordings from the
    [Sharvard corpus](https://doi.org/10.7488/ds/75) (Aubanel, García
    Lecumberri and Cooke, 2014),
    [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). Changes: joined
    into one clip, silence trimmed, resampled to 24 kHz, volume normalised.
  - `ref_fr.wav`: synthetic speech made with the
    [Piper](https://huggingface.co/rhasspy/piper-voices) voice
    `fr_FR-siwis-medium`, trained on the
    [SIWIS French Speech Synthesis Database](https://doi.org/10.7488/ds/1705)
    (Yamagishi, Honnet, Garner and Lazaridis, 2017),
    [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  - `ref_de.wav`: two recordings by Thorsten Müller from the
    [Thorsten-Voice dataset](https://huggingface.co/datasets/Thorsten-Voice/TV-44kHz-Full)
    (subset `TV-2022.10-Neutral`, ids
    `dd01c488-10f3-a683-00cf-4d215f4d9b19---65c33f37c85e96d1144aefb1d4c9ff93` and
    `dd01c488-10f3-a683-00cf-4d215f4d9b19---54ce14910516f4eedfb205a6aa3b27b7`),
    [CC0](https://creativecommons.org/publicdomain/zero/1.0/). Changes: joined
    into one clip, silence trimmed, resampled to 24 kHz, volume normalised.

## Credits

- **Word frequencies** for German, French, Spanish and Hebrew are derived from
  sentences in the [Tatoeba](https://tatoeba.org) collection, licensed under
  [CC BY 2.0 FR](https://creativecommons.org/licenses/by/2.0/fr/).
- **Korean word frequencies** are derived from the OpenSubtitles v2024 corpus
  in [OPUS](https://opus.nlpl.eu), made from subtitles on
  [OpenSubtitles.org](http://www.opensubtitles.org/). See P. Lison and
  J. Tiedemann, 2016, *OpenSubtitles2016: Extracting Large Parallel Corpora
  from Movie and TV Subtitles*, LREC 2016.
- Only word counts are used from either source. The course sentences were
  written by an LLM (Claude). Some, especially short ones, may coincide with
  sentences that already exist, in Tatoeba, subtitles or elsewhere.
- **The course audio is synthetic**, generated with [Chatterbox
  Multilingual](https://github.com/resemble-ai/chatterbox). The
  course-language voices were made by imitating short reference clips,
  credited in each course repo's README; the English lines use Chatterbox's
  built-in voice. No speaker endorses this project or is affiliated with it.
