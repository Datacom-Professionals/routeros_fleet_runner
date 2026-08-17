"""Read-only access to the existing router inventory."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from sqlalchemy import MetaData, Table, create_engine, select
from sqlalchemy.engine import Engine

IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


@dataclass(frozen=True)
class Router:
    """Non-secret inventory details safe for display and snapshots."""

    id: str
    owner: str
    hostname: str
    ip: str
    username: str


@dataclass(frozen=True)
class RouterCredentials:
    """Ephemeral connection data; never persist or log this object."""

    id: str
    hostname: str
    ip: str
    username: str
    password: str


class InventoryRepository:
    """Repository that issues SELECT statements only against hostlist."""

    def __init__(self, database_url: str, table_name: str, columns: dict[str, str]) -> None:
        for identifier in (table_name, *columns.values()):
            if not IDENTIFIER.fullmatch(identifier):
                raise ValueError(f"Unsafe SQL identifier: {identifier!r}")
        self.engine: Engine = create_engine(database_url, pool_pre_ping=True, pool_recycle=300)
        self.table_name = table_name
        self.columns = columns
        self._table: Table | None = None

    @property
    def table(self) -> Table:
        if self._table is None:
            self._table = Table(
                self.table_name, MetaData(), autoload_with=self.engine
            )
        return self._table

    def list_routers(self) -> list[Router]:
        c = self.columns
        stmt = select(
            self.table.c[c["id"]],
            self.table.c[c["owner"]],
            self.table.c[c["hostname"]],
            self.table.c[c["ip"]],
            self.table.c[c["username"]],
        ).order_by(self.table.c[c["owner"]], self.table.c[c["hostname"]])
        with self.engine.connect() as connection:
            return [self._public(row) for row in connection.execute(stmt).mappings()]

    def get_routers(self, router_ids: Iterable[str]) -> list[Router]:
        ids = list(dict.fromkeys(str(item) for item in router_ids))
        if not ids:
            return []
        c = self.columns
        stmt = select(
            self.table.c[c["id"]],
            self.table.c[c["owner"]],
            self.table.c[c["hostname"]],
            self.table.c[c["ip"]],
            self.table.c[c["username"]],
        ).where(self.table.c[c["id"]].in_(ids))
        with self.engine.connect() as connection:
            return [self._public(row) for row in connection.execute(stmt).mappings()]

    def get_credentials(self, router_id: str) -> RouterCredentials | None:
        """Fetch credentials immediately before SSH connection."""
        c = self.columns
        stmt = select(
            self.table.c[c["id"]],
            self.table.c[c["hostname"]],
            self.table.c[c["ip"]],
            self.table.c[c["username"]],
            self.table.c[c["password"]],
        ).where(self.table.c[c["id"]] == router_id)
        with self.engine.connect() as connection:
            row = connection.execute(stmt).mappings().one_or_none()
        if row is None:
            return None
        return RouterCredentials(
            id=str(row[c["id"]]),
            hostname=str(row[c["hostname"]]),
            ip=str(row[c["ip"]]),
            username=str(row[c["username"]]),
            password=str(row[c["password"]]),
        )

    def _public(self, row: dict[str, Any]) -> Router:
        c = self.columns
        return Router(
            id=str(row[c["id"]]),
            owner=str(row[c["owner"]] or ""),
            hostname=str(row[c["hostname"]]),
            ip=str(row[c["ip"]]),
            username=str(row[c["username"]]),
        )
