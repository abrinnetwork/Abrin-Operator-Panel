# Verification record — 0.1.0rc1

## Completed in the development environment

Python **3.12.16**, FastAPI **0.141.1**, Starlette **1.6.0**, Pydantic **2.13.4**, Uvicorn **0.52.1**, httpx **0.28.1**.

`python3 -m unittest discover -s tests -v`: **34 tests passed**.

Coverage of the tests includes:

- Access required for all private endpoints; viewer denied administrative and call-control APIs.
- Origin, CSRF, JSON content type, request size, strict schema and Host checks.
- Security headers and cookie flags; password hashes and file permissions.
- Login throttling persisted in SQLite; idle/absolute expiry; password/disable session revocation.
- No default administrator, public demo restricted to a viewer, live demo endpoint absent.
- Rejected validation inputs never echoed back, including passwords.
- Unique action IDs prevent resubmission; disabled controls and stale PBX block dispatch.
- Unknown AMI outcome reported as unknown, audited and not automatically retried.
- Fake TCP AMI server checks greeting, login, ActionID matching, completion events and connection reuse. This uses a real loopback socket with synthetic frames, not a production PBX.
- Transport action/field allowlists and newline rejection.
- Fresh channel resolution, per-extension ownership, explicit inventory destinations and fixed context.
- Endpoint normalization, including `Not in use`, offline and unknown states.

Additional completed checks: Python compilation, `node --check abrin_panel/static/app.js`, `bash -n deploy/install.sh`, example inventory validation, restricted dialplan generation and portable demo generation.

## Browser verification in GitHub Actions

[Workflow run 51432504250](https://github.com/abrinnetwork/Abrin-Operator-Panel/actions/runs/51432504250) completed successfully for commit `c1c36bca15e10ca31a2ae788bbc7d9faa0b825ab`. It passed the 34 backend/security tests and the Chromium smoke test: demo login, extension search and filters, favorites, disabled demo call controls, queue view, dark mode, settings, mobile overflow/navigation and logout. The logout test validates its HTTP response and waits for the login view.

The run retained real screenshots of the rendered synthetic demo: desktop, dark mode, mobile and login. The artifact `abrin-panel-screenshots` is attached to that run with a seven-day retention period. These images show the application UI with synthetic data; they are not generated design mockups or evidence of live PBX operation.

## Not completed here

**No real Issabel/Asterisk, phone, trunk or production TLS endpoint was available.** Registration changes, queue events, AMI permissions on the exact PBX, blind-transfer behavior, call-control effects, production deployment and load performance require the acceptance checks in [INSTALL.fa.md](INSTALL.fa.md).

Local browser execution was unavailable in the development workspace. Browser verification was therefore completed on the GitHub runner as recorded above. A passing smoke test is not a full accessibility, cross-browser, security or production acceptance audit.

## Reproduce

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
node --check abrin_panel/static/app.js
bash -n deploy/install.sh
```

For UI checks, first start the local demo exactly as in the README, then:

```bash
python -m playwright install chromium
python tests/browser_smoke.py
```

The script only targets `http://127.0.0.1:8088` and uses synthetic demo data. Never modify it to point at a live PBX with active calls.
