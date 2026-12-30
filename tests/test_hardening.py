import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from openmcp_guard.cli import main
from openmcp_guard.contracts import Case, ContractError, load_contract
from openmcp_guard.engine import Observation, assess
from openmcp_guard.evidence import EvidenceError, Journal, MAX_JOURNAL_BYTES

ROOT = Path(__file__).resolve().parents[1]

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"journal"
        self.path.touch()
        self.journal = Journal(self.path)

    def append(self, data):
        with self.path.open("ab") as f:
            f.write(data)

    def test_valid_delta_counts_only_new_records(self):
        self.append(b'{"case_id":"a","tool":"read"}\n')
        self.assertEqual(self.journal.observe("a", "read"), 1)
        self.assertEqual(self.journal.observe("b", "delete"), 0)
        self.journal.verify_complete()

    def test_unrelated_tool_rejected(self):
        self.append(b'{"case_id":"a","tool":"write"}\n')
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_wrong_case_rejected(self):
        self.append(b'{"case_id":"other","tool":"read"}\n')
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_duplicate_markers_counted(self):
        self.append(b'{"case_id":"a","tool":"read"}\n'*2)
        self.assertEqual(self.journal.observe("a", "read"), 2)
        case = Case("a", "employee", "read", "tenant-a", False, "allow")
        self.assertEqual(assess(case, Observation("allow", 2))["status"], "fail")

    def test_partial_record_rejected(self):
        self.append(b'{"case_id":"a","tool":"read"}')
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_duplicate_json_key_rejected(self):
        self.append(b'{"case_id":"b","case_id":"a","tool":"read"}\n')
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_malformed_records_rejected(self):
        self.append(b'not-json\n')
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_truncation_rejected(self):
        self.append(b'{"case_id":"a","tool":"read"}\n')
        self.journal.observe("a", "read")
        self.path.write_bytes(b"")
        with self.assertRaises(EvidenceError):
            self.journal.observe("b", "read")

    def test_replacement_rejected(self):
        replacement = self.path.with_name("replacement")
        replacement.touch()
        os.replace(replacement, self.path)
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

    def test_late_execution_rejected(self):
        self.journal.observe("a", "read")
        self.append(b'{"case_id":"a","tool":"read"}\n')
        with self.assertRaises(EvidenceError):
            self.journal.verify_complete()

    def test_oversized_evidence_rejected(self):
        self.append(b"x"*(MAX_JOURNAL_BYTES+1))
        with self.assertRaises(EvidenceError):
            self.journal.observe("a", "read")

class ContractHardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"guard.yaml"

    def test_depth_limit(self):
        self.path.write_text("["*40+"0"+"]"*40)
        with self.assertRaises(ContractError):
            load_contract(self.path)

    def test_size_limit(self):
        self.path.write_bytes(b"x"*65537)
        with self.assertRaises(ContractError):
            load_contract(self.path)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "POSIX named pipes only")
    def test_fifo_rejected_without_hanging(self):
        os.mkfifo(self.path)
        with self.assertRaises(ContractError):
            load_contract(self.path)

    def test_invalid_observation_rejected(self):
        c = Case("a", "employee", "read", "tenant-a", False, "allow")
        for observation in [Observation("allow", True), Observation("allow", -1), Observation("unknown", 0)]:
            with self.subTest(observation=observation), self.assertRaises(ValueError):
                assess(c, observation)

class ReportTests(unittest.TestCase):
    def call_cli(self, args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(args)
        return code, out.getvalue()

    def test_failed_assertion_has_nonzero_exit(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"guard.yaml"
            p.write_text("""version: 1
target: reference
tests:
- name: denied-but-expected-allow
  role: guest
  tool: read_inventory
  tenant: tenant-a
  approved: false
  expect: allow
""")
            code, raw = self.call_cli(["test", "--contract", str(p)])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(raw)["status"], "fail")

    def test_json_operational_error(self):
        code, raw = self.call_cli(["test", "--contract", "/missing.yaml"])
        self.assertEqual(code, 2)
        report = json.loads(raw)
        self.assertEqual(report["status"], "error")
        self.assertEqual(report["passed"], 0)

    def test_junit_error_not_success(self):
        code, raw = self.call_cli(["test", "--contract", "/missing.yaml", "--format", "junit"])
        self.assertEqual(code, 2)
        self.assertEqual(ET.fromstring(raw).attrib["errors"], "1")

    def test_sarif_error_not_success(self):
        code, raw = self.call_cli(["test", "--contract", "/missing.yaml", "--format", "sarif"])
        self.assertEqual(code, 2)
        run = json.loads(raw)["runs"][0]
        self.assertFalse(run["invocations"][0]["executionSuccessful"])
        self.assertEqual(run["results"][0]["ruleId"], "guard.validation-error")

    def test_all_formats_for_success(self):
        for fmt in ["json", "junit", "sarif"]:
            with self.subTest(format=fmt):
                code, raw = self.call_cli(["test", "--contract", str(ROOT/"examples/guard.yaml"), "--format", fmt])
                self.assertEqual(code, 0)
                if fmt == "junit":
                    self.assertEqual(ET.fromstring(raw).attrib["tests"], "24")
                elif fmt == "sarif":
                    self.assertEqual(json.loads(raw)["runs"][0]["results"], [])
                else:
                    self.assertEqual(json.loads(raw)["passed"], 24)

    def test_adapter_error_never_reports_success(self):
        with patch("openmcp_guard.cli.run_reference", side_effect=EvidenceError("private details")):
            code, raw = self.call_cli(["test", "--contract", str(ROOT/"examples/guard.yaml")])
        self.assertEqual(code, 2)
        self.assertNotIn("private details", raw)
        self.assertEqual(json.loads(raw)["status"], "error")

if __name__ == "__main__":
    unittest.main()
