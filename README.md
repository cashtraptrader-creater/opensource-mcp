# OpenMCP Guard

**Test. Verify. Trust.**

An experimental open-source toolkit for reproducible MCP authorization contract testing. The goal is to compare policy enforcement across gateways, not to replace scanners or gateways.

## Quick start

Requires Python 3.11+.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
pip install -e .
openmcp-guard init
openmcp-guard test --contract guard.yaml
openmcp-guard test --contract examples/guard.yaml --output report.json
python -m unittest discover -s tests -v
```

Exit codes: 0 = all checks pass, 1 = expectation mismatch, 2 = input or operational failure. The output file is never overwritten.

## What v0.1 actually does

- Parses versioned YAML contracts with strict validation.
- Uses the official Python MCP SDK to start a bundled synthetic stdio fixture.
- Sends role, tool, tenant and approval inputs to the fixture.
- Checks the decision against the contract and independently counts synthetic execution markers.
- Emits deterministic JSON evidence suitable for CI.
- Includes 24 example cases and automated unit/integration tests.

The reference fixture simulates authorization. Its role and tenant fields are **not authenticated identities**. Passing proves only the behavior of the bundled fixture under the selected tests. This is not a production security product, a certification or a proof that an external gateway is safe. No external target execution, scanning, telemetry, real credentials, or AI API is implemented in this version.

## Roadmap

Next: one real gateway adapter in a disposable Docker test environment; identity-bound requests and independent test-backend effects; second gateway adapter; explicit unsupported capability reporting; JUnit and SARIF; versioned compatibility matrix. See [architecture](docs/architecture.md).

## Contribute

Please open a reproducible issue or propose a focused adapter or contract test. See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md).

Apache-2.0 licensed. No affiliation with OpenAI or the Model Context Protocol project is implied.
