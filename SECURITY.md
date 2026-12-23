# Security policy

Version 0.1.0rc1 is a release candidate. Report concerns privately to **info@abrin.co**. Do not publish PBX credentials, call records or customer data in a public issue.

## Boundaries

- Separate local accounts; no implicit trust of Issabel sessions or SIP credentials.
- Opaque random session cookies, HttpOnly, SameSite=Strict, Secure in HTTPS deployments; only cookie digests are stored in SQLite. Password changes and account disabling revoke sessions.
- scrypt password hashes with independent random salts; no shipped administrator account or default password. Password hashing concurrency is bounded.
- Exact configured Origin and JSON for state-changing requests, CSRF tokens after authentication, strict schemas and 16 KiB request limits. Invalid inputs are not echoed back, including passwords.
- Persistent per-IP/per-account login throttles, per-user mutation throttles, reverse-proxy rate limiting and explicit trusted Host configuration.
- Viewer/operator/admin permissions checked server-side. An operator is bound to an extension and may control only that extension's current channel. The server resolves opaque channel IDs against fresh AMI data.
- Originate uses the user's assigned extension. Dial/transfer destinations must exist in the configured inventory; server-owned context `abrin-panel-internal` must contain only explicit internal extensions. No arbitrary context, dial string, application or AMI action comes from the browser.
- No shell commands, CLI `Command`, arbitrary AMI proxy, browser AMI credentials, database administrator password or recording download endpoint.
- AMI connects locally or uses verified TLS for a remote host. No option disables certificate verification. Configure a separate restricted AMI user and a source-IP ACL.
- CSP, frame denial, no external scripts/fonts at runtime, dynamic strings escaped, no credential storage in browser localStorage. Preferences store only theme, font size, density and favorite extension IDs.
- No call-control automatic retry. Request IDs are consumed before dispatch and rejected on duplicate submission for 24 hours. An uncertain AMI outcome is reported as uncertain, never as success.
- Successful/failed application control operations and account events are recorded without raw AMI messages or caller numbers. Audit retention is 90 days; this is an application audit trail, **not tamper-proof storage** against a host/database administrator.

## Deployment requirements

Use one application worker. Bind Uvicorn to localhost behind a dedicated HTTPS reverse proxy. Keep AMI off the public Internet. Use LAN/VPN access, or an identity proxy with MFA, where appropriate. Protect the database, environment file, inventory and TLS private keys. Restrict proxy forwarding trust to localhost; a trusted proxy must replace spoofable forwarding headers. Keep OS, Python and pinned dependencies patched and run the test suite after updates.

Call controls are **off by default**. Keeping the panel read-only does not make every Asterisk permission class read-only: `write` in AMI governs action classes, and a class may contain both status and mutating actions. Review `manager show command <Action>` and `manager show user abrin_panel` on your exact Asterisk version. Never solve a missing action by granting `all`, `command`, `config` or `system` without a deliberate security review.

## Explicit limitations

- No MFA/SSO within this first release. Do not silently substitute it for an existing MFA-protected operator workflow.
- No tenant isolation: every authenticated user can view the whole configured PBX, including caller numbers. Roles restrict control, not visibility. Deploy one instance per organization and grant viewer access accordingly.
- Live state is polled, normally every three seconds. Fast calls between polls may never be displayed; this is not a CDR report. Queue totals are since Asterisk's queue-stat reset, not necessarily today's totals.
- A PBX can change between the ownership check and an AMI mutation. Asterisk remains authoritative; ended or transferred calls can reject the operation. Validate call-transfer behavior in a pilot.
- Host compromise, malicious reverse proxies, compromised PBX accounts and distributed denial of service require infrastructure controls beyond this app.
- Automated tests and source review do not establish that a real PBX deployment is secure. No production Issabel/Asterisk, TLS endpoint or phone was available for acceptance testing here.

See [deployment guide](docs/INSTALL.fa.md) and [verification record](docs/TESTING.md).
