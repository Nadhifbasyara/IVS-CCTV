"""Daftar kamera yang harus diproses, diambil dari backend."""

import json
import urllib.request


def fetch_cameras(backend_url: str, token: str) -> dict[str, str]:
    """Nama aliran dan alamat RTSP-nya di MediaMTX."""
    request = urllib.request.Request(
        f"{backend_url}/internal/cameras", headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return {camera["path"]: camera["rtsp_url"] for camera in json.load(response)}


def changes(running: set[str], wanted: set[str]) -> tuple[set[str], set[str]]:
    """Kamera yang harus dimulai dan yang harus dihentikan."""
    return wanted - running, running - wanted
