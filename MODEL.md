# Model

What this project encodes, what the Lean kernel proves about it, and which
code has to be trusted for the result to mean anything. Written so that a
reader who wants to doubt a number knows where to look.

## Three layers

| Layer | What it is | Where | How far to believe it |
|---|---|---|---|
| **Kernel-proved** | Lean theorems about the encoded values, checked by the Lean kernel with no axioms | `VancouverLaw/`, summarised in `results/kernel/` and `results/faults/` | As far as the kernel. But each theorem is about the *encoded* values only. |
| **Script checks** | Counts and lists a Python program printed | `results/script/` | As far as the program. Nothing is proved. |
| **Trusted code** | The programs that turn a source file into the encoded values | `tools/parse_charter.py`, `tools/parse_bylaw.py`, `tools/refs.py`, `tools/catalogue.py`, and the value-writing part of `tools/gen_lean.py` | A mistake here gives wrong values, which the kernel will then check faithfully. |

No result moves up a layer. A count in `results/script/` is never quoted as
proved, and a theorem is never quoted as saying something about the source.

## The encoded values

One instrument is three lists (`VancouverLaw/Basic.lean`):

- **`Sec`** — a section: its context (`"body"`, or a schedule's name), its
  number as printed (`"306"`, `"2.1"`, `"279AA"`), whether it is only a
  bracketed note (`placeholder`), the subdivision paths printed under it
  (`"(1)"`, `"(1)(a)"`, `"(1)(a)(ii)"`), and which of those paths are themselves
  only a note (`dead`).
- **`Ref`** — a cross-reference: where it sits, the section and subdivision it
  cites, and three position numbers that tell the checker where to look.
- **`Def`** — a defined term: the term, where it is defined, and the scope its
  lead-in states.

A by-law has a fourth list, its words (`VancouverLaw/Text.lean`):

- **`Para`** — a passage: a run of words that belongs to one provision (a
  section's own words before its first subdivision, a subdivision's words, a
  definition, or words that follow a provision's subdivisions), with the
  provision it belongs to, whether it is that provision's first passage
  (`head`), a position hint as for a `Ref`, and the words as a string.

The module also holds the by-law's number, the name it gives itself for
citation, its long title, the lines above section 1 and below the last section
(`front`, `back`), what was not read (`notRead`, for example an image page),
and the City's copyright notice (`notice`; see [NOTICE.md](NOTICE.md)). A
by-law printed with a cover also has the cover's lines (`cover`) and its
headings:

- **`Heading`** — words that stand before a section and belong to no
  provision: a centred "SECTION 6" with its title, a heading at the margin
  over one section ("Utilities"), or a schedule's title and the words before
  its first section; with the context and number of the section it stands
  before.

The Charter's words are not encoded. Even with a by-law's words, this is an
audit of structure: numbering, references, definitions, and which words sit
under which provision. It does not model what the law requires.

## What the kernel proves

For each instrument, `tools/gen_lean.py` writes a Lean module whose theorems
are all proved by `decide +kernel`: the kernel evaluates a Boolean check on
the values and accepts only if it comes out `true`.

| Theorem | Says | Meaning, by the soundness theorem in `Basic.lean` |
|---|---|---|
| `secs_count`, `subs_count`, `defs_count`, `placeholders_count`, `dead_count` | how many sections, subdivision paths and definitions are encoded, and how many sections and paths are only a note | — |
| `resolved_count`, `noSection_count`, `noSub_count` | how long each of the three lists of references is | — |
| `resolved_ok` | `allResolve table resolved = true` | every reference in `resolved` names a section in the list, and the subdivision it cites, if any, is printed under that section (`allResolve_sound`) |
| `noSection_ok` | `allNoSection secs noSection = true` | for each such reference, **no** section in the whole list has the cited number (`allNoSection_sound`) |
| `noSub_ok` | `allNoSub secs noSub = true` | the cited section is in the list, and no section with that number prints the cited subdivision (`allNoSub_sound`) |
| `placeholderHits_eq` | the exact list of resolved references whose target is only a note | the target section is a placeholder, or the cited path is in `dead` (`hitsPlaceholder_sound`) |
| `dupSections_eq` | the exact list of section numbers that occur more than once | an empty list means no two sections share context and number (`dupSections_nil_sound`) |
| `dupSubs_eq` | the exact list of subdivision paths printed twice under one section | — |
| `dupDefs_eq` | the exact list of terms defined twice with the same stated scope | — |
| `charterResolved_ok`, `charterNoSection_ok`, `charterNoSub_ok`, `charterPlaceholderHits_eq` and their counts | for an instrument that cites the Charter: the same four checks as above, against the Charter's encoded sections | as above, with the Charter's table |
| `paras_count`, `paras_ok` | how many passages are encoded, and `allPlaced table paras = true` | every passage sits at an encoded section, and at a subdivision printed under it when it names one (`allPlaced_sound`) |
| `provisions_worded` | `heads paras = keysOf secs` | the first passages of the provisions, in document order, are exactly the encoded sections and their printed paths, in the order the structure lists them. So every section and every path has words (`worded_sound`), and no passage opens a provision the structure lacks |
| `catalogue_title` | `titleOf entries number = some citationName` (or the title found, or `none`) | the City's list has an entry with the by-law's number, and its title is the name the by-law gives itself for citation. The list's numbers are proved unique, so there is one such entry |
| `headings_count`, `headings_ok` | for a by-law with headings: how many, and `headingsPlaced secs headings = true` | every heading stands before an encoded section of its context (`headingsPlaced_sound`) |
| `lists_start_late`, `lateMissing_count` | for a by-law with a list that opens after its first designator: `allResolve table lateFirst = true ∧ allNoSub secs lateMissing = true` | the first designator printed in each such list is encoded, and the ones before it are printed nowhere under that section |
| `amended_named`, `amendedResolved_ok`, `amendedNoSection_ok`, `amendedNoSub_ok`, `amendedPlaceholderHits_eq` and counts | for an amending by-law whose target is encoded: that by-law's number and citation name, then the four reference checks against its sections | as for the Charter, with the amended by-law's table |

The words checks do not look at the words: they say where each passage sits
and that every provision has one. Whether the words are the source's words is
the parser's business, and is a script check (below).

The generator puts every recorded reference in exactly one of `resolved`,
`noSection`, `noSub`. The length of each list is proved. That the three lists
together are the references the parser recorded is a script check, not a
theorem, and `results/kernel/` says so under `not_proved`.

**A reference is never called dangling because a lookup missed.** Absence is
proved by scanning the whole section list. Presence is proved at a position.

### Why the generator's answers need no trust

The generator works out the answers first: which list each reference belongs
in, at what position its target sits, which paths repeat. It writes those
answers into the theorem statements. The kernel then evaluates the checks
itself. A wrong answer makes a theorem false and the build fail.

`tools/test_gen_lean.py` shows this on synthetic instruments. It tampers with
the generated Lean sixteen ways (a wrong position, a missing section moved into
`resolved`, a resolvable reference listed as missing, an omitted repeat, a
false uniqueness claim, a passage placed at the wrong subdivision, a passage
dropped or two swapped, a false claim about the City's list, and so on) and
confirms the build fails each time.

### How large checks are kept small

The Charter has 908 section numbers and 2,186 recorded references. Done
naively, the checks exhaust memory inside the kernel. Three devices keep them
cheap. None of them is taken on trust.

1. **Blocks and positions.** Sections are stored in blocks of 150. A resolved
   reference carries the block, the place in the block, and the place of its
   subdivision. The kernel does one lookup and compares what it finds with what
   the reference cites. A wrong position can only make the check fail.
2. **Numbers before strings.** Comparing two strings is slow in the kernel.
   Where one label is compared against many, a number computed from each label
   is compared first and the strings only when the numbers agree. The kernel
   computes the numbers from the strings inside the same check, and the
   soundness theorems are stated about the strings alone.
3. **Uniqueness in one pass.** Comparing every section with every other is 412
   thousand comparisons. Section numbers start with a whole number, and in the
   Charter those never go down (`279C` is followed by `279AA`, but nothing
   numbered 278 follows). Where that holds, `grouped` checks uniqueness in one
   pass by comparing each section only with its neighbours that start with the
   same number, and `grouped_sound` proves that this is enough. Where it does
   not hold (a schedule that restarts at 1), the generator states the pairwise
   check instead. Which one was used is recorded in `results/kernel/`.

The Charter module builds in about 35 seconds and 3.2 GB.

## Trusted code: the register

Everything below is a decision made by a program, not proved, that a result
depends on.

### `tools/parse_charter.py` — the Charter XML into values

**Taken from the source's own tags.** Little room for error.

- Sections, subsections, paragraphs, subparagraphs and clauses, and their
  printed numbers.
- Defined terms (`in:term`) and the provision each sits in.
- Which names are titles of other instruments (`bcl:link`, `in:doc`).

**Read out of the words.** Patterns; they can be wrong and can miss things.

- *References to the Charter's own provisions.* The source does not tag them.
  See `tools/refs.py` below.
- *Whether a provision is only a note.* Its text must be nothing but one or
  more bracketed notes beginning `[Repealed` or `[Not in force`.
- *The scope of a definition.* From the lead-in above it: "In this Act",
  "In this Part", "In this Division", "In this section". Any other lead-in is
  kept word for word with its location, so two definitions are only said to
  share a scope when the text gives the same scope in the same place.

**Interpretation added by the parser.** These go beyond what is printed.

- *Combined repeal entries are written out.* `55-65. [Repealed …]` becomes
  eleven placeholder sections, 55 to 65. The whole numbers between the printed
  ends are **inferred**: 66 of the 908 section numbers are of this kind, each
  marked `inferred` in the data. Numbers with letters or decimals that may once
  have stood inside such a range cannot be recovered and are not produced. An
  entry `266-267A.` gives 266, 267 and 267A.
- *Combined subdivision entries* such as `(4) to (12) [Repealed …]` are written
  out the same way (7 entries).
- *The items of a definition are not subdivisions of the section.* In "owner
  means (a) …, or (b) …", the items (a) and (b) belong to the definition;
  "section 2 (a)" names nothing. They are not encoded as paths. A reference
  that cites such a path is reported as `no_subdivision`, with a note saying
  the path sits inside a definition.
- *An item with no number* is read as part of its parent (5 items).
- *A lead-in can hand its list to another Act.* After "The following provisions
  of the Local Government Act apply:", the items "section 14", "section 20" are
  read as that Act's sections, not the Charter's, unless an item says "of this
  Act".

**Not read at all.**

- The four tables.
- Historical notes (`bcl:hnote`), marginal notes and headings.
- The preamble and the editorial note at the end.
- The bracketed descriptions after citations (`in:desc`). They are editorial.

**Stops rather than guesses.** An element the parser does not know, a section
number it cannot read, a combined number on a provision that is not a note, a
`DOCTYPE`: each ends the run with an error. The parser also refuses a cached
file whose SHA-256 differs from the manifest.

### `tools/refs.py` — citations in running text

This is the largest piece of trusted code and the likeliest place for a wrong
result.

**Forms read:** `section 138 (1) (c)`; lists and ranges (`sections 7 (1), 8 and
9 (2)`, `sections 10 to 12`); bare siblings (`section 5 (1) (a) or (b)`);
relative citations (`subsection (2)`, `paragraph (a)`), resolved against the
provision they sit in; chains (`paragraph (ii) of clause (a) of subsection
(2)`, `clause (c) of section 396 (1)`); `of this section`; `of that section`
(the section cited just before, in the same text); `subsection (1), except for
paragraph (g)`.

**Whose provision it is.** A citation followed by "of the" and a title the
source tags is another instrument's, on the source's word. Failing a tag, a
pattern for named and described instruments ("of the Land Title Act", "of the
by-law") decides. Other instruments' provisions are set aside and counted, not
checked: 149 citations of 40 instruments in the Charter.

**Old wording.** Older provisions say "subsection (d)" or "clause (c)" for a
lettered paragraph, and "paragraph (ii)" for a numbered subparagraph. Where the
level word and the shape of the designator disagree, the designator decides.
24 citations in the Charter were read this way; they are listed in
`results/script/vancouver-charter.json`. A lone "(i)", "(v)" or "(x)" under a
word that does not fit could be a letter or a numeral and is left unfixed.

**Known limits.**

- *Ranges check their ends only.* "sections 10 to 12" records 10 and 12.
- *Parts, Divisions and Schedules are not checked.* "Part XXVII" and "Division
  (3)" are not read as references.
- *Unfixed relative citations are dropped from the kernel's lists*, and listed
  in the script results: 3 in the Charter.
- *A paragraph cited from inside a definition* ("paragraph (a)" within a
  definition's own items) is not checked: 2 in the Charter.
- *Missed citations are not measured.* The parser counts every "section",
  "subsection", "paragraph", "subparagraph" or "clause" that is followed by a
  number or a bracket and from which it read nothing: 0 in the Charter. A
  citation in a form that does not start with one of those words would not be
  counted or read.

**Measured precision.** `tools/sample_citations.py` draws 70 of the 2,186
readings with a fixed seed. Read against the surrounding words: 69 as written,
1 misread. The reading was done by the AI assistant that wrote the patterns,
not by a person and not independently; the file says so. The one misreading is
also the one fault record this project has triaged as a parser artefact.

### `tools/parse_bylaw.py` — a by-law PDF into values and words

The City's PDFs tag nothing: no section elements, no defined-term marks. So
everything here is read out of the page, and the whole of it is trusted code.
It works on the word positions `pdftotext -bbox-layout` reports (poppler
24.02.0 for the 40 by-laws read so far). It reads two layouts. The plain one
has "BY-LAW NO. n" at the top, numbered sections, the enacting words, and
"ENACTED" with the signatures at the end. The City's printed layout (14606)
adds a cover page, "SECTION n" headings, numbers such as 2.1, and schedules
after the signatures. A scan (9283) is not read, nor is a by-law that sets out
another instrument's articles in that instrument's own numbering (14514).

**Read from the page geometry.**

- *Rows.* Words are regrouped into rows by page and height, then left to right.
  `pdftotext` emits a few lines out of order, so its own line order is not
  used. Two pieces share a row when their tops or their bottoms agree within
  2 points: in 12655 three designators are set in a larger font than their
  words and share only the bottom edge. A row's position is its bottom edge.
- *Cover.* The by-law's own first line is the last "BY-LAW NO. n" before the
  enacting words. If it is not the first row, it must open its page, and the
  pages before it must print "BY-LAW NO. n": they are the cover (and table of
  contents), kept word for word, a line to each row (14606, page 1).
- *Page numbers.* A page's last row, if it is nothing but that page's printed
  number, is dropped as a page number. Pages are numbered from the page after
  the cover: 12655 prints 2 and 3 on its pages 2 and 3, and 14606 prints 11
  on its page 12.
- *Sections.* A row that starts with "N." (or "N.M", with no closing dot, in
  the printed layout) alone at the left margin opens section N; its words
  start a tab stop further in. The first must be 1 or 1.1, and no number may
  repeat or go down; N.M must follow N.(M−1), or be N.1 when N changes. A
  skipped whole number is not caught.
- *Headings* (printed layout only). A centred "SECTION n" and the centred rows
  under it (its title) stand over the sections numbered n, n.1, n.2, …: a
  section under it with another leading number stops the run. A single piece
  at the margin directly above a section's number is a heading over that
  section ("Fire Safety Systems"). Where sections wrap to the margin, it must
  also follow a gap wider than 1.5 line steps, or a section's last line would
  pass for one. Each heading is kept, word for word, with the section it stands
  before; one that no section follows stops the run. Centred means one piece,
  more than 18 points in from the margin, its middle within 8 points of the
  page's middle.
- *Preamble.* "PREAMBLE" straight after the enacting words, closed by the
  enacting words printed again, is kept in the front word for word: a
  paragraph to each row that starts at the margin or with a designator.
- *Subdivisions.* A row that starts with "(x)" opens a subdivision of the
  deepest open provision whose words start at the designator's x position.
  This is how "(i)" is told apart: lined up with the letters it is the letter
  i, lined up with a paragraph's words it is the numeral i. Each designator
  must follow its sibling ((a) then (b); (i) then (ii)).
- *Lists that open late.* A list may open after its first designator only
  where the designator's shape leaves no doubt of its kind: (b), (ii) or (2),
  but not (v) or (x), each of which could be a letter or a numeral. The list is
  recorded with the designators it does not print, checked by the kernel
  against the structure, and listed as a fault (14606: 7.8(b) opens at (ii),
  10.1 at (b); both are so printed).
- *Designators out of line.* A designator in line with no open provision is
  read as its elder sibling's successor if its words start where the
  sibling's words start, it sits between the parent's column and those words,
  and exactly one open list fits. It is listed for review (14606: 7.8(c),
  4.5 points right of (a) and (b)).
- *Definition items.* A designator one tab stop in from a definition
  ("“owner’s agent” means: (a) …, or (b) …") is an item of the definition. It
  is kept in the definition's words, as the Charter's are, and is not a
  subdivision of the section; its path goes in the section's `in_definitions`
  so that a fault record citing it can say so.
- *Continuation.* A row with no designator continues the current passage
  and must start where that passage's lines start. A section's own words wrap
  back to the margin (the plain layout, 14514) or under themselves (14606):
  the first section that wraps decides, for the whole by-law. Where they wrap
  under themselves, a new passage at the margin stops the run.
- *Passages.* A gap between rows more than 1.5 times the line step starts a
  new passage. The line step is the smallest gap between rows of at least 8
  points (12.6 in 37 files, 12.45 in 13298, 12.03 in 14606, 11.88 in
  12655). A line step read too small cuts a sentence into two passages; this
  happened in 12655 while rows were measured by their tops, and was caught by
  hand. The script results
  now list, for review, every provision without subdivisions whose words fall
  into more than one passage (other than definitions): only 14600 s. 2, which
  quotes replacement text with its own headings. A definition head also starts a new passage
  when the passage before it ended in ".", ";", ":", "and" or "or". A new
  passage belongs to the open provision whose words start at its x position,
  so words after a list that line up with the words that introduced it ("by
  the end of the fiscal year;") belong to the provision that opened the list.
  After a page break, a passage that had not ended in ".", ";" or ":"
  continues, if the next row starts at its column and is not a definition.
- *Joins.* A row's words are joined with single spaces, except two words less
  than 0.8 points apart, which were printed touching (a superscript "th", a
  change of font inside "Fraser"). A row that ends in a letter and a hyphen
  is joined to the next with no space, keeping the hyphen ("by-" / "law"). A
  word hyphenated only to break the line would keep a stray hyphen; the four
  rows that end in a hyphen in the 40 files are all inside compounds
  ("non-grant", "by-laws", "By-law").
- *Front and back.* Everything above section 1 is the front (by-law number,
  long title, enacting words). The back runs from "ENACTED" to the line that
  is "City Clerk" or "Acting City Clerk", the last of the signatures. Both are
  kept word for word and not parsed.
- *Schedules.* If the first page after the signatures opens with a centred
  "SCHEDULE X", each page that does starts a schedule (A, B, … in order), its
  title the centred rows under that line. A schedule set out as numbered
  sections is read as provisions in its own context ("Schedule A"); its
  heading, title and any words before its first section are kept as headings
  of its first section. A schedule with a row of more than two pieces is a
  table, and one with nothing past its title is a picture: either is set aside,
  named in `notRead` and left out of the fidelity check (14606's Schedule B, a
  fee table). In a schedule, "section 1 of this Schedule" and relative
  citations are the schedule's own; any other section citation is the by-law's.
- *Attachments.* Otherwise a page after the signatures is an attachment, such
  as the plan of a designation by-law. Its words, if any, are counted and named in
  `notRead`, not read (12654's drawn plan has a 20-character caption). More
  than 100 characters there could be a schedule, so the run stops instead.
- *Pages with no text* (the plan of a designation by-law) are counted and
  named in `notRead`, not read.

**Read out of the words.**

- *Defined terms:* a passage that opens “term” means / mean / includes /
  include. Scope from the lead-in ("In this By-law:").
- *Citation name:* from section 1, "… for citation, is the “…”" or "… may be
  cited as the “…”" (14606).
- *References:* `tools/refs.py`, as for the Charter. "section 455 of the
  Vancouver Charter" is checked against the encoded Charter. Two citations in
  each grant by-law say "subsection (b)" and "subsection (p)" (or "(o)", in
  the 2020 and 2022 form) for lettered paragraphs of the same section, and
  are read as paragraphs by the shape of the designator; they are listed in
  `results/script/`.
- *Amending by-laws.* When section 1 reads "This by-law amends the
  indicated provisions of [the] … No. n.", every citation outside section 1,
  quoted replacement text included, is read as a citation of by-law n, not of
  this one: "In section 10, Council strikes out …" cites 14514's section 10.
  They are recorded under `amends`, and when the amended by-law is encoded
  the kernel checks them against it: 14759's citation of 14606's section 7.11
  resolves. 14600's citations wait for 14514. Section 1 that speaks of
  amending in other words stops the run.
- *Another instrument's articles.* A passage that opens "Article 1.2.2.2." is
  a building code's numbering, set out by a by-law that relaxes or amends it
  (14514, section 3.6). Read as plain words it would lose its structure, and
  its "(a)" would be taken for this by-law's paragraph, so the run stops.
- *Names of other instruments:* a run of capitalised words ending in "Act",
  "By-law" or "Charter", with a year in front if one is printed there and the
  number if "No. n" follows; quoted text set aside. Recorded with whether the
  name is the citation name of an encoded by-law or a title on the City's
  list. Script results only.

**Checked by the program.** The words encoded, with all whitespace removed,
must equal `pdftotext -raw` output for the same file with all whitespace
removed: nothing dropped, doubled or reordered. Only what the parser set aside
on purpose is taken out of the `-raw` text first: the pages after the
signatures that were not read (attachments, and schedules set aside as
tables or pictures), and on a page whose number was dropped, the one line of
`-raw` that is that number (the run stops if there is not exactly one). A
cover, headings and a schedule that was read are compared like the rest. All
40 files pass. This compares two modes of the same extractor, so it cannot catch a
glyph the text layer itself gets wrong. Nor can it catch words cut into the
wrong passages, which is why the review list above exists.

**Stops rather than guesses.** A wrong section number, a skipped designator, a
list that opens on a designator of doubtful kind, a designator or a row in no
known column, a missing "ENACTED" or "City Clerk", words after the signatures
on their page, more than 100 characters on a page after them that does not
open a schedule, schedules out of order, unrecognised words about amending in
section 1, no "BY-LAW NO. n" before the enacting words, a cover that does not
print the number, a heading that no section follows, a section under the wrong
"SECTION n", a PREAMBLE not closed by the enacting words, another
instrument's articles, a file whose SHA-256 differs from the manifest: each
ends the run with an error. Over many files, a file the program stops on is skipped, with nothing
of it encoded, and listed with the reason in
`results/script/bylaws-not-read.json`; a file that was read before and now
stops ends the run with nothing written. Tested on synthetic pages in
`tools/test_parse_bylaw.py`, which contain none of a by-law's text.

### `tools/gen_lean.py` — values into Lean

Trusted for one thing: writing each value from `data/instruments/*.json` into
Lean as the same value (string escaping, field order, block boundaries). The
file is plain text and the generated Lean is committed, so a reader can compare
the two. Everything else it decides is re-checked by the kernel (above): the
place of each passage and which passage is a head, as well as the references.
It also stops if a passage names no encoded provision, or a provision has no
passage, rather than write a theorem it knows to be false.

### `tools/catalogue.py` — the City's list into a table

Reads the City's printed list of consolidated by-laws into
`data/catalogue.csv`. Trusted for the row-by-row reading. The kernel checks
counts and uniqueness of what was read.

## Faults in the encoded text

`results/faults/<instrument>.json` holds one record per fault. A fault is a
statement about the encoded values, proved by the theorem the record names.
**It is not a statement that the law is wrong.** The cause may be the source
file, this project's parser, or the enactment, and telling them apart is legal
review, which has not been done. Every record carries the source URL, the
retrieval time, and `legal_review: pending`.

| Kind | The proved statement |
|---|---|
| `no_section` | no encoded section has the cited number |
| `no_subdivision` | the cited section is encoded, and no section with that number prints the cited path |
| `placeholder_target` | the reference resolves, and what it resolves to is only a repeal or not-in-force note |
| `duplicate_section` | the same context and number are encoded more than once |
| `duplicate_subdivision` | the same path is printed more than once under one section |
| `duplicate_definition` | the same term is defined more than once with the same stated scope |
| `charter_…`, `amended_…` | the first three kinds, for a citation of the Charter or of the by-law this one amends, against that instrument's encoded sections |
| `list_starts_late` | a list of subdivisions is encoded from (b) or (ii), and no (a) or (i) is printed under that section |

A `placeholder_target` is often intended: "as that section read immediately
before its repeal" is ordinary drafting. It is recorded because a reader
following the reference finds no operative text, not because it is a mistake.

**Triage.** Where this project has looked at a record and believes the cause is
its own parser, `data/triage/<instrument>.json` says so and the record gains a
`triage` field. Triage never removes a record and never changes what Lean is
asked to prove. It is this project's opinion, not legal review.

## Rules

- No `sorry`, no added axioms, no `native_decide`.
- Stricter than usual: no declaration in this project may depend on *any*
  axiom, `propext` included. `tools/AxiomAudit.lean` walks every declaration
  and fails otherwise. One exemption: the `injEq` lemma Lean generates for each
  structure, which Lean itself proves with `propext`.
- CI rebuilds the Lean, runs the audit, checks that the generated files match
  the committed data, and runs the Python tests. CI never contacts a source,
  so it does not re-run the parsers: `data/instruments/` is committed, and the
  parse is reproduced by hand with the steps in the README.
