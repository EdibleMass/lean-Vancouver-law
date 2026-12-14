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
  paragraph (a) of subsection (5)          clause (c) of section 396 (1)
  subsection (9) of that section           (the section cited just before)
  subsection (1), except for paragraph (g) (a part of what was just cited)

Older provisions use the level words loosely: "subsection (d)" or
"clause (c)" for a lettered paragraph, "paragraph (ii)" for a numbered
subparagraph. Where the word and the shape of the designator disagree,
the designator decides the level (see `effective_kind`).

Each citation is returned as a dict:

  kind      "section" | "subsection" | "paragraph" | "subparagraph" | "clause"
  label     section label for kind "section", else None (relative citation)
  path      list of subdivision designators, e.g. ["1", "a", "ii"]
  external  None, or the words after "of" naming another instrument
  role      "single" | "list" | "range-start" | "range-end"
  explicit  present when the words say whose provision it is ("of this Act")
  unfixed   present (with the reason) when the words point at a provision
            this module cannot identify, e.g. "of that section" with no
            section cited before it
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
# Words that may stand between a citation and the name of the instrument it belongs to.
OF_DOC = re.compile(r"\s*,?\s+(?:of|in|under|to)\s+(?:the\s+)?")
# Another instrument that is described, not named: "section 4 of the by-law".
OF_UNNAMED = re.compile(
    r"\s*,?\s+of\s+((?:the|that|a|an|any|such|its|their|each)\s+"
    r"(?:by-law|bylaw|regulation|order|agreement|resolution|plan|enactment|statute|Act|"
    r"zoning by-law|official development plan|building by-law|Schedule)\b[^.;:,()]{0,60})")
OF_SECTION = re.compile(r"\s+of\s+section\s+(" + SEC + r")", re.IGNORECASE)
OF_LEVEL = re.compile(r"\s+of\s+(subsection|paragraph|subparagraph|clause)\s+(?=\()", re.IGNORECASE)
OF_THIS_SECTION = re.compile(r"\s+of\s+this\s+section\b", re.IGNORECASE)
OF_THAT_SECTION = re.compile(r"\s+of\s+that\s+section\b", re.IGNORECASE)
OF_THAT_LEVEL = re.compile(r"\s+of\s+that\s+(subsection|paragraph|subparagraph|clause)\b", re.IGNORECASE)
EXCEPT = re.compile(r"\s*,?\s+(?:except(?:\s+for)?|other\s+than|excluding)\s+", re.IGNORECASE)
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
    nearest earlier designator of the same kind. Among lower-case
    designators a roman numeral pairs with a roman numeral and a letter
    with a letter where the earlier path offers the choice, so that
    "(1) (c) (i) or (g)" reads (1)(c)(i) and (1)(g), and
    "(a) (ii) or (iii)" reads (a)(ii) and (a)(iii). None if nothing fits."""
    cls = desig_class(d)
    same = [i for i, p in enumerate(prev_path) if desig_class(p) == cls]
    if not same:
        return None
    if cls == "lower":
        alike = [i for i in same if looks_roman(prev_path[i]) == looks_roman(d)]
        i = alike[-1] if alike else same[-1]
    else:
        i = same[-1]
    return prev_path[:i] + [d]


def find_citations(text, doc_spans=(), misses=None):
    """All provision citations in `text`, in order.

    `doc_spans` are (start, end) offsets of names the source itself tags as
    the title of another instrument. A citation followed by "of the" and
    such a span is external on the source's word, not on a pattern here.

    `misses`, if a list is given, collects (offset, words) for every
    "section"/"subsection"/... keyword followed by a digit or a bracket
    from which no citation could be read, so that they can be counted.
    """
    out = []
    pos = 0
    carry = None
    doc_at = {s: e for s, e in doc_spans}

    def named_after(at):
        dm = OF_DOC.match(text, at)
        if dm and dm.end() in doc_at:
            return text[dm.end():doc_at[dm.end()]]
        return None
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
            if misses is not None:
                misses.append((m.start(), text[m.start():m.start() + 60]))
            pos = m.end()
            continue
        end = items[-1][3]
        if OF_DEFINITION.match(text, end):
            pos = end
            continue            # "paragraph (a) of the definition of ..."

        # "paragraph (ii) of clause (a) of subsection (2)": read outward.
        prefix = []
        outer_kind = kind
        cur = end
        if kind != "section":
            while True:
                pm = OF_LEVEL.match(text, cur)
                if not pm:
                    break
                ppath, nxt = _read_path(text, pm.end())
                if not ppath:
                    break
                prefix = ppath + prefix
                outer_kind = KIND[pm.group(1).lower()]
                cur = nxt

        external = None
        label = None
        sec_path = []
        unfixed = None
        said_this = False
        if kind != "section":
            ps = OF_SECTION.match(text, cur)
            if ps:
                label = ps.group(1)
                sec_path, cur = _read_path(text, ps.end())
                outer_kind = "section"
            elif OF_THIS_SECTION.match(text, cur):
                cur = OF_THIS_SECTION.match(text, cur).end()
                said_this = True
            elif OF_THAT_SECTION.match(text, cur):
                cur = OF_THAT_SECTION.match(text, cur).end()
                before = [c for c in out if c["kind"] == "section"]
                if before:
                    label, external = before[-1]["label"], before[-1]["external"]
                    outer_kind = "section"
                    said_this = True
                else:
                    unfixed = "'of that section' with no section cited before it in the same text"
            elif OF_THAT_LEVEL.match(text, cur):
                # "paragraph (a) of that subsection": a part of the provision cited just before.
                tm = OF_THAT_LEVEL.match(text, cur)
                cur = tm.end()
                word = KIND[tm.group(1).lower()]
                # "That subsection" is the subsection just cited: of "subsection (3) (b)"
                # it is (3), not (3)(b). Keep the cited path down to the last
                # designator whose shape the word allows.
                held = []
                if out and not out[-1].get("unfixed") \
                        and (out[-1]["kind"] == word or out[-1]["kind"] == "section"):
                    held = list(out[-1]["path"])
                    while held and shape(held[-1]) not in FITS[word]:
                        held.pop()
                if held:
                    last = out[-1]
                    outer_kind, label, external = last["kind"], last["label"], last["external"]
                    prefix = held + prefix
                    said_this = True
                else:
                    unfixed = f"'of that {word}' with no {word} cited just before it"
        explicit = said_this
        of_this = None
        if not said_this:
            if OF_THIS.match(text, cur):
                explicit = True
                of_this = OF_THIS.match(text, cur).group(1).lower()
            else:
                name = named_after(cur)
                if name is None:
                    om = OF_OTHER.match(text, cur) or OF_UNNAMED.match(text, cur)
                    name = re.sub(r"\s+", " ", om.group(1)).strip() if om else None
                external = name

        # "subsection (1), except for paragraph (g)": a part of what was just cited.
        if carry is not None and carry["at"] == m.start() and kind != "section" \
                and outer_kind == kind and not prefix and label is None and not said_this \
                and external is None and carry["kind"] != kind \
                and (carry["kind"] == "section" or LEVELS.index(kind) > LEVELS.index(carry["kind"])) \
                and not (carry["kind"] == "section" and kind == "subsection" and carry["path"]):
            outer_kind, label, external = carry["kind"], carry["label"], carry["external"]
            prefix = list(carry["path"])
        carry = None

        for item_label, path, s0, e0, role in items:
            c = {"kind": outer_kind,
                 "label": item_label if kind == "section" else label,
                 "path": (path if kind == "section" else sec_path + prefix + path),
                 "external": external, "role": role,
                 "text": text[m.start():e0] if s0 == m.end() else text[s0:e0],
                 "start": m.start() if s0 == m.end() else s0, "end": e0}
            if unfixed:
                c["unfixed"] = unfixed
            if explicit:
                c["explicit"] = True        # "of this Act", "of this section": said outright
            if of_this == "schedule":
                c["of_this"] = "schedule"   # "Section 1 of this Schedule": the schedule's own
            out.append(c)
        if cur > end:
            out[-1]["text"] = text[out[-1]["start"]:cur]
            out[-1]["end"] = cur
        xm = EXCEPT.match(text, cur)
        if xm and ANCHOR.match(text, xm.end()):
            last = out[-1]
            carry = {"at": xm.end(), "kind": last["kind"], "label": last["label"],
                     "path": last["path"], "external": last["external"]}
        pos = cur
    return out


LEVELS = ["subsection", "paragraph", "subparagraph", "clause", "subclause"]
FITS = {"subsection": {"num"}, "paragraph": {"alpha", "either"},
        "subparagraph": {"roman", "either"}, "clause": {"upper"}}
BY_SHAPE = {"num": "subsection", "alpha": "paragraph", "roman": "subparagraph", "upper": "clause"}


def shape(d):
    """num | upper | roman | alpha | either ("(i)", "(v)", "(x)": a letter or a numeral)."""
    if d[0].isdigit():
        return "num"
    if d[0].isupper():
        return "upper"
    head = d.split(".")[0]
    if looks_roman(head):
        return "roman" if len(head) > 1 else "either"
    return "alpha"


def effective_kind(cit):
    """(kind, old_style). The level a relative citation points at.

    The level word is believed when the first designator has a shape that
    level uses. When it does not ("subsection (d)", "clause (c)",
    "paragraph (ii)"), the provision is using the older, looser wording
    and the designator's shape gives the level. A lone "(i)", "(v)" or
    "(x)" under a word that does not fit could be either a letter or a
    numeral: the kind is then None and the citation is left unfixed."""
    kind = cit["kind"]
    if kind == "section" or not cit["path"] or kind not in FITS:
        return kind, False
    sh = shape(cit["path"][0])
    if sh in FITS[kind]:
        return kind, False
    return BY_SHAPE.get(sh), True


def resolve_relative(cit, site_label, site_path):
    """Turn a citation into (section label, subdivision path string) as seen
    from the provision it sits in, or None when the words do not fix a target.

    `site_path` is the citing provision's own path below its section, as a
    list of (level, designator) pairs, e.g. [("subsection","2"),("paragraph","a")].
    """
    if cit.get("unfixed"):
        return None
    if cit["kind"] == "section":
        return cit["label"], "".join(f"({d})" for d in cit["path"])
    if site_label is None:
        return None
    kind, _ = effective_kind(cit)
    if kind is None:
        return None
    depth = LEVELS.index(kind)
    keep = []
    for level, d in site_path:
        if LEVELS.index(level) >= depth:
            break
        keep.append(d)
    have = [level for level, _ in site_path if LEVELS.index(level) < depth]
    # "paragraph (b)" from text directly under a section that has no
    # subsections is fine; "subparagraph (ii)" needs an enclosing paragraph.
    if kind in ("subparagraph", "clause") and LEVELS[depth - 1] not in have:
        return None
    return site_label, "".join(f"({d})" for d in keep + cit["path"])
