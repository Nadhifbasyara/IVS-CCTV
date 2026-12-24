"""Membagikan paket kotak ke semua penonton kamera yang sama."""

import asyncio
from collections import defaultdict

QUEUE_SIZE = 30


class Relay:
    def __init__(self) -> None:
        self._viewers: defaultdict[str, set[asyncio.Queue[str]]] = defaultdict(set)

    def subscribe(self, camera: str) -> asyncio.Queue[str]:
        queue: asyncio.Queue[str] = asyncio.Queue(maxsize=QUEUE_SIZE)
        self._viewers[camera].add(queue)
        return queue

    def unsubscribe(self, camera: str, queue: asyncio.Queue[str]) -> None:
        self._viewers[camera].discard(queue)
        if not self._viewers[camera]:
            del self._viewers[camera]

    def publish(self, camera: str, message: str) -> None:
        """Tidak pernah menunggu: penonton yang lambat kehilangan paket terlamanya."""
        for queue in self._viewers.get(camera, ()):
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)
