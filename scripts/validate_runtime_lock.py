"""Validate a clean virtualenv's pip freeze before using it for CI audit/build."""
import re
import sys
from pathlib import Path

PIN = re.compile(r"([A-Za-z0-9][A-Za-z0-9_.-]*)==([A-Za-z0-9][A-Za-z0-9_.+!-]*)")
REQUIRED = {"mcp", "pyyaml", "anyio"}

def validate(text: str) -> dict[str, str]:
    packages = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        match = PIN.fullmatch(line)
        if not match:
            raise ValueError("runtime lock must contain only exact distribution pins")
        name, version = match.groups()
        name = re.sub(r"[-_.]+", "-", name).lower()
        if name in packages or name == "openmcp-guard":
            raise ValueError("duplicate or editable project entry")
        packages[name] = version
    if not REQUIRED <= packages.keys():
        raise ValueError("runtime dependencies missing from lock")
    return packages

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: validate_runtime_lock.py FILE")
    items = validate(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(f"Validated {len(items)} pinned runtime distributions.")
