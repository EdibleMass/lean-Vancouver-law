#!/usr/bin/env python3
"""Read the Vancouver Charter XML from BC Laws into structural data.

Usage:
  python3 tools/parse_charter.py     # src-data/...vanch_00_multi.xml -> data/instruments/vancouver-charter.json
                                     #                                   results/script/vancouver-charter.json

TRUSTED CODE. Nothing in this file is proved. The Lean kernel checks the
values this program writes; it cannot check that they say what the XML
says. MODEL.md lists every decision made here. In short:

Taken from the source's own tags (little to get wrong):
  * sections, subsections, paragraphs, subparagraphs, clauses and their
    printed numbers (bcl:section ... bcl:clause, bcl:num);
  * defined terms (in:term), and which provision they sit in;
  * which names are titles of other instruments (bcl:link, in:doc).

Read out of the words (patterns; can be wrong, can miss things):
  * references to provisions of the Charter itself, which the source does
    not tag at all (tools/refs.py);
  * whether a provision is only a note, from its text being exactly
    "[Repealed ...]" or "[Not in force ...]";
  * the scope a definition states, from the lead-in sentence above it.

Interpretation added by this program:
  * a combined repeal entry such as "55-65. [Repealed ...]" is written out
    as one placeholder section per number, including the whole numbers
    between the two printed ends (see expand_range);
  * a combined subdivision entry such as "(4) to (12) [Repealed ...]" is
    written out the same way.

The program stops on anything it does not recognise rather than guess.
"""
import collections
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import refs  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
MANIFEST = os.path.join(ROOT, "data", "source-manifest.json")
DOC_ID = "vanch_00_multi.xml"
OUT = os.path.join(ROOT, "data", "instruments", "vancouver-charter.json")
SCRIPT_OUT = os.path.join(ROOT, "results", "script", "vancouver-charter.json")

B = "{http://www.gov.bc.ca/2013/bclegislation}"
I = "{http://www.qp.gov.bc.ca/2013/inline}"
A = "{http://www.gov.bc.ca/2013/legislation/act}"
O = "{http://docs.oasis-open.org/ns/oasis-exchange/table}"
X = "{http://www.w3.org/1999/xlink}"

LEVEL = {B + "subsection": "subsection", B + "paragraph": "paragraph",
         B + "subparagraph": "subparagraph", B + "clause": "clause"}
# Children of a provision that carry no provision text of their own.
FURNITURE = {B + "num", B + "marginalnote", B + "submarginalnote", B + "hnote"}
# A provision that is nothing but one or more bracketed notes.
NOTE = re.compile(r"(?:\[(?:Repealed|Not in force)\b[^\]]*\]\s*)+")
SEC_LABEL = re.compile(refs.SEC)
# A lead-in that hands its list items to another instrument:
# "The following provisions of the Local Government Act apply to the city:"
FOLLOWING = re.compile(r"\bfollowing\s+(?:provisions|sections|subsections|enactments)\s+of\s+(?:the\s+)?$")
DESIG = re.compile(r"[0-9]+(?:\.[0-9]+)*|[a-z]{1,4}(?:\.[0-9]+)*|[A-Z]{1,4}(?:\.[0-9]+)*")


class Unrecognised(Exception):
    pass


def local(tag):
    return tag.split("}")[1] if "}" in tag else tag


def plain(el):
    """All the text inside an element, whitespace collapsed."""
    return re.sub(r"\s+", " ", "".join(el.itertext())).strip()


Flat = collections.namedtuple("Flat", "text docs terms")


def flatten(el):
    """The words of one bcl:text as a single string, with the positions of
    the names the source tags as other instruments (docs) and as defined
    terms (terms). The bracketed descriptions the source adds after a
    citation (in:desc, e.g. "[Assent Voting]") are editorial and dropped."""
    buf = []
    docs, terms = [], []

    def emit(s):
        for ch in s:
            if ch.isspace():
                if buf and buf[-1] != " ":
                    buf.append(" ")
            else:
                buf.append(ch)

    def span(mark):
        start, end = mark, len(buf)
        while start < end and buf[start] == " ":
            start += 1
        while end > start and buf[end - 1] == " ":
            end -= 1
        return start, end

    def walk(e, in_doc):
        tag = e.tag
        if tag == I + "desc":
            emit(" ")
            return
        if tag == I + "br":
            emit(" ")
        mark = len(buf)
        is_doc = tag in (B + "link", I + "doc") and not in_doc
        if e.text:
            emit(e.text)
        for c in e:
            walk(c, in_doc or is_doc)
            if c.tail:
                emit(c.tail)
        if is_doc:
            s, t = span(mark)
            if t > s:
                docs.append((s, t, e.get(X + "href") or ""))
        elif tag == I + "term":
            s, t = span(mark)
            if t > s:
                terms.append((s, t))

    walk(el, False)
    while buf and buf[-1] == " ":
        buf.pop()
    return Flat("".join(buf), docs, terms)


def split_label(label):
    m = re.fullmatch(r"(\d+)(.*)", label)
    return int(m.group(1)), m.group(2)


def expand_range(a, b):
    """The section numbers covered by a combined entry "a-b".

    Returns [(label, printed)], where `printed` is False for a number the
    source does not print and this program infers: every whole number
    strictly between the two ends, and the bare number of the upper end
    when that end carries a suffix ("266-267A" covers 266, 267 and 267A).
    Numbers with letters or decimals that may once have stood inside the
    range cannot be recovered from the text and are not produced."""
    na, sa = split_label(a)
    nb, sb = split_label(b)
    if nb < na or (na == nb and not sa < sb):
        raise Unrecognised(f"range {a}-{b} does not run upward")
    out = [(a, True)]
    out += [(str(k), False) for k in range(na + 1, nb)]
    if nb > na and sb:
        out.append((str(nb), False))
    out.append((b, True))
    return out


def section_labels(raw):
    """([(label, printed)], combined?) for the printed number of a section."""
    t = re.sub(r"\s+", "", raw)
    m = re.fullmatch(r"(%s)\.?" % refs.SEC, t)
    if m:
        return [(m.group(1), True)], False
    m = re.fullmatch(r"(%s)\.?-(%s)\.?" % (refs.SEC, refs.SEC), t)
    if m:
        return expand_range(m.group(1), m.group(2)), True
    raise Unrecognised(f"section number {raw!r}")


def designators(raw):
    """The designators named by the printed number of a subdivision:
    one normally; several for a combined repeal entry."""
    if DESIG.fullmatch(raw):
        return [raw], False
    m = re.fullmatch(r"(%s)\) and \((%s)" % (DESIG.pattern, DESIG.pattern), raw)
    if m:
        return [m.group(1), m.group(2)], True
    m = re.fullmatch(r"(\d+)\) to \((\d+)", raw)
    if m and int(m.group(1)) < int(m.group(2)):
        return [str(k) for k in range(int(m.group(1)), int(m.group(2)) + 1)], True
    raise Unrecognised(f"subdivision number {raw!r}")


def path_str(path):
    return "".join(f"({d})" for _, d in path)


def scope_of(lead, label, site, part, division):
    """The scope a definition's lead-in states. Recognised lead-ins map to
    a fixed name; any other lead-in is kept word for word together with
    its site, so that two definitions are only ever said to share a scope
    when the text says so in the same words at the same place."""
    t = lead or ""
    if re.match(r"In this Act\b", t):
        return "Act"
    if re.match(r"In this Part\b", t) or re.search(r"\bin this Part:$", t):
        if part is None:
            raise Unrecognised(f"'In this Part' outside a Part at section {label}")
        return f"Part {part}"
    if re.match(r"In this Division\b", t):
        if division is None:
            raise Unrecognised(f"'In this Division' outside a Division at section {label}")
        return f"Part {part}, Division {division}"
    if re.match(r"(In this section\b|For the purposes? of this section\b)", t):
        return f"section {label}"
    return f"{site}: {t}" if t else site


class Charter:
    def __init__(self):
        self.sections = []
        self.defs = []
        self.refs = []
        self.external = []          # citations of other instruments (not checked here)
        self.unfixed = []           # relative citations whose words do not fix a target
        self.in_definition = []     # "paragraph (a)" said inside a definition: its own items
        self.old_style = []         # level word and designator shape disagree; read by shape
        self.misses = []            # keyword + number/bracket with no citation read
        self.count = collections.Counter()
        self.parts = []

    # -- structure -----------------------------------------------------

    def walk(self, el, part, division):
        for ch in el:
            tag = ch.tag
            if tag == B + "part":
                num = plain(ch.find(B + "num"))
                self.parts.append({"num": num, "heading": plain(ch.find(B + "text"))})
                self.count["parts"] += 1
                self.walk(ch, num, None)
            elif tag == B + "division":
                n = ch.find(B + "num")
                self.count["divisions"] += 1
                self.walk(ch, part, plain(n) if n is not None else plain(ch.find(B + "text")))
            elif tag == B + "section":
                self.section(ch, part, division)
            elif tag in (B + "num", B + "text", B + "preamble", B + "editorialnote"):
                continue        # headings, the preamble and the commencement note: not provisions
            else:
                raise Unrecognised(f"<{local(tag)}> under <{local(el.tag)}>")

    def note_of(self, el):
        """The bracketed note, if this provision is nothing but one."""
        texts = el.findall(B + "text")
        if any(c.tag in LEVEL or c.tag == B + "definition" for c in el) or len(texts) != 1:
            return None
        t = plain(texts[0])
        return t if NOTE.fullmatch(t) else None

    def section(self, sec, part, division):
        self.count["section_elements"] += 1
        labels, combined = section_labels(plain(sec.find(B + "num")))
        note = self.note_of(sec)
        if note is not None:
            for label, printed in labels:
                entry = {"ctx": "body", "label": label, "placeholder": True, "subs": [],
                         "dead": [], "notes": {"": note}}
                if combined:
                    entry["printed_as"] = re.sub(r"\s+", "", plain(sec.find(B + "num")))
                    if not printed:
                        entry["inferred"] = True
                        self.count["inferred_section_numbers"] += 1
                self.sections.append(entry)
            self.count["combined_section_entries" if combined else "single_placeholder_sections"] += 1
            return
        if combined:
            raise Unrecognised(f"combined section number without a repeal note: {labels}")
        label = labels[0][0]
        entry = {"ctx": "body", "label": label, "placeholder": False, "subs": [], "dead": [],
                 "notes": {}}
        self.sections.append(entry)
        self.provision(sec, entry, [], part, division)

    def provision(self, el, entry, path, part, division, inherited=None):
        """`inherited` names another instrument whose provisions the list
        items here are, when the lead-in above them said so."""
        label = entry["label"]
        for_children = inherited
        for ch in el:
            tag = ch.tag
            if tag == B + "text":
                handed = self.scan(ch, label, path, None, inherited=inherited)
                if handed:
                    for_children = handed
            elif tag in LEVEL:
                n = ch.find(B + "num")
                if n is None:
                    # An unnumbered item cannot be cited; its words are read as part of its parent.
                    self.count["unnumbered_subdivisions"] += 1
                    self.provision(ch, entry, path, part, division, for_children)
                    continue
                desigs, combined = designators(plain(n))
                note = self.note_of(ch)
                if combined and note is None:
                    raise Unrecognised(f"combined subdivision number without a repeal note at {label}")
                for d in desigs:
                    p = path + [(LEVEL[tag], d)]
                    entry["subs"].append(path_str(p))
                    if note is not None:
                        entry["dead"].append(path_str(p))
                        entry["notes"][path_str(p)] = note
                if combined:
                    self.count["combined_subdivision_entries"] += 1
                if note is None:
                    self.provision(ch, entry, path + [(LEVEL[tag], desigs[0])], part, division,
                                   for_children)
            elif tag == B + "definition":
                self.definition(ch, el, entry, path, part, division)
            elif tag in FURNITURE:
                continue
            elif tag == O + "table":
                self.count["tables_not_read"] += 1
            else:
                raise Unrecognised(f"<{local(tag)}> under <{local(el.tag)}> in section {label}")

    def definition(self, d, container, entry, path, part, division):
        label = entry["label"]
        site = label + path_str(path)
        texts = d.findall(B + "text")
        if not texts:
            raise Unrecognised(f"definition without text in section {label}")
        flat = flatten(texts[0])
        terms = [flat.text[s:e] for s, e in flat.terms]
        if not terms:
            raise Unrecognised(f"definition without a tagged term in section {label}")
        lead = None
        for c in container:
            if c is d:
                break
            if c.tag == B + "text":
                lead = plain(c)
        scope = scope_of(lead, label, site, part, division)
        for t in terms:
            self.defs.append({"term": t, "site": site, "scope": scope})
        self.count["definition_elements"] += 1

        def inner(e, within):
            for c in e:
                if c.tag == B + "text":
                    self.scan(c, label, path, terms[0], is_definition_head=(c is texts[0]))
                elif c.tag in LEVEL:
                    n = c.find(B + "num")
                    here = within
                    if n is not None:
                        # The lettered items of a definition are not subdivisions of the
                        # section: "section 2 (a)" names nothing. They are remembered only
                        # so that a fault record can say the cited path sits in a definition.
                        here = within + f"({plain(n)})"
                        entry.setdefault("in_definitions", []).append(path_str(path) + here)
                    inner(c, here)
                elif c.tag in FURNITURE:
                    continue
                else:
                    raise Unrecognised(f"<{local(c.tag)}> in a definition in section {label}")
        inner(d, "")

    # -- words ---------------------------------------------------------

    def scan(self, text_el, label, path, in_def, is_definition_head=False, inherited=None):
        """Read one text. Returns the instrument its list items belong to, if
        it is a lead-in of the "following provisions of X:" kind."""
        flat = flatten(text_el)
        self.count["texts_read"] += 1
        site = label + path_str(path) + (f' "{in_def}"' if in_def else "")
        if flat.terms and not is_definition_head:
            # A term tagged in running text: "In this section, X means ...".
            m = re.match(r"(In this section\b|For the purposes? of this section\b)", flat.text)
            for s, e in flat.terms:
                self.defs.append({"term": flat.text[s:e], "site": site,
                                  "scope": f"section {label}" if m else f"{site} (in running text)"})
                self.count["terms_tagged_in_running_text"] += 1
        handed = None
        if flat.text.endswith(":"):
            for s, e, _ in flat.docs:
                if FOLLOWING.search(flat.text[:s]):
                    handed = flat.text[s:e]
        misses = []
        for c in refs.find_citations(flat.text, [(s, e) for s, e, _ in flat.docs], misses):
            self.count["citations_read"] += 1
            quote = flat.text[max(0, c["start"] - 70):c["end"] + 70]
            rec = {"site": site, "cite": c["text"]}
            if c["external"] is not None:
                self.external.append({**rec, "of": c["external"]})
                continue
            if inherited and not c.get("explicit") and c["kind"] == "section":
                self.external.append({**rec, "of": inherited, "said_by": "lead-in"})
                continue
            if in_def and c["kind"] in ("paragraph", "subparagraph", "clause"):
                self.in_definition.append({**rec, "quote": quote})
                continue
            target = refs.resolve_relative(c, label, path)
            if target is None:
                self.unfixed.append({**rec, "quote": quote,
                                     **({"why": c["unfixed"]} if c.get("unfixed") else {})})
                continue
            kind, old = refs.effective_kind(c)
            if old:
                self.old_style.append({**rec, "word": c["kind"], "read_as": kind,
                                       "target": f"{target[0]} {target[1]}"})
            self.refs.append({"site": site, "ctx": "body", "label": target[0], "sub": target[1],
                              "cite": c["text"], "_quote": quote})
        for _, words in misses:
            self.misses.append({"site": site, "words": words})
        return handed


def parse(xml_path):
    with open(xml_path, "rb") as f:
        raw = f.read()
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise Unrecognised("the source declares a DOCTYPE or entities; refusing to parse")
    root = ET.fromstring(raw)
    if root.tag != A + "act" or plain(root.find(A + "title")) != "Vancouver Charter":
        raise Unrecognised("not the Vancouver Charter")
    c = Charter()
    for content in root:
        if content.tag == A + "content":
            c.walk(content, None, None)
        elif content.tag not in (A + "title", A + "chapter", A + "yearenacted", A + "currency"):
            raise Unrecognised(f"<{local(content.tag)}> at top level")
    c.meta = {"title": plain(root.find(A + "title")),
              "year": plain(root.find(A + "yearenacted")),
              "chapter": plain(root.find(A + "chapter"))}
    return c


def finish(c):
    """Attach a short quotation to the references that will need a reader:
    those this program's own lookup does not find. The lookup here only
    decides where to spend a quotation; the kernel decides what resolves."""
    by_label = {}
    for s in c.sections:
        by_label.setdefault(s["label"], s)
    for r in c.refs:
        s = by_label.get(r["label"])
        plain_hit = s is not None and not s["placeholder"] and \
            (r["sub"] == "" or (r["sub"] in s["subs"] and r["sub"] not in s["dead"]))
        quote = r.pop("_quote")
        if not plain_hit:
            r["quote"] = quote


def dump_instrument(inst):
    """JSON with one section, definition or reference per line, so that a
    change in the source shows up as a readable diff."""
    out = ["{"]
    scalars = [k for k in inst if not isinstance(inst[k], list)]
    for k in scalars:
        out.append(f"  {json.dumps(k)}: {json.dumps(inst[k], ensure_ascii=False)},")
    lists = [k for k in inst if isinstance(inst[k], list)]
    for i, k in enumerate(lists):
        out.append(f"  {json.dumps(k)}: [")
        rows = inst[k]
        for j, row in enumerate(rows):
            out.append("    " + json.dumps(row, ensure_ascii=False) + ("," if j < len(rows) - 1 else ""))
        out.append("  ]" + ("," if i < len(lists) - 1 else ""))
    out.append("}")
    return "\n".join(out) + "\n"


def main():
    with open(MANIFEST, encoding="utf-8") as f:
        rec = json.load(f)["documents"][DOC_ID]
    xml_path = os.path.join(ROOT, rec["cache"])
    with open(xml_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    if digest != rec["sha256"]:
        sys.exit(f"{rec['cache']} does not match the manifest; fetch it again or fix the manifest")
    c = parse(xml_path)
    finish(c)
    inst = {
        "id": "vancouver-charter",
        "module": "Charter",
        "is_charter": True,
        "title": f"{c.meta['title']}, SBC {c.meta['year']}, c {c.meta['chapter']}",
        "source": {"url": rec["url"], "retrieved_at": rec["retrieved_at"], "sha256": rec["sha256"],
                   "manifest_id": DOC_ID},
        "sections": c.sections,
        "defs": c.defs,
        "refs": c.refs,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(dump_instrument(inst))
    ext = collections.Counter(e["of"] for e in c.external)
    script = {
        "instrument": "vancouver-charter",
        "layer": "script (not proved)",
        "source": inst["source"],
        "counts": {
            **dict(sorted(c.count.items())),
            "sections_encoded": len(c.sections),
            "subdivisions_encoded": sum(len(s["subs"]) for s in c.sections),
            "definitions_encoded": len(c.defs),
            "references_to_this_instrument": len(c.refs),
            "citations_of_other_instruments": len(c.external),
            "relative_citations_not_fixed": len(c.unfixed),
            "citations_inside_definitions_not_checked": len(c.in_definition),
            "citations_read_by_designator_shape": len(c.old_style),
            "keywords_with_no_citation_read": len(c.misses),
        },
        "parts": c.parts,
        "other_instruments_cited": [{"of": k, "citations": v} for k, v in ext.most_common()],
        "relative_citations_not_fixed": c.unfixed,
        "citations_inside_definitions_not_checked": c.in_definition,
        "citations_read_by_designator_shape": c.old_style,
        "keywords_with_no_citation_read": c.misses,
    }
    os.makedirs(os.path.dirname(SCRIPT_OUT), exist_ok=True)
    with open(SCRIPT_OUT, "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(json.dumps(script["counts"], indent=2))


if __name__ == "__main__":
    try:
        main()
    except Unrecognised as e:
        sys.exit(f"UNRECOGNISED: {e}")
