import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    telegram_bot_token: str
    player_tag: str
    poll_interval: int
    database_path: str
    whitelist_chat_ids: list[int] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "Settings":
        # Parse whitelist chat IDs (comma-separated)
        whitelist_str = os.getenv("WHITELIST_CHAT_IDS", "")
        whitelist = []
        if whitelist_str:
            whitelist = [int(x.strip()) for x in whitelist_str.split(",") if x.strip()]

        return cls(
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            player_tag=os.getenv("PLAYER_TAG", ""),
            poll_interval=int(os.getenv("POLL_INTERVAL", "5")),
            database_path=os.getenv("DATABASE_PATH", "./data/clashroyale.db"),
            whitelist_chat_ids=whitelist,
        )
