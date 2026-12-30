import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from openmcp_guard.cli import main
from openmcp_guard.contracts import Case
from openmcp_guard.regression import contract_digest, compare_reports, load_report

A = Case("a","employee","read","tenant-a",False,"allow")
B = Case("b","employee","delete","tenant-a",False,"deny")

def report(fail=False):
    return {"version":"0.3.0","target":"reference","contract_digest":contract_digest([A,B]),
            "status":"fail" if fail else "pass","total":2,"passed":1 if fail else 2,
            "failed":int(fail),"results":[
            {"case":"a","expected":"allow","observed":"deny" if fail else "allow",
             "executions":0 if fail else 1,"status":"fail" if fail else "pass"},
            {"case":"b","expected":"deny","observed":"deny","executions":0,"status":"pass"}]}

class RegressionTests(unittest.TestCase):
    def test_digest_order_independent(self):
        self.assertEqual(contract_digest([A,B]),contract_digest([B,A]))

    def test_full_contract_in_digest(self):
        alternate = Case("a","admin","read","tenant-a",False,"allow")
        self.assertNotEqual(contract_digest([A,B]),contract_digest([alternate,B]))

    def test_regression_detected(self):
        r = compare_reports(report(),report(True))
        self.assertEqual(r["status"],"fail")
        self.assertEqual(r["regressions"],["a"])

    def test_improvement_detected(self):
        r = compare_reports(report(True),report())
        self.assertEqual(r["status"],"pass")
        self.assertEqual(r["improvements"],["a"])

    def test_existing_failure_not_a_pass(self):
        r = compare_reports(report(True),report(True))
        self.assertEqual(r["status"],"fail")
        self.assertEqual(r["existing_failures"],["a"])

    def test_digest_mismatch_rejected(self):
        r = report()
        r["contract_digest"] = "0"*64
        with self.assertRaises(ValueError):
            compare_reports(report(),r)

    def test_duplicate_cases_rejected(self):
        r = report()
        r["results"][1] = r["results"][0]
        with self.assertRaises(ValueError):
            compare_reports(report(),r)

    def test_inconsistent_evidence_rejected(self):
        r = report()
        r["results"][0]["executions"] = 0
        with self.assertRaises(ValueError):
            compare_reports(report(),r)

    def test_missing_case_rejected_even_with_valid_totals(self):
        r = report()
        r["results"].pop()
        r["total"] = r["passed"] = 1
        with self.assertRaises(ValueError):
            compare_reports(report(),r)

    def test_invalid_or_incomplete_report_never_passes(self):
        for key,value in [("status","error"),("total",True),("passed",1),("results",[])]:
            r = report()
            r[key] = value
            with self.subTest(key=key),self.assertRaises(ValueError):
                compare_reports(report(),r)

    def test_duplicate_json_keys_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"report.json"
            p.write_text('{"status":"pass","status":"fail"}')
            with self.assertRaises(ValueError):
                load_report(p)

    def test_cli_comparison_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b = Path(tmp)/"a.json",Path(tmp)/"b.json"
            a.write_text(json.dumps(report()))
            for current,exit_code in [(report(),0),(report(True),1),({"status":"error"},2)]:
                b.write_text(json.dumps(current))
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(main(["compare","--baseline",str(a),"--current",str(b)]),exit_code)

if __name__ == "__main__":
    unittest.main()
