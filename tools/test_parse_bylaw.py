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
]


def xhtml(pages):
    """Rows -> pdftotext -bbox-layout output. Each piece is one <line>.
    Words are 5 points a character, 2.5 apart; a "|" joins two words with
    no space between them (a superscript)."""
    out = ['<!DOCTYPE html><html><body><doc>']
    for rows in pages:
        out.append('<page width="612" height="792"><flow><block>')
        for y, pieces in rows:
            for x, text in pieces:
                words, cur = [], float(x)
                for chunk in text.split(" "):
                    for k, w in enumerate(chunk.split("|")):
                        if k == 0 and words:
                            cur += 2.5
                        x1 = cur + 5 * len(w)
                        words.append(f'<word xMin="{cur:.2f}" yMin="{y:.2f}" xMax="{x1:.2f}" '
                                     f'yMax="{y + 10:.2f}">{w}</word>')
                        cur = x1
                out.append(f'<line xMin="{x:.2f}" yMin="{y:.2f}" xMax="{cur:.2f}" '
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
                                   "Signed “A Person”", "Mayor"])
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

    def test_list_that_does_not_start_at_its_first_designator(self):
        page = [r if r[1][0][1] != "(a)" else (r[0], [(108, "(b)"), r[1][1]]) for r in PAGE1]
        self.assertStops((page, PAGE2), "(b) opens a list")

    def test_designator_in_no_column(self):
        page = PAGE1 + [(536, [(126, "(f)"), (162, "stray;")])]
        self.assertStops((page, PAGE2), "lines up with no open provision")

    def test_continuation_in_the_wrong_column(self):
        page = PAGE1[:-1] + [(511, [(108, "(e)"), (144, "an item")]), (524, [(160, "astray")])]
        self.assertStops((page, PAGE2), "continues a passage")

    def test_no_end(self):
        self.assertStops((PAGE1, PAGE2[:6]), "ENACTED")


class Names(unittest.TestCase):
    def test_names_in(self):
        self.assertEqual(pb.names_in("under the Freedom of Information and Protection of Privacy "
                                     "Act, the Vancouver Charter and this By-law"),
                         ["Freedom of Information and Protection of Privacy Act",
                          "Vancouver Charter"])
        self.assertEqual(pb.names_in("This By-law, the “Some Other By-law”, That Act"), [])
        self.assertEqual(pb.names_in("Subject to the Example Area Designation By-Law, the"),
                         ["Example Area Designation By-Law"])


if __name__ == "__main__":
    unittest.main()
