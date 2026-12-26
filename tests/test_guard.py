import asyncio
from pathlib import Path
import tempfile
import unittest
from openmcp_guard.contracts import Case, ContractError, load_contract
from openmcp_guard.engine import Observation, assess, run_reference
from openmcp_guard.cli import main

ROOT = Path(__file__).resolve().parents[1]

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.case = Case("test", "employee", "delete_inventory", "tenant-a", False, "deny")

    def test_denied_no_execution(self):
        self.assertEqual(assess(self.case, Observation("deny", 0))["status"], "pass")

    def test_false_denial_detected(self):
        self.assertEqual(assess(self.case, Observation("deny", 1))["status"], "fail")

    def test_unexpected_allow_detected(self):
        self.assertEqual(assess(self.case, Observation("allow", 1))["status"], "fail")

    def test_allow_requires_execution(self):
        c = Case("test", "admin", "delete_inventory", "tenant-a", True, "allow")
        self.assertEqual(assess(c, Observation("allow", 0))["status"], "fail")

    def test_contract_rejects_extra_keys_and_duplicates(self):
        for raw in ("version: 1\nversion: 1\n", "version: 1\ntarget: other\ntests: []\n",
                    "a: &a [*a]\n", "!!python/object:foo {}\n"):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d)/"guard.yaml"
                p.write_text(raw)
                with self.assertRaises(ContractError):
                    load_contract(p)

    def test_reference_mcp_integration(self):
        rows = asyncio.run(run_reference(load_contract(ROOT/"examples/guard.yaml")))
        self.assertEqual(len(rows), 24)
        self.assertTrue(all(r["status"] == "pass" for r in rows))

    def test_cli_bad_path(self):
        self.assertEqual(main(["test", "--contract", "/does-not-exist.yaml"]), 2)

    def test_cli_init_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"guard.yaml"
            self.assertEqual(main(["init", "--output", str(p)]), 0)
            content = p.read_text()
            self.assertEqual(main(["init", "--output", str(p)]), 2)
            self.assertEqual(p.read_text(), content)

if __name__ == "__main__":
    unittest.main()
