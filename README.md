# RouterOS Fleet Runner

RouterOS Fleet Runner is a production-oriented web application for executing
RouterOS scripts over SSH across large MikroTik fleets. It separates the web
request lifecycle from durable background execution, keeps credentials in the
existing inventory database, and preserves a complete per-router audit trail.

## Features

- Searchable, multi-router selection with owner, hostname, and IP filters
- Verbatim RouterOS script submission with execution confirmation
- Configurable concurrency and SSH timeout
- Independent worker service; browser closure never interrupts execution
- Live job/target status updates
- Full output, sanitized errors, duration, and immutable retry history
- Consolidated, searchable job responses with safe prompt/echo cleaning and text export
- Failed and explicitly selected retry workflows
- Authenticated UI, CSRF protection, secure-cookie support, and login throttling
- Administrator-only user creation, password reset, roles, and account disabling
- Read-only `routerdb.hostlist` integration with just-in-time credential reads
- Structured rotating application, worker, and error logs
- Alembic migrations, systemd services, Apache reverse proxy, backup/update tools

## Architecture

```text
Browser → Apache/TLS `/fleetrunner/` → Gunicorn/Flask → Fleet Runner database
                                      ↘ read-only routerdb.hostlist

systemd worker → claim queued job → bounded thread pool → SSHTransport → routers
       ↘ heartbeat/status/output/attempt history → Fleet Runner database
```

The web process only validates and queues work. A database claim guarded by
row locking ensures a job is owned by one worker. The worker fetches each
password directly from `hostlist` immediately before connecting and discards
it after disconnecting. Passwords are absent from Fleet Runner models.

Primary modules:

- `app/`: application factory, authenticated routes, services, templates
- `models/`: Fleet Runner audit and execution entities
- `database/`: SELECT-only inventory repository
- `transports/`: abstract transport interface and Paramiko SSH implementation
- `worker/`: durable job claimant, concurrency, recovery, state transitions
- `migrations/`: versioned schema

See [Architecture](docs/ARCHITECTURE.md) and [Security](docs/SECURITY.md).

## Installation

Ubuntu 24.04 with Python 3.12, Apache 2.4, and reachable MariaDB/MySQL is expected.
The local MariaDB administrative socket must be available if `install.sh` is
to create the Fleet Runner database automatically.

```bash
sudo ./install.sh
sudoedit /etc/routeros-fleet-runner/routeros-fleet-runner.env
sudoedit /etc/apache2/sites-available/routeros-fleet-runner.conf
sudo -u routeros-fleet .venv/bin/python scripts/manage.py create-user admin
sudo a2ensite routeros-fleet-runner.conf
sudo apache2ctl configtest
sudo systemctl reload apache2
sudo systemctl start routeros-fleet-runner routeros-fleet-runner-worker
```

Create a dedicated inventory account with `SELECT` only on the required
`routerdb.hostlist` columns. Never reuse an administrative database account.
Full steps are in [Installation](docs/INSTALL.md).

## Configuration

All runtime configuration comes from the protected systemd environment file.
Start from [.env.example](.env.example). Required values are:

- `SECRET_KEY`: long random application secret
- `FLEET_DATABASE_URL`: SQLAlchemy URL for the dedicated writable database
- `INVENTORY_DATABASE_URL`: SQLAlchemy URL for a read-only inventory user
- `INVENTORY_*_COLUMN`: mappings for the existing `hostlist` schema
- `TRUSTED_HOSTS`: comma-separated public host names
- `SSH_HOST_KEY_POLICY`: `reject` (recommended) or controlled-bootstrap `auto_add`
- `APPLICATION_ROOT`: public proxy path, normally `/fleetrunner`

`hostlist` is reflected rather than migrated and is never written. A schema
whose IP or ID column uses another name only needs configuration changes.

## Operations

```bash
sudo systemctl status routeros-fleet-runner routeros-fleet-runner-worker
sudo journalctl -u routeros-fleet-runner-worker -n 100
sudo ./backup.sh
sudo ./update.sh
```

`update.sh` performs a fast-forward-only source update, installs locked
dependencies, applies migrations, validates Apache, restarts both Fleet Runner
services, and reloads Apache only after successful validation.
Take and verify a backup before every update.

## Screenshots

Screenshots are intentionally not committed with generated or sample customer
data. Capture sanitized images of:

1. Fleet overview
2. Searchable router selection and script editor
3. Live job progress
4. Complete per-router terminal session
5. Consolidated all-router response review

Place future assets in `docs/screenshots/` and reference them here.

## Troubleshooting

- A job remains pending: verify the worker is active and can reach the Fleet DB.
- A worker fails on MariaDB 10.5: upgrade to the current code, which uses a
  portable transactional claim lock.
- Inventory fails to load: verify column mappings and `SELECT` grants.
- Authentication fails on every router: confirm the inventory account returns
  current router credentials; Fleet Runner intentionally has no credential cache.
- A running job was interrupted: after `WORKER_STALE_SECONDS`, a new worker
  returns connecting/running targets to pending and preserves earlier attempts.
- Apache returns 503: verify Gunicorn is listening on `127.0.0.1:8085`.

See [Troubleshooting](docs/TROUBLESHOOTING.md) for commands and recovery notes.

## Development

```bash
python3.12 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
pytest
python -m compileall app worker transports database models
```

Tests use SQLite and test doubles; no router is contacted. Follow
[CONTRIBUTING.md](CONTRIBUTING.md) and `AGENTS.md`. Alembic migrations are
mandatory for every schema change.

## Future roadmap

- Router online-state probes and dashboard availability metrics
- RouterOS API transport implementing the existing transport contract
- Role-based access control and external identity providers
- Scheduled jobs, approval workflows, job cancellation, and maintenance windows
- Distributed worker capacity and queue partitioning
- Exportable audit reports and external observability integrations
