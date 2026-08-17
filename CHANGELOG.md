# Changelog

All notable changes follow [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

## [1.1.0] - 2026-08-17

### Added

- Continuous consolidated per-job response review with conservative RouterOS
  prompt cleaning, copy, UTF-8 text download, and print-friendly styling.

### Fixed

- Initial shell prompt detection on older RouterOS releases that emit terminal
  cursor controls after the visible prompt.

## [1.0.0] - 2026-07-29

### Added

- Authenticated Flask application with fleet dashboard and searchable router selection.
- Administrator-only user management.
- Durable database-backed jobs, targets, terminal sessions, and retry attempts.
- Separate concurrent worker using a transport abstraction and Paramiko interactive SSH.
- Alembic schema, systemd units, Apache TLS-ready configuration, and lifecycle scripts.
- Unit tests and operator/developer documentation.

### Fixed

- Portable MariaDB 10.5 worker job claiming.
- Reverse-proxy prefix support for `/fleetrunner/`.
- RouterOS console initialization, line submission, and deterministic SSH completion detection.
