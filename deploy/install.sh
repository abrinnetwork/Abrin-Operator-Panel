#!/usr/bin/env bash
# New installations only. Review this script; it does not modify Asterisk or Apache.
set -euo pipefail
if [[ ${EUID} -ne 0 ]]; then
    echo 'Run as root on the dedicated application host.' >&2
    exit 1
fi
source_dir="$(cd -- "$(dirname -- "$0")/.." && pwd)"
app_dir=/opt/abrin-operator-panel
python_bin="${ABRIN_PYTHON:-python3}"
"$python_bin" -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ is required"'
if [[ -e "$app_dir/app" ]]; then
    echo 'Existing installation found. Use the documented backup and upgrade process.' >&2
    exit 1
fi
command -v systemctl >/dev/null
command -v useradd >/dev/null
getent passwd abrin-panel >/dev/null || useradd --system --home-dir /var/lib/abrin-panel --shell /usr/sbin/nologin abrin-panel
install -d -m 0755 "$app_dir/app"
install -d -o abrin-panel -g abrin-panel -m 0700 /var/lib/abrin-panel
install -d -o root -g abrin-panel -m 0750 /etc/abrin-panel
cp -a "$source_dir/abrin_panel" "$app_dir/app/"
cp "$source_dir/requirements.txt" "$app_dir/app/"
"$python_bin" -m venv "$app_dir/venv"
"$app_dir/venv/bin/python" -m pip install -r "$app_dir/app/requirements.txt"
chown -R root:root "$app_dir"
chmod -R go-w "$app_dir"
if [[ ! -e /etc/abrin-panel/panel.env ]]; then
    install -o root -g abrin-panel -m 0640 "$source_dir/deploy/panel.env.example" /etc/abrin-panel/panel.env
fi
if [[ ! -e /etc/abrin-panel/inventory.json ]]; then
    install -o root -g abrin-panel -m 0640 "$source_dir/deploy/inventory.example.json" /etc/abrin-panel/inventory.json
fi
install -m 0644 "$source_dir/deploy/abrin-panel.service" /etc/systemd/system/abrin-panel.service
systemctl daemon-reload
cat <<'TEXT'
Installed, not started. Next:
  1. Edit /etc/abrin-panel/panel.env and inventory.json.
  2. Configure a separate restricted AMI account and verified TLS for a remote PBX.
  3. Create an administrator:
     runuser -u abrin-panel -- sh -c 'cd /opt/abrin-operator-panel/app && /opt/abrin-operator-panel/venv/bin/python -m abrin_panel --database /var/lib/abrin-panel/abrin.sqlite3 create-user admin --role admin --extension 201'
  4. Set up a dedicated HTTPS reverse proxy. See docs/INSTALL.fa.md.
  5. systemctl enable --now abrin-panel
TEXT
