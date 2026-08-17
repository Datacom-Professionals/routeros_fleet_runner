# Installation

## Prerequisites

- Ubuntu 24.04
- Python 3.12
- MariaDB 10.6+ or MySQL 8+
- Apache 2.4 and a valid TLS certificate
- Network reachability from the worker to router TCP/22
- An existing `routerdb.hostlist`

Create a least-privilege inventory account, adjusting column names if needed:

```sql
CREATE USER 'inventory_readonly'@'127.0.0.1' IDENTIFIED BY 'strong-password';
GRANT SELECT (id, owner, hostname, ip_address, username, password)
  ON routerdb.hostlist TO 'inventory_readonly'@'127.0.0.1';
```

Run `sudo ./install.sh`. It installs operating-system dependencies, creates the
service account, virtual environment, Fleet Runner database, environment file,
migrations, systemd units, required Apache modules, and the Apache site
template. It does not enable the site or start the Fleet Runner services because
inventory credentials, host name, and certificate paths require review.

Edit `/etc/routeros-fleet-runner/routeros-fleet-runner.env`. URL-encode special
characters in SQLAlchemy database URLs. Set a non-empty `TRUSTED_HOSTS`.

Edit `/etc/apache2/sites-available/routeros-fleet-runner.conf` and replace the
marked `ServerName`, redirect destination, certificate, and private-key
placeholders. The installer preserves all unrelated enabled sites. Validate
before enabling and again before reloading:

```bash
sudo a2enmod proxy proxy_http headers ssl
sudo apache2ctl configtest
sudo a2ensite routeros-fleet-runner.conf
sudo apache2ctl configtest
sudo systemctl reload apache2
sudo systemctl daemon-reload
sudo systemctl start routeros-fleet-runner routeros-fleet-runner-worker
```

Create the first operator interactively:

```bash
sudo -u routeros-fleet /opt/routeros_fleet_runner/.venv/bin/python \
  /opt/routeros_fleet_runner/scripts/manage.py create-user admin
```

Do not expose port 8085. Gunicorn must remain bound to `127.0.0.1:8085`.
Permit HTTPS to Apache and SSH from only the worker host to managed routers
where network policy supports it. See [Apache](APACHE.md).

Set `APPLICATION_ROOT=/fleetrunner` when using the supplied path proxy.
