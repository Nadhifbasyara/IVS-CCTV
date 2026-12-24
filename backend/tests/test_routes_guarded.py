PUBLIC = {"/api/login", "/api/health"}


def test_every_api_route_is_guarded(app, client):
    """Rute baru di fase berikutnya ikut teruji, karena daftarnya dibaca dari aplikasi."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in PUBLIC:
            continue
        body = {"action": "read", "path": "cam-1", "protocol": "webrtc"} if path == "/internal/media/auth" else None
        for method in methods:
            response = client.request(method, path.format(store_id=1, user_id=1, camera_id=1, zone_id=1), json=body)
            assert response.status_code == 401, f"{method} {path}"
            checked += 1
    assert checked >= 22
