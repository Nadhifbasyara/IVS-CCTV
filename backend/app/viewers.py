"""Siapa yang sedang menonton, supaya bisa diputus saat haknya dicabut.

Disimpan di memori, jadi backend harus berjalan sebagai satu proses.
"""

import itertools
import secrets
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends
from fastapi.requests import HTTPConnection

TICKET_SECONDS = 60
MEDIA_SECONDS = 3600


@dataclass(frozen=True)
class _Ticket:
    session_hash: str
    path: str
    expires: float


@dataclass(frozen=True)
class _Media:
    session_hash: str
    expires: float


@dataclass(frozen=True)
class _Socket:
    session_hash: str
    path: str
    close: Callable[[], None]


class Viewers:
    def __init__(self, kick: Callable[[str], None], clock: Callable[[], float] = time.monotonic) -> None:
        self._kick = kick
        self._clock = clock
        self._lock = threading.Lock()
        self._ids = itertools.count()
        self._tickets: dict[str, _Ticket] = {}
        self._media: dict[str, _Media] = {}
        self._sockets: dict[int, _Socket] = {}

    def issue_ticket(self, session_hash: str, path: str) -> str:
        token = secrets.token_urlsafe(32)
        now = self._clock()
        with self._lock:
            self._tickets = {key: ticket for key, ticket in self._tickets.items() if ticket.expires > now}
            self._tickets[token] = _Ticket(session_hash, path, now + TICKET_SECONDS)
        return token

    def redeem(self, token: str, path: str) -> str | None:
        """Hash sesi login pemilik tiket, atau None jika tiketnya tidak berlaku."""
        with self._lock:
            ticket = self._tickets.get(token)
        if ticket is None or ticket.path != path or ticket.expires <= self._clock():
            return None
        return ticket.session_hash

    def add_media(self, session_hash: str, media_id: str) -> None:
        now = self._clock()
        with self._lock:
            self._media = {key: media for key, media in self._media.items() if media.expires > now}
            self._media[media_id] = _Media(session_hash, now + MEDIA_SECONDS)

    def add_socket(self, session_hash: str, path: str, close: Callable[[], None]) -> int:
        with self._lock:
            socket_id = next(self._ids)
            self._sockets[socket_id] = _Socket(session_hash, path, close)
        return socket_id

    def remove_socket(self, socket_id: int) -> None:
        with self._lock:
            self._sockets.pop(socket_id, None)

    def disconnect(self, session_hashes: Iterable[str]) -> None:
        """Memutus video dan kotak milik sesi login yang sudah berakhir."""
        ended = set(session_hashes)
        with self._lock:
            self._tickets = {key: ticket for key, ticket in self._tickets.items() if ticket.session_hash not in ended}
            media_ids = [key for key, media in self._media.items() if media.session_hash in ended]
            for media_id in media_ids:
                del self._media[media_id]
            sockets = [socket for socket in self._sockets.values() if socket.session_hash in ended]
        for socket in sockets:
            socket.close()
        for media_id in media_ids:
            self._kick(media_id)

    def disconnect_path(self, path: str) -> None:
        """Memutus kotak satu kamera. Videonya diputus MediaMTX saat path dihapus."""
        with self._lock:
            self._tickets = {key: ticket for key, ticket in self._tickets.items() if ticket.path != path}
            sockets = [socket for socket in self._sockets.values() if socket.path == path]
        for socket in sockets:
            socket.close()


def _viewers(conn: HTTPConnection) -> Viewers:
    return conn.app.state.viewers


ViewersDep = Annotated[Viewers, Depends(_viewers)]
