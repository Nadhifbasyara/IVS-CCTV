"""Jenis isian yang dipakai beberapa endpoint, dan pesan kesalahannya."""

import re
from datetime import date
from typing import Annotated
from zoneinfo import available_timezones

from fastapi import Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, StringConstraints

LABELS = {
    "username": "Username",
    "password": "Kata sandi",
    "current": "Kata sandi sekarang",
    "new": "Kata sandi baru",
    "name": "Nama",
    "role": "Peran",
    "address": "Alamat",
    "rtsp_url": "Alamat kamera",
    "opens_at": "Jam buka",
    "closes_at": "Jam tutup",
    "timezone": "Zona waktu",
    "kind": "Jenis zona",
    "points": "Titik zona",
    "alert_after_minutes": "Batas kosong",
    "empty_after_seconds": "Waktu tunggu",
    "starts_at": "Jam mulai",
    "ends_at": "Jam selesai",
    "queue_limit": "Batas antrean",
    "modules": "Modul",
}


def _password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Kata sandi minimal 8 karakter")
    if len(value) > 200:
        raise ValueError("Kata sandi terlalu panjang")
    return value


def _username(value: str) -> str:
    value = value.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,50}", value):
        raise ValueError("Username 3-50 karakter: huruf, angka, titik, garis bawah, atau strip")
    return value


def _timezone(value: str) -> str:
    if value not in available_timezones():
        raise ValueError("Zona waktu tidak dikenal")
    return value


def _day(value: date) -> date:
    if not 2000 <= value.year <= 2100:
        raise ValueError("Tanggal tidak valid")
    return value


Day = Annotated[date, AfterValidator(_day), Query()]
Username = Annotated[str, AfterValidator(_username)]
Timezone = Annotated[str, AfterValidator(_timezone)]
NewPassword = Annotated[str, AfterValidator(_password)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    """Jawaban bawaan FastAPI memuat ulang isian pengguna, termasuk kata sandi."""
    first = error.errors()[0]
    # Isian berupa daftar, misalnya titik zona, menyebut nomor urut di ujung `loc`.
    label = next((LABELS[part] for part in reversed(first["loc"]) if part in LABELS), "Isian")
    if first["type"] == "value_error":
        detail = str(first["ctx"]["error"])
    elif first["type"] in ("missing", "string_too_short"):
        detail = f"{label} wajib diisi"
    else:
        detail = f"{label} tidak valid"
    return JSONResponse({"detail": detail}, 422)
