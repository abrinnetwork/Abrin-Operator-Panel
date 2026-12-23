# API outline

The UI and API share one HTTPS origin. No CORS access is enabled. JSON POST requests require an exact `Origin` header. Authenticated mutations also require `X-CSRF-Token` from the login response. Authentication is a host-only HttpOnly session cookie; no browser-stored bearer token is used.

| Endpoint | Method | Access | Purpose |
| --- | --- | --- | --- |
| `/healthz` | GET | Public | Process health only, no PBX detail |
| `/api/public` | GET | Public | Demo flag, build version, session-presence flag |
| `/api/login` | POST | Public, throttled | Local panel account login |
| `/api/demo` | POST | Demo mode only | Viewer session with synthetic data |
| `/api/me` | GET | Authenticated | Current account and CSRF token |
| `/api/logout` | POST | Authenticated | Revoke current session |
| `/api/password` | POST | Authenticated | Change own password and revoke all sessions |
| `/api/snapshot` | GET | Authenticated, throttled | Normalized cached PBX state, age, warnings, control permissions |
| `/api/actions` | POST | Operator/admin, throttled | Restricted dial, blind transfer or hangup |
| `/api/users` | GET / POST | Admin | List/create local accounts |
| `/api/users/{id}/disable` | POST | Admin | Disable another account and revoke sessions |
| `/api/audit` | GET | Admin | Last 100 audit records |

Actions accept only `action`, `target` and `call_id`. `X-Request-ID` must contain 16–64 lowercase hexadecimal/hyphen characters. Repeated IDs for the same actor are rejected for 24 hours, including requests whose outcome is unknown. A response with `status=accepted` means AMI accepted the request; it does not mean the called person answered. No automatic mutation retry is safe.

No action accepts a channel name, custom context, application, external number or raw AMI message. Call IDs are opaque and are resolved against fresh AMI channels for control. All authenticated roles see the configured PBX; this is not a multitenant API.

Snapshot list items deliberately omit raw AMI credentials, endpoint contact IPs, dial strings and configuration values. Caller identity is shown to authenticated users and is therefore private operational data. Do not cache API responses or publish live snapshots.
