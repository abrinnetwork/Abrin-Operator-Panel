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

## Not completed here

**No real Issabel/Asterisk, phone, trunk or production TLS endpoint was available.** Registration changes, queue events, AMI permissions on the exact PBX, blind-transfer behavior, call-control effects, production deployment and load performance require the acceptance checks in [INSTALL.fa.md](INSTALL.fa.md).

**Browser smoke/visual checks were not completed locally.** The installed Chromium launcher pointed to a missing executable, the official Playwright browser download was denied by the environment, and the separate cloud browser could not reach the local development server. Do not treat the included browser script as a passing result. No screenshot is presented as proof of a rendered UI.

The repository includes `tests/browser_smoke.py` and a GitHub Actions workflow for login/demo, filters, favorites, disabled demo controls, queues, dark mode, settings, mobile overflow and logout. Run that workflow in an environment with browser support before release. Its existence does not imply a GitHub CI run has passed or that the repository has already been published.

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
