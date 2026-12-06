import hashlib
import sqlite3
from collections.abc import Sequence

from sqlalchemy import Engine


def seeded_positions(
    engine: Engine, identifiers: Sequence[str], seed: str, offset: int, limit: int
) -> list[int]:
    connection = engine.raw_connection()
    try:
        sqlite_connection = connection.driver_connection
        if not isinstance(sqlite_connection, sqlite3.Connection):
            raise TypeError("Seeded pagination requires a SQLite database")

        def seed_hash(identifier: str, value: str) -> str:
            return hashlib.sha256(f"{identifier}:{value}".encode("utf-8")).hexdigest()

        sqlite_connection.create_function(
            "SEED_HASH",
            2,
            seed_hash,
            deterministic=True,
        )
        sqlite_connection.execute(
            "CREATE TEMP TABLE IF NOT EXISTS pagination_ids (position INTEGER, identifier TEXT)"
        )
        sqlite_connection.execute("DELETE FROM pagination_ids")
        sqlite_connection.executemany(
            "INSERT INTO pagination_ids (position, identifier) VALUES (?, ?)",
            enumerate(identifiers),
        )
        rows = sqlite_connection.execute(
            "SELECT position FROM pagination_ids "
            "ORDER BY SEED_HASH(identifier, ?), identifier, position LIMIT ? OFFSET ?",
            (seed, limit if limit > 0 else -1, offset),
        ).fetchall()
        return [int(row[0]) for row in rows]
    finally:
        connection.close()
