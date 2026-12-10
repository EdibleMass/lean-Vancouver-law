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

## Status: Phase 1, paused at a checkpoint (2026-12-10)

No Vancouver instrument is encoded yet. What exists:

| Piece | State |
|---|---|
| Lean project (Lean 4.33.1, no dependencies), CI | builds; CI green |
| Core checks and soundness theorems (`VancouverLaw/Basic.lean`) | proved, axiom-free |
| Generator (`tools/gen_lean.py`) | works on synthetic fixtures; tamper tests pass |
| Axiom audit (`tools/AxiomAudit.lean`) | passes; fails on a planted `sorry`, `native_decide` and axiom |
| Catalogue of 183 consolidated by-laws (`data/catalogue.csv`) | parsed; counts kernel-checked |
| Citation extractor (`tools/refs.py`) | 22 unit tests pass; not yet run on real text |
| Source inventory ([SOURCES.md](SOURCES.md)) | partial — see below |
| Vancouver Charter | **not encoded** — the BC Laws API was down on the day |
| Any by-law | **not encoded** — vancouver.ca refuses the build container; PDFs to come from the maintainer |

## What is proved, what is only checked

**Kernel-proved** (Lean theorems, `decide +kernel`, no axioms at all):

- about the catalogue: 183 entries, numbers unique, lowest 2647, highest 14816,
  and the count in each of the project's five groupings;
- in general: if `allResolve secs refs = true` then every reference in `refs`
  names a section in `secs` (and a listed sub-provision, when it cites one); if
  `allNoSection` / `allNoSub` hold, the cited target is absent from the *whole*
  list. A reference is never called dangling because a lookup missed; absence
  is proved by full scan.

These theorems are about the **encoded** data. They say nothing about whether
the encoding matches the source.

**Script checks** (Python; believed, not proved): everything that turns a source
file into data.

**Trusted code** — a mistake here produces wrong data that the kernel will then
faithfully check:

- `tools/catalogue.py` — reads the City's list into `data/catalogue.csv`;
- `tools/refs.py` — finds citations in running text and resolves relative ones
  ("subsection (2)") against the citing provision;
- the instrument parsers, when written;
- `tools/gen_lean.py`, for emitting data as Lean values. Its *classification* of
  references into resolved and unresolved is not trusted: the kernel re-checks
  each one, and the tamper tests confirm a wrong classification fails the build.

## Rules

No `sorry`, no added axioms, no `native_decide`. The audit is stricter than the
usual standard: no declaration may depend on *any* axiom, `propext` included.
The one exemption is the compiler-generated `injEq` lemma of each structure,
which may use `propext` only.

## Reproduce

```sh
lake build                                   # kernel checks
lake env lean tools/AxiomAudit.lean          # axiom audit
python3 tools/gen_lean.py --check            # generated Lean matches data/
python3 tools/catalogue.py --check
python3 -m unittest discover -s tools -p 'test_*.py' -v
```

CI runs all five and never contacts a source. Raw downloads live in `src-data/` (not committed);
`data/source-manifest.json` records each one's URL, retrieval time and SHA-256.

## Related work

[lean-british-columbia-law](https://github.com/richardsondx/lean-british-columbia-law)
already encodes the Vancouver Charter as one of 890 BC Acts, checked at
instrument level. This project goes below that — sections, sub-provisions and
defined terms of the Charter — and adds the City's by-laws, which no existing
project covers.
