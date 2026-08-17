# Troubleshooting

Check the complete path in order:

```bash
sudo systemctl status mariadb apache2 routeros-fleet-runner routeros-fleet-runner-worker
sudo journalctl -u routeros-fleet-runner -n 100
sudo journalctl -u routeros-fleet-runner-worker -n 100
sudo journalctl -u apache2 -n 100
sudo apache2ctl configtest
sudo apache2ctl -S
```

Fleet Runner's Apache request logs are:

- `/var/log/apache2/routeros-fleet-runner-access.log`
- `/var/log/apache2/routeros-fleet-runner-error.log`

A 503 response at `/fleetrunner/` normally means Apache cannot connect to Gunicorn. Confirm the
web service is running and listening only on loopback:

```bash
sudo ss -ltnp | grep '127.0.0.1:8085'
curl --fail --header 'Host: your.fleet.example' http://127.0.0.1:8085/login
```

If a job stays pending, check `routeros-fleet-runner-worker.service` separately
from the web service. A running web service can queue jobs even when the worker
is stopped or crash-looping.

If HTTPS configuration fails, verify that both configured certificate paths are
readable, `ssl` is enabled, and `apache2ctl configtest` succeeds before reload.

Test migrations with the protected service environment loaded:

```bash
sudo bash -c 'set -a; source /etc/routeros-fleet-runner/routeros-fleet-runner.env; \
  cd /opt/routeros_fleet_runner; .venv/bin/alembic current'
```

Do not test inventory credentials on a shared command line because process
arguments and shell history may expose them. Do not manually change running
target statuses unless a backup exists and the recovery behavior is understood.
