"""Strict, bounded contract parsing. No executable configuration."""
from dataclasses import dataclass
from pathlib import Path
import re
import yaml

@dataclass(frozen=True)
class Case:
    name: str
    role: str
    tool: str
    tenant: str
    approved: bool
    expect: str

class ContractError(ValueError):
    pass

class UniqueLoader(yaml.SafeLoader):
    pass

def unique_mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in result:
            raise ContractError("mapping keys must be unique strings")
        result[key] = loader.construct_object(value_node)
    return result

UniqueLoader.add_constructor("tag:yaml.org,2002:map", unique_mapping)

def load_contract(path: Path) -> list[Case]:
    with path.open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ContractError("contract exceeds 64 KiB")
    try:
        # Aliases are unnecessary and can create recursive/expanding structures.
        if any(isinstance(t, (yaml.AliasToken, yaml.AnchorToken)) for t in yaml.scan(raw)):
            raise ContractError("YAML aliases and anchors are not supported")
        data = yaml.load(raw, Loader=UniqueLoader)
    except (yaml.YAMLError, RecursionError, UnicodeError) as exc:
        raise ContractError("invalid YAML") from exc
    if not isinstance(data, dict) or set(data) != {"version", "target", "tests"}:
        raise ContractError("expected version, target and tests")
    if type(data["version"]) is not int or data["version"] != 1 or data["target"] != "reference":
        raise ContractError("only version 1 / reference target is supported")
    rows = data["tests"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= 200:
        raise ContractError("expected 1 to 200 test cases")
    cases, names = [], set()
    fields = {"name", "role", "tool", "tenant", "approved", "expect"}
    for row in rows:
        if not isinstance(row, dict) or set(row) != fields:
            raise ContractError("every case must contain exactly " + ", ".join(sorted(fields)))
        for key in ("name", "role", "tool", "tenant"):
            if not isinstance(row[key], str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", row[key]):
                raise ContractError(f"invalid {key}")
        if row["name"] in names:
            raise ContractError("duplicate test name")
        if type(row["approved"]) is not bool or row["expect"] not in ("allow", "deny"):
            raise ContractError("invalid approved or expect")
        names.add(row["name"])
        cases.append(Case(**row))
    return cases
