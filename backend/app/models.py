import enum
from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    MetaData,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, validates


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True)}
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class Role(enum.StrEnum):
    superadmin = "superadmin"
    admin = "admin"
    employee = "employee"


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    address: Mapped[str] = mapped_column(default="", server_default="")
    opens_at: Mapped[time | None]
    closes_at: Mapped[time | None]
    timezone: Mapped[str] = mapped_column(default="Asia/Jakarta", server_default="Asia/Jakarta")
    active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("(role = 'superadmin') = (store_id IS NULL)", name="role_store"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[Role]
    store_id: Mapped[int | None] = mapped_column(ForeignKey("stores.id"), index=True)
    active: Mapped[bool] = mapped_column(default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    telegram_chat_id: Mapped[int | None] = mapped_column(BigInteger)
    telegram_enabled: Mapped[bool] = mapped_column(
        default=lambda context: context.get_current_parameters()["role"] is Role.admin, server_default="false"
    )

    store: Mapped[Store | None] = relationship()

    @validates("username")
    def _lower(self, _key: str, value: str) -> str:
        return value.lower()


class LoginSession(Base):
    __tablename__ = "login_sessions"

    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]

    user: Mapped[User] = relationship()


class LoginAttempt(Base):
    """Percobaan login yang gagal."""

    __tablename__ = "login_attempts"
    __table_args__ = (Index("ix_login_attempts_lookup", "username", "ip", "at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str]
    ip: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())


# Modul analitik yang bisa dinyalakan per kamera, dalam urutan tampil.
MODULES = ("pelanggan", "pegawai")


class Camera(Base):
    __tablename__ = "cameras"
    __table_args__ = (UniqueConstraint("store_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"))
    name: Mapped[str]
    # Memuat sandi kamera. Tidak boleh ada di jawaban API, pesan error, atau log.
    rtsp_url: Mapped[str]
    enabled: Mapped[bool] = mapped_column(default=True, server_default="true")
    modules: Mapped[list[str]] = mapped_column(
        JSONB, default=lambda: list(MODULES), server_default='["pelanggan", "pegawai"]'
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    store: Mapped[Store] = relationship()

    @property
    def path(self) -> str:
        """Nama aliran di MediaMTX."""
        return f"cam-{self.id}"


class ZoneKind(enum.StrEnum):
    door = "door"
    table = "table"
    queue = "queue"
    work_area = "work_area"


class Zone(Base):
    __tablename__ = "zones"
    __table_args__ = (UniqueConstraint("store_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # Selalu sama dengan toko kameranya. Disimpan supaya nama zona unik per toko.
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"))
    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    kind: Mapped[ZoneKind]
    # Titik [x, y] bernilai 0-1. Aturan bentuknya ada di zones.py.
    points: Mapped[list[list[float]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    # Hanya dipakai area kerja. Tanpa jam, mengikuti jam buka toko.
    alert_after_minutes: Mapped[int] = mapped_column(default=5, server_default="5")
    empty_after_seconds: Mapped[int] = mapped_column(default=10, server_default="10")
    starts_at: Mapped[time | None]
    ends_at: Mapped[time | None]
    # Hanya dipakai antrean: alert muncul mulai sebanyak ini.
    queue_limit: Mapped[int] = mapped_column(default=5, server_default="5")

    camera: Mapped[Camera] = relationship()


class AreaStatus(enum.StrEnum):
    occupied = "occupied"
    empty = "empty"


class WorkAreaPeriod(Base):
    """Ditulis mesin analitik. Status "tidak diketahui" tidak punya baris, melainkan celah."""

    __tablename__ = "work_area_periods"
    __table_args__ = (UniqueConstraint("zone_id", "started_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"))
    status: Mapped[AreaStatus]
    source: Mapped[str]
    started_at: Mapped[datetime]
    # Akhir status yang sudah pasti.
    until_at: Mapped[datetime]
    # Frame terakhir yang diperiksa.
    observed_at: Mapped[datetime]


class Direction(enum.StrEnum):
    enter = "in"
    leave = "out"


class DoorCrossing(Base):
    """Satu orang melewati garis pintu. Ditulis mesin analitik, seperti ketiga tabel sesudahnya."""

    __tablename__ = "door_crossings"
    __table_args__ = (UniqueConstraint("zone_id", "at", "track_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"))
    source: Mapped[str]
    track_id: Mapped[int]
    at: Mapped[datetime]
    direction: Mapped[Direction] = mapped_column(
        Enum(Direction, values_callable=lambda kinds: [kind.value for kind in kinds])
    )
    # Nomor dari Re-ID, kosong selama belum dikenali.
    person: Mapped[int | None]
    returning: Mapped[bool] = mapped_column(default=False, server_default="false")


class VisitState(enum.StrEnum):
    open = "open"
    done = "done"
    incomplete = "incomplete"


class ZoneVisit(Base):
    """Rombongan di meja (`person` = 0), atau satu orang di antrean."""

    __tablename__ = "zone_visits"
    __table_args__ = (UniqueConstraint("zone_id", "started_at", "person"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id", ondelete="CASCADE"))
    source: Mapped[str]
    person: Mapped[int]
    started_at: Mapped[datetime]
    until_at: Mapped[datetime]
    observed_at: Mapped[datetime]
    state: Mapped[VisitState]


class CameraHour(Base):
    """Lama kamera teramati dalam satu jam, dan lama orang berada di tiap kotak gambarnya."""

    __tablename__ = "camera_hours"
    __table_args__ = (UniqueConstraint("camera_id", "hour", "run"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"))
    source: Mapped[str]
    hour: Mapped[datetime]
    # Berbeda setiap kali mesin dijalankan, supaya penulisan ulang tidak menggandakan hitungan.
    run: Mapped[str]
    observed_seconds: Mapped[float]
    # Frame terakhir di jam itu, untuk mengetahui apakah kameranya sedang diamati.
    observed_at: Mapped[datetime]
    # Detik per kotak grid 32x18, baris demi baris.
    cells: Mapped[list[float]] = mapped_column(JSONB)


class ModuleState(Base):
    """Ingatan modul supaya bertahan saat mesin dimulai ulang. Hanya berlaku pada `day`."""

    __tablename__ = "module_states"

    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"), primary_key=True)
    module: Mapped[str] = mapped_column(primary_key=True)
    day: Mapped[date]
    state: Mapped[dict] = mapped_column(JSONB)


class AlertKind(enum.StrEnum):
    area_empty = "area_empty"
    camera_offline = "camera_offline"
    queue_long = "queue_long"


class EndReason(enum.StrEnum):
    filled = "filled"
    unknown = "unknown"
    off_duty = "off_duty"
    online = "online"
    removed = "removed"
    normal = "normal"


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index(
            "uq_alerts_open_zone",
            "zone_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL AND kind = 'area_empty'"),
        ),
        Index(
            "uq_alerts_open_camera",
            "camera_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL AND kind = 'camera_offline'"),
        ),
        Index(
            "uq_alerts_open_queue",
            "zone_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL AND kind = 'queue_long'"),
        ),
        Index("ix_alerts_store", "store_id", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("stores.id"))
    kind: Mapped[AlertKind]
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="SET NULL"))
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"))
    period_id: Mapped[int | None] = mapped_column(ForeignKey("work_area_periods.id", ondelete="SET NULL"))
    # Nama zona atau kamera saat alert dibuat, supaya riwayat tetap terbaca setelah dihapus.
    subject: Mapped[str]
    source: Mapped[str]
    # Jumlah orang saat alert antrean muncul.
    people: Mapped[int | None]
    started_at: Mapped[datetime]
    opened_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    end_reason: Mapped[EndReason | None]
    read_at: Mapped[datetime | None]

    store: Mapped[Store] = relationship()

    @property
    def sample(self) -> bool:
        return self.source == "sample"


class MessageEvent(enum.StrEnum):
    opened = "opened"
    ended = "ended"


class MessageStatus(enum.StrEnum):
    pending = "pending"
    sent = "sent"
    failed = "failed"


class AlertMessage(Base):
    """Antrean pesan Telegram."""

    __tablename__ = "alert_messages"
    __table_args__ = (UniqueConstraint("alert_id", "user_id", "event"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    event: Mapped[MessageEvent]
    status: Mapped[MessageStatus] = mapped_column(default=MessageStatus.pending, server_default="pending")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    next_try_at: Mapped[datetime] = mapped_column(server_default=func.now())
    attempts: Mapped[int] = mapped_column(default=0, server_default="0")
    sent_at: Mapped[datetime | None]

    alert: Mapped[Alert] = relationship()
    user: Mapped[User] = relationship()


class TelegramLink(Base):
    """Kode sekali pakai untuk menghubungkan akun. Satu pengguna punya paling banyak satu."""

    __tablename__ = "telegram_links"

    code_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    expires_at: Mapped[datetime]

    user: Mapped[User] = relationship()
