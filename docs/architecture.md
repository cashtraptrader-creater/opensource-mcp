# Architecture and scope

Contract -> strict parser -> runner -> adapter -> MCP endpoint -> decision + execution evidence -> reporter.

The only v0.3 adapter talks to the bundled reference fixture over stdio. It writes execution markers to a fresh temporary directory. The report combines an observed decision and an independently read marker count; this is a test-fixture observation, not tamper-resistant production attestation.

An external gateway adapter must bind test roles to authenticated test principals, map real responses without conflating timeouts with denials, and observe effects using a controlled downstream test service. It must not run against production or silently skip unsupported assertions. Test endpoints and credentials must be disposable. No automatic execution of commands from YAML is permitted.

Future adapters should implement the Adapter protocol and publish supported capabilities, tested gateway versions, and known limitations. Versioned security contracts should complement existing MCP conformance and OWASP security regression projects, not claim to replace them.

The journal is bounded, verified as a regular file, and checked for identity changes, prior-byte mutation and unexpected case/tool markers. The runner checks again after the fixture exits. This does not establish trust in a malicious fixture or replace external isolation. On any operational error the CLI emits an explicit error report and discards partial successes.

Version 0.3 adds contract digests and comparisons of complete validated JSON reports. The digest covers every declared case field (order independent), not the fixture version, authenticity, or runtime state. CI also compares the host and restrictive Docker reference runs with the same resolved runtime dependency versions. See [CI security](ci-security.md).
