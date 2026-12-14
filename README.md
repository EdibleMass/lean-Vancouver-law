# lean-vancouver-law

A reproducible structural audit of City of Vancouver law in Lean 4. Scope: the
Vancouver Charter (SBC 1953, c 55) and the City's by-laws.

It follows the method of
[lean-canadian-law](https://github.com/richardsondx/lean-canadian-law),
[lean-montreal-law](https://github.com/hristovassilev/lean-montreal-law) and
[lean-halifax-law](https://github.com/meetr1912/lean-halifax-law): parse the
published text into plain data, generate Lean values from it, and have the Lean
kernel check structural claims — above all, that every cross-reference points
at a provision that exists.

Findings are **faults in the encoded text**. They are never claims that the law
is wrong: a fault can come from the source file, the parser, or the law, and
only a lawyer can say which. Each finding carries its source (URL and
retrieval date, or `null` for a supplied file whose origin was not given, with
the file's SHA-256) and `legal_review: pending`.

## Status: Phase 1, Charter and 40 by-laws (2026-12-14)

| Piece | State |
|---|---|
| Lean project (Lean 4.33.1, no dependencies), CI | builds in about 40 s |
| Core checks and soundness theorems (`VancouverLaw/Basic.lean`, `VancouverLaw/Text.lean`) | proved, axiom-free |
| **Vancouver Charter** (`VancouverLaw/Gen/Charter.lean`) | **encoded and kernel-checked** — see below |
| **40 by-laws** (`VancouverLaw/Gen/Bylaw<n>.lean`) | **encoded with their text and kernel-checked**, from 42 PDFs the maintainer supplied — see below |
| 2 more by-laws supplied | **not encoded**: 9283 is a scan with no text layer; 14514 sets out another by-law's articles in that by-law's own numbering, which the parser does not read |
| Charter sections a by-law cites | the 21 grant by-laws cite s. 455 for a definition, and 14606 cites ss. 220 and 305 in two definitions; all resolve. None of the 40 names the Charter section it is made under |
| Amending by-laws | 14759's citation of 14606 is checked against the encoded 14606 and resolves; 14600's citations of 14514 wait for 14514 |
| Catalogue of 183 consolidated by-laws (`data/catalogue.csv`) | parsed; counts kernel-checked; linked to each encoded by-law |
| Source inventory ([SOURCES.md](SOURCES.md)) | BC Laws read first-hand; 42 City PDFs and the City's Terms of Use read from copies the maintainer supplied; City sites still refuse the build container |
| What is trusted and what is proved ([MODEL.md](MODEL.md)) | written |
| Notices ([NOTICE.md](NOTICE.md)) | King's Printer Licence statement; City of Vancouver copyright notice and Terms of Use URL, carried by every file with by-law text |

## The Charter slice

Source: the whole-Act XML from BC Laws, retrieved 2026-12-11
(`data/source-manifest.json` has the URL, time and SHA-256).

**Kernel-proved** about the encoded Charter (`results/kernel/vancouver-charter.json`
names the theorem behind each number):

| | |
|---|---|
| Section numbers encoded | 908, no number repeated |
| … of which only a repeal or not-in-force note | 148 |
| Subdivision paths encoded | 5,006 (77 only a note) |
| Defined terms encoded | 230 |
| References to the Charter's own provisions that **resolve** | 2,173 |
| … whose target does not exist as a section | 0 |
| … whose section exists but prints no such subdivision | 13 |
| Resolved references that land on a repeal note | 4 |
| Subdivision paths printed twice under one section | 2 (both in s. 208) |
| Terms defined twice with the same stated scope | 1 ("improvements", s. 2) |

That is 20 fault records in `results/faults/vancouver-charter.json`. They are
faults in the encoded text. One of the 13 is this project's own misreading and
is marked so (`data/triage/`); one more cites a path that sits inside a
definition. None has had legal review.

**Not proved** — and it matters as much as the table:

- The 908 numbers come from 825 section elements. Seventeen combined repeal
  entries such as `55-65.` were written out one number each, and 66 of those
  numbers are inferred, not printed.
- The 2,186 references were read out of ordinary words by patterns
  (`tools/refs.py`); the source does not tag them. In a fixed random sample of
  70, 69 were read as written and 1 was misread. The sample was judged by the
  AI assistant that wrote the patterns, not by a person. Citations the patterns
  missed altogether are not measured.
- 149 citations of 40 other instruments were set aside, not checked. Three
  relative citations could not be pinned to a target and were dropped.
- Tables, historical notes, headings and the preamble are not read. References
  to Parts, Divisions and Schedules are not checked. A range ("sections 10 to
  12") is checked at its two ends only.

[MODEL.md](MODEL.md) has the full register.

## The by-laws

Source: 42 PDFs uploaded by the maintainer on 2026-12-14. **Their source URLs
and download times were not given**; the manifest records `null` for both and
the SHA-256 of each file. [SOURCES.md](SOURCES.md) lists every file and
assesses its text layer.

40 are encoded, with their words, under the City's Terms of Use:
non-commercial use, with the City's copyright notice and the terms' URL
([NOTICE.md](NOTICE.md)). They are electronic copies, not official versions.

| Kind | By-laws |
|---|---|
| BIA designation (16) | 12654, 13297, 13631, 13929, 13931, 13933, 13937, 13939, 13941, 13943, 13945, 14280, 14282, 14284, 14628, 14630 |
| BIA grant allocation, 2020 and 2022 form (2) | 12655, 13298 |
| BIA grant allocation, 2023–2026 form (19) | 13632, 13930, 13932, 13934, 13938, 13940, 13942, 13944, 13946, 14281, 14283, 14285, 14629, 14631, 14633, 14635, 14637, 14639, 14641 |
| Amending (2) | 14600 (amends 14514), 14759 (amends 14606) |
| General (1) | 14606, Abandoned and Vacated Buildings By-law (12 pages, printed with a cover) |

Not encoded: 9283 (Advance Real Property Tax By-law), a 2006 scan with no
text layer; and 14514 (2026 FIFA World Cup By-law, 40 pages). From its
section 3.6, 14514 sets out articles of the Building By-law in that by-law's
own numbering ("Article 1.2.2.2.", sentences "2)", clauses "a)"), and later
sections amend other by-laws by quoting them. The parser reads its cover,
preamble and sections 1.1 to 3.5, then stops rather than flatten the quoted
articles into section 3.6.

**Kernel-proved** about each encoded by-law (`results/kernel/bylaw-<n>.json`):

| | designation | grant, 2020/2022 | grant, 2023–2026 | amending | 14606 |
|---|---|---|---|---|---|
| Sections encoded, no number repeated | 5 | 7 | 8 | 3 | 47 (43, and 4 in Schedule A) |
| Subdivision paths encoded | 0 | 31 | 45 | 0 | 61 |
| Passages of text, each at an encoded provision | 5 | 52 | 67 | 7 (14600), 3 (14759) | 123 |
| Provisions whose words are encoded (all, in order) | 5 of 5 | 38 of 38 | 53 of 53 | 3 of 3 | 108 of 108 |
| Headings, each before an encoded section | — | — | — | — | 24 |
| Defined terms encoded, none twice | 0 | 13 | 13 | 0 | 12 |
| References to the by-law's own provisions: resolve / don't | 2 / 0 | 3 / 0 | 3 / 0 | none | 32 / 1 |
| References to the Charter: resolve / don't | none | 1 / 0 (s. 455) | 1 / 0 (s. 455) | none | 2 / 0 (ss. 220, 305) |
| Citations of the amended by-law: resolve / don't | — | — | — | 14759: 1 / 0 (14606 s. 7.11); 14600: not checked | — |
| Lists that open after their first designator | — | — | — | — | 2 |
| Title on the City's list equals the by-law's own citation name | yes, except 13937 | yes | yes | not on the list | yes |

Fault records: none for 39 of the 40 (`count` is 0). Three for 14606, in
`results/faults/bylaw-14606.json`, each proved and each as printed on the
rendered page:

- Section 7.18 cites "section 17.16"; the by-law has no section 17.16. It has
  a section 7.16; whether that was meant is for legal review.
- Section 7.8(b) prints subparagraphs (ii) and (iii) and no (i).
- Section 10.1 prints paragraphs (b) to (e) and no (a).

**Not proved:**

- That the encoded words are the PDF's words. A script check compares them
  with what `pdftotext -raw` extracts from the same file, whitespace aside,
  and they are equal for all 40. Both come from the same program, so a fault
  in the PDF's own text layer would pass.
- The structure. The PDFs tag nothing; sections, subdivisions and passages
  are read from where the words sit on the page (`tools/parse_bylaw.py`). The
  parser stops on anything it does not recognise, and is tested on synthetic
  pages, but it is trusted code. One misreading was found by hand and fixed:
  three subparagraphs of 12655 had been cut in two mid-sentence. The script
  results now list provisions whose words fall into several passages, for
  review.
- The plans. Each designation by-law designates "that portion of the city
  outlined in black" on "the plan attached to and forming part of this
  by-law" (13941 adds "except for the hatched portion"). The plans are images
  (in 12654, a drawing) and are not read, so the boundary of each area is not
  encoded.
- 14606's Schedule B, the fee table. Tables are set aside and named in
  `notRead`; the fees are not encoded.
- Anything about meaning: amounts, dates, conditions, who must do what. Only
  where the words sit, and which provisions they cite.

**Observations** (script results, not proved, `legal_review: pending`):

- Section 3 of every grant by-law makes the grant "Subject to the <area>
  Business Improvement Area Designation By-Law". In all 21, that name is not
  the designation by-law's own citation name ("2024 Chinatown BIA
  Designation By-law", for example) nor a title on the City's list. So the
  encoding does not link a grant by-law to its designation by-law. For 16 of
  the 21, the designation by-law of the same area is encoded; those for
  Kerrisdale, Mount Pleasant, West Broadway and West End (2026) were not
  supplied, and the City's list has no designation entry for Kitsilano 4th
  Avenue.
- The City's list gives 13937 as "2024 Point Grey Village BIA Designation
  By law", without the hyphen; the by-law's own citation name has it. The
  `catalogue_title` theorem states the list's title as it is.
- The grant by-laws define "business promotion scheme" as defined in section
  455 of the Vancouver Charter. The encoded Charter has that term among the
  definitions in s. 455.
- Two citations in each grant by-law say "subsection (b)" and "subsection (p)"
  (or "(o)") for lettered paragraphs; they are read as paragraphs.
- 14759 strikes "7.6(b)" in 14606's section 7.11 and puts "7.6(d)" in its
  place. The kernel checks its citation of section 7.11 against the encoded
  14606, and it resolves. The encoded 14606 is the text as enacted, before
  that change: its 7.11 cites 7.6(b), which exists, so it is not a fault
  record. 7.11 speaks of an order "requiring a building to be demolished",
  which is the wording of 7.6(d); 7.6(b) is an order to bring a property into
  compliance.
- 14600 replaces 14514's section 10 ("[Reserved]") with new text; not
  checked, since 14514 is not encoded.
- In 14606, 7.8(c) is set about 4.5 points right of (a) and (b); it is read as
  their successor and listed for review. Section 6.2(b) reads "5E Celsius" on
  the page and in the text layer; kept as printed.

## What is proved, what is only checked

**Kernel-proved** (Lean theorems, `decide +kernel`, no axioms at all):

- about the Charter: the table above;
- about each by-law: the table above, including that every passage sits at an
  encoded provision and every provision has words;
- about the catalogue: 183 entries, numbers unique, lowest 2647, highest 14816,
  and the count in each of the project's five groupings;
- in general: if `allResolve` holds then every reference in the list names a
  section that is encoded (and a printed subdivision, when it cites one); if
  `allNoSection` / `allNoSub` hold, the cited target is absent from the *whole*
  list. A reference is never called dangling because a lookup missed; absence
  is proved by full scan.

These theorems are about the **encoded** data. They say nothing about whether
the encoding matches the source.

**Script checks** (Python; believed, not proved): everything in
`results/script/`, and everything that turns a source file into data.

**Trusted code** — a mistake here produces wrong data that the kernel will then
faithfully check:

- `tools/parse_charter.py` — reads the Charter XML into sections, subdivisions,
  definitions and references;
- `tools/parse_bylaw.py` — reads a by-law PDF's page geometry into sections,
  subdivisions, passages of text, definitions and references (two layouts so
  far; see MODEL.md);
- `tools/refs.py` — finds citations in running text and resolves relative ones
  ("subsection (2)") against the citing provision;
- `tools/catalogue.py` — reads the City's list into `data/catalogue.csv`;
- `tools/gen_lean.py`, for writing data out as Lean values. Its *answers* (which
  reference resolves where, what repeats) are not trusted: the kernel re-checks
  each one, and the tamper tests confirm a wrong answer fails the build.

## Rules

No `sorry`, no added axioms, no `native_decide`. The audit is stricter than the
usual standard: no declaration may depend on *any* axiom, `propext` included.
The one exemption is the compiler-generated `injEq` lemma of each structure,
which may use `propext` only.

## Reproduce

Everything CI runs, from the committed data, with no network:

```sh
lake build                                   # kernel checks (about 40 s, 3.2 GB)
lake env lean tools/AxiomAudit.lean          # axiom audit
python3 tools/gen_lean.py --check            # generated Lean matches data/
python3 tools/catalogue.py --check
python3 -m unittest discover -s tools -p 'test_*.py' -v
```

The steps CI does not run, because they need the source files:

```sh
python3 tools/fetch.py charter               # 4 listings + 1 document, 5 s apart, cached
python3 -I tools/parse_charter.py            # src-data/ -> data/instruments/, results/script/
python3 -I tools/sample_citations.py         # the 70-citation sample, keeping judgements
```

For a by-law PDF (needs `pdftotext` from poppler; the City's site refuses
automated downloads, so the file comes by hand). Use the URL and download time
when they are known, and `-` for the URL when not:

```sh
python3 tools/fetch.py add bylaw-13930.pdf - /path/to/13930.pdf --how "supplied by ..."
python3 -I tools/parse_bylaw.py              # every registered bylaw-<n>.pdf -> data/instruments/, results/script/
                                             # (files it stops on: results/script/bylaws-not-read.json)
```

Then, for either:

```sh
python3 tools/gen_lean.py                    # -> VancouverLaw/Gen/, results/kernel/, results/faults/
```

Raw downloads and supplied files live in `src-data/` (not committed). `data/source-manifest.json`
records each one's URL, retrieval time and SHA-256, and the parser refuses a
cached file whose hash differs. If BC Laws has published a newer consolidation,
the fetch will produce a different hash and different results; that is the
point of recording it.

## Related work

[lean-british-columbia-law](https://github.com/richardsondx/lean-british-columbia-law)
already encodes the Vancouver Charter as one of 890 BC Acts, checked at
instrument level. This project goes below that — sections, sub-provisions and
defined terms of the Charter — and adds the City's by-laws, which no existing
project covers.
