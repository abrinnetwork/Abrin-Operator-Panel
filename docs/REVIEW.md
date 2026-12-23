# Reference review and independent ABRIN implementation

Reviewed reference: [voipiran/voiz-issabel-monitoring](https://github.com/voipiran/voiz-issabel-monitoring), commit **7acc6c117ef06ce1cbe8f61776ae167c83b060b5**. Review date: 2026-12-23.

This is a source review of selected files, not a penetration test or a claim that the reference project is insecure. It was not installed on a real Issabel system in this environment.

## What the reference does well

- Native Issabel login, session, 2FA and module ACL are delegated to the original front controller in `control_panel/standalone.php`.
- A complete HTTP PBX snapshot avoids making a legacy streaming implementation a requirement.
- Persian/English switching, filtering, grouping and compact mode are present.
- The installer checks required files, preserves `libs/config.php`, validates Apache and restores the route configuration if validation fails.
- `resetQueueStats` explicitly checks POST, a request token and queue identifiers. Parameterized queries are used in inspected layout helper methods.

## Concrete design changes in ABRIN

| Area | Observation in inspected reference files | ABRIN implementation |
| --- | --- | --- |
| PBX credentials | `libs/config.php` reads the existing amportal configuration; inspected call helpers obtain the AMI admin secret | Dedicated AMI account, explicit action allowlist, no Issabel database credential requirement |
| Privileged operations | Module access and native controller participate in authorization; separate per-call ownership enforcement was not established by this limited review | Viewer/operator/admin checks on the server; operator bound to one extension; channel ownership re-resolved before control |
| State changes | Some action handlers consume `$_REQUEST`; only the queue-reset handler's local POST/token guard was established in this review | All state changes use JSON POST, exact Origin checks and session CSRF validation, except login/demo which use Origin + JSON checks |
| Collection | `pbxSnapshot` builds a snapshot for a web request | One periodic backend collector per process; all browsers read its cache; stale and disconnected status shown explicitly |
| Client stack | Shipped assets include jQuery 1.8.3, Ember 1.5.1 and Handlebars 1.3.0 | No JavaScript framework, package manager or external CDN at runtime; locally served font |
| Appearance | Existing Issabel templates and a standalone view | Independent ABRIN layout, supplied logo, Vazirmatn, dark/light modes, responsive navigation |
| Installation | Native Issabel module and Apache route installation | Separate application service; Asterisk and web-server configuration changes are manual and documented |

The absence of a local check is **not proof** that native Issabel does not enforce it elsewhere. Native controller behavior and effective AMI permissions must be tested on the real deployment.

## Licensing and attribution

Inspected reference PHP files contain PaloSanto GPLv2 notices. ABRIN does **not** copy or rebrand those files, the templates, bundled scripts, icons, proprietary fonts or webphone. It implements the requested functions independently using documented AMI actions. Hamed Koohfallah / VoIPIran are credited here for the useful reference project and inspiration. ABRIN's own code is MIT; Vazirmatn is distributed under its separate OFL; the supplied ABRIN logo remains a trademark/brand asset.

## Scope and limits

This release is **0.1.0rc1**, not a claim of superior security in every deployment. ABRIN accounts do not yet offer Issabel SSO or MFA, unlike an Issabel deployment with native 2FA. Deploy behind an organization's VPN or an MFA-enabled identity proxy for sensitive environments. There is no CDR historical reporting, webphone, call recording, supervisor listening, queue reset/pause, conferencing control or HA in this release. These capabilities are not represented by fake buttons or simulated production data.

Implemented controls: click-to-call using the user's own extension, blind transfer, and hangup. All are disabled by default, disabled in public demo mode, and restricted to an explicit inventory and a dedicated internal-only dialplan context.

## Sources

- [Inspected front controller](https://github.com/voipiran/voiz-issabel-monitoring/blob/7acc6c117ef06ce1cbe8f61776ae167c83b060b5/control_panel/index.php)
- [Inspected authentication integration](https://github.com/voipiran/voiz-issabel-monitoring/blob/7acc6c117ef06ce1cbe8f61776ae167c83b060b5/control_panel/standalone.php)
- [Inspected call/layout helpers](https://github.com/voipiran/voiz-issabel-monitoring/blob/7acc6c117ef06ce1cbe8f61776ae167c83b060b5/control_panel/libs/paloControlPanelUtils.class.php)
- [Inspected installer](https://github.com/voipiran/voiz-issabel-monitoring/blob/7acc6c117ef06ce1cbe8f61776ae167c83b060b5/install2.sh)
- [Asterisk AMI specification](https://docs.asterisk.org/Configuration/Interfaces/Asterisk-Manager-Interface-AMI/AMI-v2-Specification/)
- [CoreShowChannels](https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/CoreShowChannels/)
- [PJSIPShowEndpoints](https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/PJSIPShowEndpoints/)
- [BlindTransfer](https://docs.asterisk.org/Latest_API/API_Documentation/AMI_Actions/BlindTransfer/)
