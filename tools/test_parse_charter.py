"""Tests for tools/parse_charter.py. Script checks, not proofs.

The XML here is synthetic: it uses the element names of the BC Laws
Charter document but none of its text.
"""
import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

import parse_charter as pc

NS = ('xmlns:act="http://www.gov.bc.ca/2013/legislation/act" '
      'xmlns:bcl="http://www.gov.bc.ca/2013/bclegislation" '
      'xmlns:in="http://www.qp.gov.bc.ca/2013/inline" '
      'xmlns:xlink="http://www.w3.org/1999/xlink" '
      'xmlns:oasis="http://docs.oasis-open.org/ns/oasis-exchange/table"')

BODY = """
<bcl:preamble><bcl:text>Whereas section 900 is mentioned here and must not be read.</bcl:text></bcl:preamble>
<bcl:part><bcl:num>I</bcl:num><bcl:text>Interpretation</bcl:text>
 <bcl:section><bcl:marginalnote>Definitions</bcl:marginalnote><bcl:num>1.</bcl:num>
  <bcl:text>In this Act:</bcl:text>
  <bcl:definition><bcl:text><in:term>city</in:term> means the City;</bcl:text></bcl:definition>
  <bcl:definition><bcl:text><in:term>owner</in:term> means</bcl:text>
   <bcl:paragraph><bcl:num>a</bcl:num><bcl:text>a person named in section 3 (1), or</bcl:text></bcl:paragraph>
   <bcl:paragraph><bcl:num>b</bcl:num><bcl:text>a person described in paragraph (a);</bcl:text></bcl:paragraph>
  </bcl:definition>
 </bcl:section>
 <bcl:section><bcl:num>2.1</bcl:num>
  <bcl:text>The following provisions of the <bcl:link resource="leg" xlink:href="/x">Local Government Act</bcl:link> apply to the city:</bcl:text>
  <bcl:paragraph><bcl:num>a</bcl:num><bcl:text>section 14 <in:desc>[notice]</in:desc>;</bcl:text></bcl:paragraph>
  <bcl:paragraph><bcl:num>b</bcl:num><bcl:text>section 3 (2) of this Act.</bcl:text></bcl:paragraph>
 </bcl:section>
 <bcl:section><bcl:num>3.</bcl:num>
  <bcl:subsection><bcl:num>1</bcl:num><bcl:text>The Council may act under subsection (2) or section 99.</bcl:text>
   <bcl:paragraph><bcl:num>a</bcl:num><bcl:text>as in section 107 of the <in:doc>Land Title Act</in:doc>,</bcl:text></bcl:paragraph>
   <bcl:paragraph><bcl:text>and an item with no number that cites section 4.</bcl:text></bcl:paragraph>
  </bcl:subsection>
  <bcl:subsection><bcl:num>2</bcl:num><bcl:text>[Repealed 1999-1-2.]</bcl:text></bcl:subsection>
  <bcl:subsection><bcl:num>3) and (4</bcl:num><bcl:text>[Repealed 2000-1-2.]</bcl:text></bcl:subsection>
  <bcl:subsection><bcl:num>5) to (7</bcl:num><bcl:text>[Repealed 2001-1-2.]</bcl:text></bcl:subsection>
  <bcl:subsection><bcl:num>8</bcl:num><bcl:text>In this section, <in:term>lot</in:term> means a parcel.</bcl:text></bcl:subsection>
 </bcl:section>
 <bcl:section><bcl:num>4.</bcl:num><bcl:text>[Repealed 2003-52-506.]</bcl:text></bcl:section>
 <bcl:section><bcl:num>5-<in:br/>7A.</bcl:num><bcl:text>[Repealed 1993-74-1.]</bcl:text></bcl:section>
 <bcl:section><bcl:num>8.</bcl:num><bcl:text>[Repealed 1990-1-1.] [Not in force.]</bcl:text></bcl:section>
</bcl:part>
"""


def document(body=BODY, title="Vancouver Charter", head=""):
    return (f'<?xml version="1.0" encoding="UTF-8"?>{head}<act:act {NS}>'
            f'<act:title>{title}</act:title><act:chapter>55</act:chapter>'
            f'<act:yearenacted>1953</act:yearenacted><act:currency/>'
            f'<act:content>{body}</act:content></act:act>')


def parse(text):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "doc.xml")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        c = pc.parse(p)
    pc.finish(c)
    return c


class Numbers(unittest.TestCase):
    def test_range_fills_in_the_whole_numbers_between_the_ends(self):
        self.assertEqual(pc.expand_range("340", "343"),
                         [("340", True), ("341", False), ("342", False), ("343", True)])

    def test_upper_end_with_a_suffix_also_covers_its_bare_number(self):
        self.assertEqual(pc.expand_range("266", "267A"),
                         [("266", True), ("267", False), ("267A", True)])

    def test_range_within_one_number(self):
        self.assertEqual(pc.expand_range("484A", "484B"), [("484A", True), ("484B", True)])

    def test_range_that_does_not_run_upward_is_refused(self):
        for a, b in (("12", "10"), ("5A", "5A"), ("5B", "5A")):
            with self.assertRaises(pc.Unrecognised):
                pc.expand_range(a, b)

    def test_section_number_forms(self):
        self.assertEqual(pc.section_labels("2."), ([("2", True)], False))
        self.assertEqual(pc.section_labels("2.1"), ([("2.1", True)], False))
        self.assertEqual(pc.section_labels("565B.-565C."), ([("565B", True), ("565C", True)], True))
        with self.assertRaises(pc.Unrecognised):
            pc.section_labels("Schedule")

    def test_subdivision_number_forms(self):
        self.assertEqual(pc.designators("1.1"), (["1.1"], False))
        self.assertEqual(pc.designators("e) and (e.1"), (["e", "e.1"], True))
        self.assertEqual(pc.designators("4) to (12"), ([str(k) for k in range(4, 13)], True))
        with self.assertRaises(pc.Unrecognised):
            pc.designators("a) to (c")          # lettered ranges are not guessed at


class Words(unittest.TestCase):
    def flat(self, inner):
        el = ET.fromstring(f"<bcl:text {NS}>{inner}</bcl:text>")
        return pc.flatten(el)

    def test_editorial_descriptions_are_dropped(self):
        f = self.flat("section 14 <in:desc>[notice of meeting]</in:desc> applies")
        self.assertEqual(f.text, "section 14 applies")

    def test_tagged_titles_and_terms_are_located(self):
        f = self.flat('under the <in:doc>Land  Title\nAct</in:doc>, <in:term>lot</in:term> means')
        self.assertEqual([f.text[s:e] for s, e, _ in f.docs], ["Land Title Act"])
        self.assertEqual([f.text[s:e] for s, e in f.terms], ["lot"])

    def test_note_pattern(self):
        for t in ("[Repealed 2003-52-506.]", "[Not in force.]",
                  "[Not in force. Repealed 2024-11-33.]", "[Repealed 1990-1-1.] [Not in force.]"):
            self.assertTrue(pc.NOTE.fullmatch(t), t)
        for t in ("[Repealed 2003-52-506.] and more", "Repealed.", "[See section 4.]"):
            self.assertFalse(pc.NOTE.fullmatch(t), t)

    def test_scope_names(self):
        self.assertEqual(pc.scope_of("In this Act:", "2", "2", "I", None), "Act")
        self.assertEqual(pc.scope_of("In this Part:", "9", "9", "II", None), "Part II")
        self.assertEqual(pc.scope_of("In this Division:", "9", "9", "II", "(3)"), "Part II, Division (3)")
        self.assertEqual(pc.scope_of("In this section:", "9", "9(1)", "II", None), "section 9")
        # An unrecognised lead-in is kept word for word with its site, never merged.
        self.assertEqual(pc.scope_of("For sections 4 and 5:", "9", "9(1)", "II", None),
                         "9(1): For sections 4 and 5:")
        with self.assertRaises(pc.Unrecognised):
            pc.scope_of("In this Part:", "9", "9", None, None)


class WholeDocument(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = parse(document())
        cls.by = {s["label"]: s for s in cls.c.sections}

    def test_sections_in_document_order(self):
        self.assertEqual([s["label"] for s in self.c.sections],
                         ["1", "2.1", "3", "4", "5", "6", "7", "7A", "8"])

    def test_combined_repeal_entry_becomes_one_placeholder_per_number(self):
        for label in ("5", "6", "7", "7A"):
            s = self.by[label]
            self.assertTrue(s["placeholder"])
            self.assertEqual(s["printed_as"], "5-7A.")
            self.assertEqual(s["notes"], {"": "[Repealed 1993-74-1.]"})
        self.assertEqual([l for l in ("5", "6", "7", "7A") if self.by[l].get("inferred")], ["6", "7"])
        self.assertEqual(self.c.count["inferred_section_numbers"], 2)
        self.assertEqual(self.c.count["combined_section_entries"], 1)

    def test_single_placeholders(self):
        self.assertTrue(self.by["4"]["placeholder"])
        self.assertTrue(self.by["8"]["placeholder"])      # two notes in one text
        self.assertEqual(self.c.count["single_placeholder_sections"], 2)
        self.assertFalse(self.by["3"]["placeholder"])

    def test_subdivision_paths_and_dead_ones(self):
        s = self.by["3"]
        self.assertEqual(s["subs"], ["(1)", "(1)(a)", "(2)", "(3)", "(4)", "(5)", "(6)", "(7)", "(8)"])
        self.assertEqual(s["dead"], ["(2)", "(3)", "(4)", "(5)", "(6)", "(7)"])
        self.assertEqual(s["notes"]["(6)"], "[Repealed 2001-1-2.]")
        self.assertEqual(self.c.count["combined_subdivision_entries"], 2)
        self.assertEqual(self.c.count["unnumbered_subdivisions"], 1)

    def test_items_of_a_definition_are_not_subdivisions_of_the_section(self):
        s = self.by["1"]
        self.assertEqual(s["subs"], [])
        self.assertEqual(s["in_definitions"], ["(a)", "(b)"])

    def test_definitions_and_their_scopes(self):
        self.assertEqual(self.c.defs, [
            {"term": "city", "site": "1", "scope": "Act"},
            {"term": "owner", "site": "1", "scope": "Act"},
            {"term": "lot", "site": "3(8)", "scope": "section 3"},
        ])
        self.assertEqual(self.c.count["terms_tagged_in_running_text"], 1)

    def test_references_to_this_instrument(self):
        got = [(r["site"], r["label"], r["sub"]) for r in self.c.refs]
        self.assertEqual(got, [
            ('1 "owner"', "3", "(1)"),
            ("2.1(b)", "3", "(2)"),         # "of this Act" overrides the lead-in
            ("3(1)", "3", "(2)"),
            ("3(1)", "99", ""),
            ("3(1)", "4", ""),              # from the unnumbered item: sited at its parent
        ])

    def test_quotation_only_where_a_reader_will_be_needed(self):
        quoted = {(r["site"], r["label"], r["sub"]) for r in self.c.refs if "quote" in r}
        self.assertEqual(quoted, {("2.1(b)", "3", "(2)"), ("3(1)", "3", "(2)"),
                                  ("3(1)", "99", ""), ("3(1)", "4", "")})
        self.assertFalse(any("_quote" in r for r in self.c.refs))

    def test_other_instruments_are_set_aside_not_checked(self):
        self.assertEqual(self.c.external, [
            {"site": "2.1(a)", "cite": "section 14", "of": "Local Government Act", "said_by": "lead-in"},
            {"site": "3(1)(a)", "cite": "section 107", "of": "Land Title Act"},
        ])

    def test_paragraph_cited_inside_a_definition_is_not_checked(self):
        self.assertEqual([(d["site"], d["cite"]) for d in self.c.in_definition],
                         [('1 "owner"', "paragraph (a)")])

    def test_preamble_is_not_read(self):
        self.assertFalse(any(r["label"] == "900" for r in self.c.refs))
        self.assertEqual(self.c.parts, [{"num": "I", "heading": "Interpretation"}])


class Refusals(unittest.TestCase):
    def test_doctype_is_refused(self):
        with self.assertRaises(pc.Unrecognised):
            parse(document(head='<!DOCTYPE act [<!ENTITY x "y">]>'))

    def test_another_act_is_refused(self):
        with self.assertRaises(pc.Unrecognised):
            parse(document(title="Community Charter"))

    def test_unknown_element_stops_the_parse(self):
        bad = BODY.replace("<bcl:subsection><bcl:num>8</bcl:num>",
                           "<bcl:mystery/><bcl:subsection><bcl:num>8</bcl:num>")
        with self.assertRaises(pc.Unrecognised):
            parse(document(bad))

    def test_combined_number_on_a_live_section_is_refused(self):
        bad = BODY.replace("<bcl:text>[Repealed 1993-74-1.]</bcl:text>",
                           "<bcl:text>Words that are not a note.</bcl:text>")
        with self.assertRaises(pc.Unrecognised):
            parse(document(bad))


if __name__ == "__main__":
    unittest.main()
