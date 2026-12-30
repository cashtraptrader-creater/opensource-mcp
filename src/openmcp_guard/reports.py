"""Machine-readable reports; no tool arguments, raw responses or secrets."""
import json
import xml.etree.ElementTree as ET

def render_report(report: dict, fmt: str) -> str:
    if fmt == "json":
        return json.dumps(report, indent=2, allow_nan=False) + "\n"
    if fmt == "junit":
        operational = report["status"] == "error"
        suite = ET.Element("testsuite", name="openmcp-guard",
                           tests=str(report["total"] + int(operational)),
                           failures=str(report["failed"]), errors=str(int(operational)))
        for row in report["results"]:
            case = ET.SubElement(suite, "testcase", classname=report["target"], name=row["case"])
            if row["status"] == "fail":
                ET.SubElement(case, "failure", message="Security expectation mismatch")
        if operational:
            case = ET.SubElement(suite, "testcase", classname=report["target"], name="guard-operational-error")
            ET.SubElement(case, "error", message="Security validation did not complete")
        return ET.tostring(suite, encoding="unicode", xml_declaration=True) + "\n"
    if fmt == "sarif":
        results = [{"ruleId": "guard.contract-mismatch", "level": "error",
                    "message": {"text": "Security expectation mismatch: " + r["case"]}}
                   for r in report["results"] if r["status"] == "fail"]
        if report["status"] == "error":
            results.append({"ruleId": "guard.validation-error", "level": "error",
                            "message": {"text": "Security validation did not complete"}})
        return json.dumps({"version": "2.1.0", "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "runs": [{"tool": {"driver": {"name": "OpenMCP Guard", "version": report["version"],
                     "rules": [{"id": "guard.contract-mismatch"}, {"id": "guard.validation-error"}]}},
                     "invocations": [{"executionSuccessful": report["status"] != "error"}],
                     "results": results}]}, indent=2) + "\n"
    raise ValueError("unsupported report format")
