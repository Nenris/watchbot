import aiosqlite
import os
import random
from typing import Optional

DB_PATH = os.environ.get("DB_PATH", "watchlist.db")


class Database:
    def __init__(self):
        self._db: Optional[aiosqlite.Connection] = None

    async def init(self):
        self._db = await aiosqlite.connect(DB_PATH)
        self._db.row_factory = aiosqlite.Row
        await self._db.execute("""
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
        await self._db.commit()

    async def add_item(
        self,
        title: str,
        media_type: str,
        year: Optional[int],
        tmdb_id: Optional[int],
        added_by: str,
    ) -> int:
        cursor = await self._db.execute(
            """INSERT INTO watchlist (title, media_type, year, tmdb_id, added_by)
               VALUES (?, ?, ?, ?, ?)""",
            (title, media_type, year, tmdb_id, added_by),
        )
        await self._db.commit()
        return cursor.lastrowid

    async def get_items(self, watched: bool = False, media_type: Optional[str] = None) -> list[dict]:
        if media_type:
            cursor = await self._db.execute(
                "SELECT * FROM watchlist WHERE watched = ? AND media_type = ? ORDER BY title",
                (1 if watched else 0, media_type),
            )
        else:
            cursor = await self._db.execute(
                "SELECT * FROM watchlist WHERE watched = ? ORDER BY media_type, title",
                (1 if watched else 0,),
            )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]

    async def get_item(self, item_id: int) -> Optional[dict]:
        cursor = await self._db.execute(
            "SELECT * FROM watchlist WHERE id = ?", (item_id,)
        )
        row = await cursor.fetchone()
        return dict(row) if row else None

    async def mark_watched(self, item_id: int):
        await self._db.execute(
            "UPDATE watchlist SET watched = 1 WHERE id = ?", (item_id,)
        )
        await self._db.commit()

    async def delete_item(self, item_id: int):
        await self._db.execute("DELETE FROM watchlist WHERE id = ?", (item_id,))
        await self._db.commit()

    async def get_random_item(self) -> Optional[dict]:
        cursor = await self._db.execute(
            "SELECT * FROM watchlist WHERE watched = 0"
        )
        rows = await cursor.fetchall()
        if not rows:
            return None
        return dict(random.choice(rows))


db = Database()
