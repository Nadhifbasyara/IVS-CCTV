"""Mengirim paket kotak ke backend."""

import asyncio
import logging

import websockets

from ivs_engine.packet import BoxPacket

RECONNECT_SECONDS = 1
QUEUE_SIZE = 30

log = logging.getLogger(__name__)


def put_latest(queue: asyncio.Queue[BoxPacket], packet: BoxPacket) -> None:
    """Paket paling lama dibuang jika antrean penuh, karena kotak lama tidak berguna."""
    if queue.full():
        queue.get_nowait()
    queue.put_nowait(packet)


async def publish(queue: asyncio.Queue[BoxPacket], url: str) -> None:
    while True:
        try:
            async with websockets.connect(url) as ws:
                log.info("tersambung ke backend")
                while True:
                    await ws.send((await queue.get()).to_json())
        except (OSError, websockets.WebSocketException) as error:
            # Alamat tidak dicatat karena berisi token.
            log.warning("backend terputus (%s), mencoba lagi", type(error).__name__)
            await asyncio.sleep(RECONNECT_SECONDS)
