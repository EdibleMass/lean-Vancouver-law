# Sources

Status at 2026-12-14. The Vancouver Charter has been fetched and read
first-hand. Five City by-laws have been read from PDFs the maintainer supplied,
and the City's Terms of Use from a copy of the page the maintainer supplied.
The City's sites still refuse this project's build container, so nothing has
been fetched from them, and the gaps are marked rather than filled from memory.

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
| Vancouver Charter, BC Laws (CiviX API) | XML, one document for the whole Act **[read]** | the publisher's own text; no scan, no OCR **[read]** | no status attribute and no "current to" date in the XML; a repealed or not-in-force provision is a numbered entry whose whole text is a bracketed note **[read]** | King's Printer Licence – British Columbia v1.1, read; statement required by s. 3.3 is in [NOTICE.md](NOTICE.md) **[read]** | yes; `robots.txt` disallows generic agents, the API page invites API use (see below) |
| Vancouver Charter, A2AJ capture | Parquet row: Markdown text plus a JSON map of sections | derived from the BC Laws XML | whatever BC Laws showed on 2026-11-28 | dataset card says MIT; underlying text remains BC's | yes (Hugging Face) |
| City of Vancouver consolidated by-laws | PDF, one per by-law | **[not assessed]** — no consolidated copy obtained | "consolidated to" date on the cover page and under the title **[upload]**; nothing machine-readable known | City Terms of Use, read **[upload]**: non-commercial reproduction with a copyright notice and the terms' URL; see [NOTICE.md](NOTICE.md) | **no** — Cloudflare returns 403 |
| City of Vancouver individual (as-enacted) by-laws | PDF, one per by-law **[upload]** | five files: born-digital, from Word, embedded fonts, no OCR; plan pages are images with no text **[read]** | no consolidation date; enactment date and expiry are in the words **[read]** | same Terms of Use | **no**; files supplied by the maintainer |

## 1. Vancouver Charter — BC Laws

- **Instrument:** Vancouver Charter, SBC 1953, c 55.
- **Publisher:** King's Printer for British Columbia, via BC Laws.
- **Document used:** `https://www.bclaws.gov.bc.ca/civix/document/id/complete/statreg/vanch_00_multi/xml`,
  retrieved 2026-12-11T01:05:47Z, 1,843,197 bytes, SHA-256
  `cf351fb00863da48…` (full value in `data/source-manifest.json`). **[read]**
- **How it was found:** `tools/fetch.py charter` walks the API's listings from
  the top (`/civix/content/complete/statreg/`) to the letter "V", to the folder
  "Vancouver Charter [SBC 1953] c. 55" (id `vanch`), to its `Act` folder, and
  fetches the one document titled "Vancouver Charter". Four listings and one
  document; with the licence page, six requests to BC Laws in all, five seconds
  apart, each cached. The listings as returned are summarised in
  `data/charter-listing.json`. **[read, 2026-12-11]**

### Format

**[read, 2026-12-11]** unless marked.

- The Charter's folder holds five sub-folders: `Act`, `Tables of Legislative
  Changes`, `Act Point in Time`, `Regulations`, `Regulations Point in Time`.
  Only `Act` is used. Regulations under the Charter are out of scope so far.
- `Act` lists 36 entries: a table of contents (HTML), the Preamble and 33 Parts
  as 34 separate XML documents, and one XML document for the whole Act
  (`vanch_00_multi`). This project reads only the whole-Act document.
- Root element `act:act`, then `act:title`, `act:chapter` (55),
  `act:yearenacted` (1953), `act:currency`, and 34 `act:content` elements (the
  Preamble and the Parts).
- Counted by script in the whole-Act document: 825 `bcl:section`, 1,875
  `bcl:subsection`, 2,633 `bcl:paragraph`, 549 `bcl:subparagraph`, 36
  `bcl:clause`, 188 `bcl:definition`, 33 `bcl:part`, 66 `bcl:division`, 760
  `bcl:hnote` (historical notes), 4 tables.
- **What the source tags, and what it does not.** Titles of *other*
  instruments are tagged (292 `bcl:link`, 313 `in:doc`). Defined terms are
  tagged (230 `in:term`). The bracketed descriptions that follow a citation,
  such as `[definitions for Division (3) of Part XXVII]`, are tagged (`in:desc`)
  and are editorial. References to provisions of the Charter itself are **not**
  tagged at all: they are ordinary words. That decides where the trusted code
  sits: structure, definitions and other instruments' names come from tags;
  internal references come from the patterns in `tools/refs.py`.
- Section numbers are printed with a trailing full stop when whole ("2.") and
  without one when decimal ("2.1"). Seventeen entries carry a combined number
  for a run of repealed sections, for example `55-65.` or `266-267A.`.

Text-layer quality does not arise: this is the publisher's text, not a scan.

### How in-force status is exposed

**[read, 2026-12-11]**

- **No date.** `act:currency` holds only a pointer to the Tables of Legislative
  Changes (`act:tlcDirPath`, `act:tlc`). The XML does not say what date the
  consolidation is current to. The only date this project can attach is its own
  retrieval time.
- **No status attribute** on sections or anything below them.
- **Placeholders are the only signal.** A provision that is repealed or not in
  force keeps its number and has, as its entire text, a bracketed note:
  `[Repealed 2003-52-506.]`, `[Not in force.]`,
  `[Not in force. Repealed 2024-11-33.]`. Counted by this project's parser: 48
  single sections and 17 combined entries that are only a note (148 section
  numbers once the combined entries are written out), and 77 subdivision paths.
  Sections 562.03 and 562.05 are `[Not in force.]`.
- **Instrument level.** The listings carry a status field. In the "V" listing,
  five Acts are marked `Repealed` and one `Replaced`; the Charter's is empty.
  So whether a whole Act is in force is exposed by the API; whether a provision
  is, only by the placeholder text.
- **No change detection.** Responses carry no `ETag`, and `Last-Modified` is
  the time of the request, so a conditional re-fetch tells nothing. A changed
  consolidation shows up only as a changed SHA-256.

### Reuse terms

- **[read, 2026-12-11]** King's Printer Licence – British Columbia, version
  1.1, `https://www.bclaws.gov.bc.ca/standards/Licence.html` (cached copy
  recorded in the manifest). It permits use, copying, publication and
  distribution, in whole or in part, and changing the format, for any lawful
  commercial or non-commercial purpose (s. 2). Conditions (s. 3): due diligence
  that the information is accurate and current; no removal of the Province's
  notices; and a set statement displayed at least once with any reproduction.
  It grants no right to claim official status or endorsement (s. 5).
- That statement is reproduced word for word in [NOTICE.md](NOTICE.md).
- The XML's own header comment still points at the older "Queen's Printer
  License" (`www.bclaws.ca/standards/2014/QP-License_1.0.html`). This project
  follows the current licence page.
- **[read, 2026-12-10]** `https://www.bclaws.gov.bc.ca/bclawsapi.html`:
  "All documents on BC Laws are now published under a permissible licence, which
  allows commercial and non-commercial access to, and use of, the legislative
  materials on the site (please check the licence as some restrictions apply)."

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
  programmatic use of the API. This project does not crawl. It made the six
  requests described above, after the maintainer was asked and agreed
  (2026-12-11). Any wider retrieval, for example of the Charter's regulations
  or point-in-time versions, should be put to the maintainer again.

- **Outage on 2026-12-10.** From 10:42 to 11:08 UTC every CiviX request
  returned `502.3 Bad Gateway` from the front-end proxy, while static pages
  returned 200. The API answered normally on 2026-12-11.

## 2. Vancouver Charter — A2AJ capture (secondary)

A second copy of the same BC Laws text, kept as a possible cross-check on this
project's own parse. It is not the primary source and nothing in the repository
is generated from it. The cross-check has not been run.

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
  `unofficial_sections_en` is a JSON map with 907 section keys. Neither number
  has been reconciled with this project's own parse of the XML (825 section
  elements; 908 section numbers once combined repeal entries are written out).
  Defined terms appear as `*term* means` (188 such lines, which matches the 188
  `bcl:definition` elements). **[read]**; counts are script output.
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
`python3 tools/fetch.py add ID URL FILE --retrieved-at ...`, or with `-` for
the URL when it is not known (section 4).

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

### Text-layer quality — [not assessed] for consolidated copies

No consolidated copy has been obtained. Five as-enacted copies have, and were
assessed by the steps below (section 4). Each new file gets the same recorded
assessment before it is parsed:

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

### Reuse terms

- The list page's footer links the Terms of Use
  (`https://vancouver.ca/your-government/terms-of-use.aspx`) and reads
  "© 2026 City of Vancouver". **[upload]**
- **[upload, 2026-12-14]** The Terms of Use page, as copied by the maintainer
  into a working session. Its "Bylaws, Council minutes, and corporate
  policies" section is quoted word for word in [NOTICE.md](NOTICE.md). In
  short: the City's electronic by-laws are not official versions and may lack
  plans, pictures or text; they are the City's copyright; they may not be
  distributed or used for commercial purposes; they may be reproduced or
  distributed for non-commercial purposes if the Terms of Use, or a copyright
  notice and the terms' URL, go with them. The page shows no revision date and
  says the City may change the terms at any time by posting them.
- The page's general "Limited licence and restrictions on use" forbids copying
  and derivative works "except as otherwise stated in these Terms of Use"; the
  by-law section is such a statement, for reproduction and distribution.
- The earlier **[snippet]** reading of these terms turned out to be accurate.
- **What this project does.** The maintainer decided (2026-12-14) to include
  by-law text on those terms. Every file holding it carries the copyright
  notice and the terms' URL; see [NOTICE.md](NOTICE.md). The PDFs themselves
  are not committed. It is the maintainer's reading, not legal advice.

### Observations on the list

Script-level observations about the encoded list, not kernel results and not
statements about the by-laws. `legal_review: pending`; source URL to be added
with `page_url`.

- Seven entries print "By law" without a hyphen.
- The Kitsilano 4th Avenue BIA has a grant-allocation entry (14635) and a rate
  entry (14736) but no designation entry, and 14634 is the only number absent
  from the run 14628–14641. The other 21 BIAs each have a designation entry.

## 4. City of Vancouver — individual (as-enacted) by-laws

### The five files supplied on 2026-12-14

**[upload]** Five PDFs uploaded by the maintainer in a working session, under
their by-law numbers as file names. **The source URL and the download time were
not given.** The manifest records `url: null` and `retrieved_at: null`, and
`received_at` is when this project registered them
(`python3 tools/fetch.py add bylaw-N.pdf - FILE`). Every fault and result
record for them carries the same nulls. The files are cached under
`src-data/uploads/`, which is not committed.

| No. | Citation name (s. 1) | Enacted (as printed) | Pages | Bytes | SHA-256 |
|---|---|---|---|---|---|
| 13632 | 2023 Robson Street Business Improvement Area Grant Allocation By-law | 28 March 2023 | 5 | 116,438 | `35d111c108a4126e…` |
| 13929 | 2024 Chinatown BIA Designation By-law | 12 March 2024 | 2 | 308,875 | `9a2e9766cc2c4b10…` |
| 13930 | 2024 Chinatown Business Improvement Area Grant Allocation By-law | 12 March 2024 | 5 | 110,178 | `a58ead55a6b0687f…` |
| 13931 | 2024 Fraser Street BIA Designation By-law | 12 March 2024 | 2 | 389,504 | `e19fa99969703bbd…` |
| 13932 | 2024 Fraser Street Business Improvement Area Grant Allocation By-law | 12 March 2024 | 5 | 114,387 | `c5add7b24762033d…` |

Full hashes are in `data/source-manifest.json`. All five numbers are on the
City's list of consolidated by-laws, and each title there equals the citation
name the by-law gives itself in s. 1 (kernel-proved, `catalogue_title`).

### Text-layer assessment

**[read, 2026-12-14]**, by `pdfinfo`, `pdffonts`, `pdfimages -list` and
`pdftotext` (poppler 24.02.0):

1. **Born-digital.** Creator "Acrobat PDFMaker 22 for Word" (13632) or
   "… 23 for Word" (the others); producer Adobe PDF Library 22.3.39 or
   23.6.96; tagged PDF. Fonts are embedded subsets of text fonts: Arial and
   Arial Bold in all five, Trebuchet MS in the three grant by-laws, Times New
   Roman in 13931. No page is a scan and there is no OCR layer.
2. **Characters per page.** 13632: 2,325 / 2,242 / 2,017 / 2,389 / 683.
   13930: 2,310 / 2,238 / 2,182 / 2,296 / 602. 13932: 2,338 / 2,242 / 2,182 /
   2,296 / 602. 13929: 1,193 / 1. 13931: 1,199 / 1. Page 2 of each designation
   by-law is a single 1700 × 2200 greyscale image — the plan of the area — with
   no text. It is recorded as not read.
3. **Reading order.** One column, no page numbers, no running headers or
   footers. `pdftotext` emits a few lines out of top-to-bottom order (two or
   three per grant by-law, each next to a designator such as "(f)"), so the
   parser rebuilds rows from positions (MODEL.md). In 13930 and 13932 one
   paragraph, 4(p), continues across a page break; in 13632 none does.
4. **Glyphs.** The only characters outside ASCII are curly quotes and
   apostrophes; no ligatures, soft hyphens or private-use glyphs. Words that
   touch with no space are joined by the parser: the superscript ordinal in
   the enactment line of 13632, 13929 and 13931 ("28" + "th", "12" + "th"),
   and "F" + "raser" at a change of font in 13932. 13929's text layer has a
   stray "_" before "Signed"; it is kept as printed.
5. **Not parsed:** the two plans. There are no tables or forms.

**Currency.** None carries a "consolidated to" date or a bracketed date under
the title, which the list page says consolidated copies carry. So these are
read as as-enacted copies. Whether they are the files the City's list links
to is **[not assessed]**. 13632's PDF metadata gives creation and modification
on 2023-03-27, the day before the enactment date it prints; recorded, not
interpreted.

### Other hosts

Out of the Phase 1 slice; recorded so the full-catalogue plan starts from
something. All **[snippet]** unless marked.

- Individual (as-enacted) by-laws: a search page and per-by-law PDFs on
  `bylaws.vancouver.ca`. Scanned versus born-digital for older years:
  **[not assessed]**.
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

The first by-laws actually encoded are the five the maintainer supplied
(section 4): short, as-enacted BIA by-laws, not the candidates above. A long
consolidated by-law with many internal references is still to come.

## 6. Open items

1. City of Vancouver: the URL and download time of the five supplied PDFs
   (the manifest has `null` for both); the list page's URL; a consolidated
   copy, to assess that format too. 13631, Robson Street's designation by-law,
   which 13632 s. 3 relies on, was not supplied.
2. BC Laws: the consolidation's "current to" date is not in the XML. The HTML
   pages or the Tables of Legislative Changes may state it; neither has been
   fetched.
3. Reconcile the A2AJ capture's section counts with this project's parse, or
   drop the capture.
4. Regulations under the Charter (`regvanch`): out of scope so far; decide.
