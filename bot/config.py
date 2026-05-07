import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    deepseek_api_key: str
    deepseek_model: str = "deepseek-chat"
    deepseek_base_url: str = "https://api.deepseek.com"
    request_timeout_seconds: float = 60.0
    max_context_messages: int = 12
    max_user_message_chars: int = 4000
    log_level: str = "INFO"


def load_settings() -> Settings:
    load_dotenv()

    telegram_bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    deepseek_api_key = os.getenv("DEEPSEEK_API_KEY", "").strip()

    missing = []
    if not telegram_bot_token:
        missing.append("TELEGRAM_BOT_TOKEN")
    if not deepseek_api_key:
        missing.append("DEEPSEEK_API_KEY")
    if missing:
        raise RuntimeError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    return Settings(
        telegram_bot_token=telegram_bot_token,
        deepseek_api_key=deepseek_api_key,
        deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip(),
        deepseek_base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").strip().rstrip("/"),
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "60")),
        max_context_messages=int(os.getenv("MAX_CONTEXT_MESSAGES", "12")),
        max_user_message_chars=int(os.getenv("MAX_USER_MESSAGE_CHARS", "4000")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
    )
