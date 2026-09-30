"""Small SQLite catalog and contained filesystem paths. No scientific decisions."""

from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3


class StorageError(ValueError):
    """An expected workspace/catalog failure with a safe user-facing message."""


class Catalog:
    def __init__(self, workspace: Path):
        self.root = Path(workspace).absolute()

    def path(self, *parts: str) -> Path:
        target = self.root.joinpath(*parts)
        # Reject traversal, symlinks and Windows junctions, including the root.
        if any(part in {".", ".."} or "/" in part or "\\" in part or ":" in part for part in parts):
            raise StorageError("Unsafe managed path.")
        if not target.resolve().is_relative_to(self.root.resolve()):
            raise StorageError("Managed path escapes the workspace.")
        current = target
        while True:
            if current.is_symlink() or (current.exists() and current.resolve() != current.absolute()):
                raise StorageError("Managed paths must not contain links or junctions.")
            if current == self.root:
                break
            current = current.parent
        return target

    @contextmanager
    def connection(self, *, write=False):
        path = self.path("catalog.sqlite3")
        if not write and not path.exists():
            yield None
            return
        if write:
            self.root.mkdir(parents=True, exist_ok=True)
        connection = None
        try:
            connection = sqlite3.connect(path if write else path.as_uri() + "?mode=ro", uri=not write)
            connection.execute("PRAGMA foreign_keys=ON")
            schema_version = connection.execute("PRAGMA user_version").fetchone()[0]
            if schema_version not in {0, 1}:
                raise StorageError("Unsupported catalog schema version.")
            if schema_version == 0 and write:
                connection.executescript("""
                    BEGIN IMMEDIATE;
                    CREATE TABLE recordings (
                        id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, document TEXT NOT NULL
                    );
                    CREATE TABLE dataset_versions (
                        id TEXT PRIMARY KEY, document TEXT NOT NULL
                    );
                    CREATE TABLE version_recordings (
                        version_id TEXT NOT NULL REFERENCES dataset_versions(id),
                        recording_id TEXT NOT NULL REFERENCES recordings(id),
                        PRIMARY KEY (version_id, recording_id)
                    );
                    PRAGMA user_version=1;
                    COMMIT;
                """)
            yield connection
            if write:
                connection.commit()
        except BaseException as exc:
            if connection is not None:
                connection.rollback()
            # SQLite syntax/constraint/programming errors remain defects, not
            # ordinary storage failures. Extended codes share the low-byte base.
            code = getattr(exc, "sqlite_errorcode", 0) & 0xff
            if isinstance(exc, sqlite3.Error) and code in {
                sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_READONLY,
                sqlite3.SQLITE_CANTOPEN, sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR,
                sqlite3.SQLITE_NOTADB, sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_PERM,
            }:
                raise StorageError("Could not access the catalog. Check its integrity, permissions, disk space, and other open processes.") from exc
            raise
        finally:
            if connection is not None:
                connection.close()

    def save_recording(self, document: dict):
        with self.connection(write=True) as conn:
            conn.execute("INSERT INTO recordings VALUES (?, ?, ?)",
                         (document["recording_id"], document["provenance"]["sha256"],
                          json.dumps(document, allow_nan=False)))

    def get_recording(self, recording_id: str) -> dict | None:
        with self.connection() as conn:
            row = conn.execute("SELECT document FROM recordings WHERE id=?", (recording_id,)).fetchone() if conn else None
        return json.loads(row[0]) if row else None

    def list_recordings(self, limit: int, offset: int) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute("SELECT id, sha256 FROM recordings ORDER BY rowid LIMIT ? OFFSET ?",
                                (limit, offset)).fetchall() if conn else []
        return [{"recording_id": row[0], "sha256": row[1]} for row in rows]

    def save_version(self, document: dict):
        with self.connection(write=True) as conn:
            conn.execute("INSERT INTO dataset_versions VALUES (?, ?)",
                         (document["version_id"], json.dumps(document, allow_nan=False)))
            conn.executemany("INSERT INTO version_recordings VALUES (?, ?)",
                             [(document["version_id"], member["recording_id"]) for member in document["recordings"]])

    def get_version(self, version_id: str) -> dict | None:
        with self.connection() as conn:
            row = conn.execute("SELECT document FROM dataset_versions WHERE id=?", (version_id,)).fetchone() if conn else None
        return json.loads(row[0]) if row else None
