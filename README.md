# TowerOfLLM
Using an LLM to generate human language courses by creatomg a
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

## License

- **Code** (`tools/` and other source files): MIT — see [`LICENSE`](LICENSE).
- **Course content** (everything under each language directory, e.g.
  `german/`: JSON data, audio, and PDFs):
  [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

## Credits

- Word frequencies are derived from sentences in the
  [Tatoeba](https://tatoeba.org) collection, licensed under CC BY 2.0 FR.
  Only word counts are used; course sentences are newly written.
