# CI security and isolation

The CI matrix tests Python 3.11–3.13. A separate Python 3.12 job resolves runtime
dependencies in a fresh editable-install virtual environment, checks consistency,
validates a fully version-pinned freeze, and audits those exact distributions using
PyPA pip-audit. Vulnerability findings and collection errors fail the job. The
scanner is installed in a separate virtual environment to avoid contaminating the
runtime dependency list. The audit uses external advisory information and does
not prove that packages contain no vulnerabilities or malicious code.

On successful audit, CI builds the test image with those runtime pins, checks
installed requirements, and runs the synthetic fixture with Docker's restrictive
profile. Its startup smoke test verifies that the runtime is non-root, the root
filesystem is read-only, only the loopback network interface is present, effective
capabilities are zero and no-new-privileges is set. CI compares the full result
against the host fixture run. GitHub Actions are pinned by commit SHA, and
Dependabot is configured to propose weekly updates for pip, Actions and Docker.

To reproduce on a Linux host with Python 3.12 and Docker:

```bash
python3.12 -m venv .venv-runtime
.venv-runtime/bin/python -m pip install -e .
.venv-runtime/bin/python -m pip check
.venv-runtime/bin/python -m pip freeze --exclude-editable > runtime-requirements.txt
python3.12 scripts/validate_runtime_lock.py runtime-requirements.txt
python3.12 -m venv .venv-audit
.venv-audit/bin/python -m pip install pip-audit==2.10.1
.venv-audit/bin/python -m pip_audit --strict --no-deps --disable-pip -r runtime-requirements.txt
docker build -t openmcp-guard:ci .
docker run --rm --pull=never --network=none --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,noexec,size=32m,mode=1777 \
  --cap-drop=ALL --security-opt=no-new-privileges \
  --memory=384m --memory-swap=384m --cpus=1 --pids-limit=64 \
  openmcp-guard:ci
```

## Boundaries

- Runtime isolation does not protect the build stage: dependency installation and
  image builds use network access and execute trusted build code.
- The Python base image uses a mutable 3.12-slim tag; build packages, audit-tool
  transitive dependencies and OS packages are not covered by the runtime audit.
  The resolved per-run pins are not a hash-locked reproducible release.
- Docker is defense in depth, not a guarantee against container escape.
- Do not mount production credentials, the Docker socket, or customer data.
  This image contains only the synthetic reference fixture and is not a gateway
  sandbox. The fixture can forge its own journal; real gateways require an
  independently controlled test backend.
- Generic SARIF output is not yet integrated into GitHub code scanning.

References: [PyPA pip-audit](https://github.com/pypa/pip-audit),
[Docker run reference](https://docs.docker.com/reference/cli/docker/container/run/).
