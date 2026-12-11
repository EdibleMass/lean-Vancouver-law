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
only a lawyer can say which. Each finding carries a source URL, a retrieval
date and `legal_review: pending`.

## Status: Phase 1, Charter half of the slice done (2026-12-11)

| Piece | State |
|---|---|
| Lean project (Lean 4.33.1, no dependencies), CI | builds in about 40 s; CI green |
| Core checks and soundness theorems (`VancouverLaw/Basic.lean`) | proved, axiom-free |
| **Vancouver Charter** (`VancouverLaw/Gen/Charter.lean`) | **encoded and kernel-checked** — see below |
| Any by-law | **not encoded** — vancouver.ca refuses the build container; PDFs to come from the maintainer |
| Charter sections a by-law cites as its authority | not started; needs a by-law |
| Catalogue of 183 consolidated by-laws (`data/catalogue.csv`) | parsed; counts kernel-checked |
| Source inventory ([SOURCES.md](SOURCES.md)) | BC Laws read first-hand; City of Vancouver still unread |
| What is trusted and what is proved ([MODEL.md](MODEL.md)) | written |
| Licence statement ([NOTICE.md](NOTICE.md)) | King's Printer Licence read; City terms unread |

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

## What is proved, what is only checked

**Kernel-proved** (Lean theorems, `decide +kernel`, no axioms at all):

- about the Charter: the table above;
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

The step CI does not run, because it contacts the source:

```sh
python3 tools/fetch.py charter               # 4 listings + 1 document, 5 s apart, cached
python3 -I tools/parse_charter.py            # src-data/ -> data/instruments/, results/script/
python3 tools/gen_lean.py                    # -> VancouverLaw/Gen/, results/kernel/, results/faults/
python3 -I tools/sample_citations.py         # the 70-citation sample, keeping judgements
```

Raw downloads live in `src-data/` (not committed). `data/source-manifest.json`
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
