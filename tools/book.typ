// Course book template. Language-neutral: everything comes from the book
// model that tools/pdf.py writes (sys.inputs.data). Explanations and glosses
// are English; target-language text is tagged with its language code so it
// hyphenates correctly.
//
// Right-to-left languages (language.dir == "rtl") keep this English,
// left-to-right book frame. Only target-language text runs right to left: its
// column swaps to the right of the English one (flush with the margin), and a
// target word quoted inside an English line is isolated in a box so the
// Unicode bidi algorithm can't reorder the words around it.

#let D = json(sys.inputs.at("data"))
#let L = D.language.code
#let RTL = D.language.at("dir", default: "ltr") == "rtl"
// Right-to-left text gets wider word spaces (this share of the font's word
// space), so readers see where one pointed word ends and the next begins
// (owner, 2026-12-13).
#let RTL_SPACE = 150%
// false: sentences and their translations break only between words (owner,
// 2026-12-15, for Spanish: "ca-sa", "Ma-drid" are hard on a beginner).
#let HYPHENATE = D.language.at("hyphenate", default: true)
#let B = D.book
#let LATER = B.first > 1   // not the course's first book: it builds on the words before it

// ---------------------------------------------------------------- palette
#let ink = rgb("#1f1c18")
#let muted = rgb("#6e675d")
#let faint = rgb("#a39a8c")
#let accent = rgb("#8c2f22")      // oxblood
#let tint = rgb("#f5efe3")        // warm paper tint for grammar boxes
#let rule-c = rgb("#d8cfbf")
#let review-c = rgb("#9a6a1f")    // reviewer notes: ochre "pencil"
#let ahead-c = rgb("#7a7266")     // notes on words borrowed from later pages

// The Noto fonts only supply what EB Garamond and Source Sans 3 lack (Hebrew
// letters and niqqud, Hangul), so Latin-script books are set as before.
#let serif = ("EB Garamond", "Noto Serif Hebrew", "Noto Serif KR")
#let sans = ("Source Sans 3", "Noto Sans Hebrew", "Noto Sans KR")
#let script-fonts = (   // credited in the colophon when the language's own name uses the script
  (script: regex("[\u{0590}-\u{05FF}]"), fonts: "Noto Serif Hebrew and Noto Sans Hebrew"),
  (script: regex("[\u{1100}-\u{11FF}\u{3130}-\u{318F}\u{AC00}-\u{D7AF}]"), fonts: "Noto Serif KR and Noto Sans KR"),
).filter(f => D.language.native_name.contains(f.script)).map(f => f.fonts)
// handwriting fonts of the script overview (Hebrew: Gveret Levin), also credited
#let hand-fonts = (D.at("script", default: (sections: ())).sections
  .map(sec => sec.at("handwriting", default: none)).filter(f => f != none).dedup())
// Korean breaks lines between words (at spaces), never between two syllables,
// but Unicode line breaking allows a break between any two Hangul syllables.
#let HANGUL = D.language.native_name.contains(regex("\p{Hangul}"))
// Speech registers (Korean: casual, polite): every sentence carries one. The
// first is the default and unmarked; the others are named, in grey, after the
// English (owner, 2026-12-13).
#let registers = D.language.at("registers", default: ())

#let pos-names = (
  ADJ: "adjective", ADP: "preposition", ADV: "adverb", AUX: "auxiliary verb",
  CCONJ: "conjunction", DET: "determiner", INTJ: "interjection", NOUN: "noun",
  NUM: "numeral", PART: "particle", PRON: "pronoun", PROPN: "proper noun",
  SCONJ: "subordinating conjunction", VERB: "verb", X: "other",
)

// ---------------------------------------------------------------- document
#set document(title: B.title, keywords: (D.language.name, "vocabulary"))
#set page(
  width: 155mm, height: 235mm,
  margin: (inside: 21mm, outside: 17mm, top: 19mm, bottom: 23mm),
  binding: left,
  footer: context {
    set text(font: sans, size: 7.5pt, fill: muted, number-type: "lining")
    let folio = text(fill: ink, str(counter(page).get().first()))
    let title = text(tracking: 0.1em, upper(B.title))
    if calc.odd(here().page()) { h(1fr); title; h(1.2em); folio } else { folio; h(1.2em); title; h(1fr) }
  },
)
#set text(font: serif, size: 10.5pt, fill: ink, lang: "en", number-type: "old-style",
          hyphenate: true, costs: (hyphenation: 80%))
#set par(justify: true, leading: 0.6em, spacing: 0.9em)
#show heading: it => none   // headings exist only for PDF bookmarks
// RTL: a right-to-left phrase quoted in English text (glosses, morphology,
// explanations: plain strings in the data) is isolated in a box, or a digit or
// "+" next to it would join its run (`שֶׁל + 1st person` -> `1 + שֶׁלst`).
// Words joined by spaces or "..." stay one phrase; ", / = +" split phrases, so a
// list reads left to right. Text set right to left (target()) is left alone.
#show: doc => if RTL {
  let rtl-letter = "[\\p{Hebrew}\\p{Arabic}]"
  show regex(rtl-letter + "+(?:(?:\\s+|\\.\\.\\.\\s*|…\\s*)" + rtl-letter + "+)*"): it => context {
    if text.dir == rtl { it } else { box(text(spacing: RTL_SPACE, it)) }
  }
  doc
} else { doc }
// Hangul: box every space-delimited run that contains Hangul (with its
// punctuation and particle hyphens), so a line can only break at a space.
// The space between two Korean words is widened (KO_SPACE of the font's word
// space): the Latin fonts' space is thin next to full-width Hangul syllables,
// and readers could hardly see where a word ends (owner, 2026-12-13).
#let KO_SPACE = 250%
#show: doc => if HANGUL {
  show regex("[^\\s]*\\p{Hangul}[^\\s]*"): box
  // after the box rule, so it runs first: on the text, before the words are boxed
  show regex("[^\\s]*\\p{Hangul}[^\\s]*(?: +[^\\s]*\\p{Hangul}[^\\s]*)+"): it => text(spacing: KO_SPACE, it)
  doc
} else { doc }

#let target(body) = if RTL { text(lang: L, dir: rtl, spacing: RTL_SPACE, body) } else { text(lang: L, body) }
// A target word inside an English line.
#let quoted(body) = if RTL { box(target(body)) } else { target(body) }
// Rows of target text over (or beside) English. LTR: one paragraph, as before.
// RTL: separate paragraphs, so each runs in its own direction, right-aligned.
#let over(a, b, gap: 0.45em) = if RTL {
  set align(right)
  set par(spacing: gap)
  block({ set text(dir: rtl); a })
  block(text(dir: ltr, b))
} else { a; linebreak(); b }
#let label-caps(body, fill: accent, size: 6.8pt) = text(
  font: sans, size: size, weight: "semibold", tracking: 0.13em, fill: fill,
  number-type: "lining", upper(body))
#let ornament = box(line(length: 14mm, stroke: 0.6pt + accent))

// What this book actually contains, so the front matter only describes that.
#let has-reviews = D.stats.reviews > 0 or D.entries.any(e =>
  e.review.len() > 0 or e.meanings.any(m => m.review.len() > 0) or
  e.grammar.any(c => c.review.len() > 0 or c.examples.any(x => x.review.len() > 0)))
#let first-ahead = {   // the first borrowed-words note in the book: the legend's sample
  let found = none
  for e in D.entries {
    for m in e.meanings {
      for s in m.sentences { if found == none and s.ahead.len() > 0 { found = s.ahead } }
    }
    if found != none { break }
  }
  found
}

#let first-marked = {   // the first sentence in a non-default register: the legend's sample
  let found = none
  if registers.len() > 1 {
    for e in D.entries {
      for m in e.meanings {
        for s in m.sentences {
          if found == none and s.at("register", default: none) not in (none, registers.first()) {
            found = (text: s.text, en: s.en, register: s.register, review: ())
          }
        }
      }
      if found != none { break }
    }
  }
  found
}

// ---------------------------------------------------------------- pieces
#let note-label = "NOTE"
#let review-note(t, fill: review-c) = block(
  above: 0.35em, below: 0.25em, inset: (left: 2.4mm, y: 0.5mm),
  stroke: (left: 0.6pt + fill), breakable: false,
)[
  #set par(justify: false, leading: 0.48em)
  #set text(font: sans, size: 7.4pt, fill: fill, number-type: "lining", hyphenate: true)
  #text(weight: "semibold", tracking: 0.09em, note-label)#h(0.55em)#t
]

// Under an ahead sentence: the forms it borrows from later pages.
#let ahead-note(words) = review-note(fill: ahead-c, {
  [Uses #if words.len() == 1 [a word] else [words] from later in the course: ]
  words.map(w => [#quoted(text(font: serif, size: 8.6pt, style: "italic", w.form)) (#w.order)]).join(", ")
  [.]
})

// After the English of a sentence in a non-default register: " · polite".
#let rmark(s) = {
  let r = s.at("register", default: none)
  if r != none and r != registers.first() { text(style: "normal", fill: faint)[ · #r] }
}

#let gmark(nums) = if nums.len() > 0 {
  h(0.2em)
  let mark = super(typographic: false, size: 6.4pt, baseline: -0.45em,
        text(font: sans, fill: accent, weight: "semibold", number-type: "lining",
             nums.map(n => "§" + str(n)).join(" ")))
  if RTL { box(text(dir: ltr, mark)) } else { mark }
}

// Target language | English rows (English | target for RTL), with reviewer
// remarks spanning both columns.
#let pairs(items, size: 10.5pt, row-gap: 0.5em) = {
  let cells = ()
  for s in items {
    let t = text(size: size, target(s.text)) + gmark(s.at("grammar", default: ()))
    let en = text(size: size - 0.5pt, style: "italic", fill: muted, { s.en; rmark(s) })
    if RTL { cells.push(en); cells.push({ set text(dir: rtl); t }) } else { cells.push(t); cells.push(en) }
    let ahead = s.at("ahead", default: ())
    if ahead.len() > 0 {
      cells.push(grid.cell(colspan: 2, inset: (left: 3mm, bottom: 0.15em), ahead-note(ahead)))
    }
    for r in s.review {
      cells.push(grid.cell(colspan: 2, inset: (left: 3mm, bottom: 0.15em), review-note(r)))
    }
  }
  set par(justify: false)
  set text(hyphenate: HYPHENATE)
  grid(columns: (1fr, 1fr), column-gutter: 5mm, row-gutter: row-gap, ..cells)
}

#let concept-box(c) = block(
  width: 100%, fill: tint, stroke: (left: 1.4pt + accent),
  inset: (left: 4.5mm, right: 4mm, top: 3.4mm, bottom: 3.8mm),
  above: 1.0em, below: 1.0em, breakable: true,
)[
  #block(below: 0.5em, label-caps("Grammar  §" + str(c.number)))
  #block(below: 0.6em, text(size: 12pt, weight: "semibold", c.title))
  #set text(size: 10pt)
  #c.explanation
  #if c.examples.len() > 0 {
    v(0.25em)
    pairs(c.examples, size: 9.8pt, row-gap: 0.4em)
  }
  #if c.related.len() > 0 {
    v(0.2em)
    set text(size: 8.4pt, fill: muted)
    [_See also_ ]
    c.related.map(r => {
      r.title
      if r.number != none { [ (§#r.number, word #r.entry)] }
    }).join("; ")
  }
  #for r in c.review { review-note(r) }
]

// Sound-change rule (sounds.toml, Korean): on the first entry that shows it.
// A fixed example with its pronunciation, then the word on this page that shows
// the rule (placed by tools/pdf.py at every render, so it moves with the data).
#let sound-box(r) = block(
  width: 100%, fill: tint, stroke: (left: 1.4pt + accent),
  inset: (left: 4.5mm, right: 4mm, top: 3.4mm, bottom: 3.8mm),
  above: 1.0em, below: 1.0em, breakable: true,
)[
  #block(below: 0.5em, label-caps(r.label))
  #block(below: 0.6em, text(size: 12pt, weight: "semibold", r.title))
  #set text(size: 10pt)
  #r.explanation
  #if r.example != none or r.word != none {
    v(0.25em)
    set par(justify: false)
    if r.example != none {
      text(size: 11pt, target(r.example)); text(fill: muted)[ sounds like ]; text(style: "italic", r.translit)
    }
    if r.example != none and r.word != none { h(1.2em) }
    if r.word != none {
      text(size: 8.4pt, fill: muted)[On this page: ]
      text(size: 11pt, target(r.word))
      if r.word_translit != none { text(fill: muted)[ · ]; text(style: "italic", r.word_translit) }
    }
  }
]

#let meaning-head(i, n, mn, e) = {
  let bits = (pos-names.at(mn.pos, default: mn.pos),)
  if mn.morph != none { bits.push(mn.morph) }
  block(above: 1.25em, below: 0.6em, sticky: true, {
    set par(justify: false)
    if n > 1 { text(fill: accent, weight: "semibold", number-type: "lining", str(i)); h(0.6em) }
    text(weight: "medium", size: 11pt, mn.gloss)
    if mn.base != e.base and mn.base != e.form { text(fill: muted)[ · _of_ #quoted(mn.base)] }
    linebreak()
    text(font: sans, size: 7.6pt, fill: muted, bits.join(" · "))
  })
  for r in mn.review { review-note(r) }
}

#let entry-page(e) = {
  pagebreak(weak: true)
  heading(level: 2, bookmarked: true)[#e.order #e.form]
  // header
  context {
    let num = text(size: 34pt, fill: accent, number-type: "lining", str(e.order))
    let indent = measure(num).width + 4mm
    // room for what hangs below the headword: niqqud, low Hangul, Latin descenders (y, qué)
    set par(justify: false, leading: if RTL { 0.9em } else if HANGUL { 0.7em } else { 1em }, hanging-indent: indent)
    num; h(4mm); text(size: 30pt, weight: "semibold", target(e.form))
    linebreak()
    let translit = e.at("translit", default: none)
    if translit != none { text(size: 12.5pt, fill: muted, translit); text(size: 12.5pt, fill: faint)[ · ] }
    let translation = text(size: 12.5pt, style: "italic", fill: muted, e.translation)
    if RTL or HANGUL { translation } else {
      // a translation of two lines keeps normal spacing (German etwa): the 1em is for the headword
      box(width: 100% - indent, { set par(leading: 0.5em, hanging-indent: 0pt); translation })
    }
  }
  v(if RTL or HANGUL { 0.6em } else { 0.4em })   // Latin: given back for the 1em above, so fewer pages spill
  line(length: 100%, stroke: 0.5pt + rule-c)
  v(-0.55em)
  {
    set text(font: sans, size: 7pt, fill: faint, number-type: "lining")
    if e.base != e.form [form of #quoted(e.base) #h(0.8em)]
    h(1fr)
    [frequency rank #e.frequency_rank · #e.count occurrences]
  }
  for r in e.review { review-note(r) }
  // grammar commentary first, then the sentences
  for c in e.grammar { concept-box(c) }
  for r in e.at("sounds", default: ()) { sound-box(r) }
  let n = e.meanings.len()
  for (i, mn) in e.meanings.enumerate(start: 1) {
    meaning-head(i, n, mn, e)
    if mn.sentences.len() > 0 { pairs(mn.sentences) } else {
      text(size: 9.5pt, style: "italic", fill: faint)[No sentences yet: they need words that come later in the course.]
    }
  }
}

// ---------------------------------------------------------------- front matter
#page(footer: none)[
  #set align(center)
  #set par(justify: false)
  #v(26%)
  #label-caps(D.language.native_name, size: 8pt)
  #v(1.2em)
  #block(width: 62%, text(size: 30pt, weight: "medium", number-type: "lining", hyphenate: false, B.title))
  #if B.subtitle != none { v(0.4em); text(size: 13pt, style: "italic", fill: muted, B.subtitle) }
  #v(2.2em)
  #ornament
  #v(1fr)
  #if B.pilot {
    label-caps("Pilot edition", size: 7.5pt)
    linebreak()
    text(size: 10pt, fill: muted, number-type: "lining")[words #B.first–#B.last of #B.planned_last]
  }
  #v(8%)
]

#page(footer: none)[
  #set text(size: 8.6pt, fill: muted)
  #set par(justify: false, leading: 0.55em, spacing: 1.1em)
  #v(1fr)
  *#B.title* \
  #D.language.name · words #B.first–#B.last#if B.pilot [ (pilot edition; the book will cover #B.first–#B.planned_last)]

  This book and its data are licensed under the *Creative Commons Attribution 4.0
  International License* (CC BY 4.0). You may copy, share and adapt them for any
  purpose, provided you give appropriate credit and indicate changes.
  #link("https://creativecommons.org/licenses/by/4.0/")

  *Word frequencies.* #D.language.source.
  #if D.language.source_url != none [#link(D.language.source_url).]
  The learning order follows these counts, moved by a few places where that lets
  early sentences be formed.

  *How the content was made.* Sentences, translations and grammar notes were
  written by a language model#if D.models.len() > 0 [ (#D.models.join(", "))] and
  checked by program: every sentence uses only words taught up to its page#if LATER [, here or in an
  earlier book],
  plus names, except for a few marked sentences that borrow words from later
  pages. An automatic reviewer then read everything#if has-reviews [; its remarks are
  printed where they apply, marked #text(font: sans, size: 7pt, weight: "semibold", tracking: 0.09em, fill: review-c, note-label).] else [; what it flagged was
  corrected or checked and left as is.] Some sentences, especially short ones, may
  coincide with sentences that already exist elsewhere.

  #if D.contributors.len() > 0 [
    *Thanks.* Some example sentences were suggested by readers and are printed
    as they wrote them. Thank you to #D.contributors.join(", ", last: " and ").
  ]

  #if script-fonts.len() == 0 [Set in EB Garamond and Source Sans 3 (SIL Open Font License).] else [Set in
  EB Garamond and Source Sans 3, with #script-fonts.join(" and ") for the #D.language.name#if hand-fonts.len() > 0 [
  and #hand-fonts.join(" and ") for the handwritten letters]
  (all SIL Open Font License).] Typeset with Typst.

  Built #D.built · #D.stats.entries words · #D.stats.sentences sentences ·
  #D.stats.concepts grammar notes
]

#page(footer: none)[
  #heading(level: 1, bookmarked: true)[How to use this book]
  #v(6%)
  #align(center, text(size: 18pt, weight: "medium")[How to use this book])
  #v(1.4em)
  #set par(spacing: 1em)
  Each page teaches one #D.language.name word form, in the order you should
  learn them: the most frequent words first. The large number is the word's
  place in that order; the word index at the back uses these numbers.

  Under the word come its *grammar notes*, then its *example sentences*, grouped
  by meaning when a word has more than one. #if LATER [This book continues the
  course and assumes you know words 1–#(B.first - 1) from the earlier books. Every
  sentence uses only those words and the ones on its own page and earlier pages.] else [Every
  sentence uses only words from its own page and earlier pages, so you can read
  the book from the front and understand every line.] Names of people and places are the only exception,
  apart from a few marked sentences (see below).

  A grammar point is explained once, on the page where it first appears, and
  numbered with #text(font: sans, fill: accent, weight: "semibold", size: 8pt, "§"). The same
  mark after a sentence shows where that point is at work.#if LATER [ The numbers
  run through the whole course, so this book does not start at §1; a lower
  number is explained in an earlier book.]

  Some meanings can't be shown yet with the words you know: an article, say,
  before you have met any nouns. Those meanings still get a sentence, which
  borrows a word or two from later pages. A grey note under it lists the
  borrowed words with their numbers#if first-ahead == none [.] else [:]

  #if first-ahead != none { block(above: 0.7em, below: 1.2em, ahead-note(first-ahead)) }

  #if registers.len() > 1 [
    Every #D.language.name sentence is #registers.map(r => [_#{r}_]).join(", ", last: " or ").
    #if registers == ("casual", "polite") [Casual speech is for friends, family and children; polite speech is for
    strangers, older people and most adults you don't know well.]
    #registers.slice(1).map(r => upper(r.first()) + r.slice(1)).join(" and ") sentences
    say so after the English:

    #if first-marked != none { block(above: 0.7em, below: 1.2em, pairs((first-marked,))) }
  ]

  #if has-reviews [
    Ochre notes come from an automatic reviewer. They point out a sentence or
    translation that may be unusual or imprecise; read the sentence with that in
    mind:

    #block(above: 0.7em, below: 1.2em, review-note[The English is freer than the #D.language.name here.])
  ]

  #v(1fr)
  #align(center, ornament)
  #v(1fr)
]

// ---------------------------------------------------------------- reading the script
// Optional (script.toml: Hebrew, Korean): tables of signs with their names, sounds and
// an example word, before the word pages.
#let S = D.at("script", default: none)
#let script-table(sec) = {
  block(above: 1.8em, below: 0.7em, sticky: true, label-caps(sec.title, size: 7.5pt))
  if sec.intro != none { block(below: 0.9em, sticky: true, text(size: 9.6pt, sec.intro)) }
  set par(justify: false, leading: 0.55em)
  let hand = sec.at("handwriting", default: none)   // font of a handwritten column
  let cells = ()
  for r in sec.rows {
    // right-to-left signs and examples flush right, others flush left
    cells.push(align(if RTL { right } else { left }, text(size: 18pt, target(r.sign))))
    if hand != none {
      // the font's own word space is too narrow to part a pair such as נ ן
      cells.push(align(if RTL { right } else { left },
        text(font: hand, size: 19pt, target(r.hand.split(" ").join(h(0.7em))))))
    }
    cells.push(text(size: 9.8pt, style: "italic", r.name))
    cells.push(text(size: 9.4pt, r.sound))
    cells.push(if r.example != none {
      set align(if RTL { right } else { left })
      text(size: 12pt, target(r.example))
      linebreak()
      text(size: 8pt, fill: muted, r.translit)
      if r.order != none {
        text(font: sans, size: 7pt, fill: accent, weight: "semibold", number-type: "lining")[ #h(0.15em)#r.order]
      }
    })
  }
  grid(columns: if hand != none { (13mm, 16mm, 17mm, 1fr, 25mm) } else { (13mm, 23mm, 1fr, 25mm) },
       column-gutter: 3.5mm, align: horizon,
       stroke: (x, y) => if y > 0 { (top: 0.3pt + rule-c) },
       inset: (x: 0pt, y: 0.5em), ..cells)
}
#if S != none {
  page(footer: none, {
    heading(level: 1, bookmarked: true, S.title)
    v(2%)
    align(center, text(size: 18pt, weight: "medium", S.title))
    v(1.2em)
    set par(spacing: 1em)
    if S.intro != none { S.intro }
    if S.sections.any(sec => sec.rows.any(r => r.order != none)) [
      A red number after an example is that word's number in this book.
    ]
    for sec in S.sections { script-table(sec) }
  })
}

// ---------------------------------------------------------------- word pages
#pagebreak(to: "odd")
#heading(level: 1, bookmarked: true)[Words #B.first–#B.last]
#counter(page).update(1)
#for e in D.entries { entry-page(e) }

// ---------------------------------------------------------------- appendix
#let section-title(t, sub: none) = {
  pagebreak(to: "odd", weak: true)
  heading(level: 1, bookmarked: true, t)
  v(12%)
  align(center, {
    label-caps("Appendix", size: 7.5pt)
    v(0.5em)
    text(size: 22pt, weight: "medium", t)
    if sub != none { v(0.2em); text(style: "italic", fill: muted, sub) }
  })
  v(2em)
}

// One tense: person (with English) | form | minimal sentence over its translation.
// RTL mirrors the columns: sentence | form | person.
#let tense-table(t) = block(breakable: false, width: 100%, above: 1.5em, below: 0.4em, {
  block(below: 0.7em, sticky: true, label-caps(t.label, size: 6.8pt))
  set par(justify: false, leading: 0.45em)
  set text(hyphenate: HYPHENATE)
  let cells = ()
  for r in t.forms {
    let row = ()
    row.push({
      let p = text(size: 9.6pt, target(r.person))
      if r.person_en != none {
        over(p, text(font: sans, size: 6.9pt, fill: muted, hyphenate: false, r.person_en))
      } else { p }
    })
    row.push({
      set align(right) if RTL
      set text(dir: rtl) if RTL
      text(size: 10.5pt, weight: "semibold", hyphenate: false, target(r.form))
    })
    row.push(if r.example != none {
      over(text(size: 9.8pt, target(r.example.text)),
           text(size: 8.6pt, style: "italic", fill: muted, r.example.en))
    })
    cells += if RTL { row.rev() } else { row }
  }
  grid(columns: if RTL { (1fr, 31mm, 27.5mm) } else { (27.5mm, 31mm, 1fr) }, column-gutter: 3mm,
       stroke: (x, y) => if y > 0 { (top: 0.3pt + rule-c) },
       inset: (x: 0pt, y: 0.42em), ..cells)
})

#let A = D.appendix
#if A != none [
#section-title(
  "The " + str(A.wanted) + " most common verbs",
  sub: "with full conjugation tables",
)
#if A.illustrative {
  review-note[Illustrative: the verb data for this book is not generated yet.
  This shows #A.verbs.len() of #A.wanted verbs, from the format example.]
}
#for vb in A.verbs {
  pagebreak(weak: true)
  heading(level: 2, bookmarked: true, vb.base)
  block(below: 0.95em, {
    text(size: 24pt, weight: "semibold", target(vb.base))
    h(0.6em)
    text(size: 13pt, style: "italic", fill: muted, vb.translation)
  })
  if vb.participles.len() > 0 {
    set text(font: sans, size: 7.8pt, fill: muted)
    // participles (German "past", French "present"), the Spanish gerund and, as Hebrew has none, the infinitive
    vb.participles.pairs().map(((k, f)) => {
      if k in ("infinitive", "gerund") [#k] else [#k participle]
      [ #text(font: serif, size: 10pt, fill: ink, quoted(f))]
    }).join(h(1.5em))
  }
  line(length: 100%, stroke: 0.5pt + rule-c)
  for t in vb.tenses { tense-table(t) }
}
]

// ---------------------------------------------------------------- indexes
#let leader-row(left, right) = box(width: 100%, {
  left
  box(width: 1fr, inset: (x: 0.25em), repeat(text(fill: rule-c, ".")))
  text(number-type: "lining", size: 8.5pt, fill: muted, right)
})

// Index headings: an accented or ligature initial files under its base letter,
// matching the sort order from tools/pdf.py (sort_key), unless the language
// counts it as a letter of its own (Spanish Ñ).
#let own-initials = D.language.at("index_letters", default: ())
#let initial-fold = (
  "À": "A", "Á": "A", "Â": "A", "Ã": "A", "Ä": "A", "Å": "A", "Æ": "A", "Ç": "C",
  "È": "E", "É": "E", "Ê": "E", "Ë": "E", "Ì": "I", "Í": "I", "Î": "I", "Ï": "I",
  "Ñ": "N", "Ò": "O", "Ó": "O", "Ô": "O", "Õ": "O", "Ö": "O", "Ø": "O", "Œ": "O",
  "Ù": "U", "Ú": "U", "Û": "U", "Ü": "U", "Ý": "Y", "Ÿ": "Y",
)

#pagebreak(to: "odd", weak: true)
#heading(level: 1, bookmarked: true)[Index of words]
#align(center, text(size: 18pt, weight: "medium")[Index of words])
#align(center, text(size: 9pt, style: "italic", fill: muted)[numbers refer to words, not pages])
#v(1.2em)
#{
  set par(justify: false, spacing: 0.32em)
  set text(size: 9.6pt)
  columns(3, gutter: 6mm, {
    let initial = none
    for x in D.index {
      let c = x.form.codepoints().first()
      let first = upper(c)   // a letter without its niqqud
      if first not in own-initials { first = initial-fold.at(first, default: first) }
      // before upper(): upper("ß") is two characters, and to-unicode takes one
      let cp = str.to-unicode(c)
      if cp >= 0xAC00 and cp <= 0xD7A3 {   // a Hangul syllable files under its initial consonant
        first = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ".clusters().at(calc.quo(cp - 0xAC00, 588))
      }
      if first != initial {
        initial = first
        block(above: 0.9em, below: 0.4em, sticky: true, label-caps(first, size: 7.5pt))
      }
      leader-row(target(x.form), str(x.order))
    }
  })
}

#pagebreak(weak: true)
#heading(level: 1, bookmarked: true)[Index of grammar]
#align(center, text(size: 18pt, weight: "medium")[Index of grammar])
#align(center, text(size: 9pt, style: "italic", fill: muted)[§ number, then the word where it is explained])
#v(1.2em)
#{
  set par(justify: false, spacing: 0.42em)
  set text(size: 9.8pt)
  for g in D.grammar_index {
    leader-row(g.title, "§" + str(g.number) + "  ·  " + str(g.entry))
  }
}
