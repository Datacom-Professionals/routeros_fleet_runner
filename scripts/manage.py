#!/usr/bin/env python3
"""Administrative command-line utility."""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

from dotenv import load_dotenv

# Allow this administrative script to run by absolute path from any directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Administrative invocations do not inherit systemd's EnvironmentFile.
load_dotenv("/etc/routeros-fleet-runner/routeros-fleet-runner.env", override=False)

from app import create_app
from app.extensions import db
from models import User


def create_user(username: str) -> None:
    app = create_app()
    with app.app_context():
        if User.query.filter_by(username=username).first():
            raise SystemExit("User already exists")
        password = getpass.getpass("Password: ")
        confirmation = getpass.getpass("Confirm password: ")
        if not password:
            raise SystemExit("Password cannot be empty")
        if password != confirmation:
            raise SystemExit("Passwords do not match")
        user = User(username=username)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        print(f"Created user {username}")


def main() -> None:
    parser = argparse.ArgumentParser()
    subcommands = parser.add_subparsers(dest="command", required=True)
    command = subcommands.add_parser("create-user")
    command.add_argument("username")
    args = parser.parse_args()
    if args.command == "create-user":
        create_user(args.username)


if __name__ == "__main__":
    main()
