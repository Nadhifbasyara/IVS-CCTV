import asyncio
import json

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.main import create_app
from app.relay import Relay

INGEST = "/ws/ingest?token=rahasia"


@pytest.fixture
def client():
    with TestClient(create_app(ingest_token="rahasia")) as client:
        yield client


def packet(camera, t_ms):
    return json.dumps({"camera": camera, "t_ms": t_ms, "rtp": 9, "boxes": []})


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_viewer_gets_only_its_camera(client):
    with client.websocket_connect("/ws/boxes/a") as viewer, client.websocket_connect(INGEST) as engine:
        engine.send_text(packet("b", 1))
        engine.send_text(packet("a", 2))
        assert viewer.receive_json() == {"camera": "a", "t_ms": 2, "rtp": 9, "boxes": []}


@pytest.mark.parametrize("url", ["/ws/ingest?token=salah", "/ws/ingest"])
def test_wrong_token_rejected(client, url):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect(url) as engine:
            engine.receive_text()
    assert closed.value.code == 1008


def test_empty_token_refused_at_startup():
    with pytest.raises(ValueError):
        create_app(ingest_token="")


def test_bad_packet_ignored(client):
    with client.websocket_connect("/ws/boxes/a") as viewer, client.websocket_connect(INGEST) as engine:
        engine.send_text("{rusak")
        engine.send_text('{"camera": "a"}')
        engine.send_text(packet("a", 3))
        assert viewer.receive_json()["t_ms"] == 3


def test_slow_viewer_drops_oldest():
    async def run():
        relay = Relay()
        queue = relay.subscribe("a")
        for i in range(1, 41):
            relay.publish("a", str(i))
        return [queue.get_nowait() for _ in range(queue.qsize())]

    assert asyncio.run(run()) == [str(i) for i in range(11, 41)]


def test_unsubscribed_viewer_gets_nothing():
    async def run():
        relay = Relay()
        queue = relay.subscribe("a")
        relay.unsubscribe("a", queue)
        relay.publish("a", "x")
        return queue.empty()

    assert asyncio.run(run())
