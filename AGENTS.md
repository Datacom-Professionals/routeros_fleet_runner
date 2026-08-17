# AGENTS.md

# Sysadmin Email Reporter - AI Development Guide

This repository contains production software used by Datacom Professionals to collect, parse, store, and report on sysadmin email alerts.

Reliability and reporting accuracy are more important than elegance or cleverness.

---

# Project Overview

Current implementation:

- Python
- Flask
- MariaDB / MySQL
- Gmail IMAP
- Apache reverse proxy
- systemd deployment
- Git/GitHub

Current purpose:

- Collect relevant sysadmin emails.
- Parse alert/report content.
- Store normalized data in MariaDB.
- Present reports through a Flask web interface.

---

# Development Philosophy

When modifying this project:

- Preserve existing behavior unless explicitly instructed otherwise.
- Make the smallest possible change.
- Prefer reliability and readable code over cleverness.
- Do not refactor unrelated code.
- Do not make cosmetic changes unless requested.
- Keep commits focused on a single objective.
- Preserve report meanings and output structure unless explicitly requested.

Assume report output may be used for customer-facing or operational decisions.

---

# Investigation Before Modification

Before changing code:

1. Determine the actual root cause.
2. Determine whether the issue originates in:
   - this repository
   - Python dependencies
   - MariaDB/MySQL
   - Gmail/IMAP
   - Apache/systemd
   - the operating system
   - an external service

3. If the problem is outside this repository, explain why before making changes.
4. If no repository change is appropriate, do not modify the code.

---

# Configuration and Secrets

Never embed credentials in source code.

Production configuration belongs in:

config.py

The repository contains:

config.example.py

Never commit:

config.py

Never expose:

- passwords
- Gmail app passwords
- database passwords
- API keys
- SSH keys
- production-only secrets

---

# Logging and Reports

Logging is important.

Do not remove existing logging.

Do not change report formats or field meanings unless explicitly requested.

If new functionality is added, include useful logging that follows the existing style.

---

# Git Workflow

Never automatically:

- commit
- tag
- push

After making changes:

1. Explain the root cause.
2. Explain why the proposed solution is correct.
3. Summarize the files changed.
4. Show the complete git diff.
5. Wait for user approval before committing.

---

# Documentation

If functionality changes, update:

- README.md
- CHANGELOG.md

If deployment changes, update:

- docs/INSTALL.md
- docs/APACHE.md
- docs/SYSTEMD.md

If future plans change, update:

- ROADMAP.md

---

# Testing

Before recommending a commit, suggest appropriate validation.

Examples:

- python -m py_compile app.py collector.py db.py mail_utils.py parser.py reports.py reparse_emails.py
- python app.py --version
- systemctl status sysadmin-email-reporter
- journalctl -u sysadmin-email-reporter -n 50
- apachectl configtest
- Run a representative collector pass
- Verify web UI through Apache proxy

Do not assume code is correct simply because it compiles.
