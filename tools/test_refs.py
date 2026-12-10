"""Tests for tools/refs.py. Script checks, not proofs."""
import unittest

from refs import find_citations, resolve_relative


def brief(text):
    return [(c["kind"], c["label"], "".join(f"({d})" for d in c["path"]), c["external"], c["role"])
            for c in find_citations(text)]


class Sections(unittest.TestCase):
    def test_single_with_path(self):
        self.assertEqual(brief("as required by section 138 (1) (c)."),
                         [("section", "138", "(1)(c)", None, "single")])

    def test_decimal_and_letter_labels(self):
        self.assertEqual(brief("under section 2.1 or 193D or 279A.1"),
                         [("section", "2.1", "", None, "list"),
                          ("section", "193D", "", None, "list"),
                          ("section", "279A.1", "", None, "list")])

    def test_list_with_paths(self):
        self.assertEqual(brief("sections 7 (1), 8 and 9 (2) (b) apply"),
                         [("section", "7", "(1)", None, "list"),
                          ("section", "8", "", None, "list"),
                          ("section", "9", "(2)(b)", None, "list")])

    def test_range(self):
        self.assertEqual(brief("sections 10 to 12 do not apply"),
                         [("section", "10", "", None, "range-start"),
                          ("section", "12", "", None, "range-end")])

    def test_sibling_designators(self):
        self.assertEqual(brief("section 5 (1) (a) or (b)"),
                         [("section", "5", "(1)(a)", None, "list"),
                          ("section", "5", "(1)(b)", None, "list")])
        self.assertEqual(brief("section 5 (1) or (2)"),
                         [("section", "5", "(1)", None, "list"),
                          ("section", "5", "(2)", None, "list")])
        self.assertEqual(brief("section 10 (2) to (5)"),
                         [("section", "10", "(2)", None, "range-start"),
                          ("section", "10", "(5)", None, "range-end")])

    def test_roman_sibling_stays_at_subparagraph_level(self):
        self.assertEqual(brief("section 4 (1) (a) (ii) or (iii)"),
                         [("section", "4", "(1)(a)(ii)", None, "list"),
                          ("section", "4", "(1)(a)(iii)", None, "list")])

    def test_decimal_subsection(self):
        self.assertEqual(brief("section 294 (8.1)"),
                         [("section", "294", "(8.1)", None, "single")])

    def test_and_followed_by_a_word_ends_the_list(self):
        self.assertEqual(brief("section 5 and the regulations"),
                         [("section", "5", "", None, "single")])

    def test_no_designator_no_citation(self):
        self.assertEqual(brief("this section applies despite any other section of this Act"), [])
        self.assertEqual(brief("a cross section of the road"), [])


class Externals(unittest.TestCase):
    def test_named_act_covers_the_whole_list(self):
        self.assertEqual(brief("sections 5 and 6 of the Local Government Act apply"),
                         [("section", "5", "", "the Local Government Act", "list"),
                          ("section", "6", "", "the Local Government Act", "list")])

    def test_charter_from_a_bylaw(self):
        self.assertEqual(brief("pursuant to section 272 (1) (f) of the Vancouver Charter,"),
                         [("section", "272", "(1)(f)", "the Vancouver Charter", "single")])

    def test_this_act_is_internal(self):
        self.assertEqual(brief("section 5 of this Act"), [("section", "5", "", None, "single")])
        self.assertEqual(brief("section 5 of this By-law"), [("section", "5", "", None, "single")])

    def test_that_act(self):
        self.assertEqual(brief("section 12 of that Act")[0][3], "that Act")

    def test_other_bylaw(self):
        self.assertEqual(brief("section 4 of By-law No. 4450")[0][3], "By-law No. 4450")
        self.assertEqual(brief("section 4 of the License By-law")[0][3], "the License By-law")

    def test_definition_paragraphs_are_skipped(self):
        self.assertEqual(brief('paragraph (a) of the definition of "owner"'), [])


class Relative(unittest.TestCase):
    def test_subsection_list(self):
        self.assertEqual(brief("subsections (1) and (3)"),
                         [("subsection", None, "(1)", None, "list"),
                          ("subsection", None, "(3)", None, "list")])

    def test_subsection_of_section(self):
        self.assertEqual(brief("subsection (2) of section 10"),
                         [("section", "10", "(2)", None, "single")])

    def test_resolve_subsection(self):
        c = find_citations("subject to subsection (4)")[0]
        self.assertEqual(resolve_relative(c, "306", [("subsection", "1"), ("paragraph", "a")]),
                         ("306", "(4)"))

    def test_resolve_paragraph_inside_subsection(self):
        c = find_citations("referred to in paragraph (b)")[0]
        self.assertEqual(resolve_relative(c, "306", [("subsection", "1"), ("paragraph", "a")]),
                         ("306", "(1)(b)"))

    def test_resolve_paragraph_in_section_without_subsections(self):
        c = find_citations("paragraph (b)")[0]
        self.assertEqual(resolve_relative(c, "12", [("paragraph", "a")]), ("12", "(b)"))
        self.assertEqual(resolve_relative(c, "12", []), ("12", "(b)"))

    def test_subparagraph_needs_an_enclosing_paragraph(self):
        c = find_citations("subparagraph (ii)")[0]
        self.assertIsNone(resolve_relative(c, "12", [("subsection", "1")]))
        self.assertEqual(
            resolve_relative(c, "12", [("subsection", "1"), ("paragraph", "a"), ("subparagraph", "i")]),
            ("12", "(1)(a)(ii)"))

    def test_absolute_section_ignores_site(self):
        c = find_citations("section 9 (2)")[0]
        self.assertEqual(resolve_relative(c, "1", [("subsection", "7")]), ("9", "(2)"))


if __name__ == "__main__":
    unittest.main()
