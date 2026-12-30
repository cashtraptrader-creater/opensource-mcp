# Changelog

## 0.3.0 — regression comparison and CI hardening

- Compare complete JSON reports by canonical contract digest, case IDs and validated decisions.
- Report new regressions, improvements and existing failures; reject inconsistent/incomplete evidence.
- Pin CI action commit revisions; configure weekly dependency checks and Dependabot.
- Add an exact-runtime dependency audit and restrictive, offline Docker fixture test in CI.
- External gateway support remains planned.

## 0.2.0 — security and reliability hardening

- Fail closed for unexpected, malformed, duplicate-key, replaced, truncated or late execution evidence; enforce bounded journal reads.
- Reject deep YAML, aliases and non-regular contract inputs.
- Explicit operational-error reports with JSON, JUnit and SARIF output.
- Regression tests for evidence, input validation and report exit codes.
- External gateway adapter remains planned.

## 0.1.0 — initial experimental MVP

- Strict version 1 contracts, reference MCP fixture, evidence-aware runner and CLI.
- JSON reporting, 24 example security scenarios and CI configuration.
- External gateway integrations are planned, not implemented.
