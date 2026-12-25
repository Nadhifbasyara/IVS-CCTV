"""Daftar kamera dan area kerja yang harus diproses, diambil dari backend."""

import json
import urllib.request

from ivs_engine.work_area import ZoneConfig


def _get(backend_url: str, token: str, name: str) -> list[dict]:
    request = urllib.request.Request(f"{backend_url}/internal/{name}", headers={"Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def fetch_cameras(backend_url: str, token: str) -> dict[str, str]:
    """Nama aliran dan alamat RTSP-nya di MediaMTX."""
    return {camera["path"]: camera["rtsp_url"] for camera in _get(backend_url, token, "cameras")}


def fetch_zones(backend_url: str, token: str) -> dict[str, list[ZoneConfig]]:
    """Area kerja per nama aliran."""
    zones: dict[str, list[ZoneConfig]] = {}
    for zone in _get(backend_url, token, "zones"):
        points = tuple((x, y) for x, y in zone["points"])
        zones.setdefault(zone["path"], []).append(ZoneConfig(zone["id"], points, zone["empty_after_seconds"] * 1000))
    return zones


def changes(running: set[str], wanted: set[str]) -> tuple[set[str], set[str]]:
    """Kamera yang harus dimulai dan yang harus dihentikan."""
    return wanted - running, running - wanted
