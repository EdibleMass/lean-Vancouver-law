# Notice

## Vancouver Charter (British Columbia)

These materials contain information that has been derived from information
originally made available by the Province of British Columbia at:
http://www.bclaws.gov.bc.ca and this information is being used in accordance
with the King's Printer Licence – British Columbia available at:
https://www.bclaws.gov.bc.ca/standards/Licence.html . They have not, however,
been produced in affiliation with, or with the endorsement of, the Province of
British Columbia and THESE MATERIALS ARE NOT AN OFFICIAL VERSION.

The paragraph above is the statement required by section 3.3 of the licence
(version 1.1, read 2026-12-11), word for word.

What in this repository is derived from that information:

- `data/instruments/vancouver-charter.json` — section numbers, subdivision
  numbers, defined terms, bracketed repeal notes, and the wording of citations;
- `VancouverLaw/Gen/Charter.lean` — the same values as Lean data;
- `results/` — counts, and short quotations of the Charter's text around a
  citation, where a reader will need them;
- `data/charter-listing.json` — titles and identifiers from the BC Laws listing.

The full text of the Charter is not redistributed here. `tools/fetch.py`
retrieves it from BC Laws into `src-data/`, which is not committed.

**Currency.** The licence asks for due diligence that the information is
accurate and current. The values here were derived from the document retrieved
on 2026-12-11 (URL, time and SHA-256 in `data/source-manifest.json`). The
source does not state the date its consolidation is current to. Nothing here
tracks amendments made after that retrieval. For the law, read BC Laws.

**No official status.** Nothing in this repository is an official version of
any enactment, and nothing in it is legal advice. Its findings are faults in
this project's encoding of the text, each marked `legal_review: pending`.

## City of Vancouver by-laws

`data/catalogue.csv` lists the by-law numbers and titles that appear on the
City's list of consolidated by-laws, taken from a print of that list supplied
by the maintainer. No by-law text is in this repository. The City's terms of
use have not yet been read by this project; that is recorded as an open item in
[SOURCES.md](SOURCES.md), and no by-law text will be added before it is closed.
