"""SQLite adapter for local personal facts and notes."""

from pathlib import Path
import sqlite3
from contextlib import contextmanager
from collections.abc import Iterator

from backend.modules.personal_memory.domain.facts import MemoryField, PersonalNote


class SQLitePersonalMemoryRepository:
    """Persist only supported personal facts and short notes in a local database."""

    def __init__(self, path: Path) -> None:
        self._path = path.expanduser()
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def get_fact(self, field: MemoryField) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT value FROM personal_facts WHERE field = ?", (field.value,)
            ).fetchone()
        return row[0] if row else None

    def save_fact(self, field: MemoryField, value: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO personal_facts (field, value) VALUES (?, ?) "
                "ON CONFLICT(field) DO UPDATE SET value = excluded.value",
                (field.value, value),
            )

    def forget_fact(self, field: MemoryField) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM personal_facts WHERE field = ?", (field.value,))
        return cursor.rowcount > 0

    def add_note(self, note: PersonalNote) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT OR IGNORE INTO personal_notes (text) VALUES (?)", (note.text,)
            )
        return cursor.rowcount > 0

    def latest_notes(self, limit: int = 3) -> list[str]:
        safe_limit = max(0, min(limit, 3))
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT text FROM personal_notes ORDER BY id DESC LIMIT ?", (safe_limit,)
            ).fetchall()
        return [row[0] for row in rows]

    def delete_note(self, text: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM personal_notes WHERE text = ?", (text,))
        return cursor.rowcount > 0

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self._path, timeout=5)
        connection.execute("PRAGMA busy_timeout = 5000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS personal_facts ("
                "field TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS personal_notes ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL UNIQUE)"
            )
