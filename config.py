"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Missing required environment variable {name}. "
            f"Copy .env.example to .env and set {name}."
        )
    return value.strip()


@dataclass(frozen=True)
class Settings:
    """Typed application settings for the Fyers POC."""

    fyers_app_id: str
    fyers_secret_key: str
    fyers_redirect_uri: str


settings = Settings(
    fyers_app_id=_require_env("FYERS_APP_ID"),
    fyers_secret_key=_require_env("FYERS_SECRET_KEY"),
    fyers_redirect_uri=_require_env("FYERS_REDIRECT_URI"),
)
