from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Card:
    id: int
    name: str
    level: int
    max_level: int
    elixir_cost: int
    rarity: Optional[str] = None
    star_level: Optional[int] = None
    evolution_level: Optional[int] = None


@dataclass
class Player:
    tag: str
    name: str
    trophies: int
    king_level: int
    wins: int
    losses: int
    three_crown_wins: int
    total_games: int
    max_trophies: int
    clan_name: Optional[str] = None
    clan_tag: Optional[str] = None
    cards_found: int = 0
    donations: int = 0
    war_day_wins: int = 0
    cards: list[Card] = field(default_factory=list)

    @property
    def win_rate(self) -> float:
        total = self.wins + self.losses
        return (self.wins / total * 100) if total > 0 else 0.0
