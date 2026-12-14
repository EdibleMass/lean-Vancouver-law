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

**© City of Vancouver.** This repository contains the text of City of
Vancouver by-laws, reproduced for non-commercial purposes under the City's
Terms of Use: https://vancouver.ca/your-government/terms-of-use.aspx . The
text is an electronic copy as published by the City, **not an official
version**.

The Terms of Use say, under "Bylaws, Council minutes, and corporate policies"
(word for word, from a copy of the page the maintainer supplied on 2026-12-14;
the page shows no revision date):

> The City’s bylaws, Council meeting records, and policies on the Site are
> electronic copies made for uploading to the Site and so are not official
> versions. The official format may be different and may also have plans,
> pictures, other graphics, or text that may be missing or altered.
>
> These electronic copies are the copyright of the City of Vancouver and cannot
> be distributed or used for commercial purposes. The electronic copies may be
> reproduced or distributed for non-commercial purposes only if you include
> with them these Terms of Use or a copyright notice and the URL for these
> Terms of Use.

This project takes the second option: the copyright notice and the URL travel
with the text. Every file that holds by-law text carries them:

- `data/instruments/bylaw-<number>.json` — the by-law's words, provision by
  provision, with its title block and enactment lines; the notice is the
  `notice` field;
- `VancouverLaw/Gen/Bylaw<number>.lean` — the same words as Lean strings; the
  notice is the module's first comment and its `notice` definition;
- `results/` — short quotations, and citations as printed.

`data/catalogue.csv` lists by-law numbers and titles from the City's list of
consolidated by-laws, taken from a print of that list supplied by the
maintainer.

**Non-commercial only.** The City's text may not be used or distributed for
commercial purposes. This repository has no licence of its own; if one is ever
added for the code, it does not extend to the City's text, and must say so.
Anyone copying the by-law text out of this repository must keep the notice and
URL with it.

**What is not reproduced.** The PDFs themselves are not committed
(`src-data/` is not tracked). Plans and other images in the by-laws are not
reproduced: they have no text layer and are recorded as not read. As the Terms
of Use warn, plans, pictures or text may also be missing from the City's
electronic copies themselves.

**Whose decision.** Including the text on these terms is the maintainer's
decision (2026-12-14), read from the clause above. It is not legal advice.
The clause permits reproduction and distribution; this project also changes
the format (into JSON and Lean strings) and adds no words of its own to the
text.
