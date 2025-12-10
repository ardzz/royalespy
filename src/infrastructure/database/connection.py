import aiosqlite
import os
from pathlib import Path


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._connection: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        """Establish database connection and create tables."""
        # Ensure directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        self._connection = await aiosqlite.connect(self.db_path)
        self._connection.row_factory = aiosqlite.Row
        await self._create_tables()

    async def disconnect(self) -> None:
        """Close database connection."""
        if self._connection:
            await self._connection.close()
            self._connection = None

    @property
    def connection(self) -> aiosqlite.Connection:
        if not self._connection:
            raise RuntimeError("Database not connected")
        return self._connection

    async def _create_tables(self) -> None:
        """Create database tables."""
        await self._connection.executescript("""
            CREATE TABLE IF NOT EXISTS matches (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                timestamp INTEGER NOT NULL,
                arena TEXT,
                game_mode TEXT,
                event_tag TEXT,
                deck_selection TEXT,
                is_ladder INTEGER DEFAULT 0,
                raw_data TEXT,
                created_at INTEGER DEFAULT (strftime('%s', 'now'))
            );

            CREATE TABLE IF NOT EXISTS match_players (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                match_id TEXT NOT NULL,
                player_tag TEXT NOT NULL,
                player_name TEXT,
                crowns INTEGER DEFAULT 0,
                winner INTEGER DEFAULT 0,
                clan_name TEXT,
                clan_tag TEXT,
                cards_json TEXT,
                FOREIGN KEY (match_id) REFERENCES matches(id)
            );

            CREATE INDEX IF NOT EXISTS idx_matches_timestamp ON matches(timestamp);
            CREATE INDEX IF NOT EXISTS idx_matches_type ON matches(type);
            CREATE INDEX IF NOT EXISTS idx_match_players_tag ON match_players(player_tag);
            CREATE INDEX IF NOT EXISTS idx_match_players_match ON match_players(match_id);
        """)
        await self._connection.commit()
