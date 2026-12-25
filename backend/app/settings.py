import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    database_url: str
    ingest_token: str
    media_token: str
    cookie_secure: bool
    # Kosong berarti pengirim video uji tidak diizinkan.
    publish_password: str = ""
    # Kosong berarti fitur Telegram mati.
    telegram_token: str = field(default="", repr=False)
    media_api_url: str = "http://mediamtx:9997"
    media_rtsp_url: str = "rtsp://mediamtx:8554"
    # Alamat MediaMTX dilihat dari browser.
    whep_base_url: str = "http://localhost:8889"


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
        publish_password=os.environ.get("PUBLISH_PASSWORD", ""),
        telegram_token=os.environ.get("TELEGRAM_BOT_TOKEN", ""),
    )
