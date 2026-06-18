from __future__ import annotations

import sqlite3
from pathlib import Path

from proxy_mart.domain.entities import ReleaseNoteRecord


class ReleaseRepository:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path

    def version_exists(self, version: str) -> bool:
        if not self.db_path.exists():
            return False
        with sqlite3.connect(self.db_path) as connection:
            table_cursor = connection.execute(
                "select 1 from sqlite_master where type = 'table' and name = 'release_notes'"
            )
            if table_cursor.fetchone() is None:
                return False
            cursor = connection.execute("select 1 from release_notes where dist_version = ?", (version,))
            return cursor.fetchone() is not None

    def insert(self, record: ReleaseNoteRecord, overwrite: bool = False) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.db_path) as connection:
            self._ensure_schema(connection)
            cursor = connection.execute(
                "select 1 from release_notes where dist_version = ?",
                (record.dist_version,),
            )
            if cursor.fetchone() is not None:
                if not overwrite:
                    raise ValueError(f"Версия `{record.dist_version}` уже есть в release_notes_db/develops.db.")
                connection.execute("delete from release_notes where dist_version = ?", (record.dist_version,))
            connection.execute(
                """
                insert into release_notes (dist_version, dev_label, dev_comment, author, created_at)
                values (?, ?, ?, ?, ?)
                """,
                (record.dist_version, record.dev_label, record.dev_comment, record.author, record.created_at),
            )

    @staticmethod
    def _ensure_schema(connection: sqlite3.Connection) -> None:
        connection.execute(
            """
            create table if not exists release_notes (
                dist_version text,
                dev_label text,
                dev_comment text,
                author text,
                created_at text
            )
            """
        )

