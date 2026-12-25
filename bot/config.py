import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Config:
    bot_token: str
    bot_username: str
    db_path: str
    proxy_url: str | None = None

def load_config() -> Config:
    token = os.getenv("BOT_TOKEN", "").strip()
    username = os.getenv("BOT_USERNAME", "").strip().lstrip("@")
    db_path = os.getenv("DB_PATH", "data/inventory.db").strip()
    proxy_url = os.getenv("PROXY_URL", "").strip() or None
    if not token or not username:
        raise RuntimeError("Set BOT_TOKEN and BOT_USERNAME in .env")
    return Config(
        bot_token=token,
        bot_username=username,
        db_path=db_path,
        proxy_url=proxy_url,
    )
