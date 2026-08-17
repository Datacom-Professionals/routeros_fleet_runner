# systemd

The web and worker are separate units and both use
`Restart=on-failure`. Sandboxing enables a private temporary directory,
read-only system filesystem, no home access, and a narrow log write path.
The web unit binds Gunicorn to `127.0.0.1:8085` for Apache to proxy; do not
change this to a wildcard or public address.

```bash
sudo systemctl status routeros-fleet-runner
sudo systemctl status routeros-fleet-runner-worker
sudo journalctl -u routeros-fleet-runner-worker --since today
```

Stop the worker before planned database maintenance. SIGTERM stops polling;
currently executing router tasks finish within their configured SSH timeout.
The stale-job recovery path handles an unclean worker termination.
