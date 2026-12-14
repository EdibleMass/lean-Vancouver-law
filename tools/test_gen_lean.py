"""Tests for tools/gen_lean.py. Script checks, not proofs.

The tests in `KernelRejectsBadSorting` need `lake` on PATH and are
skipped without it. They are the evidence for the claim in MODEL.md that
the generator's answers are not trusted: a mis-sorted reference, a wrong
position, an omitted repeat or a false claim that the sections are
grouped makes the Lean build fail.
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import gen_lean

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
FIX = os.path.join(HERE, "fixtures", "instruments")


def load(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


class Classify(unittest.TestCase):
    def test_three_classes(self):
        inst = load("a-charter.json")
        res, nosec, nosub = gen_lean.classify(inst["sections"], inst["refs"])
        self.assertEqual([(r["label"], r["sub"], i, j) for r, i, j in res],
                         [("2", "(1)(a)", 1, 1), ("2.1", "", 2, 0), ("1", "", 4, 0),
                          ("2", "(2)", 1, 3)])
        self.assertEqual([r["label"] for r, _, _ in nosec], ["9"])
        self.assertEqual([(r["label"], r["sub"]) for r, _, _ in nosub], [("3", "(c)")])

    def test_schedule_restart_is_not_a_duplicate(self):
        inst = load("a-charter.json")
        self.assertEqual(gen_lean.dup_sections(inst["sections"]), [])
        self.assertEqual(gen_lean.dup_sections(load("b-bylaw.json")["sections"]), [("body", "1")])

    def test_duplicate_definitions(self):
        self.assertEqual(gen_lean.dup_defs(load("a-charter.json")["defs"]),
                         [("instrument", "city")])

    def test_duplicate_subdivision_paths(self):
        self.assertEqual(gen_lean.dup_subs(load("a-charter.json")["sections"]),
                         [("body", "3", "(a)")])

    def test_placeholder_hits_cover_sections_and_subdivisions(self):
        inst = load("a-charter.json")
        text, summary, faults = gen_lean.module_for(inst, "a-charter.json", None)
        self.assertIn('placeholderHits table resolved = '
                      '[("3(a)", "2.1", ""), ("1", "2", "(2)")]', text)
        self.assertEqual(summary["proved"]["resolved_to_placeholder"], 2)
        kinds = [f["kind"] for f in faults]
        self.assertEqual(kinds, ["no_section", "no_subdivision", "placeholder_target",
                                 "placeholder_target", "duplicate_subdivision",
                                 "duplicate_definition"])

    def test_every_proved_number_names_a_theorem_the_module_states(self):
        charter = load("a-charter.json")
        for name in ("a-charter.json", "b-bylaw.json", "c-ordered.json", "d-words.json"):
            text, summary, _ = gen_lean.module_for(load(name), name, charter, {})
            self.assertEqual(set(summary["proved"]), set(summary["theorem"]))
            for key, names in summary["theorem"].items():
                for thm in names.split(", "):
                    self.assertIn(f"theorem {thm} : ", text, (name, key))
            p = summary["proved"]
            self.assertEqual(summary["not_proved"]["references_recorded"],
                             p["resolved"] + p["fault_no_section"] + p["fault_no_subdivision"])

    def test_every_fault_record_carries_provenance_and_review_status(self):
        for name in ("a-charter.json", "b-bylaw.json"):
            charter = load("a-charter.json")
            _, _, faults = gen_lean.module_for(load(name), name, charter)
            self.assertTrue(faults)
            for f in faults:
                self.assertEqual(f["legal_review"], "pending")
                self.assertIn("source_url", f)
                self.assertIn("retrieved_at", f)
                self.assertTrue(f["proved_by"].startswith("VancouverLaw.Gen."))
            self.assertEqual(len({f["id"] for f in faults}), len(faults))

    def test_leading_number(self):
        self.assertEqual([gen_lean.lead(x) for x in ("306", "2.1", "279AA", "A.1", "", "007B")],
                         [306, 2, 279, 0, 0, 7])

    def test_one_pass_check_is_chosen_only_where_it_holds(self):
        def secs(*labels):
            return [{"ctx": "body", "label": x, "subs": []} for x in labels]
        # Letter suffixes are not in any fixed order in the source; only the number matters.
        self.assertTrue(gen_lean.grouped(secs("279A", "279C", "279AA", "279A.1", "280")))
        self.assertTrue(gen_lean.grouped(secs()))
        self.assertFalse(gen_lean.grouped(secs("279", "280", "279A")))      # number goes down
        self.assertFalse(gen_lean.grouped(secs("279A", "279B", "279A")))    # repeat in a run
        text, summary, _ = gen_lean.module_for(load("c-ordered.json"), "c-ordered.json", None)
        self.assertIn("theorem sections_grouped : grouped secs = true", text)
        self.assertEqual(summary["section_uniqueness_check"], "one pass (sections_grouped)")
        text, summary, _ = gen_lean.module_for(load("a-charter.json"), "a-charter.json", None)
        self.assertNotIn("sections_grouped", text)          # a schedule restarts at 1
        self.assertEqual(summary["section_uniqueness_check"], "pairwise")

    def test_position_is_block_and_offset(self):
        old = gen_lean.CHUNK
        try:
            gen_lean.CHUNK = 2
            r = {"site": "s", "ctx": "body", "label": "9", "sub": ""}
            self.assertTrue(gen_lean.ref_lit(r, 5, 0).endswith(", 2, 1, 0⟩"))
        finally:
            gen_lean.CHUNK = old

    def test_string_escaping(self):
        self.assertEqual(gen_lean.lean_str('a"b\\c\n'), '"a\\"b\\\\c\\n"')

    def test_chunking_joins_every_chunk(self):
        lines = []
        n = gen_lean.emit_chunked(lines, "xs", "Ref", [f"r{i}" for i in range(7)])
        self.assertEqual(n, 1)
        old = gen_lean.CHUNK
        try:
            gen_lean.CHUNK = 3
            lines = []
            parts = gen_lean.chunks([f"r{i}" for i in range(7)], 3)
            self.assertEqual([len(p) for p in parts], [3, 3, 1])
        finally:
            gen_lean.CHUNK = old


class Words(unittest.TestCase):
    def test_passages_carry_positions_and_heads(self):
        inst = load("d-words.json")
        placed, n_keys = gen_lean.place(inst["sections"], inst["text"])
        self.assertEqual(n_keys, 5)
        self.assertEqual([(i, j, h) for _, i, j, h in placed],
                         [(0, 0, True), (0, 0, False), (1, 0, True), (1, 0, True), (1, 1, True),
                          (1, 2, True), (1, 1, False)])

    def test_module_states_the_text_theorems(self):
        text, summary, _ = gen_lean.module_for(load("d-words.json"), "d-words.json", None,
                                               {12654: "Not this one"})
        for thm in ("paras_ok", "paras_count", "provisions_worded", "catalogue_title"):
            self.assertIn(f"theorem {thm} : ", text)
        self.assertIn("titleOf VancouverLaw.Gen.Catalogue.entries number = none", text)
        self.assertIn("-- Synthetic text written for the tests; not law.", text)
        self.assertEqual(summary["proved"]["passages"], 7)
        self.assertIsNone(summary["proved"]["city_list_title"])
        text, summary, _ = gen_lean.module_for(load("d-words.json"), "d-words.json", None,
                                               {99001: "Fixture By-law"})
        self.assertIn("entries number = some citationName", text)
        self.assertTrue(summary["proved"]["city_list_title_is_citation_name"])

    def test_passage_at_no_provision_stops_the_generator(self):
        inst = load("d-words.json")
        inst["text"].append({"ctx": "body", "label": "2", "path": "(c)", "text": "stray"})
        with self.assertRaises(SystemExit):
            gen_lean.place(inst["sections"], inst["text"])

    def test_provision_without_words_stops_the_generator(self):
        inst = load("d-words.json")
        inst["text"] = [w for w in inst["text"] if w["path"] != "(b)(i)"]
        with self.assertRaises(SystemExit):
            gen_lean.place(inst["sections"], inst["text"])


class Printed(unittest.TestCase):
    """A by-law printed with a cover, headings, a schedule, lists that open
    late, and citations of the by-law it amends."""

    def test_module_states_the_printed_theorems(self):
        words = load("d-words.json")
        text, summary, faults = gen_lean.module_for(load("e-printed.json"), "e-printed.json",
                                                    None, None, {99001: words})
        self.assertIn("import VancouverLaw.Gen.FixtureWords", text)
        self.assertIn('def cover : List String := ["CITY OF VANCOUVER", "BY-LAW NO. 99002"]', text)
        for thm in ("headings_ok", "headings_count", "lists_start_late", "amended_named",
                    "amendedResolved_ok", "amendedNoSection_ok"):
            self.assertIn(f"theorem {thm} : ", text)
        self.assertIn("citationName = amendedName", text)
        p = summary["proved"]
        self.assertEqual((p["headings"], p["lists_starting_late"], p["designators_not_printed"],
                          p["amended_resolved"], p["amended_fault_no_section"]), (3, 2, 2, 1, 1))
        self.assertTrue(p["amended_bylaw_named_as_encoded"])
        self.assertEqual(sorted(f["kind"] for f in faults),
                         ["amended_no_section", "list_starts_late", "list_starts_late"])
        late = [f["statement"] for f in faults if f["kind"] == "list_starts_late"]
        self.assertEqual(late, ["The encoded section 1.2 prints its subdivisions from (b); "
                                "it prints no (a).",
                                "The encoded section 1.2(c) prints its subdivisions from (ii); "
                                "it prints no (i)."])

    def test_amended_bylaw_not_encoded_is_not_checked(self):
        text, summary, _ = gen_lean.module_for(load("e-printed.json"), "e-printed.json", None)
        self.assertNotIn("amended", text)
        self.assertNotIn("amended_resolved", summary["proved"])

    def test_late_list_that_disagrees_with_the_sections_stops_the_generator(self):
        inst = load("e-printed.json")
        inst["lists_opening_late"][0]["not_printed"] = ["(c)"]       # (c) is printed
        with self.assertRaises(SystemExit):
            gen_lean.module_for(inst, "e-printed.json", None)


class GeneratedFilesCurrent(unittest.TestCase):
    def test_committed_lean_matches_data(self):
        for rel, text in gen_lean.build().items():
            path = os.path.join(ROOT, rel)
            self.assertTrue(os.path.exists(path), f"missing generated file {rel}")
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), text, f"stale generated file {rel}")


@unittest.skipUnless(shutil.which("lake"), "lake not on PATH")
class KernelRejectsBadSorting(unittest.TestCase):
    """Build the fixtures in a scratch project, honest and tampered."""

    def scratch(self, files):
        d = tempfile.mkdtemp(prefix="vanlaw-fixture-")
        self.addCleanup(shutil.rmtree, d, ignore_errors=True)
        for rel, text in files.items():
            if not rel.endswith(".lean"):
                continue
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
        os.makedirs(os.path.join(d, "VancouverLaw", "Gen"), exist_ok=True)
        for rel in ("Basic.lean", "Text.lean", "Catalogue.lean", "Gen/Catalogue.lean"):
            shutil.copy(os.path.join(ROOT, "VancouverLaw", rel),
                        os.path.join(d, "VancouverLaw", rel))
        for name in ("lakefile.toml", "lean-toolchain"):
            shutil.copy(os.path.join(ROOT, name), d)
        with open(os.path.join(d, "VancouverLaw.lean"), "w") as f:
            f.write("import VancouverLaw.Basic\nimport VancouverLaw.Gen\n")
        return subprocess.run(["lake", "build"], cwd=d, capture_output=True, text=True)

    def test_honest_fixture_builds(self):
        r = self.scratch(gen_lean.build(FIX))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_wrong_position_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        good = '⟨"1", "body", "2", "(1)(a)", 0, 1, 1⟩'
        self.assertIn(good, files[rel])
        for bad in ('⟨"1", "body", "2", "(1)(a)", 0, 0, 1⟩',     # another section
                    '⟨"1", "body", "2", "(1)(a)", 1, 1, 1⟩',     # no such block
                    '⟨"1", "body", "2", "(1)(a)", 0, 1, 0⟩'):    # another subdivision
            tampered = dict(files)
            tampered[rel] = files[rel].replace(good, bad)
            self.assertNotEqual(self.scratch(tampered).returncode, 0, bad)

    def test_fault_moved_into_resolved_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        good = '⟨"1", "body", "2", "(1)(a)", 0, 1, 1⟩'
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, good + ',\n  ⟨"3(b)", "body", "9", "", 0, 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_omitted_placeholder_hit_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        full = '[("3(a)", "2.1", ""), ("1", "2", "(2)")]'
        self.assertIn(full, files[rel])
        files[rel] = files[rel].replace(full, '[("3(a)", "2.1", "")]')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_omitted_duplicate_subdivision_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        for whole in ("dupSubs secs0", "dupSubs secs"):
            self.assertIn(whole + ' = [("body", "3", "(a)")]', files[rel])
        # Dropped from the statement about the whole list only, then from both.
        one = dict(files)
        one[rel] = files[rel].replace('dupSubs secs = [("body", "3", "(a)")]', 'dupSubs secs = []')
        self.assertNotEqual(self.scratch(one).returncode, 0)
        both = dict(files)
        both[rel] = one[rel].replace('dupSubs secs0 = [("body", "3", "(a)")]', 'dupSubs secs0 = []')
        self.assertNotEqual(self.scratch(both).returncode, 0)

    def test_false_claim_that_sections_are_grouped_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureOrdered.lean"
        self.assertIn("theorem sections_grouped", files[rel])
        good = '⟨"body", "2AA", false, ["(a)"], []⟩'
        self.assertIn(good, files[rel])
        # A second section 2A, and separately a number that goes down.
        for bad in ('⟨"body", "2A", false, ["(a)"], []⟩', '⟨"body", "1A", false, ["(a)"], []⟩'):
            tampered = dict(files)
            tampered[rel] = files[rel].replace(good, bad)
            # Keep the references honest, so that only the uniqueness claim is false.
            tampered[rel] = tampered[rel].replace('⟨"1(1)", "body", "2AA", "(a)", 0, 4, 0⟩',
                                                  '⟨"1(1)", "body", "%s", "(a)", 0, 4, 0⟩'
                                                  % bad.split('"')[3])
            r = self.scratch(tampered)
            self.assertNotEqual(r.returncode, 0, bad)
            out = r.stdout + r.stderr
            # The one thing the kernel objects to is the uniqueness claim.
            self.assertIn("grouped secs = true\nis false", out)
            self.assertEqual(out.count("error: VancouverLaw/"), 1, out)

    def test_pairwise_check_reports_every_repeat(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureBylaw.lean"
        full = 'dupSections secs = [("body", "1")]'
        self.assertIn(full, files[rel])
        files[rel] = files[rel].replace(full, 'dupSections secs = []')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_misplaced_passage_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureWords.lean"
        good = '⟨"body", "2", "(b)(i)", true, 0, 1, 2, "one,"⟩'
        self.assertIn(good, files[rel])
        # The position of another subdivision, then a path the section does not print.
        for bad in ('⟨"body", "2", "(b)(i)", true, 0, 1, 1, "one,"⟩',
                    '⟨"body", "2", "(b)(ii)", true, 0, 1, 2, "one,"⟩'):
            tampered = dict(files)
            tampered[rel] = files[rel].replace(good, bad)
            self.assertNotEqual(self.scratch(tampered).returncode, 0, bad)

    def test_dropped_or_reordered_passage_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureWords.lean"
        one = '  ⟨"body", "2", "(b)(i)", true, 0, 1, 2, "one,"⟩,\n'
        self.assertIn(one, files[rel])
        dropped = dict(files)
        dropped[rel] = files[rel].replace(one, "").replace(
            "paras.length = 7", "paras.length = 6")
        r = self.scratch(dropped)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("heads paras = keysOf secs\nis false", r.stdout + r.stderr)
        two = '  ⟨"body", "2", "(a)", true, 0, 1, 0, "first;"⟩,\n'
        swapped = dict(files)
        swapped[rel] = files[rel].replace(two + one, one + two) if two + one in files[rel] \
            else files[rel].replace(two, "").replace(one, one + two)
        self.assertNotEqual(swapped[rel], files[rel])
        self.assertNotEqual(self.scratch(swapped).returncode, 0)

    def test_false_catalogue_claim_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureWords.lean"
        good = "titleOf VancouverLaw.Gen.Catalogue.entries number = none"
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, good.replace("none", "some citationName"))
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_heading_before_no_section_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixturePrinted.lean"
        good = '⟨"body", "1.2", "subheading", ["Lists"]⟩'
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, good.replace("1.2", "1.3"))
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_printed_designator_claimed_missing_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixturePrinted.lean"
        good = '⟨"1.2(c)", "body", "1.2", "(c)(i)", 0, 1, 0⟩'
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, good.replace("(c)(i)", "(c)(ii)"))
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_amended_fault_moved_into_resolved_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixturePrinted.lean"
        good = '⟨"1.1", "body", "2", "(b)(i)", 0, 1, 2⟩'
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, good + ',\n  ⟨"1.1", "body", "7", "", 0, 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_resolvable_reference_listed_as_fault_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        fault = '⟨"3(b)", "body", "9", "", 0, 0, 0⟩'
        self.assertIn(fault, files[rel])
        files[rel] = files[rel].replace(fault, '⟨"3(b)", "body", "3", "", 0, 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)


if __name__ == "__main__":
    unittest.main()
