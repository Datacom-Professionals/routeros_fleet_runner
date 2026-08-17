#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run update.sh as root." >&2
  exit 1
fi

APP_DIR=/opt/routeros_fleet_runner
ENV_FILE=/etc/routeros-fleet-runner/routeros-fleet-runner.env

cd "${APP_DIR}"
git pull --ff-only
"${APP_DIR}/.venv/bin/pip" install -r requirements.txt
set -a
source "${ENV_FILE}"
set +a
"${APP_DIR}/.venv/bin/alembic" upgrade head
install -m 0644 systemd/routeros-fleet-runner.service /etc/systemd/system/
install -m 0644 systemd/routeros-fleet-runner-worker.service /etc/systemd/system/
systemctl daemon-reload
apache2ctl configtest
systemctl restart routeros-fleet-runner-worker.service routeros-fleet-runner.service
systemctl reload apache2
echo "Update complete."
