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
    that follow a provision's subdivisions.

Read out of the words (patterns; can be wrong, can miss things):
  * defined terms: a passage that opens “term” means / mean / includes;
  * the scope of a definition, from the section's words above it
    ("In this By-law:");
  * citations of provisions, of the Charter and of other instruments
    (tools/refs.py), and names of other instruments;
  * the citation name, from section 1 ("... for citation, is the “...”").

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
ABUT = 0.8          # points: words closer than this were printed with no space between
SEC_NUM = re.compile(r"(\d+(?:\.\d+)?[A-Z]{0,2})\.")
DESIG = re.compile(r"\(([0-9]+|[a-z]{1,4}|[A-Z]{1,4})\)")
DEF_HEAD = re.compile(r"“([^”]+)”\s+(?:means|mean|includes|include)\b")
NOTE = re.compile(r"(?:\[(?:Repealed|Not in force)\b[^\]]*\]\s*)+")
CITATION = re.compile(r"for citation, is the “([^”]+)”")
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
PAGE_RE = re.compile(r"<page\b[^>]*>(.*?)</page>", re.S)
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
    """Pages of lines of words, from `pdftotext -bbox-layout`. A regular
    expression, not an XML parser: the input is that program's output,
    and no entity or DOCTYPE in it is ever resolved."""
    pages = []
    for pm in PAGE_RE.finditer(xhtml):
        lines = []
        for lm in LINE_RE.finditer(pm.group(1)):
            words = [Word(float(a), float(b), float(c), float(d), html.unescape(t))
                     for a, b, c, d, t in WORD_RE.findall(lm.group(5))]
            if words:
                lines.append(words)
        pages.append(lines)
    return pages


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
        segs = sorted(((ws[0].y0, ws[0].x0, Seg(ws[0].x0, ws[-1].x1, line_text(ws, count)))
                       for ws in lines), key=lambda t: (t[0], t[1]))
        cur = None
        for y, _, seg in segs:
            if cur is not None and abs(y - cur[0]) <= 2.0:
                cur[1].append(seg)
            else:
                cur = (y, [seg])
                out.append(cur + (pno,))
        if not lines:
            count["pages_without_text"] += 1
    return [Row(p, y, sorted(s, key=lambda g: g.x)) for y, s, p in out]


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


def path_str(path):
    return "".join(f"({d})" for _, d in path)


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
    def __init__(self, number):
        self.number = number
        self.count = collections.Counter()
        self.sections, self.passages = [], []
        self.front, self.back = [], []
        self.defs, self.refs, self.charter_refs = [], [], []
        self.external, self.unfixed, self.old_style, self.misses = [], [], [], []
        self.named = []

    # rows -> provisions and passages

    def read(self, rows):
        body = self.read_front(rows)
        stack, prev = [], None
        # The line step: the smallest gap between rows on a page. Gaps under 8 points
        # are not line breaks (a raised superscript set as its own row).
        gaps = [b.y - a.y for a, b in zip(body, body[1:]) if a.page == b.page and b.y - a.y >= 8.0]
        step = min(gaps) if gaps else 0.0
        self.line_step = step
        for k, row in enumerate(body):
            text = " ".join(s.text for s in row.segs)
            if text.startswith("ENACTED by Council"):
                self.back = [" ".join(s.text for s in r.segs) for r in body[k:]]
                break
            head = row.segs[0]
            if len(row.segs) > 2:
                self.count["rows_in_more_than_two_pieces"] += 1
            rest = " ".join(s.text for s in row.segs[1:])
            tab = len(row.segs) > 1 and row.segs[1].x - head.x > 15
            if tab and SEC_NUM.fullmatch(head.text) and abs(head.x - self.margin) < TOL:
                stack = [self.open_section(SEC_NUM.fullmatch(head.text).group(1),
                                           row.segs[1].x, rest, row)]
            elif tab and DESIG.fullmatch(head.text):
                if not stack:
                    raise Unrecognised(f"designator {head.text} before any section, page {row.page}")
                stack = self.open_subdivision(stack, DESIG.fullmatch(head.text).group(1),
                                              head.x, row.segs[1].x, rest, row)
            else:
                if not stack:
                    raise Unrecognised(f"words before any section, page {row.page}: {text[:50]!r}")
                new_block = prev is None or row.page != prev.page or row.y - prev.y > 1.5 * step
                stack = self.plain(stack, row, head.x, text, new_block)
            prev = row
        else:
            raise Unrecognised("no 'ENACTED by Council' line: the end of the by-law was not found")
        self.finish_sections()

    def read_front(self, rows):
        """BY-LAW NO. n / the long title / THE COUNCIL ... enacts as follows:"""
        texts = [" ".join(s.text for s in r.segs) for r in rows]
        m = re.fullmatch(r"BY-LAW NO\. (\d+)", texts[0]) if texts else None
        if not m:
            raise Unrecognised(f"first line is not 'BY-LAW NO. n': {texts[:1]}")
        if int(m.group(1)) != self.number:
            raise Unrecognised(f"the file prints by-law number {m.group(1)}, not {self.number}")
        k = next((i for i, t in enumerate(texts)
                  if t.startswith("THE COUNCIL OF THE CITY OF VANCOUVER")), None)
        if k is None or k < 2:
            raise Unrecognised("no enacting formula after the title")
        if not texts[k].endswith("enacts as follows:"):
            raise Unrecognised(f"enacting formula not on one line: {texts[k]!r}")
        self.front = [texts[0], " ".join(texts[1:k]), texts[k]]
        self.long_title = self.front[1]
        self.margin = rows[k].segs[0].x
        return rows[k + 1:]

    def passage(self, node, text, wrap, row, term=None):
        p = {"node": node, "text": text, "wrap": wrap, "page": row.page}
        if term is not None:
            p["term"] = term
        self.passages.append(p)
        return p

    def open_section(self, label, col, text, row):
        if self.sections:
            last = self.sections[-1]["label"]
            if lead(label) < lead(last) or label == last:
                raise Unrecognised(f"section {label} after section {last}, page {row.page}")
        elif label != "1":
            raise Unrecognised(f"the first section is numbered {label}")
        sec = {"ctx": "body", "label": label, "placeholder": False, "subs": [], "dead": []}
        self.sections.append(sec)
        node = Node(sec, [], col)
        self.passage(node, text, self.margin, row)
        return node

    def open_subdivision(self, stack, d, x, col, text, row):
        for depth in range(len(stack) - 1, -1, -1):
            if abs(stack[depth].child_col - x) < TOL:
                break
        else:
            raise Unrecognised(f"designator ({d}) at x={x:.1f}, page {row.page}, lines up with "
                               f"no open provision")
        parent = stack[depth]
        if parent.kind is None:
            kind = first_of(d)
            if kind is None:
                raise Unrecognised(f"({d}) opens a list under {parent.sec['label']}"
                                   f"{path_str(parent.path)}, page {row.page}")
            parent.kind = kind
        elif d != next_of(parent.last, parent.kind):
            raise Unrecognised(f"({d}) follows ({parent.last}) under {parent.sec['label']}"
                               f"{path_str(parent.path)}, page {row.page}")
        parent.last = d
        node = Node(parent.sec, parent.path + [(LEVEL[parent.kind], d)], col)
        parent.sec["subs"].append(path_str(node.path))
        self.passage(node, text, col, row)
        return stack[:depth + 1] + [node]

    def plain(self, stack, row, x, text, new_block):
        cur = self.passages[-1]
        dm = DEF_HEAD.match(text)
        if dm is not None and re.search(r"([.;:]|\band|\bor)$", cur["text"].rstrip()):
            new_block = True        # a definition after one that ended, even with no wider gap
        if not new_block:
            if abs(x - cur["wrap"]) >= TOL:
                raise Unrecognised(f"line at x={x:.1f}, page {row.page}, continues a passage "
                                   f"whose lines start at x={cur['wrap']:.1f}: {text[:50]!r}")
            self.join(cur, text)
            return stack
        if row.page != cur["page"] and dm is None and abs(x - cur["wrap"]) < TOL \
                and not cur["text"].rstrip().endswith((".", ";", ":")):
            self.count["passages_continued_across_a_page"] += 1
            self.join(cur, text)
            cur["page"] = row.page
            return stack
        for depth in range(len(stack) - 1, -1, -1):
            if abs(stack[depth].child_col - x) < TOL:
                break
        else:
            if abs(x - self.margin) < TOL:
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

    def finish_sections(self):
        """Mark provisions whose only words are a repeal note."""
        by = collections.defaultdict(list)
        for p in self.passages:
            by[(p["node"].sec["label"], path_str(p["node"].path))].append(p["text"])
        for s in self.sections:
            own = by[(s["label"], "")]
            if not s["subs"] and len(own) == 1 and NOTE.fullmatch(own[0]):
                s["placeholder"] = True
            for q in s["subs"]:
                words = by[(s["label"], q)]
                if len(words) == 1 and NOTE.fullmatch(words[0]):
                    s["dead"].append(q)

    # passages -> definitions and references

    def scan(self):
        leads = {}
        for p in self.passages:
            node = p["node"]
            label, path = node.sec["label"], path_str(node.path)
            key = (label, path)
            if "term" in p:
                lead_in = leads.get(key, "")
                if re.match(r"In this By-law\b", lead_in, re.I):
                    scope = "By-law"
                elif re.match(r"In this section\b", lead_in):
                    scope = f"section {label}"
                else:
                    scope = f"{label}{path}: {lead_in}" if lead_in else f"{label}{path}"
                self.defs.append({"term": p["term"], "site": label + path, "scope": scope})
            else:
                leads.setdefault(key, p["text"])
            site = label + path + (f' "{p["term"]}"' if "term" in p else "")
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
                target = refs.resolve_relative(c, label, node.path)
                if target is None:
                    self.unfixed.append({**rec, "quote": quote,
                                         **({"why": c["unfixed"]} if c.get("unfixed") else {})})
                    continue
                kind, old = refs.effective_kind(c)
                if old:
                    self.old_style.append({**rec, "word": c["kind"], "read_as": kind,
                                           "target": f"{target[0]} {target[1]}".strip()})
                self.refs.append({"site": site, "ctx": "body", "label": target[0],
                                  "sub": target[1], "cite": c["text"]})
            for _, words in misses:
                self.misses.append({"site": site, "words": words})
            for name in names_in(p["text"]):
                self.named.append({"site": site, "name": name})

    # checks and output

    def words_in_order(self):
        """Every encoded word in document order, with the numbers and
        designators that the structure holds put back in front of their words."""
        out = list(self.front)
        seen = set()
        for p in self.passages:
            node = p["node"]
            if not node.path and id(node) not in seen:
                out.append(node.sec["label"] + ".")
            elif node.path and id(node) not in seen:
                out.append(f"({node.path[-1][1]})")
            seen.add(id(node))
            out.append(p["text"])
        return out + self.back

    def text_entries(self):
        return [{"ctx": "body", "label": p["node"].sec["label"], "path": path_str(p["node"].path),
                 "text": p["text"]} for p in self.passages]


def lead(label):
    m = re.match(r"\d+", label)
    return int(m.group(0)) if m else 0


NAME_END = re.compile(r"^(Act|By-[Ll]aw|Bylaw|Charter)[,.;:)]*$")
NAME_WORD = re.compile(r"^[A-Z][\w’'().-]*$")
NAME_LINK = {"of", "and", "for", "on"}
NAME_SKIP = {"This", "That", "Such", "Each", "Any", "The", "A", "An", "Every", "Subject"}


def names_in(text):
    """Names of instruments: capitalised words ending in Act, By-law or
    Charter. Quoted words (defined terms, the by-law's own citation name)
    are skipped. Script-level only; nothing is checked against these."""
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
            out.append(" ".join(words + [m.group(1)]))
    return out


def squeeze(s):
    return re.sub(r"\s+", "", s)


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
    bl = Bylaw(number)
    pages = read_bbox(xhtml)
    bl.count["pages"] = len(pages)
    bl.read(rows_of(pages, bl.count))
    bl.scan()
    bl.not_read = [f"page {i}: no text layer (an image); not read"
                   for i, lines in enumerate(pages, 1) if not lines]
    m = CITATION.search(bl.passages[0]["text"]) if bl.passages else None
    bl.citation_name = m.group(1) if m else None
    return bl


def parse_pdf(path, number):
    bl = parse_bbox(pdftotext(path, "-bbox-layout"), number)
    bl.fidelity = fidelity(bl.words_in_order(), pdftotext(path, "-raw"))
    return bl


def manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)["documents"]


def catalogue_titles():
    import csv
    with open(CATALOGUE, encoding="utf-8", newline="") as f:
        return {int(r["number"]): r["title"] for r in csv.DictReader(f)}


def main(argv):
    version = pdftotext_version()
    docs = manifest()
    found = {int(m.group(1)): k for k in docs for m in [re.fullmatch(r"bylaw-(\d+)\.pdf", k)] if m}
    wanted = [int(a) for a in argv] or sorted(found)
    if not wanted:
        sys.exit("no bylaw-<n>.pdf registered in data/source-manifest.json")
    parsed = {}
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
            sys.exit(f"bylaw-{n}: UNRECOGNISED: {e}")
        if not bl.fidelity["equal"]:
            sys.exit(f"bylaw-{n}: encoded words differ from the text layer: {bl.fidelity}")
        parsed[n] = (bl, rec, found[n])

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
            "front": bl.front,
            "back": bl.back,
            "not_read": bl.not_read,
            "sections": bl.sections,
            "defs": bl.defs,
            "refs": bl.refs,
            "charter_refs": bl.charter_refs,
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
                "relative_citations_not_fixed": len(bl.unfixed),
                "citations_read_by_designator_shape": len(bl.old_style),
                "keywords_with_no_citation_read": len(bl.misses),
                "instrument_names_read": len(bl.named),
            },
            "line_step_points": round(bl.line_step, 2),
            "fidelity": bl.fidelity,
            "not_read": bl.not_read,
            "instrument_names_read": named,
            "other_instruments_cited": bl.external,
            "relative_citations_not_fixed": bl.unfixed,
            "citations_read_by_designator_shape": bl.old_style,
            "keywords_with_no_citation_read": bl.misses,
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
