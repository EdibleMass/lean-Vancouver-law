"""Tests for tools/parse_bylaw.py. Script checks, not proofs.

The pages here are synthetic: rows of made-up words placed where a City
by-law places them (margin 72, tab stops every 36 points), written out
in the format `pdftotext -bbox-layout` produces. None of a by-law's text
is used.
"""
import unittest

import parse_bylaw as pb

FRONT = [(70, [(256, "BY-LAW NO. 99001")]),
         (108, [(150, "A By-law about Fixtures")]),
         (121, [(176, "for testing only")]),
         (146, [(72, "THE COUNCIL OF THE CITY OF VANCOUVER, in public meeting, enacts as follows:")])]

PAGE1 = FRONT + [
    (172, [(72, "1."), (108, "The name of this By-law, for citation, is the “Fixture By-law”.")]),
    (197, [(72, "2."), (108, "In this By-law:")]),
    (222, [(108, "“widget” means a thing described in section 3;")]),
    (247, [(108, "“gadget” means a widget that is")]),
    (260, [(108, "blue; and")]),
    (273, [(108, "“sprocket” means a part;")]),
    (298, [(72, "3."), (108, "The following apply:")]),
    (323, [(108, "(a)"), (144, "first item;")]),
    (348, [(108, "(b)"), (144, "second item, kept in a separate sub-")]),
    (361, [(144, "ledger account;")]),
    (386, [(108, "(c)"), (144, "third item:")]),
    (411, [(144, "(i)"), (180, "roman one,")]),
    (436, [(144, "(ii)"), (180, "roman two,")]),
    (461, [(144, "by the end;")]),
    (486, [(108, "(d)"), (144, "see subsection (b) and section 455 of the Vancouver Charter;")]),
    (511, [(108, "(e)"), (144, "an item that runs onto")]),
]
PAGE2 = [
    (70, [(144, "the next page;")]),
    (95, [(108, "(f)"), (144, "six;")]),
    (120, [(108, "(g)"), (144, "seven;")]),
    (145, [(108, "(h)"), (144, "eight;")]),
    (170, [(108, "(i)"), (144, "the letter i, under the Example Records Act.")]),
    (195, [(72, "4."), (108, "This By-law is long enough that its words wrap")]),
    (208, [(72, "back to the margin.")]),
    (245, [(72, "ENACTED by Council this 1|st day of April, 2000")]),
    (300, [(362, "Signed"), (490, "“A Person”")]),
    (313, [(509, "Mayor")]),
    (350, [(362, "Signed"), (490, "“B Person”")]),
    (363, [(490, "City Clerk")]),
]


def xhtml(pages):
    """Rows -> pdftotext -bbox-layout output. Each piece is one <line>.
    Words are 5 points a character, 2.5 apart; a "|" joins two words with
    no space between them (a superscript). A piece is (x, text), or
    (x, text, height) for a larger font: same bottom, higher top."""
    out = ['<!DOCTYPE html><html><body><doc>']
    for rows in pages:
        out.append('<page width="612" height="792"><flow><block>')
        for y, pieces in rows:
            for x, text, *h in pieces:
                top = y + 10 - (h[0] if h else 10)
                words, cur = [], float(x)
                for chunk in text.split(" "):
                    for k, w in enumerate(chunk.split("|")):
                        if k == 0 and words:
                            cur += 2.5
                        x1 = cur + 5 * len(w)
                        words.append(f'<word xMin="{cur:.2f}" yMin="{top:.2f}" xMax="{x1:.2f}" '
                                     f'yMax="{y + 10:.2f}">{w}</word>')
                        cur = x1
                out.append(f'<line xMin="{x:.2f}" yMin="{top:.2f}" xMax="{cur:.2f}" '
                           f'yMax="{y + 10:.2f}">' + "".join(words) + "</line>")
        out.append("</block></flow></page>")
    out.append("</doc></body></html>")
    return "\n".join(out)


def parse(pages=(PAGE1, PAGE2, []), number=99001):
    return pb.parse_bbox(xhtml(pages), number)


def texts(bl):
    return [(p["node"].sec["label"], pb.path_str(p["node"].path), p["text"]) for p in bl.passages]


class Structure(unittest.TestCase):
    def test_front_and_back(self):
        bl = parse()
        self.assertEqual(bl.front, ["BY-LAW NO. 99001", "A By-law about Fixtures for testing only",
                                    "THE COUNCIL OF THE CITY OF VANCOUVER, in public meeting, "
                                    "enacts as follows:"])
        self.assertEqual(bl.back, ["ENACTED by Council this 1st day of April, 2000",
                                   "Signed “A Person”", "Mayor", "Signed “B Person”", "City Clerk"])
        self.assertEqual(bl.citation_name, "Fixture By-law")
        self.assertEqual(bl.not_read, ["page 3: no text layer (an image); not read"])
        self.assertEqual(bl.count["words_joined_without_space"], 1)

    def test_sections_and_subdivisions(self):
        bl = parse()
        self.assertEqual([s["label"] for s in bl.sections], ["1", "2", "3", "4"])
        self.assertEqual(bl.sections[2]["subs"],
                         ["(a)", "(b)", "(c)", "(c)(i)", "(c)(ii)", "(d)", "(e)", "(f)", "(g)",
                          "(h)", "(i)"])

    def test_letter_i_and_numeral_i_are_told_apart_by_position(self):
        bl = parse()
        self.assertIn("(c)(i)", bl.sections[2]["subs"])     # under (c)'s words: the numeral
        self.assertEqual(bl.sections[2]["subs"][-1], "(i)")  # with the letters: the letter

    def test_passages(self):
        t = texts(parse())
        self.assertIn(("2", "", "“gadget” means a widget that is blue; and"), t)
        self.assertIn(("2", "", "“sprocket” means a part;"), t)
        self.assertIn(("3", "(b)", "second item, kept in a separate sub-ledger account;"), t)
        self.assertIn(("3", "(e)", "an item that runs onto the next page;"), t)
        self.assertIn(("4", "", "This By-law is long enough that its words wrap back to the margin."), t)
        # Words after a list belong to the provision that holds the list, not its last item.
        i = t.index(("3", "(c)(ii)", "roman two,"))
        self.assertEqual(t[i + 1], ("3", "(c)", "by the end;"))

    def test_definitions(self):
        bl = parse()
        self.assertEqual(bl.defs, [{"term": "widget", "site": "2", "scope": "By-law"},
                                   {"term": "gadget", "site": "2", "scope": "By-law"},
                                   {"term": "sprocket", "site": "2", "scope": "By-law"}])

    def test_references(self):
        bl = parse()
        self.assertEqual([(r["site"], r["label"], r["sub"]) for r in bl.refs],
                         [('2 "widget"', "3", ""), ("3(d)", "3", "(b)")])
        self.assertEqual([(r["site"], r["label"]) for r in bl.charter_refs], [("3(d)", "455")])
        self.assertEqual([o["cite"] for o in bl.old_style], ["subsection (b)"])
        self.assertEqual([n["name"] for n in bl.named], ["Vancouver Charter", "Example Records Act"])

    def test_every_word_is_kept_in_order(self):
        bl = parse()
        raw = "\n".join(" ".join(t.replace("|", "") for _, t in pieces)
                        for page in (PAGE1, PAGE2) for _, pieces in page)
        self.assertTrue(pb.fidelity(bl.words_in_order(), raw)["equal"])
        rec = pb.fidelity(bl.words_in_order(), raw.replace("third", "3rd"))
        self.assertFalse(rec["equal"])
        self.assertIn("first_difference_at", rec)

    def test_rows_are_rebuilt_from_positions(self):
        # A designator emitted after the words beside it still opens its row.
        k = next(i for i, (_, pieces) in enumerate(PAGE1) if pieces[0][1] == "3.")
        y, (num, words) = PAGE1[k]
        page = PAGE1[:k] + [(y, [words]), (y, [num])] + PAGE1[k + 1:]
        self.assertEqual(texts(parse((page, PAGE2, []))), texts(parse()))

    def test_a_provision_split_into_passages_is_listed_for_review(self):
        self.assertEqual(parse().split_provisions(), [])
        # Move (b)'s second line down: a wider gap, so a second passage under (b).
        page = [(y + 20 if t == "ledger account;" else y, pieces)
                for y, pieces in PAGE1 for t in [pieces[0][1]]]
        split = parse((page, PAGE2, [])).split_provisions()
        self.assertEqual([(x["site"], x["passages"]) for x in split], [("3(b)", 2)])

    def test_designator_in_a_larger_font_shares_its_row(self):
        # Its top is 4 points higher than its words'; its bottom is the same.
        page = [(y, [(x, t, 14) if t == "(ii)" else (x, t) for x, t in pieces])
                for y, pieces in PAGE1]
        bl = parse((page, PAGE2, []))
        self.assertEqual(texts(bl), texts(parse()))
        self.assertEqual(bl.count["rows_joined_by_their_bottoms"], 1)


class PageFurniture(unittest.TestCase):
    """Page numbers, and pages that follow the signatures."""

    def test_page_number_is_dropped_and_its_line_taken_out_of_the_check(self):
        page1 = PAGE1 + [(700, [(300, "1")])]
        bl = parse((page1, PAGE2, []))
        self.assertEqual(texts(bl), texts(parse()))
        self.assertEqual(bl.page_numbers, [1])
        raw = ["\n".join(" ".join(t.replace("|", "") for _, t in pieces) for _, pieces in page)
               for page in (page1, PAGE2, [])]
        self.assertTrue(pb.fidelity(bl.words_in_order(), pb.raw_read("\f".join(raw) + "\f", bl))["equal"])
        # The number must be on exactly one line of that page's -raw text.
        twice = raw[:]
        twice[0] += "\n1"
        with self.assertRaises(pb.Unrecognised):
            pb.raw_read("\f".join(twice), bl)

    def test_a_lone_number_that_is_not_the_page_number_is_kept(self):
        page1 = PAGE1 + [(536, [(144, "7")])]           # under (e), a continuation "7"
        bl = parse((page1, PAGE2, []))
        self.assertEqual(bl.page_numbers, [])
        self.assertIn(("3", "(e)", "7 the next page;"), texts(bl))      # kept, as words

    def test_a_page_after_the_signatures_is_not_read(self):
        plan = [(300, [(250, "Example Area")])]
        bl = parse((PAGE1, PAGE2, plan))
        self.assertEqual(bl.back[-1], "City Clerk")
        self.assertEqual(bl.attached, {3: 11})
        self.assertEqual(bl.not_read,
                         ["page 3: follows the signatures; its 11 characters of text are not read"])
        raw = ["\n".join(" ".join(t.replace("|", "") for _, t in pieces) for _, pieces in page)
               for page in (PAGE1, PAGE2, plan)]
        self.assertTrue(pb.fidelity(bl.words_in_order(), pb.raw_read("\f".join(raw), bl))["equal"])


def centre(text, width=612):
    """A piece set in the middle of the page, as xhtml() lays words out."""
    w = sum(5 * len(c) for c in text.replace("|", " ").split(" ")) + 2.5 * text.count(" ")
    return (width / 2 - w / 2, text)


# A by-law printed with a cover: page 1 the cover; its own first line opens
# page 2; "SECTION n" headings; numbers like 2.1; words that wrap under
# themselves; a schedule set out as provisions and one set out as a table.
COVER = [(150, [centre("CITY OF VANCOUVER")]), (480, [centre("EXAMPLE THINGS")]),
         (505, [centre("BY-LAW NO. 99001")]), (600, [centre("April 1, 2000")])]
PRINTED_2 = [
    (86, [centre("BY-LAW NO. 99001")]),
    (126, [centre("A By-law about printed fixtures")]),
    (176, [(72, "THE COUNCIL OF THE CITY OF VANCOUVER, in public meeting, enacts as follows:")]),
    (215, [centre("SECTION 1")]),
    (228, [centre("INTERPRETATION")]),
    (252, [(72, "1."), (108, "This by-law may be cited as the “Printed Fixture By-law”.")]),
    (291, [centre("SECTION 2")]),
    (304, [centre("DEFINITIONS")]),
    (328, [(72, "2.1"), (108, "In this by-law:")]),
    (353, [(108, "“agent” means:")]),
    (378, [(144, "(a)"), (180, "a person named by the owner, or")]),
    (403, [(144, "(b)"), (180, "a person the City names;")]),
    (428, [(108, "“owner” means the owner;")]),
    (453, [(72, "2.2"), (108, "Schedule A forms part of this by-law and its words")]),
    (466, [(108, "wrap under themselves.")]),
    (505, [centre("SECTION 3")]),
    (518, [centre("DUTIES")]),
    (543, [(72, "Notices")]),
    (568, [(72, "3.1"), (108, "An owner must:")]),
    (593, [(108, "(b)"), (144, "keep the property clean;")]),
    (618, [(108, "(c)"), (144, "post notices as section 2.1 requires; and")]),
    (643, [(112.5, "(d)"), (144, "follow section 2.2.")]),
]
PRINTED_3 = [
    (86, [centre("SECTION 4")]),
    (99, [centre("FORCE")]),
    (124, [(72, "4."), (108, "This by-law comes into force on enactment.")]),
    (160, [(72, "ENACTED by Council this 1|st day of April, 2000")]),
    (200, [(362, "Signed"), (490, "“A Person”")]),
    (213, [(509, "Mayor")]),
    (250, [(362, "Signed"), (490, "“B Person”")]),
    (263, [(490, "City Clerk")]),
]
SCHEDULE_A = [
    (86, [centre("SCHEDULE A")]),
    (111, [centre("Example Requirements")]),
    (135, [(72, "The following apply to every owner:")]),
    (160, [(72, "1."), (108, "Boards must be:")]),
    (185, [(108, "(a)"), (144, "plywood; and")]),
    (210, [(108, "(b)"), (144, "painted.")]),
    (235, [(72, "2."), (108, "Fasteners must suit the boards in section 1 of this Schedule.")]),
]
SCHEDULE_B = [
    (86, [centre("SCHEDULE B")]),
    (111, [centre("Fees")]),
    (140, [(80, "Item"), (235, "Activity"), (410, "Fee")]),
    (160, [(85, "1"), (170, "Inspection"), (400, "$10.00")]),
    (750, [(301, "4")]),            # page 5, numbered from the page after the cover
]
PRINTED = (COVER, PRINTED_2, PRINTED_3, SCHEDULE_A, SCHEDULE_B)


def raw_of(pages):
    return "\f".join("\n".join(" ".join(t.replace("|", "") for _, t in pieces)
                               for _, pieces in page) for page in pages) + "\f"


class Printed(unittest.TestCase):
    def setUp(self):
        self.bl = parse(PRINTED)

    def test_cover_front_and_page_number(self):
        bl = self.bl
        self.assertEqual(bl.cover, ["CITY OF VANCOUVER", "EXAMPLE THINGS", "BY-LAW NO. 99001",
                                    "April 1, 2000"])
        self.assertEqual(bl.front[:2], ["BY-LAW NO. 99001", "A By-law about printed fixtures"])
        self.assertEqual(bl.citation_name, "Printed Fixture By-law")
        self.assertEqual((bl.page_offset, bl.page_numbers), (1, [5]))

    def test_sections_headings_and_schedules(self):
        bl = self.bl
        self.assertEqual([(s["ctx"], s["label"]) for s in bl.sections],
                         [("body", "1"), ("body", "2.1"), ("body", "2.2"), ("body", "3.1"),
                          ("body", "4"), ("Schedule A", "1"), ("Schedule A", "2")])
        self.assertEqual([(h["ctx"], h["before"], h["kind"], h["lines"]) for h in bl.headings], [
            ("body", "1", "part", ["SECTION 1", "INTERPRETATION"]),
            ("body", "2.1", "part", ["SECTION 2", "DEFINITIONS"]),
            ("body", "3.1", "part", ["SECTION 3", "DUTIES"]),
            ("body", "3.1", "subheading", ["Notices"]),
            ("body", "4", "part", ["SECTION 4", "FORCE"]),
            ("Schedule A", "1", "schedule", ["SCHEDULE A", "Example Requirements"]),
            ("Schedule A", "1", "lead_in", ["The following apply to every owner:"])])
        self.assertEqual(bl.section_wrap, "words")
        self.assertIn(("2.2", "", "Schedule A forms part of this by-law and its words wrap "
                                  "under themselves."), texts(bl))

    def test_definition_items_stay_in_the_definition(self):
        bl = self.bl
        self.assertIn(("2.1", "", "“agent” means: (a) a person named by the owner, or (b) a "
                                  "person the City names;"), texts(bl))
        self.assertEqual(bl.sections[1]["subs"], [])
        self.assertEqual(bl.sections[1]["in_definitions"], ["(a)", "(b)"])
        self.assertEqual([d["term"] for d in bl.defs], ["agent", "owner"])

    def test_list_opening_late_and_designator_out_of_line(self):
        bl = self.bl
        self.assertEqual(bl.sections[3]["subs"], ["(b)", "(c)", "(d)"])
        self.assertEqual([(x["label"], x["first"], x["not_printed"]) for x in bl.late_lists],
                         [("3.1", "(b)", ["(a)"])])
        self.assertEqual([(x["site"], x["x"], x["column"]) for x in bl.out_of_line],
                         [("3.1(d)", 112.5, 108.0)])

    def test_citations_in_a_schedule(self):
        self.assertEqual([(r["site"], r["ctx"], r["label"]) for r in self.bl.refs],
                         [("3.1(c)", "body", "2.1"), ("3.1(d)", "body", "2.2"),
                          ("Schedule A 2", "Schedule A", "1")])

    def test_table_schedule_is_set_aside_and_every_other_word_kept(self):
        bl = self.bl
        self.assertEqual(bl.not_read, ["page 5: Schedule B (Fees), a table; its 45 characters "
                                       "of text are not read"])
        self.assertTrue(pb.fidelity(bl.words_in_order(), pb.raw_read(raw_of(PRINTED), bl))["equal"])
        tampered = raw_of(PRINTED).replace("plywood", "pine")
        self.assertFalse(pb.fidelity(bl.words_in_order(), pb.raw_read(tampered, bl))["equal"])


class PrintedVariants(unittest.TestCase):
    FORMULA = "THE COUNCIL OF THE CITY OF VANCOUVER, in public meeting, enacts as follows:"

    def test_preamble_between_two_enacting_formulas(self):
        head = [r for r in PRINTED_2 if r[0] <= 176]
        preamble = [(190, [(72, "PREAMBLE")]), (203, [(72, "Council wishes to:")]),
                    (216, [(108, "(a)"), (144, "do one thing; and")]),
                    (229, [(144, "more of it;")]), (242, [(108, "(b)"), (144, "do another.")]),
                    (255, [(72, self.FORMULA)])]
        rest = [(y + 60, p) for y, p in PRINTED_2 if y > 176]
        pages = (COVER, head + preamble + rest, PRINTED_3, SCHEDULE_A, SCHEDULE_B)
        bl = parse(pages)
        self.assertEqual(bl.front[2:], [self.FORMULA, "PREAMBLE", "Council wishes to:",
                                        "(a) do one thing; and more of it;", "(b) do another.",
                                        self.FORMULA])
        self.assertEqual(bl.long_title, "A By-law about printed fixtures")
        self.assertEqual(texts(bl), texts(parse(PRINTED)))
        self.assertTrue(pb.fidelity(bl.words_in_order(), pb.raw_read(raw_of(pages), bl))["equal"])

    def test_margin_headings_where_sections_wrap_to_the_margin(self):
        # 2.2 wraps to the margin; a new 2.3 follows its last line with no wider gap, so
        # that line is 2.2's words, not a heading. "Notices", after a wider gap, is one.
        page = [(y, [(72, "wrap to the margin.")]) if y == 466 else (y, p)
                for y, p in PRINTED_2]
        page = [r for r in page if r[0] <= 466] + [(479, [(72, "2.3"), (108, "More.")])] \
            + [r for r in page if r[0] > 466]
        bl = parse((COVER, page, PRINTED_3, SCHEDULE_A, SCHEDULE_B))
        self.assertEqual(bl.section_wrap, "margin")
        self.assertIn(("2.2", "", "Schedule A forms part of this by-law and its words wrap to "
                                  "the margin."), texts(bl))
        self.assertEqual([(h["before"], h["lines"]) for h in bl.headings if h["kind"] == "subheading"],
                         [("3.1", ["Notices"])])

    def test_article_of_another_instrument_stops(self):
        page = PRINTED_2 + [(668, [(144, "Article 3.2.5.12. Automatic Sprinkler Systems")])]
        with self.assertRaises(pb.Unrecognised) as cm:
            parse((COVER, page, PRINTED_3, SCHEDULE_A, SCHEDULE_B))
        self.assertIn("another instrument's article", str(cm.exception))


class Amending(unittest.TestCase):
    PAGE = FRONT + [
        (172, [(72, "1."), (108, "This by-law amends the indicated provisions of the 2000 "
                                 "Example By-law No. 99000.")]),
        (197, [(72, "2."), (108, "In section 7, Council strikes out “3” and substitutes “4”.")]),
        (222, [(72, "3."), (108, "This by-law comes into force on enactment.")]),
        (260, [(72, "ENACTED by Council this 1|st day of April, 2000")]),
        (300, [(362, "Signed"), (490, "“A Person”")]),
        (313, [(490, "City Clerk")]),
    ]

    def test_citations_are_of_the_amended_bylaw(self):
        bl = parse(([r for r in self.PAGE],))
        self.assertEqual(bl.amends, {"name": "2000 Example By-law", "number": 99000})
        self.assertEqual(bl.refs, [])
        self.assertEqual([(r["site"], r["label"]) for r in bl.amended_refs], [("2", "7")])
        self.assertEqual(bl.named[0], {"site": "1", "name": "2000 Example By-law", "number": 99000})

    def test_other_words_about_amending_stop_the_run(self):
        page = [(y, [(x, "This by-law amends some by-laws.") if t.startswith("This by-law amends")
                     else (x, t) for x, t in pieces]) for y, pieces in self.PAGE]
        with self.assertRaises(pb.Unrecognised) as cm:
            parse((page,))
        self.assertIn("speaks of amending", str(cm.exception))


class StopsRatherThanGuesses(unittest.TestCase):
    def assertStops(self, pages, words, number=99001):
        with self.assertRaises(pb.Unrecognised) as cm:
            parse(pages, number)
        self.assertIn(words, str(cm.exception))

    def test_wrong_number(self):
        self.assertStops((PAGE1, PAGE2), "not 99002", number=99002)

    def test_skipped_designator(self):
        page = [r if r[1][0][1] != "(b)" else (r[0], [(108, "(z)"), r[1][1]]) for r in PAGE1]
        self.assertStops((page, PAGE2), "(z) follows (a)")

    def test_list_opening_on_a_designator_of_doubtful_kind(self):
        # "(v)" could be the letter or the numeral: a list may not open there.
        page = [r if r[1][0][1] != "(a)" else (r[0], [(108, "(v)"), r[1][1]]) for r in PAGE1]
        self.assertStops((page, PAGE2), "(v) opens a list")

    def test_words_at_the_margin_where_sections_wrap_under_themselves(self):
        # After 2.2, and with no section under them: not a heading, and not 2.2's words.
        page = [r for r in PRINTED_2 if r[0] <= 466] + [(491, [(72, "More words.")])] \
            + [r for r in PRINTED_2 if r[0] > 466]
        self.assertStops((COVER, page, PRINTED_3, SCHEDULE_A, SCHEDULE_B), "lines up with no")

    def test_section_under_the_wrong_heading(self):
        page = [(y, [(72, "4.1") if t == "3.1" else (x, t) for x, t in p]) for y, p in PRINTED_2]
        self.assertStops((COVER, page, PRINTED_3, SCHEDULE_A, SCHEDULE_B),
                         "section 4.1 under the heading SECTION 3")

    def test_decimal_sections_in_sequence(self):
        page = [(y, [(72, "2.3") if t == "2.2" else (x, t) for x, t in p]) for y, p in PRINTED_2]
        self.assertStops((COVER, page, PRINTED_3, SCHEDULE_A, SCHEDULE_B),
                         "section 2.3 after section 2.1")

    def test_heading_followed_by_no_section(self):
        page = [(y, [(x, "SECTION 9") if t == "SECTION 4" else (x, t) for x, t in p])
                for y, p in PRINTED_3]
        self.assertStops((COVER, PRINTED_2, page, SCHEDULE_A, SCHEDULE_B),
                         "under the heading SECTION 9")

    def test_cover_that_does_not_print_the_number(self):
        cover = [r for r in COVER if "BY-LAW NO." not in r[1][0][1]]
        self.assertStops((cover, PRINTED_2, PRINTED_3, SCHEDULE_A, SCHEDULE_B),
                         "do not print its number")

    def test_designator_in_no_column(self):
        page = PAGE1 + [(536, [(126, "(f)"), (162, "stray;")])]
        self.assertStops((page, PAGE2), "lines up with no open provision")

    def test_continuation_in_the_wrong_column(self):
        page = PAGE1[:-1] + [(511, [(108, "(e)"), (144, "an item")]), (524, [(160, "astray")])]
        self.assertStops((page, PAGE2), "continues a passage")

    def test_no_text_at_all(self):
        self.assertStops(([], []), "no text layer on any of its 2 pages")

    def test_no_end(self):
        self.assertStops((PAGE1, PAGE2[:6]), "ENACTED")

    def test_no_city_clerk(self):
        self.assertStops((PAGE1, PAGE2[:-1]), "City Clerk")

    def test_words_after_the_signatures_on_their_page(self):
        self.assertStops((PAGE1, PAGE2 + [(400, [(72, "Schedule A")])]), "after the signatures")

    def test_a_page_of_text_after_the_signatures(self):
        schedule = [(100 + 13 * i, [(72, "Schedule words that run on and on.")]) for i in range(5)]
        self.assertStops((PAGE1, PAGE2, schedule), "a schedule?")


class Names(unittest.TestCase):
    def test_names_in(self):
        self.assertEqual(pb.names_in("under the Freedom of Information and Protection of Privacy "
                                     "Act, the Vancouver Charter and this By-law"),
                         [("Freedom of Information and Protection of Privacy Act", None),
                          ("Vancouver Charter", None)])
        self.assertEqual(pb.names_in("This By-law, the “Some Other By-law”, That Act"), [])
        self.assertEqual(pb.names_in("Subject to the Example Area Designation By-Law, the"),
                         [("Example Area Designation By-Law", None)])

    def test_year_in_front_and_number_after(self):
        self.assertEqual(pb.names_in("amends the 2026 Example Event By-law No. 99000."),
                         [("2026 Example Event By-law", 99000)])
        self.assertEqual(pb.names_in("in the year 2026 Other By-law applies"),
                         [("2026 Other By-law", None)])


if __name__ == "__main__":
    unittest.main()
