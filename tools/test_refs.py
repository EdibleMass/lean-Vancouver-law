"""Tests for tools/refs.py. Script checks, not proofs."""
import unittest

from refs import effective_kind, find_citations, resolve_relative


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


def targets(text, label, path=(), docs=()):
    """(section label, subdivision path) for each citation, as seen from `label` + `path`."""
    return [resolve_relative(c, label, list(path)) for c in find_citations(text, docs)]


class Chains(unittest.TestCase):
    """Citations that name their parent provisions after themselves."""

    def test_paragraphs_of_a_subsection_of_this_section(self):
        self.assertEqual(
            targets("paragraphs (c) and (d) of subsection (5) of this section",
                    "10", [("subsection", "7")]),
            [("10", "(5)(c)"), ("10", "(5)(d)")])

    def test_chain_of_three_levels(self):
        self.assertEqual(
            targets("Paragraph (ii) of clause (a) of subsection (2) applies",
                    "240", [("subsection", "3")]),
            [("240", "(2)(a)(ii)")])

    def test_path_printed_after_the_section_number_comes_first(self):
        self.assertEqual(targets("referred to in clause (c) of section 396 (1)", "5"),
                         [("396", "(1)(c)")])

    def test_of_that_section_uses_the_section_cited_before(self):
        self.assertEqual(targets("under section 279 and subsection (9) of that section", "1"),
                         [("279", ""), ("279", "(9)")])

    def test_of_that_section_with_nothing_before_is_left_unfixed(self):
        cits = find_citations("subsection (9) of that section")
        self.assertIn("unfixed", cits[0])
        self.assertEqual(targets("subsection (9) of that section", "1"), [None])

    def test_of_that_subsection_means_the_subsection_not_the_whole_path(self):
        self.assertEqual(
            targets("subsection (3) (b) and paragraph (a) of that subsection", "8"),
            [("8", "(3)(b)"), ("8", "(3)(a)")])
        self.assertEqual(
            targets("section 9 (2) (c) applies and subparagraph (i) of that paragraph", "1"),
            [("9", "(2)(c)"), ("9", "(2)(c)(i)")])
        self.assertEqual(
            targets("paragraph (b) and clause (A) of that subparagraph", "1",
                    [("subsection", "1")])[1], None)

    def test_exception_is_a_part_of_what_was_just_cited(self):
        self.assertEqual(
            targets("subject to subsection (1), except for paragraph (g)",
                    "306", [("subsection", "2")]),
            [("306", "(1)"), ("306", "(1)(g)")])

    def test_letter_sibling_does_not_pair_with_a_roman_numeral(self):
        self.assertEqual(targets("section 5 (1) (c) (i) or (g)", "1"),
                         [("5", "(1)(c)(i)"), ("5", "(1)(g)")])


class WhoseProvision(unittest.TestCase):
    def test_title_tagged_by_the_source_decides(self):
        text = "section 107 of the Land Title Act applies"
        at = text.index("Land Title Act")
        cits = find_citations(text, [(at, at + len("Land Title Act"))])
        self.assertEqual(cits[0]["external"], "Land Title Act")
        # Without the tag the pattern for a named Act still catches it.
        self.assertEqual(find_citations(text)[0]["external"], "the Land Title Act")

    def test_described_but_unnamed_instrument_is_external(self):
        self.assertEqual(find_citations("section 4 of the by-law")[0]["external"], "the by-law")

    def test_of_this_act_is_marked_explicit(self):
        c = find_citations("section 12 of this Act")[0]
        self.assertIsNone(c["external"])
        self.assertTrue(c["explicit"])
        self.assertNotIn("explicit", find_citations("section 12 applies")[0])


class OldWording(unittest.TestCase):
    """Level words that do not fit the designator: the designator decides."""

    def test_subsection_with_a_letter_is_a_paragraph(self):
        c = find_citations("as set out in subsection (d)")[0]
        self.assertEqual(effective_kind(c), ("paragraph", True))
        self.assertEqual(resolve_relative(c, "319", []), ("319", "(d)"))

    def test_clause_with_a_lower_case_letter_is_a_paragraph(self):
        self.assertEqual(targets("under clause (c)", "240", [("subsection", "2")]),
                         [("240", "(2)(c)")])

    def test_paragraph_with_a_roman_numeral_is_a_subparagraph(self):
        self.assertEqual(
            targets("in paragraph (ii)", "7", [("subsection", "1"), ("paragraph", "a")]),
            [("7", "(1)(a)(ii)")])

    def test_word_that_fits_is_not_old_style(self):
        self.assertEqual(effective_kind(find_citations("paragraph (i)")[0]), ("paragraph", False))
        self.assertEqual(effective_kind(find_citations("subsection (2)")[0]), ("subsection", False))

    def test_lone_i_under_a_word_that_does_not_fit_is_left_unfixed(self):
        c = find_citations("described in subsection (i)")[0]
        self.assertEqual(effective_kind(c), (None, True))
        self.assertIsNone(resolve_relative(c, "7", []))


class Misses(unittest.TestCase):
    def test_keyword_before_a_bracket_with_no_designator_is_counted(self):
        misses = []
        self.assertEqual(find_citations("the section (as amended) applies", (), misses), [])
        self.assertEqual([w for _, w in misses], ["section (as amended) applies"])

    def test_nothing_is_counted_when_everything_is_read(self):
        misses = []
        find_citations("section 5 (1) and subsection (2)", (), misses)
        self.assertEqual(misses, [])


if __name__ == "__main__":
    unittest.main()
