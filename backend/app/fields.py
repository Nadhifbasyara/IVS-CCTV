"""Jenis isian yang dipakai beberapa endpoint, dan pesan kesalahannya."""

from typing import Annotated

from fastapi import Request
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
}


def _password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Kata sandi minimal 8 karakter")
    if len(value) > 200:
        raise ValueError("Kata sandi terlalu panjang")
    return value


NewPassword = Annotated[str, AfterValidator(_password)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


async def validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    """Jawaban bawaan FastAPI memuat ulang isian pengguna, termasuk kata sandi."""
    first = error.errors()[0]
    field = str(first["loc"][-1])
    label = LABELS.get(field, "Isian")
    if first["type"] == "value_error":
        detail = str(first["ctx"]["error"])
    elif first["type"] in ("missing", "string_too_short"):
        detail = f"{label} wajib diisi"
    else:
        detail = f"{label} tidak valid"
    return JSONResponse({"detail": detail}, 422)
