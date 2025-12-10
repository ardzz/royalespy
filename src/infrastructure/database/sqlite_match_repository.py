import json
from datetime import datetime
from typing import Optional

from src.domain.entities import Match, MatchPlayer
from src.domain.repositories import MatchRepository
from .connection import Database


class SQLiteMatchRepository(MatchRepository):
    def __init__(self, database: Database):
        self._db = database

    async def save(self, match: Match) -> None:
        """Save a match to the database."""
        conn = self._db.connection

        # Insert match
        await conn.execute(
            """
            INSERT OR IGNORE INTO matches
            (id, type, timestamp, arena, game_mode, event_tag, deck_selection, is_ladder, raw_data)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                match.id,
                match.type,
                int(match.timestamp.timestamp()),
                match.arena,
                match.game_mode,
                match.event_tag,
                match.deck_selection,
                1 if match.is_ladder else 0,
                None,
            ),
        )

        # Insert players
        for player in match.players:
            await conn.execute(
                """
                INSERT OR IGNORE INTO match_players
                (match_id, player_tag, player_name, crowns, winner, clan_name, clan_tag, cards_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    match.id,
                    player.tag,
                    player.name,
                    player.crowns,
                    player.winner,
                    player.clan_name,
                    player.clan_tag,
                    json.dumps(player.cards) if player.cards else None,
                ),
            )

        await conn.commit()

    async def get_by_id(self, match_id: str) -> Optional[Match]:
        """Get a match by ID."""
        conn = self._db.connection

        cursor = await conn.execute(
            "SELECT * FROM matches WHERE id = ?", (match_id,)
        )
        row = await cursor.fetchone()

        if not row:
            return None

        return await self._row_to_match(row)

    async def exists(self, match_id: str) -> bool:
        """Check if match exists."""
        conn = self._db.connection
        cursor = await conn.execute(
            "SELECT 1 FROM matches WHERE id = ?", (match_id,)
        )
        return await cursor.fetchone() is not None

    async def get_all(
        self,
        player_tag: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Match]:
        """Get all matches with optional filtering."""
        conn = self._db.connection

        if player_tag:
            tag = player_tag.upper().lstrip("#")
            cursor = await conn.execute(
                """
                SELECT DISTINCT m.* FROM matches m
                JOIN match_players mp ON m.id = mp.match_id
                WHERE UPPER(REPLACE(mp.player_tag, '#', '')) = ?
                ORDER BY m.timestamp DESC
                LIMIT ? OFFSET ?
                """,
                (tag, limit, offset),
            )
        else:
            cursor = await conn.execute(
                """
                SELECT * FROM matches
                ORDER BY timestamp DESC
                LIMIT ? OFFSET ?
                """,
                (limit, offset),
            )

        rows = await cursor.fetchall()
        return [await self._row_to_match(row) for row in rows]

    async def get_matches_since(
        self,
        since: datetime,
        player_tag: Optional[str] = None,
    ) -> list[Match]:
        """Get matches since a specific datetime."""
        conn = self._db.connection
        since_ts = int(since.timestamp())

        if player_tag:
            tag = player_tag.upper().lstrip("#")
            cursor = await conn.execute(
                """
                SELECT DISTINCT m.* FROM matches m
                JOIN match_players mp ON m.id = mp.match_id
                WHERE m.timestamp >= ? AND UPPER(REPLACE(mp.player_tag, '#', '')) = ?
                ORDER BY m.timestamp DESC
                """,
                (since_ts, tag),
            )
        else:
            cursor = await conn.execute(
                """
                SELECT * FROM matches WHERE timestamp >= ?
                ORDER BY timestamp DESC
                """,
                (since_ts,),
            )

        rows = await cursor.fetchall()
        return [await self._row_to_match(row) for row in rows]

    async def count(self, player_tag: Optional[str] = None) -> int:
        """Count total matches."""
        conn = self._db.connection

        if player_tag:
            tag = player_tag.upper().lstrip("#")
            cursor = await conn.execute(
                """
                SELECT COUNT(DISTINCT m.id) FROM matches m
                JOIN match_players mp ON m.id = mp.match_id
                WHERE UPPER(REPLACE(mp.player_tag, '#', '')) = ?
                """,
                (tag,),
            )
        else:
            cursor = await conn.execute("SELECT COUNT(*) FROM matches")

        row = await cursor.fetchone()
        return row[0] if row else 0

    async def get_stats(self, player_tag: str) -> dict:
        """Get aggregated stats for a player."""
        conn = self._db.connection
        tag = player_tag.upper().lstrip("#")

        cursor = await conn.execute(
            """
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN winner = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN winner = -1 THEN 1 ELSE 0 END) as losses,
                SUM(CASE WHEN winner = 0 THEN 1 ELSE 0 END) as draws
            FROM match_players
            WHERE UPPER(REPLACE(player_tag, '#', '')) = ?
            """,
            (tag,),
        )
        row = await cursor.fetchone()

        if not row:
            return {"total": 0, "wins": 0, "losses": 0, "draws": 0, "win_rate": 0.0}

        total = row["total"] or 0
        wins = row["wins"] or 0
        losses = row["losses"] or 0
        draws = row["draws"] or 0
        win_rate = (wins / (wins + losses) * 100) if (wins + losses) > 0 else 0.0

        # Get stats by match type
        cursor = await conn.execute(
            """
            SELECT
                m.type,
                COUNT(*) as total,
                SUM(CASE WHEN mp.winner = 1 THEN 1 ELSE 0 END) as wins,
                SUM(CASE WHEN mp.winner = -1 THEN 1 ELSE 0 END) as losses
            FROM matches m
            JOIN match_players mp ON m.id = mp.match_id
            WHERE UPPER(REPLACE(mp.player_tag, '#', '')) = ?
            GROUP BY m.type
            """,
            (tag,),
        )
        type_rows = await cursor.fetchall()
        by_type = {}
        for tr in type_rows:
            t_wins = tr["wins"] or 0
            t_losses = tr["losses"] or 0
            by_type[tr["type"]] = {
                "total": tr["total"],
                "wins": t_wins,
                "losses": t_losses,
                "win_rate": (t_wins / (t_wins + t_losses) * 100) if (t_wins + t_losses) > 0 else 0.0,
            }

        return {
            "total": total,
            "wins": wins,
            "losses": losses,
            "draws": draws,
            "win_rate": win_rate,
            "by_type": by_type,
        }

    async def _row_to_match(self, row) -> Match:
        """Convert database row to Match entity."""
        conn = self._db.connection

        # Get players for this match
        cursor = await conn.execute(
            "SELECT * FROM match_players WHERE match_id = ?", (row["id"],)
        )
        player_rows = await cursor.fetchall()

        players = []
        for pr in player_rows:
            cards = json.loads(pr["cards_json"]) if pr["cards_json"] else []
            players.append(
                MatchPlayer(
                    tag=pr["player_tag"],
                    name=pr["player_name"] or "",
                    crowns=pr["crowns"] or 0,
                    winner=pr["winner"] or 0,
                    clan_name=pr["clan_name"],
                    clan_tag=pr["clan_tag"],
                    cards=cards,
                )
            )

        return Match(
            id=row["id"],
            type=row["type"],
            timestamp=datetime.fromtimestamp(row["timestamp"]),
            arena=row["arena"] or "",
            game_mode=row["game_mode"] or "",
            event_tag=row["event_tag"],
            deck_selection=row["deck_selection"],
            is_ladder=bool(row["is_ladder"]),
            players=players,
        )
