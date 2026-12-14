#!/usr/bin/env python3
"""Read City of Vancouver by-law PDFs into structural data and text.

Usage:
  python3 -I tools/parse_bylaw.py             # every bylaw-<n>.pdf registered in the manifest
  python3 -I tools/parse_bylaw.py 13930 13931 # only these numbers

  -> data/instruments/bylaw-<n>.json    sections, subdivisions, definitions, references, words
     results/script/bylaw-<n>.json      counts and checks a script made (not proved)

Needs `pdftotext` (poppler). Register a PDF first with
`python3 tools/fetch.py add bylaw-<n>.pdf URL FILE` (URL `-` when unknown).

TRUSTED CODE. Nothing in this file is proved. The Lean kernel checks the
values this program writes; it cannot check that they say what the PDF
says. MODEL.md lists every decision made here. In short:

Read from the page geometry (pdftotext -bbox-layout):
  * a section starts where a line holds only "<number>." at the left
    margin, with its words a tab stop further in;
  * a subdivision starts where a line holds only "(x)"; it belongs to the
    deepest open provision whose words start at the designator's x
    position. So "(i)" lined up with the letters is the letter i, and
    "(i)" lined up with a paragraph's words is the numeral i;
  * a line with no number belongs to the provision whose words start at
    its x position (a section's own words wrap back to the margin). A
    larger gap between lines starts a new passage: a definition, or words
    that follow a provision's subdivisions;
  * the printed layout (14606): a cover page before the body, page numbers
    one less than the PDF's, sections numbered N.M under centred
    "SECTION n" headings, headings at the margin, and schedules that open
    with a centred "SCHEDULE X" at the top of a page. A schedule that is a
    table is set aside, not read.

Read out of the words (patterns; can be wrong, can miss things):
  * defined terms: a passage that opens “term” means / mean / includes;
  * the scope of a definition, from the section's words above it
    ("In this By-law:");
  * citations of provisions, of the Charter and of other instruments
    (tools/refs.py), and names of other instruments;
  * the citation name, from section 1 ("... for citation, is the “...”",
    or "... may be cited as the “...”").

Checked by this program, and recorded in results/script/:
  * every designator follows its sibling in order ((a), (b), ...; (i), (ii), ...);
  * the words encoded, with every space and line break removed, are
    exactly the words `pdftotext -raw` extracts from the same file, with
    every space and line break removed: nothing dropped, nothing doubled,
    nothing reordered. This compares two extraction modes of the same
    program, so it cannot catch a glyph the text layer itself gets wrong.

Pages with no text layer (the plan of a designation by-law) are counted
and named, not read. The program stops on anything it does not recognise
rather than guess.
"""
import collections
import glob
import hashlib
import html
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refs  # noqa: E402
from parse_charter import dump_instrument  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST = os.path.join(ROOT, "data", "source-manifest.json")
CATALOGUE = os.path.join(ROOT, "data", "catalogue.csv")
INSTRUMENTS = os.path.join(ROOT, "data", "instruments")
SCRIPT = os.path.join(ROOT, "results", "script")

TERMS_URL = "https://vancouver.ca/your-government/terms-of-use.aspx"
NOTICE = ("Text of a City of Vancouver by-law. © City of Vancouver. Reproduced for "
          "non-commercial purposes under the City's Terms of Use, " + TERMS_URL + ". "
          "An electronic copy as published by the City, not an official version.")

TOL = 3.0           # points: two x positions closer than this are the same column
TAB = 36.0          # points: one tab stop
CENTRE_TOL = 8.0    # points: a piece whose middle is this close to the page's middle is centred
ABUT = 0.8          # points: words closer than this were printed with no space between
SEC_NUM = re.compile(r"(\d+(?:\.\d+)?[A-Z]{0,2})\.")
SEC_DEC = re.compile(r"(\d+\.\d+[A-Z]{0,2})")     # "2.1": a printed by-law's number, no dot after
DECIMAL = re.compile(r"(\d+)\.(\d+)")
PART = re.compile(r"SECTION (\d+)")                # a printed by-law's heading over sections n.1, n.2, ...
SCHEDULE = re.compile(r"SCHEDULE ([A-Z])")
BYLAW_NO = re.compile(r"BY-LAW NO\. (\d+)")
ARTICLE = re.compile(r"Article \d+(?:\.\d+)+\.")   # a building code's numbering, not a by-law's
DESIG = re.compile(r"\(([0-9]+|[a-z]{1,4}|[A-Z]{1,4})\)")
DEF_HEAD = re.compile(r"“([^”]+)”\s+(?:means|mean|includes|include)\b")
NOTE = re.compile(r"(?:\[(?:Repealed|Not in force)\b[^\]]*\]\s*)+")
CITATION = re.compile(r"(?:for citation, is|may be cited as) the “([^”]+)”")
CLERK = re.compile(r"(?:Acting )?City Clerk")     # the last line of the signatures
AMENDS = re.compile(r"This by-law amends the indicated provisions of (?:the )?(.+) No\. (\d+)\.")
ATTACHED_MAX = 100  # characters: more text than this after the signatures stops the run
LEVEL = {"num": "subsection", "alpha": "paragraph", "roman": "subparagraph", "upper": "clause"}
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii",
         "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx"]


class Unrecognised(Exception):
    pass


# -- the page ----------------------------------------------------------

Word = collections.namedtuple("Word", "x0 y0 x1 y1 text")
Seg = collections.namedtuple("Seg", "x x1 text")
Row = collections.namedtuple("Row", "page y segs")

ATTRS = r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)"'
PAGE_RE = re.compile(r"<page\b([^>]*)>(.*?)</page>", re.S)
WIDTH_RE = re.compile(r'\bwidth="([\d.]+)"')
LINE_RE = re.compile(r"<line " + ATTRS + r">(.*?)</line>", re.S)
WORD_RE = re.compile(r"<word " + ATTRS + r">(.*?)</word>", re.S)


def pdftotext(path, *args):
    r = subprocess.run(["pdftotext", *args, path, "-"], capture_output=True)
    if r.returncode != 0:
        raise Unrecognised(f"pdftotext {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode("utf-8")


def pdftotext_version():
    r = subprocess.run(["pdftotext", "-v"], capture_output=True, text=True)
    return (r.stderr or r.stdout).splitlines()[0].strip()


def read_bbox(xhtml):
    """Pages of lines of words, and each page's width, from `pdftotext
    -bbox-layout`. A regular expression, not an XML parser: the input is
    that program's output, and no entity or DOCTYPE in it is ever resolved."""
    pages, widths = [], []
    for pm in PAGE_RE.finditer(xhtml):
        wm = WIDTH_RE.search(pm.group(1))
        widths.append(float(wm.group(1)) if wm else None)
        lines = []
        for lm in LINE_RE.finditer(pm.group(2)):
            words = [Word(float(a), float(b), float(c), float(d), html.unescape(t))
                     for a, b, c, d, t in WORD_RE.findall(lm.group(5))]
            if words:
                lines.append(words)
        pages.append(lines)
    return pages, widths


def line_text(words, count):
    """Words joined by single spaces, except where two words touch: a
    superscript ("12" "th") or a change of font in mid-word."""
    out = words[0].text
    for prev, w in zip(words, words[1:]):
        if w.x0 - prev.x1 < ABUT:
            out += w.text
            count["words_joined_without_space"] += 1
        else:
            out += " " + w.text
    return out


def rows_of(pages, count):
    """Every printed row, top to bottom, its pieces left to right. pdftotext
    does not always emit lines in reading order (a designator can come
    after the words beside it), so rows are rebuilt from the positions."""
    out = []
    for pno, lines in enumerate(pages, 1):
        segs = sorted(((ws[0].y0, ws[0].y1, ws[0].x0, Seg(ws[0].x0, ws[-1].x1, line_text(ws, count)))
                       for ws in lines), key=lambda t: (t[0], t[2]))
        cur = None
        for top, bottom, _, seg in segs:
            # Same row if the tops or the bottoms agree: a designator set in a
            # larger font than its words shares their bottom, not their top.
            if cur is not None and (abs(top - cur[0]) <= 2.0 or abs(bottom - cur[1]) <= 2.0):
                cur[2].append(seg)
                if abs(top - cur[0]) > 2.0:
                    count["rows_joined_by_their_bottoms"] += 1
            else:
                cur = (top, bottom, [seg])
                out.append(cur + (pno,))
        if not lines:
            count["pages_without_text"] += 1
    # A row's position is its bottom edge, which pieces in different font
    # sizes share; gaps between rows (the line step) are measured on it.
    return [Row(p, bottom, sorted(s, key=lambda g: g.x)) for _, bottom, s, p in out]


# -- designators -------------------------------------------------------

def shape_of(d):
    if d.isdigit():
        return "num"
    if d.isupper():
        return "upper"
    return "alpha"


def first_of(d):
    """The kind of list a designator can open, or None."""
    return {"1": "num", "a": "alpha", "i": "roman", "A": "upper"}.get(d)


def next_of(d, kind):
    if kind == "num":
        return str(int(d) + 1)
    if kind == "roman":
        i = ROMAN.index(d)
        return ROMAN[i + 1] if i + 1 < len(ROMAN) else None
    if len(d) == 1 and d.lower() != "z":
        return chr(ord(d) + 1)
    return None


def late_kind(d):
    """The kind of list a designator other than the first can open, when
    its shape leaves no doubt: a number, a letter that is not also a Roman
    numeral (i, v, x), or a Roman numeral of more than one letter. None
    otherwise."""
    if d.isdigit():
        return "num"
    if d in ROMAN and len(d) > 1:
        return "roman"
    if len(d) == 1 and d.isalpha() and d.lower() not in "ivx":
        return "upper" if d.isupper() else "alpha"
    return None


def before_in_list(d, kind):
    """The designators of a list of this kind that come before d."""
    if kind == "num":
        return [str(k) for k in range(1, int(d))]
    if kind == "roman":
        return ROMAN[:ROMAN.index(d)]
    first = "A" if kind == "upper" else "a"
    return [chr(c) for c in range(ord(first), ord(d))]


def path_str(path):
    return "".join(f"({d})" for _, d in path)


def row_text(row):
    return " ".join(s.text for s in row.segs)


def sec_number(text):
    """A section's label from its number as printed ("4." or "2.1"), or None."""
    m = SEC_NUM.fullmatch(text) or SEC_DEC.fullmatch(text)
    return m.group(1) if m else None


# -- the provisions ----------------------------------------------------

class Node:
    """An open provision: a section (path []) or a subdivision."""

    def __init__(self, sec, path, child_col):
        self.sec = sec              # the section entry this provision belongs to
        self.path = path            # [(level, designator), ...]
        self.child_col = child_col  # x where its words start, and its subdivisions' designators
        self.kind = None            # the kind of list its subdivisions form
        self.last = None            # its last subdivision's designator


class Bylaw:
    def __init__(self, number, widths=()):
        self.number = number
        self.widths = list(widths)  # each page's width, for telling a centred heading
        self.count = collections.Counter()
        self.sections, self.passages = [], []
        self.cover, self.front, self.back = [], [], []
        self.defs, self.refs, self.charter_refs = [], [], []
        self.external, self.unfixed, self.old_style, self.misses = [], [], [], []
        self.named = []
        self.attached = {}          # page -> characters of text after the signatures, not read
        self.set_aside_why = {}     # page -> why a page after the signatures is not read
        self.page_numbers = []      # pages whose printed page number was dropped
        self.page_offset = 0        # printed page number = page - this (the cover is not counted)
        self.amends = None          # {"name", "number"} when this by-law amends another
        self.amended_refs = []      # citations of the amended by-law's provisions
        self.headings = []          # words that stand before a section: headings, a schedule's title
        self.pending = []           # headings read and waiting for their section
        self.part = None            # n of the "SECTION n" heading the sections stand under
        self.printed = {}           # id(section) -> its number as printed: "4." or "2.1"
        self.section_wrap = None    # where a section's own words wrap: "margin" or "words"
        self.late_lists = []        # lists that open after their first designator
        self.out_of_line = []       # designators printed off their column, for review

    # rows -> provisions and passages

    def read(self, rows):
        body = self.read_front(rows)
        texts = [row_text(r) for r in body]
        k = next((i for i, t in enumerate(texts) if t.startswith("ENACTED by Council")), None)
        if k is None:
            raise Unrecognised("no 'ENACTED by Council' line: the end of the by-law was not found")
        end = next((j for j in range(k, len(texts)) if CLERK.fullmatch(texts[j])), None)
        if end is None:
            raise Unrecognised("no 'City Clerk' line after 'ENACTED': the end of the "
                               "signatures was not found")
        self.back = texts[k:end + 1]
        after = body[end + 1:]
        if any(r.page == body[end].page for r in after):
            raise Unrecognised(f"words after the signatures on page {body[end].page}")
        schedules = self.schedules_in(after)
        tables = {r.page for sch in schedules if sch["set_aside"] for r in sch["rows"]}
        # The line step: the smallest gap between rows on a page. Gaps under 8 points
        # are not line breaks (a raised superscript set as its own row). A schedule
        # set out as a table has its own spacing and is not measured.
        gaps = [b.y - a.y for a, b in zip(body, body[1:])
                if a.page == b.page and b.y - a.y >= 8.0 and a.page not in tables]
        self.line_step = min(gaps) if gaps else 0.0
        self.read_provisions(body[:k], "body")
        if schedules:
            self.read_schedules(schedules)
        else:
            self.read_attachments(after)
        self.finish_sections()

    def read_attachments(self, after):
        """A page after the signatures is an attachment (the plan of a
        designation by-law): its words, if any, are counted and not read.
        More than a few words there could be a schedule, so the run stops."""
        chars = collections.Counter()
        for r in after:
            chars[r.page] += sum(len(squeeze(s.text)) for s in r.segs)
        for page, n in sorted(chars.items()):
            if n > ATTACHED_MAX:
                raise Unrecognised(f"page {page} follows the signatures and has {n} characters "
                                   f"of text: a schedule? not read by this program")
            self.attached[page] = n

    def centred(self, row):
        """One piece, in the middle of the page and away from the margin: a heading."""
        if len(row.segs) != 1 or not self.widths or self.widths[row.page - 1] is None:
            return False
        s = row.segs[0]
        return s.x - self.margin > TAB / 2 \
            and abs((s.x + s.x1) / 2 - self.widths[row.page - 1] / 2) <= CENTRE_TOL

    def opens_section(self, row):
        head = row.segs[0]
        return len(row.segs) > 1 and row.segs[1].x - head.x > 15 \
            and abs(head.x - self.margin) < TOL and sec_number(head.text) is not None

    def schedules_in(self, after):
        """Pages after the signatures whose first line is a centred
        "SCHEDULE X": the schedules, each running to the next. Its title is
        the centred lines under that one. A schedule whose lines hold more
        than two pieces is a table, and one with no lines past its title is
        a picture; both are set aside, not read. [] if the first page after
        the signatures does not open with such a line."""
        def head_of(i):
            r = after[i]
            m = SCHEDULE.fullmatch(row_text(r)) if self.centred(r) else None
            return m if m and (i == 0 or after[i - 1].page != r.page) else None
        if not after or head_of(0) is None:
            return []
        out = []
        for i, r in enumerate(after):
            m = head_of(i)
            if m:
                out.append({"letter": m.group(1), "rows": [r]})
            else:
                out[-1]["rows"].append(r)
        letters = [s["letter"] for s in out]
        if letters != [chr(ord("A") + i) for i in range(len(out))]:
            raise Unrecognised(f"schedules lettered {letters}, not A, B, ... in order")
        for sch in out:
            rows = sch["rows"]
            j = 1
            while j < len(rows) and self.centred(rows[j]):
                j += 1
            sch["title"] = [row_text(r) for r in rows[1:j]]
            sch["content"] = rows[j:]
            table = any(len(r.segs) > 2 for r in sch["content"])
            sch["set_aside"] = "a table" if table else "no text past its title" \
                if not sch["content"] else None
        return out

    def read_schedules(self, schedules):
        for sch in schedules:
            ctx = f"Schedule {sch['letter']}"
            name = ctx + (f" ({' '.join(sch['title'])})" if sch["title"] else "")
            if sch["set_aside"]:
                chars = collections.Counter()
                for r in sch["rows"]:
                    chars[r.page] += sum(len(squeeze(s.text)) for s in r.segs)
                for page, n in sorted(chars.items()):
                    self.attached[page] = n
                    self.set_aside_why[page] = f"{name}, {sch['set_aside']}"
                continue
            content = sch["content"]
            first = next((i for i, r in enumerate(content) if self.opens_section(r)), None)
            if first is None:
                raise Unrecognised(f"{ctx}: no numbered section")
            self.pending.append({"ctx": ctx, "kind": "schedule",
                                 "lines": [row_text(sch["rows"][0])] + sch["title"]})
            if first:
                if any(len(r.segs) > 1 for r in content[:first]):
                    raise Unrecognised(f"{ctx}: words in columns before its first section")
                self.pending.append({"ctx": ctx, "kind": "lead_in",
                                     "lines": [row_text(r) for r in content[:first]]})
            self.part = None
            self.read_provisions(content[first:], ctx)

    def read_front(self, rows):
        """BY-LAW NO. n / the long title / THE COUNCIL ... enacts as follows:
        In a printed by-law a cover (and a table of contents) comes first;
        the by-law's own first line then opens a later page."""
        texts = [row_text(r) for r in rows]
        k = next((i for i, t in enumerate(texts)
                  if t.startswith("THE COUNCIL OF THE CITY OF VANCOUVER")), None)
        starts = [i for i in range(k if k is not None else min(1, len(texts)))
                  if BYLAW_NO.fullmatch(texts[i])]
        if not starts:
            raise Unrecognised(f"first line is not 'BY-LAW NO. n': {texts[:1]}")
        i = starts[-1]
        if int(BYLAW_NO.fullmatch(texts[i]).group(1)) != self.number:
            raise Unrecognised(f"the file prints by-law number "
                               f"{BYLAW_NO.fullmatch(texts[i]).group(1)}, not {self.number}")
        if i:
            if rows[i - 1].page == rows[i].page:
                raise Unrecognised(f"'BY-LAW NO. n' on page {rows[i].page} has words above it")
            if not any(f"BY-LAW NO. {self.number}" in t for t in texts[:i]):
                raise Unrecognised("the pages before 'BY-LAW NO. n' do not print its number")
            self.cover = texts[:i]
            self.count["cover_pages"] = rows[i].page - 1
        if k is None or k < i + 2:
            raise Unrecognised("no enacting formula after the title")
        if not texts[k].endswith("enacts as follows:"):
            raise Unrecognised(f"enacting formula not on one line: {texts[k]!r}")
        self.front = [texts[i], " ".join(texts[i + 1:k]), texts[k]]
        self.long_title = self.front[1]
        self.margin = rows[k].segs[0].x
        if k + 1 < len(texts) and texts[k + 1] == "PREAMBLE":
            # PREAMBLE / its words / the enacting formula again: kept in the front, a
            # paragraph to each line that starts at the margin or with a designator.
            again = next((j for j in range(k + 2, len(texts)) if texts[j] == texts[k]), None)
            if again is None or any(PART.fullmatch(t) or self.opens_section(r)
                                    for t, r in zip(texts[k + 1:again], rows[k + 1:again])):
                raise Unrecognised("a PREAMBLE not closed by the enacting formula")
            for r in rows[k + 1:again]:
                if abs(r.segs[0].x - self.margin) < TOL or DESIG.fullmatch(r.segs[0].text):
                    self.front.append(row_text(r))
                else:
                    self.front[-1] += " " + row_text(r)
            self.front.append(texts[again])
            self.count["preamble_lines"] = again - k - 1
            k = again
        return rows[k + 1:]

    def read_provisions(self, rows, ctx):
        stack, prev = [], None
        k = 0
        while k < len(rows):
            row = rows[k]
            text = row_text(row)
            head = row.segs[0]
            if len(row.segs) > 2:
                self.count["rows_in_more_than_two_pieces"] += 1
            rest = " ".join(s.text for s in row.segs[1:])
            tab = len(row.segs) > 1 and row.segs[1].x - head.x > 15
            if self.cover and self.centred(row) and PART.fullmatch(text):
                # "SECTION 6" / "UTILITIES AND FIRE SAFETY SYSTEMS", centred over sections 6.1, 6.2, ...
                j = k + 1
                while j < len(rows) and self.centred(rows[j]) and not PART.fullmatch(row_text(rows[j])):
                    j += 1
                if j == k + 1:
                    raise Unrecognised(f"no title under {text!r}, page {row.page}")
                self.part = int(PART.fullmatch(text).group(1))
                self.pending.append({"ctx": ctx, "kind": "part",
                                     "lines": [row_text(r) for r in rows[k:j]]})
                stack, prev, k = [], None, j
                continue
            if self.cover and len(row.segs) == 1 and abs(head.x - self.margin) < TOL \
                    and k + 1 < len(rows) and self.opens_section(rows[k + 1]) \
                    and (self.section_wrap == "words" or k == 0 or rows[k - 1].page != row.page
                         or row.y - rows[k - 1].y > 1.5 * self.line_step):
                # "Fire Safety Systems": a heading at the margin over the next section. Where
                # sections wrap to the margin, only after a wider gap: not a section's last line.
                self.pending.append({"ctx": ctx, "kind": "subheading", "lines": [text]})
                stack, prev, k = [], None, k + 1
                continue
            if self.opens_section(row):
                stack = [self.open_section(sec_number(head.text), head.text, row.segs[1].x,
                                           rest, row, ctx)]
            elif self.pending:
                raise Unrecognised(f"{self.pending[-1]['lines'][0]!r} is not followed by a "
                                   f"numbered section, page {row.page}: {text[:50]!r}")
            elif tab and DESIG.fullmatch(head.text):
                if not stack:
                    raise Unrecognised(f"designator {head.text} before any section, page {row.page}")
                d = DESIG.fullmatch(head.text).group(1)
                cur = self.passages[-1]
                if "term" in cur and abs(head.x - (cur["col"] + TAB)) < TOL \
                        and not any(abs(n.child_col - head.x) < TOL for n in stack):
                    self.definition_item(cur, d, row.segs[1].x, f"{head.text} {rest}", row)
                else:
                    stack = self.open_subdivision(stack, d, head.x, row.segs[1].x, rest, row)
            else:
                if not stack:
                    raise Unrecognised(f"words before any section, page {row.page}: {text[:50]!r}")
                if ARTICLE.match(text):
                    # Another instrument's provisions, set out in its own numbering (the
                    # articles a by-law relaxes or amends): read as plain words they would
                    # lose their structure, and their "(a)" would be taken for this one's.
                    raise Unrecognised(f"{text[:60]!r}, page {row.page}, in section "
                                       f"{stack[0].sec['label']}: another instrument's article, "
                                       f"set out in its own numbering; not read by this program")
                new_block = prev is None or row.page != prev.page \
                    or row.y - prev.y > 1.5 * self.line_step
                stack = self.plain(stack, row, head.x, text, new_block)
            prev = row
            k += 1
        if self.pending:
            raise Unrecognised(f"{self.pending[-1]['lines'][0]!r} is followed by no section")

    def passage(self, node, text, wrap, row, term=None):
        p = {"node": node, "text": text, "wrap": wrap,
             "col": wrap if wrap is not None else node.child_col, "page": row.page}
        if term is not None:
            p["term"] = term
        self.passages.append(p)
        return p

    def open_section(self, label, printed, col, text, row, ctx):
        same = [s["label"] for s in self.sections if s["ctx"] == ctx]
        where = "" if ctx == "body" else f" of {ctx}"
        if same:
            last = same[-1]
            if lead(label) < lead(last) or label == last:
                raise Unrecognised(f"section {label} after section {last}{where}, page {row.page}")
            dm, dl = DECIMAL.fullmatch(label), DECIMAL.fullmatch(last)
            if dm and (int(dm.group(2)) != int(dl.group(2)) + 1 if dl and lead(label) == lead(last)
                       else dm.group(2) != "1"):
                raise Unrecognised(f"section {label} after section {last}{where}, page {row.page}")
        elif label not in ("1", "1.1"):
            raise Unrecognised(f"the first section{where} is numbered {label}")
        if self.part is not None and lead(label) != self.part:
            raise Unrecognised(f"section {label} under the heading SECTION {self.part}, "
                               f"page {row.page}")
        sec = {"ctx": ctx, "label": label, "placeholder": False, "subs": [], "dead": []}
        self.sections.append(sec)
        self.printed[id(sec)] = printed
        for h in self.pending:
            self.headings.append({**h, "before": label})
        self.pending = []
        node = Node(sec, [], col)
        # A section's own words wrap to the margin or under themselves; which, is
        # learnt from its first wrapped line (`continues`).
        self.passage(node, text, None, row)
        return node

    def open_subdivision(self, stack, d, x, col, text, row):
        for depth in range(len(stack) - 1, -1, -1):
            if abs(stack[depth].child_col - x) < TOL:
                break
        else:
            depth = self.out_of_line_parent(stack, d, x, col, row)
        parent = stack[depth]
        if parent.kind is None:
            kind = first_of(d)
            if kind is None:
                kind = late_kind(d)
                if kind is None:
                    raise Unrecognised(f"({d}) opens a list under {parent.sec['label']}"
                                       f"{path_str(parent.path)}, page {row.page}")
                # "(b)" with no "(a)": recorded, and checked by the kernel against the structure.
                self.late_lists.append({"ctx": parent.sec["ctx"], "label": parent.sec["label"],
                                        "parent": path_str(parent.path), "first": f"({d})",
                                        "not_printed": [f"({e})" for e in before_in_list(d, kind)],
                                        "page": row.page})
            parent.kind = kind
        elif d != next_of(parent.last, parent.kind):
            raise Unrecognised(f"({d}) follows ({parent.last}) under {parent.sec['label']}"
                               f"{path_str(parent.path)}, page {row.page}")
        parent.last = d
        node = Node(parent.sec, parent.path + [(LEVEL[parent.kind], d)], col)
        parent.sec["subs"].append(path_str(node.path))
        self.passage(node, text, col, row)
        return stack[:depth + 1] + [node]

    def out_of_line_parent(self, stack, d, x, col, row):
        """A designator in line with no open provision, whose words start
        where its elder sibling's words start and which is that sibling's
        successor, between the parent's column and its words: printed a
        little off its column. Read as the successor and listed for review.
        Stops unless exactly one open list fits."""
        fits = [depth for depth in range(len(stack) - 1)
                if stack[depth].kind is not None
                and abs(stack[depth + 1].child_col - col) < TOL
                and d == next_of(stack[depth].last, stack[depth].kind)
                and stack[depth].child_col < x < col]
        if len(fits) != 1:
            raise Unrecognised(f"designator ({d}) at x={x:.1f}, page {row.page}, lines up with "
                               f"no open provision")
        parent = stack[fits[0]]
        self.out_of_line.append({"site": self.site_of(parent.sec, path_str(parent.path) + f"({d})"),
                                 "x": round(x, 1), "column": round(parent.child_col, 1),
                                 "page": row.page})
        return fits[0]

    def definition_item(self, p, d, col, text, row):
        """"(a) any person ..." one tab in from a definition: an item of the
        definition, kept in its words (as in the Charter: MODEL.md), not a
        subdivision of the provision."""
        items = p.setdefault("items", [])
        if not items:
            kind = first_of(d)
            if kind is None:
                raise Unrecognised(f"({d}) opens the items of the definition of “{p['term']}”, "
                                   f"page {row.page}")
            p["item_kind"] = kind
        elif d != next_of(items[-1], p["item_kind"]):
            raise Unrecognised(f"({d}) follows ({items[-1]}) in the definition of "
                               f"“{p['term']}”, page {row.page}")
        items.append(d)
        self.join(p, text)
        p["wrap"], p["page"] = col, row.page
        node = p["node"]
        node.sec.setdefault("in_definitions", []).append(path_str(node.path) + f"({d})")
        self.count["definition_items"] += 1

    def continues(self, p, x):
        """Whether a line at x can carry on passage p's words."""
        if p["wrap"] is not None:
            return abs(x - p["wrap"]) < TOL
        for how, col in (("margin", self.margin), ("words", p["node"].child_col)):
            if abs(x - col) < TOL and self.section_wrap in (None, how):
                self.section_wrap, p["wrap"] = how, col
                return True
        return False

    def plain(self, stack, row, x, text, new_block):
        cur = self.passages[-1]
        dm = DEF_HEAD.match(text)
        if dm is not None and re.search(r"([.;:]|\band|\bor)$", cur["text"].rstrip()):
            new_block = True        # a definition after one that ended, even with no wider gap
        if not new_block:
            if not self.continues(cur, x):
                wrap = cur["wrap"] if cur["wrap"] is not None else self.margin
                raise Unrecognised(f"line at x={x:.1f}, page {row.page}, continues a passage "
                                   f"whose lines start at x={wrap:.1f}: {text[:50]!r}")
            self.join(cur, text)
            return stack
        if row.page != cur["page"] and dm is None \
                and not cur["text"].rstrip().endswith((".", ";", ":")) and self.continues(cur, x):
            self.count["passages_continued_across_a_page"] += 1
            self.join(cur, text)
            cur["page"] = row.page
            return stack
        for depth in range(len(stack) - 1, -1, -1):
            if abs(stack[depth].child_col - x) < TOL:
                break
        else:
            if abs(x - self.margin) < TOL and self.section_wrap != "words":
                depth = 0           # a new paragraph of the section's own words
            else:
                raise Unrecognised(f"passage at x={x:.1f}, page {row.page}, lines up with no "
                                   f"open provision: {text[:50]!r}")
        node = stack[depth]
        self.passage(node, text, x, row, term=dm.group(1) if dm else None)
        self.count["passages_after_the_first"] += 1
        return stack[:depth + 1]

    def join(self, p, text):
        if re.search(r"[A-Za-z]-$", p["text"]):
            p["text"] += text           # "by-" / "law": the hyphen is printed, the break is not
            self.count["lines_joined_at_a_hyphen"] += 1
        else:
            p["text"] += " " + text

    @staticmethod
    def site_of(sec, path=""):
        return ("" if sec["ctx"] == "body" else sec["ctx"] + " ") + sec["label"] + path

    def finish_sections(self):
        """Mark provisions whose only words are a repeal note."""
        by = collections.defaultdict(list)
        for p in self.passages:
            by[(id(p["node"].sec), path_str(p["node"].path))].append(p["text"])
        for s in self.sections:
            own = by[(id(s), "")]
            if not s["subs"] and len(own) == 1 and NOTE.fullmatch(own[0]):
                s["placeholder"] = True
            for q in s["subs"]:
                words = by[(id(s), q)]
                if len(words) == 1 and NOTE.fullmatch(words[0]):
                    s["dead"].append(q)

    # passages -> definitions and references

    def scan(self):
        leads = {}
        for p in self.passages:
            node = p["node"]
            ctx, label, path = node.sec["ctx"], node.sec["label"], path_str(node.path)
            key = (ctx, label, path)
            here = self.site_of(node.sec, path)
            if "term" in p:
                lead_in = leads.get(key, "")
                if re.match(r"In this By-law\b", lead_in, re.I):
                    scope = "By-law"
                elif re.match(r"In this section\b", lead_in):
                    scope = f"section {here}"
                else:
                    scope = f"{here}: {lead_in}" if lead_in else here
                self.defs.append({"term": p["term"], "site": here, "scope": scope})
            else:
                leads.setdefault(key, p["text"])
            site = here + (f' "{p["term"]}"' if "term" in p else "")
            misses = []
            for c in refs.find_citations(p["text"], (), misses):
                self.count["citations_read"] += 1
                rec = {"site": site, "cite": c["text"]}
                quote = p["text"][max(0, c["start"] - 70):c["end"] + 70]
                if c["external"] is not None:
                    name = re.sub(r"^the\s+", "", c["external"])
                    if name == "Vancouver Charter" and c["kind"] == "section" \
                            and not c.get("unfixed"):
                        lab, sub = refs.resolve_relative(c, None, [])
                        self.charter_refs.append({"site": site, "ctx": "body", "label": lab,
                                                  "sub": sub, "cite": c["text"]})
                    else:
                        self.external.append({**rec, "of": name})
                    continue
                if c.get("of_this") == "schedule" and ctx == "body":
                    self.unfixed.append({**rec, "quote": quote,
                                         "why": "'of this Schedule' outside a schedule"})
                    continue
                if self.amends is not None and label != "1" and ctx == "body":
                    # "In section 10, Council strikes out ...": the amended by-law's section.
                    target = refs.resolve_relative(c, None, [])
                    if target is None:
                        self.unfixed.append({**rec, "quote": quote,
                                             "why": "relative citation in an amending by-law"})
                    else:
                        self.amended_refs.append({"site": site, "ctx": "body", "label": target[0],
                                                  "sub": target[1], "cite": c["text"]})
                    continue
                target = refs.resolve_relative(c, label, node.path)
                if target is None:
                    self.unfixed.append({**rec, "quote": quote,
                                         **({"why": c["unfixed"]} if c.get("unfixed") else {})})
                    continue
                # In a schedule, "Section 1 of this Schedule" and "paragraph (b)" are the
                # schedule's own; "section 7.19" is the by-law's.
                tctx = ctx if c.get("of_this") == "schedule" or c["kind"] != "section" else "body"
                kind, old = refs.effective_kind(c)
                if old:
                    self.old_style.append({**rec, "word": c["kind"], "read_as": kind,
                                           "target": f"{target[0]} {target[1]}".strip()})
                self.refs.append({"site": site, "ctx": tctx, "label": target[0],
                                  "sub": target[1], "cite": c["text"]})
            for _, words in misses:
                self.misses.append({"site": site, "words": words})
            for name, num in names_in(p["text"]):
                self.named.append({"site": site, "name": name,
                                   **({"number": num} if num is not None else {})})

    # checks and output

    def words_in_order(self):
        """Every encoded word in document order, with the headings, numbers
        and designators that the structure holds put back in front of their
        words, and the signatures before the first schedule."""
        out = list(self.cover) + list(self.front)
        before = collections.defaultdict(list)
        for h in self.headings:
            before[(h["ctx"], h["before"])] += h["lines"]
        seen, signed = set(), False
        for p in self.passages:
            node = p["node"]
            if node.sec["ctx"] != "body" and not signed:
                out += self.back
                signed = True
            if not node.path and id(node) not in seen:
                out += before[(node.sec["ctx"], node.sec["label"])]
                out.append(self.printed[id(node.sec)])
            elif node.path and id(node) not in seen:
                out.append(f"({node.path[-1][1]})")
            seen.add(id(node))
            out.append(p["text"])
        return out + ([] if signed else self.back)

    def split_provisions(self):
        """Provisions with no subdivisions whose words fall into more than one
        passage, not counting definitions. Not wrong in itself (quoted text
        with its own headings, a second paragraph), but it is what a line
        step read too small looks like: a sentence cut in two. For review."""
        by = collections.defaultdict(list)
        for p in self.passages:
            by[id(p["node"])].append(p)
        out = []
        for ps in by.values():
            node = ps[0]["node"]
            path = path_str(node.path)
            subs = node.sec["subs"]
            parent = any(q.startswith(path) and q != path for q in subs) if path else bool(subs)
            plain = [p for p in ps if "term" not in p]
            if not parent and len(plain) > 1:
                out.append({"site": self.site_of(node.sec, path), "passages": len(ps),
                            "starts": [p["text"][:50] for p in ps]})
        return out

    def text_entries(self):
        return [{"ctx": p["node"].sec["ctx"], "label": p["node"].sec["label"],
                 "path": path_str(p["node"].path), "text": p["text"]} for p in self.passages]


def lead(label):
    m = re.match(r"\d+", label)
    return int(m.group(0)) if m else 0


NAME_END = re.compile(r"^(Act|By-[Ll]aw|Bylaw|Charter)[,.;:)]*$")
NAME_WORD = re.compile(r"^[A-Z][\w’'().-]*$")
NAME_LINK = {"of", "and", "for", "on"}
NAME_SKIP = {"This", "That", "Such", "Each", "Any", "The", "A", "An", "Every", "Subject"}


def names_in(text):
    """Names of instruments: capitalised words ending in Act, By-law or
    Charter, with a year in front if one is printed there, and the number
    if "No. n" follows. Quoted words (defined terms, the by-law's own
    citation name) are skipped. (name, number or None) pairs. Script-level
    only; nothing is checked against these."""
    text = re.sub(r"“[^”]*”", lambda m: " " * len(m.group(0)), text)
    toks = text.split()
    out = []
    for i, t in enumerate(toks):
        m = NAME_END.match(t)
        if not m or i == 0:
            continue
        j = i
        while j > 0 and (NAME_WORD.match(toks[j - 1]) or toks[j - 1] in NAME_LINK):
            j -= 1
        words = toks[j:i]
        while words and (words[0] in NAME_LINK or words[0] in NAME_SKIP):
            words = words[1:]
        if words and NAME_WORD.match(words[0]):
            if len(words) == i - j and j > 0 and re.fullmatch(r"\d{4}", toks[j - 1]):
                words = [toks[j - 1]] + words           # "2026 FIFA World Cup By-law"
            name = " ".join(words + [m.group(1)])
            d = re.fullmatch(r"(\d+)[.,;:)]*", toks[i + 2]) \
                if toks[i + 1:i + 2] == ["No."] and i + 2 < len(toks) else None
            out.append((name, int(d.group(1)) if d else None))
    return out


def squeeze(s):
    return re.sub(r"\s+", "", s)


def raw_read(raw, bl):
    """`pdftotext -raw` output, less what the parser set aside on purpose:
    pages after the signatures, and the one line on a page that is its
    dropped page number. Pages are separated by form feeds."""
    pages = raw.split("\f")
    if pages and pages[-1].strip() == "":
        pages = pages[:-1]
    if len(pages) != bl.count["pages"]:
        raise Unrecognised(f"-raw gives {len(pages)} pages, -bbox-layout {bl.count['pages']}")
    out = []
    for no, text in enumerate(pages, 1):
        if no in bl.attached:
            continue
        if no in bl.page_numbers:
            lines = text.split("\n")
            hits = [i for i, line in enumerate(lines) if line.strip() == str(no - bl.page_offset)]
            if len(hits) != 1:
                raise Unrecognised(f"page {no}: the page number is on {len(hits)} lines of -raw")
            del lines[hits[0]]
            text = "\n".join(lines)
        out.append(text)
    return "\n".join(out)


def fidelity(encoded_words, raw):
    a, b = squeeze("".join(encoded_words)), squeeze(raw)
    rec = {"check": "the encoded words, all whitespace removed, equal `pdftotext -raw` output "
                    "with all whitespace removed",
           "characters_compared": len(b), "equal": a == b}
    if a != b:
        k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        rec["first_difference_at"] = k
        rec["encoded_here"] = a[max(0, k - 30):k + 30]
        rec["raw_here"] = b[max(0, k - 30):k + 30]
    return rec


def parse_bbox(xhtml, number):
    """Everything but the fidelity check, from `pdftotext -bbox-layout` output."""
    pages, widths = read_bbox(xhtml)
    bl = Bylaw(number, widths)
    bl.count["pages"] = len(pages)
    if not any(pages):
        raise Unrecognised(f"no text layer on any of its {len(pages)} pages (a scan?); "
                           f"not read without OCR")
    rows = rows_of(pages, bl.count)
    bl.page_offset = cover_pages(rows, number)
    bl.read(drop_page_numbers(rows, bl))
    first = bl.passages[0]["text"] if bl.passages else ""
    m = AMENDS.fullmatch(first)
    if m:
        bl.amends = {"name": m.group(1), "number": int(m.group(2))}
    elif re.search(r"\bamends?\b", first):
        raise Unrecognised(f"section 1 speaks of amending, in words not recognised: {first[:80]!r}")
    bl.scan()
    bl.not_read = sorted(
        [(i, f"page {i}: no text layer (an image); not read")
         for i, lines in enumerate(pages, 1) if not lines] +
        [(i, f"page {i}: " + (bl.set_aside_why[i] if i in bl.set_aside_why
                               else "follows the signatures")
          + f"; its {n} characters of text are not read")
         for i, n in bl.attached.items()])
    bl.not_read = [t for _, t in bl.not_read]
    m = CITATION.search(first)
    bl.citation_name = m.group(1) if m else None
    return bl


def cover_pages(rows, number):
    """How many pages come before the page that opens with the by-law's own
    "BY-LAW NO. n" (the last one before the enacting formula): 0 unless the
    by-law is printed with a cover. Its pages are numbered from the one after
    the cover. read_front checks the rest."""
    texts = [row_text(r) for r in rows]
    k = next((i for i, t in enumerate(texts)
              if t.startswith("THE COUNCIL OF THE CITY OF VANCOUVER")), len(texts))
    starts = [i for i in range(k) if BYLAW_NO.fullmatch(texts[i])]
    return rows[starts[-1]].page - 1 if starts else 0


def drop_page_numbers(rows, bl):
    """A page's last row, if it is nothing but that page's printed number
    (its own number, less the cover pages of a printed by-law), is a page
    number: dropped, and the page noted."""
    last = {}
    for k, r in enumerate(rows):
        last[r.page] = k
    drop = {k for page, k in last.items()
            if len(rows[k].segs) == 1 and rows[k].segs[0].text == str(page - bl.page_offset)}
    bl.page_numbers = sorted(rows[k].page for k in drop)
    if drop:
        bl.count["page_numbers_dropped"] = len(drop)
    return [r for k, r in enumerate(rows) if k not in drop]


def parse_pdf(path, number):
    bl = parse_bbox(pdftotext(path, "-bbox-layout"), number)
    bl.fidelity = fidelity(bl.words_in_order(), raw_read(pdftotext(path, "-raw"), bl))
    return bl


def manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)["documents"]


def catalogue_titles():
    import csv
    with open(CATALOGUE, encoding="utf-8", newline="") as f:
        return {int(r["number"]): r["title"] for r in csv.DictReader(f)}


def record_not_read(stopped, docs, found, version, whole):
    """results/script/bylaws-not-read.json: every registered by-law the
    program stopped on, and why. Rewritten whole only on a run over every
    registered file; a run over some numbers updates their entries."""
    path = os.path.join(SCRIPT, "bylaws-not-read.json")
    old = {}
    if not whole and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = {e["number"]: e for e in json.load(f)["bylaws"]}
    for n in list(old):
        if n in stopped or os.path.exists(os.path.join(INSTRUMENTS, f"bylaw-{n}.json")):
            old.pop(n)
    for n, why in stopped.items():
        rec = docs[found[n]]
        old[n] = {"number": n, "manifest_id": found[n], "sha256": rec["sha256"], "stopped_at": why}
    os.makedirs(SCRIPT, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"layer": "script (not proved)",
                   "about": "Registered by-law PDFs this program stopped on rather than guess. "
                            "Nothing of them is encoded.",
                   "extracted_with": version,
                   "bylaws": [old[n] for n in sorted(old)]}, f, indent=2, ensure_ascii=False)
        f.write("\n")


def main(argv):
    version = pdftotext_version()
    docs = manifest()
    found = {int(m.group(1)): k for k in docs for m in [re.fullmatch(r"bylaw-(\d+)\.pdf", k)] if m}
    wanted = [int(a) for a in argv] or sorted(found)
    if not wanted:
        sys.exit("no bylaw-<n>.pdf registered in data/source-manifest.json")
    parsed, stopped = {}, {}
    for n in wanted:
        if n not in found:
            sys.exit(f"bylaw-{n}.pdf is not registered; use tools/fetch.py add")
        rec = docs[found[n]]
        path = os.path.join(ROOT, rec["cache"])
        with open(path, "rb") as f:
            if hashlib.sha256(f.read()).hexdigest() != rec["sha256"]:
                sys.exit(f"{rec['cache']} does not match the manifest")
        try:
            bl = parse_pdf(path, n)
        except Unrecognised as e:
            stopped[n] = str(e)
            print(f"bylaw-{n}: not read: {e}", file=sys.stderr)
            continue
        if not bl.fidelity["equal"]:
            sys.exit(f"bylaw-{n}: encoded words differ from the text layer: {bl.fidelity}")
        parsed[n] = (bl, rec, found[n])
    again = [n for n in stopped if os.path.exists(os.path.join(INSTRUMENTS, f"bylaw-{n}.json"))]
    if again:
        sys.exit(f"read before, and now not read: {again}; nothing written")
    record_not_read(stopped, docs, found, version, whole=not argv)

    # Names cited, against the citation names of every encoded by-law and the City's list.
    names = {}
    for path in glob.glob(os.path.join(INSTRUMENTS, "bylaw-*.json")):
        with open(path, encoding="utf-8") as f:
            inst = json.load(f)
        if inst.get("citation_name"):
            names[inst["citation_name"]] = inst["id"]
    for n, (bl, _, _) in parsed.items():
        if bl.citation_name:
            names[bl.citation_name] = f"bylaw-{n}"
    titles = {t: k for k, t in catalogue_titles().items()}

    for n, (bl, rec, doc_id) in parsed.items():
        source = {"url": rec["url"], "retrieved_at": rec["retrieved_at"], "sha256": rec["sha256"],
                  "manifest_id": doc_id}
        for k in ("received_at", "how"):
            if rec.get(k):
                source[k] = rec[k]
        inst = {
            "id": f"bylaw-{n}",
            "module": f"Bylaw{n}",
            "title": f"By-law No. {n}" + (f", {bl.citation_name}" if bl.citation_name else ""),
            "number": n,
            "citation_name": bl.citation_name,
            "long_title": bl.long_title,
            "notice": NOTICE,
            "source": source,
            **({"cover": bl.cover} if bl.cover else {}),
            "front": bl.front,
            "back": bl.back,
            "not_read": bl.not_read,
            **({"headings": bl.headings} if bl.headings else {}),
            "sections": bl.sections,
            "defs": bl.defs,
            "refs": bl.refs,
            "charter_refs": bl.charter_refs,
            **({"amends": {**bl.amends, "refs": bl.amended_refs}} if bl.amends else {}),
            **({"lists_opening_late": [{k: x[k] for k in ("ctx", "label", "parent", "first",
                                                           "not_printed")}
                                       for x in bl.late_lists]} if bl.late_lists else {}),
            "text": bl.text_entries(),
        }
        os.makedirs(INSTRUMENTS, exist_ok=True)
        with open(os.path.join(INSTRUMENTS, f"bylaw-{n}.json"), "w", encoding="utf-8") as f:
            f.write(dump_instrument(inst))
        named = [{**x, "citation_name_of_encoded_bylaw": names.get(x["name"]),
                  "title_on_city_list_of": titles.get(x["name"])} for x in bl.named]
        script = {
            "instrument": inst["id"],
            "layer": "script (not proved)",
            "source": source,
            "extracted_with": version,
            "counts": {
                **dict(sorted(bl.count.items())),
                "sections_encoded": len(bl.sections),
                "subdivisions_encoded": sum(len(s["subs"]) for s in bl.sections),
                "passages_encoded": len(bl.passages),
                "definitions_encoded": len(bl.defs),
                "references_to_this_instrument": len(bl.refs),
                "references_to_the_charter": len(bl.charter_refs),
                "citations_of_other_instruments": len(bl.external),
                "citations_of_the_amended_bylaw": len(bl.amended_refs),
                "relative_citations_not_fixed": len(bl.unfixed),
                "citations_read_by_designator_shape": len(bl.old_style),
                "keywords_with_no_citation_read": len(bl.misses),
                "instrument_names_read": len(bl.named),
            },
            "line_step_points": round(bl.line_step, 2),
            "fidelity": bl.fidelity,
            "set_aside_before_the_fidelity_check": {
                "page_numbers_dropped_on_pages": bl.page_numbers,
                **({"page_numbers_printed_less": bl.page_offset} if bl.page_offset else {}),
                "pages_after_the_signatures": sorted(bl.attached),
            },
            "not_read": bl.not_read,
            **({"amends": {**bl.amends, "citations": bl.amended_refs,
                           "note": "Every citation outside section 1 is read as a citation of "
                                   "the amended by-law, not of this one."}}
               if bl.amends else {}),
            "instrument_names_read": named,
            "other_instruments_cited": bl.external,
            "relative_citations_not_fixed": bl.unfixed,
            "citations_read_by_designator_shape": bl.old_style,
            "keywords_with_no_citation_read": bl.misses,
            "for_review_provisions_in_several_passages": bl.split_provisions(),
            **({"layout": {
                "cover": "the by-law's own first line opens page "
                         f"{bl.page_offset + 1}; the {bl.page_offset} page(s) before it are "
                         "kept word for word as its cover",
                "sections_wrap": bl.section_wrap,
                "headings": len(bl.headings),
                "schedules_read": sorted({s["ctx"] for s in bl.sections if s["ctx"] != "body"}),
            }} if bl.cover else {}),
            **({"lists_opening_late": bl.late_lists} if bl.late_lists else {}),
            **({"for_review_designators_out_of_line": bl.out_of_line} if bl.out_of_line else {}),
        }
        os.makedirs(SCRIPT, exist_ok=True)
        with open(os.path.join(SCRIPT, f"bylaw-{n}.json"), "w", encoding="utf-8") as f:
            json.dump(script, f, indent=2, ensure_ascii=False)
            f.write("\n")
        c = script["counts"]
        print(f"bylaw-{n}: {c['sections_encoded']} sections, {c['subdivisions_encoded']} "
              f"subdivisions, {c['passages_encoded']} passages, {c['definitions_encoded']} "
              f"definitions, {c['references_to_this_instrument']} references, "
              f"{c['references_to_the_charter']} to the Charter; text layer matched "
              f"({bl.fidelity['characters_compared']} characters)")


if __name__ == "__main__":
    main(sys.argv[1:])
