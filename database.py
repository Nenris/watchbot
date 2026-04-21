import os
import random
import libsql_experimental as libsql
from typing import Optional

TURSO_URL   = os.environ["TURSO_URL"]
TURSO_TOKEN = os.environ["TURSO_TOKEN"]


def _row_to_dict(cursor, row) -> dict:
    cols = [d[0] for d in cursor.description]
    return dict(zip(cols, row))


class Database:
    def __init__(self):
        self._conn = None

    async def init(self):
        self._conn = libsql.connect(TURSO_URL, auth_token=TURSO_TOKEN)
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS watchlist (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT    NOT NULL,
                media_type  TEXT    NOT NULL DEFAULT 'unknown',
                year        INTEGER,
                tmdb_id     INTEGER,
                watched     INTEGER NOT NULL DEFAULT 0,
                added_by    TEXT,
                added_at    TEXT    NOT NULL DEFAULT (datetime('now'))
            )
        """)
        self._conn.commit()

    def _fetchall(self, cursor) -> list[dict]:
        rows = cursor.fetchall()
        return [_row_to_dict(cursor, r) for r in rows]

    def _fetchone(self, cursor) -> Optional[dict]:
        row = cursor.fetchone()
        return _row_to_dict(cursor, row) if row else None

    async def add_item(
        self,
        title: str,
        media_type: str,
        year: Optional[int],
        tmdb_id: Optional[int],
        added_by: str,
    ) -> int:
        cursor = self._conn.execute(
            """INSERT INTO watchlist (title, media_type, year, tmdb_id, added_by)
               VALUES (?, ?, ?, ?, ?)""",
            (title, media_type, year, tmdb_id, added_by),
        )
        self._conn.commit()
        return cursor.lastrowid

    async def get_items(self, watched: bool = False, media_type: Optional[str] = None) -> list[dict]:
        if media_type:
            cursor = self._conn.execute(
                "SELECT * FROM watchlist WHERE watched = ? AND media_type = ? ORDER BY title",
                (1 if watched else 0, media_type),
            )
        else:
            cursor = self._conn.execute(
                "SELECT * FROM watchlist WHERE watched = ? ORDER BY media_type, title",
                (1 if watched else 0,),
            )
        return self._fetchall(cursor)

    async def get_item(self, item_id: int) -> Optional[dict]:
        cursor = self._conn.execute(
            "SELECT * FROM watchlist WHERE id = ?", (item_id,)
        )
        return self._fetchone(cursor)

    async def mark_watched(self, item_id: int):
        self._conn.execute(
            "UPDATE watchlist SET watched = 1 WHERE id = ?", (item_id,)
        )
        self._conn.commit()

    async def delete_item(self, item_id: int):
        self._conn.execute("DELETE FROM watchlist WHERE id = ?", (item_id,))
        self._conn.commit()

    async def get_random_item(self) -> Optional[dict]:
        cursor = self._conn.execute(
            "SELECT * FROM watchlist WHERE watched = 0"
        )
        rows = self._fetchall(cursor)
        return random.choice(rows) if rows else None


db = Database()
