#!/usr/bin/env bash
set -euo pipefail

if [[ ${EUID} -ne 0 ]]; then
  echo "Run install.sh as root." >&2
  exit 1
fi

APP_DIR=/opt/routeros_fleet_runner
ENV_DIR=/etc/routeros-fleet-runner
ENV_FILE="${ENV_DIR}/routeros-fleet-runner.env"
SERVICE_USER=routeros-fleet

if [[ ! -f "${APP_DIR}/pyproject.toml" ]]; then
  echo "Expected application source at ${APP_DIR}." >&2
  exit 1
fi

apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3.12 python3.12-venv python3-dev build-essential default-libmysqlclient-dev \
  mariadb-client apache2
a2enmod proxy proxy_http headers ssl

id "${SERVICE_USER}" >/dev/null 2>&1 || useradd --system --home "${APP_DIR}" --shell /usr/sbin/nologin "${SERVICE_USER}"
install -d -m 0750 -o root -g "${SERVICE_USER}" "${ENV_DIR}"
install -d -m 0750 -o "${SERVICE_USER}" -g "${SERVICE_USER}" /var/log/routeros-fleet-runner
install -d -m 0750 -o root -g root /var/backups/routeros-fleet-runner

if [[ ! -f "${ENV_FILE}" ]]; then
  fleet_password="$(openssl rand -hex 24)"
  secret_key="$(openssl rand -hex 48)"
  inventory_url="${INVENTORY_DATABASE_URL:-mysql+pymysql://inventory_readonly:CHANGE_ME@127.0.0.1/routerdb?charset=utf8mb4}"
  install -m 0640 -o root -g "${SERVICE_USER}" /dev/null "${ENV_FILE}"
  {
    echo "SECRET_KEY=${secret_key}"
    echo "FLEET_DB_HOST=127.0.0.1"
    echo "FLEET_DB_PORT=3306"
    echo "FLEET_DB_NAME=routeros_fleet_runner"
    echo "FLEET_DB_USER=routeros_fleet"
    echo "FLEET_DB_PASSWORD=${fleet_password}"
    echo "FLEET_DATABASE_URL=mysql+pymysql://routeros_fleet:${fleet_password}@127.0.0.1/routeros_fleet_runner?charset=utf8mb4"
    echo "INVENTORY_DATABASE_URL=${inventory_url}"
    echo "INVENTORY_TABLE=hostlist"
    echo "INVENTORY_ID_COLUMN=id"
    echo "INVENTORY_OWNER_COLUMN=owner"
    echo "INVENTORY_HOSTNAME_COLUMN=hostname"
    echo "INVENTORY_IP_COLUMN=ip_address"
    echo "INVENTORY_USERNAME_COLUMN=username"
    echo "INVENTORY_PASSWORD_COLUMN=password"
    echo "WORKER_POLL_SECONDS=2"
    echo "WORKER_STALE_SECONDS=900"
    echo "SSH_HOST_KEY_POLICY=reject"
    echo "LOG_LEVEL=INFO"
    echo "LOG_DIR=/var/log/routeros-fleet-runner"
    echo "SESSION_COOKIE_SECURE=true"
    echo "APPLICATION_ROOT=/fleetrunner"
    echo "TRUSTED_HOSTS="
  } >> "${ENV_FILE}"

  mariadb <<SQL
CREATE DATABASE IF NOT EXISTS routeros_fleet_runner CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'routeros_fleet'@'127.0.0.1' IDENTIFIED BY '${fleet_password}';
ALTER USER 'routeros_fleet'@'127.0.0.1' IDENTIFIED BY '${fleet_password}';
GRANT ALL PRIVILEGES ON routeros_fleet_runner.* TO 'routeros_fleet'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
  echo "Created ${ENV_FILE}. Set INVENTORY_DATABASE_URL and TRUSTED_HOSTS before production use."
fi

python3.12 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/pip" install --upgrade pip
"${APP_DIR}/.venv/bin/pip" install -r "${APP_DIR}/requirements.txt"
set -a
source "${ENV_FILE}"
set +a
cd "${APP_DIR}"
"${APP_DIR}/.venv/bin/alembic" upgrade head

install -m 0644 systemd/routeros-fleet-runner.service /etc/systemd/system/
install -m 0644 systemd/routeros-fleet-runner-worker.service /etc/systemd/system/
APACHE_SITE=/etc/apache2/sites-available/routeros-fleet-runner.conf
if [[ ! -e "${APACHE_SITE}" ]]; then
  install -m 0644 apache/routeros-fleet-runner.conf "${APACHE_SITE}"
else
  echo "Preserving existing Apache site configuration at ${APACHE_SITE}."
fi
systemctl daemon-reload
systemctl enable routeros-fleet-runner.service routeros-fleet-runner-worker.service

if grep -Eq 'fleet-runner\.example\.invalid|REPLACE_WITH_' "${APACHE_SITE}"; then
  echo "Apache site contains placeholders and was not enabled."
else
  apache2ctl configtest
  a2ensite routeros-fleet-runner.conf
  if apache2ctl configtest; then
    systemctl reload apache2
    echo "Enabled and loaded the validated Fleet Runner Apache site."
  else
    a2dissite routeros-fleet-runner.conf
    echo "Apache validation failed; the Fleet Runner site was disabled again." >&2
    exit 1
  fi
fi

echo "Installation complete."
echo "Next: edit ${ENV_FILE} and replace the placeholders in ${APACHE_SITE}."
echo "Create an operator:"
echo "  sudo -u ${SERVICE_USER} ${APP_DIR}/.venv/bin/python ${APP_DIR}/scripts/manage.py create-user admin"
echo "If the site still contains placeholders, enable it after editing:"
echo "  apache2ctl configtest"
echo "  a2ensite routeros-fleet-runner.conf"
echo "  apache2ctl configtest && systemctl reload apache2"
echo "No existing Apache sites were disabled or changed."
