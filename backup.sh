#!/usr/bin/env bash
set -euo pipefail

ENV_FILE=/etc/routeros-fleet-runner/routeros-fleet-runner.env
BACKUP_DIR=/var/backups/routeros-fleet-runner

if [[ ! -r "${ENV_FILE}" ]]; then
  echo "Cannot read ${ENV_FILE}." >&2
  exit 1
fi
set -a
source "${ENV_FILE}"
set +a

install -d -m 0750 "${BACKUP_DIR}"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
option_file="$(mktemp)"
trap 'rm -f "${option_file}"' EXIT
chmod 0600 "${option_file}"
{
  echo "[client]"
  echo "host=${FLEET_DB_HOST}"
  echo "port=${FLEET_DB_PORT}"
  echo "user=${FLEET_DB_USER}"
  echo "password=${FLEET_DB_PASSWORD}"
} > "${option_file}"

mariadb-dump --defaults-extra-file="${option_file}" \
  --single-transaction --routines --triggers "${FLEET_DB_NAME}" |
  gzip -9 > "${BACKUP_DIR}/fleet-runner-${timestamp}.sql.gz"
apache_site=/etc/apache2/sites-available/routeros-fleet-runner.conf
if [[ -r "${apache_site}" ]]; then
  gzip -9 -c "${apache_site}" > "${BACKUP_DIR}/apache-site-${timestamp}.conf.gz"
else
  echo "Warning: ${apache_site} is not readable; database backup is still complete." >&2
fi
find "${BACKUP_DIR}" -type f -name 'fleet-runner-*.sql.gz' -mtime +30 -delete
find "${BACKUP_DIR}" -type f -name 'apache-site-*.conf.gz' -mtime +30 -delete
echo "Backup created: ${BACKUP_DIR}/fleet-runner-${timestamp}.sql.gz"
