#!/usr/bin/env python3
"""Find provision citations in running text. TRUSTED CODE: nothing here is proved.

Neither source tags references to sections of the same instrument, so
they are read out of the words by the patterns below. The Lean kernel
later proves, for every citation this module reports, whether its target
is in the encoded section list. It cannot prove that this module read the
sentence correctly, or that it did not miss a citation. The precision of
this module is measured by hand-judged samples (results/script/), and its
known blind spots are listed in MODEL.md.

Drafting forms handled (British Columbia style, which the City follows):

  section 138 (1) (c)            sections 10 to 12        section 5 or 6
  sections 7 (1), 8 and 9 (2)    section 5 (1) (a) or (b)
  subsection (2)                 subsections (1) and (3)  paragraph (a)
  subparagraph (ii)              clause (A)
  section 272 of the Vancouver Charter     (external: named instrument)
  section 5 of this Act / of this By-law   (internal, said explicitly)

Each citation is returned as a dict:

  kind      "section" | "subsection" | "paragraph" | "subparagraph" | "clause"
  label     section label for kind "section", else None (relative citation)
  path      list of subdivision designators, e.g. ["1", "a", "ii"]
  external  None, or the words after "of" naming another instrument
  role      "single" | "list" | "range-start" | "range-end"
  text      the matched words
  start,end character offsets in the input
"""
import re

SEC = r"\d+(?:\.\d+)*[A-Z]{0,2}(?:\.\d+)*"
DESIG = r"\(\s*([0-9]+(?:\.[0-9]+)*|[a-z]{1,4}(?:\.[0-9]+)*|[A-Z]{1,4}(?:\.[0-9]+)*)\s*\)"
ANCHOR = re.compile(
    r"\b(sections?|subsections?|paragraphs?|subparagraphs?|clauses?|ss?\.)\s+(?=[\d(])",
    re.IGNORECASE)
SEC_RE = re.compile(SEC)
DESIG_RE = re.compile(DESIG)
CONNECT = re.compile(r"\s*(,\s*and\b|,\s*or\b|,|\band\b|\bor\b|\bto\b|\bthrough\b|-|–)\s*", re.IGNORECASE)
# What follows the list decides whose provisions these are.
OF_THIS = re.compile(r"\s*,?\s+of\s+this\s+(Act|By-law|Bylaw|Part|Division|Schedule|section)\b", re.IGNORECASE)
OF_OTHER = re.compile(
    r"\s*,?\s+(?:of|in|under)\s+(the\s+[A-Z][^.;:()]{2,90}?(?:Act|Charter|Code|Regulation|By-law|Bylaw)(?:\s+No\.\s*\d+)?"
    r"|that\s+(?:Act|By-law|Bylaw|regulation|enactment)"
    r"|the\s+Act\b"
    r"|By-law\s+No\.\s*\d+)")
OF_SECTION = re.compile(r"\s+of\s+section\s+(" + SEC + r")", re.IGNORECASE)
OF_DEFINITION = re.compile(r"\s+of\s+the\s+definition\b", re.IGNORECASE)

KIND = {"section": "section", "sections": "section", "s.": "section", "ss.": "section",
        "subsection": "subsection", "subsections": "subsection",
        "paragraph": "paragraph", "paragraphs": "paragraph",
        "subparagraph": "subparagraph", "subparagraphs": "subparagraph",
        "clause": "clause", "clauses": "clause"}

ROMAN = re.compile(r"^(?=[ivxlc])(x{0,3})(ix|iv|v?i{0,3})$")


def desig_class(d):
    """Rough level of a designator: num, lower, roman, upper."""
    if d[0].isdigit():
        return "num"
    if d[0].isupper():
        return "upper"
    return "lower"


def looks_roman(d):
    return bool(ROMAN.match(d.split(".")[0]))


def _read_path(text, pos):
    """Read consecutive "(x)" designators. Returns (path, new_pos)."""
    path = []
    while True:
        m = re.compile(r"\s{0,2}" + DESIG).match(text, pos)
        if not m:
            return path, pos
        path.append(m.group(1))
        pos = m.end()


def _sibling(prev_path, d):
    """Path for a bare "(d)" that follows a connector: a sibling of the
    last earlier designator of the same class. None if there is none."""
    cls = desig_class(d)
    for i in range(len(prev_path) - 1, -1, -1):
        p = prev_path[i]
        if desig_class(p) == cls:
            # "(a) (ii) or (iii)": a roman numeral is a sibling of a roman numeral,
            # not of the lettered paragraph above it.
            if cls == "lower" and looks_roman(d) and not looks_roman(p) \
                    and i < len(prev_path) - 1:
                continue
            return prev_path[:i] + [d]
    return None


def find_citations(text):
    """All provision citations in `text`, in order."""
    out = []
    pos = 0
    while True:
        m = ANCHOR.search(text, pos)
        if not m:
            break
        kind = KIND[m.group(1).lower()]
        items = []      # (label, path, start, end, role)
        cur = m.end()
        pending_role = None
        while True:
            start = cur
            if kind == "section":
                sm = SEC_RE.match(text, cur)
                if sm:
                    label = sm.group(0)
                    path, cur = _read_path(text, sm.end())
                elif items:
                    # "section 5 (1) (a) or (b)": bare sibling designator
                    dm = DESIG_RE.match(text, cur)
                    if not dm:
                        break
                    sib = _sibling(items[-1][1], dm.group(1))
                    if sib is None:
                        break
                    label = items[-1][0]
                    rest, cur = _read_path(text, dm.end())
                    path = sib + rest
                else:
                    break
            else:
                dm = DESIG_RE.match(text, cur)
                if not dm:
                    break
                label = None
                first = dm.group(1)
                rest, cur = _read_path(text, dm.end())
                if items and len(items[-1][1]) > 1:
                    sib = _sibling(items[-1][1], first)
                    path = (sib if sib is not None else [first]) + rest
                else:
                    path = [first] + rest
            items.append([label, path, start, cur, pending_role or "single"])
            cm = CONNECT.match(text, cur)
            if not cm:
                break
            # Only continue the list if another designator really follows.
            nxt = cm.end()
            follows = (SEC_RE.match(text, nxt) if kind == "section" else None) or DESIG_RE.match(text, nxt)
            if not follows:
                break
            conn = cm.group(1).lower().strip(", ")
            if conn in ("to", "through", "-", "–"):
                items[-1][4] = "range-start"
                pending_role = "range-end"
            else:
                if items[-1][4] == "single":
                    items[-1][4] = "list"
                pending_role = "list"
            cur = nxt
        if not items:
            pos = m.end()
            continue
        end = items[-1][3]
        resume = end
        external = None
        parent_section = None
        if OF_DEFINITION.match(text, end):
            pos = end
            continue            # "paragraph (a) of the definition of ..."
        if OF_THIS.match(text, end):
            pass
        else:
            om = OF_OTHER.match(text, end)
            if om:
                external = re.sub(r"\s+", " ", om.group(1)).strip()
            elif kind != "section":
                ps = OF_SECTION.match(text, end)
                if ps:
                    parent_section = ps.group(1)
                    resume = ps.end()
                    om2 = OF_OTHER.match(text, ps.end())
                    if om2:
                        external = re.sub(r"\s+", " ", om2.group(1)).strip()
        for label, path, s, e, role in items:
            k = kind
            if parent_section is not None:
                k, label = "section", parent_section
            out.append({"kind": k, "label": label, "path": path, "external": external,
                        "role": role, "text": text[m.start():e] if s == m.end() else text[s:e],
                        "start": m.start() if s == m.end() else s, "end": e})
        pos = resume
    return out


LEVELS = ["subsection", "paragraph", "subparagraph", "clause", "subclause"]


def resolve_relative(cit, site_label, site_path):
    """Turn a citation into (section label, subdivision path string) as seen
    from the provision it sits in, or None when the words do not fix a target.

    `site_path` is the citing provision's own path below its section, as a
    list of (level, designator) pairs, e.g. [("subsection","2"),("paragraph","a")].
    """
    if cit["kind"] == "section":
        return cit["label"], "".join(f"({d})" for d in cit["path"])
    if site_label is None:
        return None
    depth = LEVELS.index(cit["kind"])
    keep = []
    for level, d in site_path:
        if LEVELS.index(level) >= depth:
            break
        keep.append(d)
    have = [level for level, _ in site_path if LEVELS.index(level) < depth]
    # "paragraph (b)" from text directly under a section that has no
    # subsections is fine; "subparagraph (ii)" needs an enclosing paragraph.
    if cit["kind"] in ("subparagraph", "clause") and LEVELS[depth - 1] not in have:
        return None
    return site_label, "".join(f"({d})" for d in keep + cit["path"])
