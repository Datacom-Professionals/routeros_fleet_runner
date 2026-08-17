# Architecture

```text
Browser → Apache/TLS /fleetrunner/ → Gunicorn/Flask on 127.0.0.1:8085
                                  ↓
                      Fleet Runner database

systemd worker → RouterTransport → managed routers
```

Flask is an authenticated control plane. Job submission creates a `jobs` row
and one `job_targets` row per selected inventory ID in a single transaction.
No request handler opens SSH.

The worker polls the Fleet Runner database and claims one pending job using
`SELECT ... FOR UPDATE SKIP LOCKED`. It executes bounded batches with a thread
pool, using a separate Flask application context/database session per thread.
Heartbeats permit another worker to recover abandoned connecting/running
targets after a configured stale interval.

Each attempt is append-only in `target_attempts`. The target row contains the
latest terminal session for efficient display. Retry resets execution state but
does not erase an earlier attempt.

`InventoryRepository` reflects the existing table and exposes no update method.
Public router fields are snapshotted for historical meaning. The password is
returned only by `get_credentials()` just before connection and is never
assigned to a persistence entity.

`RouterTransport` defines `connect`, `execute`, and `disconnect`.
`SSHTransport` is the initial implementation; API support can be added without
changing routes, jobs, or audit models.

The SSH transport requests RouterOS line-oriented console mode using the
documented `+ct` login options. Logical script newlines are submitted as
terminal Enter, and a unique `:put` marker provides deterministic completion
without depending on screen redraw sequences.

Apache 2.4 is the only public HTTP service. It preserves the original Host
header and supplies the forwarded client, protocol, host, and `/fleetrunner`
prefix headers. Gunicorn is deliberately loopback-only and is never exposed
directly.
