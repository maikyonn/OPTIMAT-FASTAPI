"""Application configuration using Pydantic settings."""
from functools import lru_cache
from typing import List, Optional

from pydantic import PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration for the OPTIMAT backend."""

    # FastAPI metadata
    app_name: str = "OPTIMAT Unified API"
    environment: str = "development"
    debug: bool = False

    # Networking
    server_host: str = "0.0.0.0"
    server_port: int = 8001
    log_level: str = "INFO"
    allowed_origins: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:43111",
        "http://127.0.0.1:43111",
        "https://main.d1qi4pssbzh6rx.amplifyapp.com",  # Amplify temporary URL
        "https://master.d3loqorszhsxp7.amplifyapp.com",  # Amplify master branch URL
        "https://optimat.us",
        "https://www.optimat.us",
        "https://api.optimat.us",
        "https://api-chat.optimat.us",
    ]
    allowed_origin_regex: Optional[str] = r"https?://(localhost|127\.0\.0\.1)(:\d+)?$|https://.*\.amplifyapp\.com$"

    # API prefixes (empty since nginx strips /api-providers/ before proxying)
    providers_api_prefix: str = ""

    # PostgreSQL / Aurora configuration
    database_url: PostgresDsn
    reader_database_url: Optional[PostgresDsn] = None
    db_min_connections: int = 1
    db_max_connections: int = 20
    db_schema: str = "optimat"

    # External services
    google_maps_api_key: str
    public_transit_api_url: str = "https://optimat-public-routing-d6661503e067.herokuapp.com/public-routing"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value):  # type: ignore[override]
        """Allow comma-separated env values for allowed origins."""
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
