---
name: course/repos
description: Why the project is a hub plus one TowerOfLLM-<Language> output repo per course, the owner decisions behind that split, and the checklist for standing up a new course repo.
---

# Hub and course repos

What lives where is in `coga/context.md` and `docs/format.md`. This topic
keeps why it is split that way and how to stand up a new course repo.

## Why the split (owner, 2026-12-03/05)

- Audio dominates the size: ~355 KB of mp3 per entry, ~0.37 GB per language
  at 1,000 words. Five languages in one repo would be ~3.6 GB, and GitHub
  advises staying under 1 GB. mp3s don't compress in git, and every
  regeneration stays in history.
- Split by language, not "audio vs text": a learner downloads one course, and
  a course's text and audio change in the same commit.
- Coga lives only in the hub: `[layout] contexts` must be inside the checkout
  (symlinks and submodules are rejected), so contexts can't be shared across
  repos. Course repos have no `coga/`.

## Fixed decisions

- Names: the hub stays `TowerOfLLM` (not renamed); courses are
  `TowerOfLLM-<Language>`.
- Course repos are flat: `json/`, `audio/` and the book PDFs sit at the root.
- The hub's history is never rewritten or force-pushed. It still holds the old
  German outputs (~321 MB), and that is accepted.
- Issues and corrections go to the hub, not the course repo.
- Licences: hub code is MIT; course content is CC BY 4.0. Each course repo's
  `LICENSE` is the official CC BY 4.0 legalcode text, so GitHub detects
  `cc-by-4.0`. This does not relicense the hub scripts.

## New course repo checklist

1. The owner creates the empty public GitHub repo. Agents don't run
   `gh repo create`.
2. Clone it next to the hub as `../TowerOfLLM-<Language>`. The first push
   from an empty clone is `git -C ../TowerOfLLM-<Language> push -u origin
   main`, because `tools.repo` fetches origin/main first and that fails on an
   empty remote.
3. Copy German's `README.md` and `LICENSE`. Keep `LICENSE` verbatim and adapt
   the README: examples, language-specific notes, and a "Status: in progress"
   note until the book and audio exist. Keep the CC BY 4.0 and Tatoeba
   attribution and the link back to the hub.
4. Set the GitHub description, the homepage (the hub) and the topics.
5. Add the course to `README.md` § Repos and to `coga/context.md`.
