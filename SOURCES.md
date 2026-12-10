# Sources

Status at 2026-12-10. This is a recon inventory, not a finished one: two of the
three sources could not be read from the build container on the day, and the
gaps are marked rather than filled from memory.

Every fact below carries one of these tags, so a reader can tell what was
checked and how:

| Tag | Meaning |
|---|---|
| **[read]** | Read from the source itself during this project's work, on the date given. |
| **[upload]** | Taken from a file the maintainer supplied. |
| **[third-party]** | Taken from another project's documentation or dataset, not from the source. |
| **[snippet]** | Seen only in search-engine result summaries. Treat as a lead, not a fact. |
| **[not assessed]** | Not established at all. |

## Summary

| Source | Format | Text layer | In-force status | Reuse terms | Reachable from CI/cloud |
|---|---|---|---|---|---|
| Vancouver Charter, BC Laws (CiviX API) | XML | native text (no OCR) **[third-party]** | current consolidation; repealed provisions kept as bracketed placeholders; no per-section status attribute **[third-party]** | King's Printer Licence – British Columbia; licence text **not yet read** | API backend returned 502 throughout the session; `robots.txt` disallows generic agents (see below) |
| Vancouver Charter, A2AJ capture | Parquet row: Markdown text plus a JSON map of sections | derived from the BC Laws XML | whatever BC Laws showed on 2026-11-28 | dataset card says MIT; underlying text remains BC's | yes (Hugging Face) |
| City of Vancouver consolidated by-laws | PDF, one per by-law | **[not assessed]** — no by-law PDF obtained | "consolidated to" date on the cover page and under the title **[upload]**; nothing machine-readable known | City Terms of Use; **not yet read** | **no** — Cloudflare returns 403 |
| City of Vancouver individual (as-enacted) by-laws | PDF **[snippet]** | **[not assessed]** | **[not assessed]** | same Terms of Use | **no** |

## 1. Vancouver Charter — BC Laws

- **Instrument:** Vancouver Charter, SBC 1953, c 55.
- **Publisher:** King's Printer for British Columbia, via BC Laws.
- **Document URL:** `https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/vanch_00_multi/xml`
  **[third-party]** — this is the URL recorded in the A2AJ capture's metadata
  (section 2). Not fetched successfully by this project yet.
- **Listing URL pattern:** `https://www.bclaws.gov.bc.ca/civix/content/complete/statreg/{id}/`,
  documents at `.../civix/document/id/complete/statreg/{docId}/xml`
  **[third-party]** (lean-british-columbia-law's fetcher). `tools/fetch.py charter`
  is written against this pattern and has **not** been run against the live API.

### Format

XML. **[third-party]** (lean-british-columbia-law README and model): namespaces
`act`, `reg`, `bcl`, `in`, `oasis`, `xlink`; cross-references to *other*
instruments are tagged (`bcl:link`), defined terms are tagged (`in:term`);
references to sections *within* the same Act are plain text and have to be
extracted by a parser. That last point decides where the trusted code sits for
the Charter: structure comes from tags, internal references come from
`tools/refs.py`.

Text-layer quality does not arise: the XML is the publisher's own text, not a
scan. **[third-party]**

### How in-force status is exposed

- BC Laws publishes a current consolidation. Where the "current to" date sits in
  the XML is **[not assessed]**.
- Repealed provisions stay in place as numbered placeholders with a bracketed
  note, for example `[Repealed 1992-79-12.]`, including combined labels such as
  `(j) and (k) [Repealed 1992-79-12.]` and `565B.- 565C [Repealed 2023-45-35.]`.
  **[third-party]** (seen in the A2AJ capture). A quick regular-expression count
  finds about 146 such sections; that is a script estimate, not a result.
- There is no per-section status attribute. **[third-party]**
  (lean-british-columbia-law). Enacted-but-not-in-force provisions: **[not assessed]**.

### Reuse terms

- **[read, 2026-12-10]** `https://www.bclaws.gov.bc.ca/bclawsapi.html`:
  "All documents on BC Laws are now published under a permissible licence, which
  allows commercial and non-commercial access to, and use of, the legislative
  materials on the site (please check the licence as some restrictions apply)."
  The same page says the King's Printer is releasing access to the API, with
  documentation at `/civix/template/complete/api/index.html`.
- The licence itself (King's Printer Licence – British Columbia,
  `https://www.bclaws.gov.bc.ca/standards/Licence.html`) returned 502 and has
  **not been read**. Its conditions (attribution wording, the not-an-official-version
  statement) are known here only **[third-party]**. `NOTICE.md` is not written
  until the licence has been read first-hand.

### Access

- **[read, 2026-12-10]** `https://www.bclaws.gov.bc.ca/robots.txt`:

  ```
  User-agent: Googlebot
  Allow: /

  User-agent: Bingbot
  Allow: /

  # Block everything else
  User-agent: *
  Disallow: /
  ```

  So the site asks generic crawlers to stay out, while the API page invites
  programmatic use of the API. This project does not crawl: the planned
  retrieval is a fixed, short list of documented API URLs (the listing path down
  to the Vancouver Charter folder, then the Charter's documents — a few dozen
  requests at most), one request per five seconds, cached on disk, re-fetched
  only conditionally. lean-british-columbia-law retrieves the same API.
  Whether that reading of the two signals is acceptable is the maintainer's
  call, and it is flagged here so that it is made deliberately.

- **Outage on the day.** From 10:42 to 11:08 UTC on 2026-12-10 every CiviX
  request returned `502.3 Bad Gateway` from the front-end proxy (IIS Application
  Request Routing, error `0x80072efd`, "A connection with the server could not
  be established"), on both `www.bclaws.gov.bc.ca/civix/...` and
  `free.bcpublications.ca`. Static pages (`bclawsapi.html`, `robots.txt`)
  returned 200. That pattern is a backend outage, not a refusal. Polling was one
  request every four minutes and was stopped at 11:08.

## 2. Vancouver Charter — A2AJ capture (secondary)

A second copy of the same BC Laws text, useful as a cross-check on this
project's own parse and as a labelled fallback while CiviX is down. It is not
the primary source and nothing in the repository is generated from it yet.

- **Dataset:** `a2aj/canadian-laws` on Hugging Face, file
  `LEGISLATION-BC/train.parquet` at commit
  `9110c15533d23c564d9065db8014f8d8213d2c24`.
- **Retrieved:** 2026-12-10T11:04:42Z, 26,621,161 bytes, SHA-256
  `076b7ccccf0eb93537c1f2d6e47e3031be1946f312e193962d46abc0fe24626d`
  (`data/source-manifest.json`). **[read]**
- **The Charter row:** citation "SBC 1953, c 55"; scraped by A2AJ at
  2026-11-28T12:23:47Z from the BC Laws URL in section 1. **[read]**
- **Shape:** `unofficial_text_en` is 899,469 characters of Markdown with 33
  Part headings (I to XXXI, plus XXIV-A and XXIV-B) and 891 section headings;
  `unofficial_sections_en` is a JSON map with 907 section keys. The 907/891
  difference is not yet reconciled. Defined terms appear as `*term* means`
  (188 such lines). **[read]**; counts are script output.
- **Loss against the XML:** the tagging of external links and defined terms is
  flattened to Markdown, and five section keys sit out of document order at the
  end of the map (`279A.1`, `279AA`, `523C.1`, `565B.- 565C`, `571AA`). A parse
  of this copy would therefore trust more parser code than a parse of the XML.
- **Reuse terms:** the dataset card declares `mit`. **[read]** That covers
  A2AJ's packaging; the legislative text is still British Columbia's and still
  subject to the King's Printer Licence.

## 3. City of Vancouver — consolidated by-laws

**Nothing on the City's sites has been read first-hand.** `vancouver.ca`,
`bylaws.vancouver.ca` and `council.vancouver.ca` answer this project's build
container with Cloudflare's `403` "Sorry, you have been blocked" page — for
every path tried, `robots.txt` included (first seen 2026-12-10T10:42:32Z,
Cloudflare ray `a67ba4bb3f561341`). That is the City declining automated
access from this network. The project does not route around it: no altered
user agent, no proxy, no mirror. `tools/fetch.py` treats 403 as final and
never retries it. By-law files therefore reach the repository's pipeline by
hand, from the maintainer, registered with
`python3 tools/fetch.py add ID URL FILE --retrieved-at ...`.

### What is known

- **The list.** **[upload]** The City's "Alphabetical List - Consolidated
  Bylaws", printed to PDF by the maintainer at 2026-12-10T11:01:04Z (SHA-256
  `ee9918867d1905652a6312a5bc56dfd09ab12affbea0ec890e3a55404071bfe8`). It lists
  183 consolidated by-laws, numbered 2647 to 14816. Parsed into
  `data/catalogue.csv`; provenance in `data/catalogue-source.json`. The print
  carries no page URL (`page_url` is `null` until the maintainer fills it in)
  and no link targets, so the list gives numbers and titles but not file URLs.
  The print itself is not committed: it embeds the printing device's metadata.
- **File URL pattern.** `https://bylaws.vancouver.ca/consolidated/<number>.PDF`
  — maintainer-supplied, one example (`12654`). One polite request for it from
  the container was refused (403) and not repeated. An older pattern,
  `https://bylaws.vancouver.ca/<number>c.PDF`, appears in search results
  **[snippet]**; whether it still resolves is **[not assessed]**.
- **Format.** PDF, one file per by-law. **[snippet]** / maintainer's example.

### Text-layer quality — [not assessed]

No by-law PDF has been obtained, so nothing can be said about text layers yet.
When files arrive, each gets a recorded assessment before it is parsed:

1. producer and creation tool (`pdfinfo`), and whether fonts are embedded text
   fonts or the file is page images with an OCR layer (`pdffonts`, `pdfimages -list`);
2. characters per page, to find image-only pages;
3. reading order under `pdftotext -layout` and `-raw` — multi-column pages,
   running headers and footers, page-break splits inside a section;
4. ligatures, soft hyphens and private-use glyphs that break label matching;
5. tables, schedules, maps and forms, which are out of scope for structural
   parsing and are counted rather than parsed.

A browser "print to PDF" of the City's viewer is not a substitute for the
original file: printing re-renders the pages and can change the text layer.

### How in-force status is exposed

- **[upload]** The list page says: "This list contains some of the City's most
  widely used bylaws. They are consolidated versions, which include all
  amendments to the date set out on the cover page and in square brackets below
  the title on page 1. By-law updates occur after Council has enacted amendments
  to them."
- So currency is a date printed in each PDF, for people to read. No
  machine-readable status or version field is known. The list is "some of" the
  by-laws, not all of them; it is not a register of what is in force.
- How repealed by-laws, and amendments enacted since a consolidation date, are
  exposed: **[not assessed]**.

### Reuse terms — not yet read

- The list page's footer links the Terms of Use
  (`https://vancouver.ca/your-government/terms-of-use.aspx`) and reads
  "© 2026 City of Vancouver". **[upload]**
- **[snippet]** only: electronic by-laws on the site are not the official
  versions; the City holds copyright; reproduction is allowed for
  non-commercial purposes with the copyright notice and source URL; commercial
  distribution is not.
- Until the Terms of Use have been read first-hand, the repository carries only
  derived structural data for by-laws — numbers, titles, section labels,
  defined-term names, reference targets — and neither the PDFs nor their text.
  That is what the instrument format (`data/instruments/*.json`) holds anyway.

### Observations on the list

Script-level observations about the encoded list, not kernel results and not
statements about the by-laws. `legal_review: pending`; source URL to be added
with `page_url`.

- Seven entries print "By law" without a hyphen.
- The Kitsilano 4th Avenue BIA has a grant-allocation entry (14635) and a rate
  entry (14736) but no designation entry, and 14634 is the only number absent
  from the run 14628–14641. The other 21 BIAs each have a designation entry.

## 4. City of Vancouver — individual by-laws and other hosts

Out of the Phase 1 slice; recorded so the full-catalogue plan starts from
something. All **[snippet]** unless marked.

- Individual (as-enacted) by-laws: a search page and per-by-law PDFs on
  `bylaws.vancouver.ca`. Scanned versus born-digital, by year: **[not assessed]**.
- Zoning and Development By-law material under `bylaws.vancouver.ca/Zoning/`;
  CD-1 by-laws on `cd1-bylaws.vancouver.ca` (not probed).
- The Building By-law's full text is not published on the City's site.
- `opendata.vancouver.ca` is reachable (`robots.txt` returned 200) **[read]**
  but is not a source of by-law text.

## 5. Candidates for the by-law slice

The slice wants one consolidated by-law with many internal references and
explicit Charter authority. From the catalogue:

| No. | Title | Why |
|---|---|---|
| 2849 | Street and Traffic By-law | long, heavily cross-referenced internally; first choice |
| 4450 | Licence By-law | long, definition-heavy; alternative |
| 9360 | Ticket Offences By-law | cites the Charter (s. 482.1) **[snippet]** and many *other* by-laws' sections, so it tests cross-instrument references — useful second, not first |
| 12654 | 2020 Downtown Vancouver BIA Designation By-law | the maintainer's example URL; short, good as a first PDF text-layer probe |

## 6. Open items

1. BC Laws: fetch the Charter XML once CiviX answers; read the licence page;
   record the "current to" date and how not-in-force provisions appear.
2. BC Laws `robots.txt` versus the published API: maintainer to confirm the
   approach in section 1.
3. City of Vancouver: original PDFs for the slice, each with its URL and
   download time; the list page's URL; the Terms of Use read first-hand.
4. Reconcile 907 section keys against 891 headings in the A2AJ capture.
