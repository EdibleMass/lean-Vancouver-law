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
        for name in ("a-charter.json", "b-bylaw.json", "c-ordered.json"):
            text, summary, _ = gen_lean.module_for(load(name), name, charter)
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
        os.makedirs(os.path.join(d, "VancouverLaw"), exist_ok=True)
        shutil.copy(os.path.join(ROOT, "VancouverLaw", "Basic.lean"),
                    os.path.join(d, "VancouverLaw", "Basic.lean"))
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

    def test_resolvable_reference_listed_as_fault_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        fault = '⟨"3(b)", "body", "9", "", 0, 0, 0⟩'
        self.assertIn(fault, files[rel])
        files[rel] = files[rel].replace(fault, '⟨"3(b)", "body", "3", "", 0, 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)


if __name__ == "__main__":
    unittest.main()
