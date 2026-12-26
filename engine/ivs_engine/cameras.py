"""Daftar kamera dan zona yang harus diproses, diambil dari backend."""

import json
import urllib.request
from dataclasses import dataclass
from datetime import time

from ivs_engine.work_area import ZoneConfig


@dataclass(frozen=True)
class CameraConfig:
    path: str
    rtsp_url: str
    modules: tuple[str, ...]
    timezone: str
    # Jam hari buka berganti: tengah malam, atau jam tutup toko yang buka lewat tengah malam.
    day_starts_at: time

    @property
    def id(self) -> int:
        return int(self.path.removeprefix("cam-"))


def _get(backend_url: str, token: str, name: str) -> list[dict]:
    request = urllib.request.Request(f"{backend_url}/internal/{name}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def fetch_cameras(backend_url: str, token: str) -> dict[str, CameraConfig]:
    """Kamera per nama aliran."""
    return {
        camera["path"]: CameraConfig(
            camera["path"],
            camera["rtsp_url"],
            tuple(camera["modules"]),
            camera["timezone"],
            time.fromisoformat(camera["day_starts_at"]),
        )
        for camera in _get(backend_url, token, "cameras")
    }


def parse_zone(zone: dict) -> ZoneConfig:
    points = tuple((x, y) for x, y in zone["points"])
    return ZoneConfig(zone["id"], zone["kind"], points, zone["empty_after_seconds"] * 1000)


def fetch_zones(backend_url: str, token: str) -> dict[str, list[ZoneConfig]]:
    """Zona per nama aliran."""
    zones: dict[str, list[ZoneConfig]] = {}
    for zone in _get(backend_url, token, "zones"):
        zones.setdefault(zone["path"], []).append(parse_zone(zone))
    return zones


def changes(running: set[str], wanted: set[str]) -> tuple[set[str], set[str]]:
    """Kamera yang harus dimulai dan yang harus dihentikan."""
    return wanted - running, running - wanted
