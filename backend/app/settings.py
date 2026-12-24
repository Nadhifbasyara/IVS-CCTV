import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    ingest_token: str
    media_token: str
    cookie_secure: bool


def load_settings() -> Settings:
    def required(name: str) -> str:
        value = os.environ.get(name, "")
        if not value:
            raise ValueError(f"{name} belum diisi")
        return value

    return Settings(
        database_url=required("DATABASE_URL"),
        ingest_token=required("INGEST_TOKEN"),
        media_token=required("MEDIA_TOKEN"),
        cookie_secure=os.environ.get("COOKIE_SECURE") == "1",
    )
