"""Tests for tools/gen_lean.py. Script checks, not proofs.

The last two tests need `lake` on PATH and are skipped without it. They
are the evidence for the claim in MODEL.md that the generator's sorting
of references is not trusted: a mis-sorted reference or a wrong position
makes the Lean build fail.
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
                         [("2", "(1)(a)", 1, 1), ("2.1", "", 2, 0), ("1", "", 4, 0)])
        self.assertEqual([r["label"] for r, _, _ in nosec], ["9"])
        self.assertEqual([(r["label"], r["sub"]) for r, _, _ in nosub], [("3", "(c)")])

    def test_schedule_restart_is_not_a_duplicate(self):
        inst = load("a-charter.json")
        self.assertEqual(gen_lean.dup_sections(inst["sections"]), [])
        self.assertEqual(gen_lean.dup_sections(load("b-bylaw.json")["sections"]), [("body", "1")])

    def test_duplicate_definitions(self):
        self.assertEqual(gen_lean.dup_defs(load("a-charter.json")["defs"]),
                         [("instrument", "city")])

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
        good = '⟨"1", "body", "2", "(1)(a)", 1, 1⟩'
        self.assertIn(good, files[rel])
        files[rel] = files[rel].replace(good, '⟨"1", "body", "2", "(1)(a)", 0, 1⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_fault_moved_into_resolved_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        good = '⟨"1", "body", "2", "(1)(a)", 1, 1⟩'
        files[rel] = files[rel].replace(good, good + ',\n  ⟨"3(b)", "body", "9", "", 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)

    def test_resolvable_reference_listed_as_fault_fails(self):
        files = gen_lean.build(FIX)
        rel = "VancouverLaw/Gen/FixtureCharter.lean"
        fault = '⟨"3(b)", "body", "9", "", 0, 0⟩'
        self.assertIn(fault, files[rel])
        files[rel] = files[rel].replace(fault, '⟨"3(b)", "body", "3", "", 0, 0⟩')
        self.assertNotEqual(self.scratch(files).returncode, 0)


if __name__ == "__main__":
    unittest.main()
