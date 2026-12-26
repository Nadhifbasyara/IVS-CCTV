"""Mesin analitik untuk laptop tanpa GPU.

ENGINE_MODE=sample  orang buatan, video tidak di-decode (bawaan)
ENGINE_MODE=marker  mencari kotak merah, untuk mengukur sinkronisasi
ENGINE_MODE=detect  orang sungguhan dengan YOLO11 di CPU, hanya satu kamera (DETECT_CAMERA)
"""

import asyncio
import logging
import os
import signal
import threading
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import psycopg

from ivs_engine.cameras import CameraConfig, changes, fetch_cameras, fetch_zones
from ivs_engine.clock import FrameTime
from ivs_engine.marker import find_red_square
from ivs_engine.modules import Frame, ModuleRunner, load_modules
from ivs_engine.packet import Box, BoxPacket
from ivs_engine.pipeline import CameraPipeline, Gst
from ivs_engine.publish import QUEUE_SIZE, publish, put_latest
from ivs_engine.recorder import Recorder
from ivs_engine.sample import sample_tracks
from ivs_engine.states import Memory, StateStore
from ivs_engine.worker import LatestWorker

REFRESH_SECONDS = 10
RESTART_SECONDS = 1
FLUSH_SECONDS = 1
MODULES_FOLDER = Path(__file__).parent.parent / "modules"
MODELS_FOLDER = Path("/models")
DETECT_FPS = 5
TIMED_FRAMES = 100
# Nama sumber di paket kotak dan di database.
SOURCES = {"sample": "sample", "marker": "marker", "detect": "python"}

log = logging.getLogger("ivs_engine")


async def watch_camera(path: str, open_pipeline: Callable[[], CameraPipeline]) -> None:
    """Menjaga satu kamera tetap tersambung. Tidak memengaruhi kamera lain."""
    while True:
        log.info("membuka %s", path)
        try:
            reason = await open_pipeline().run()
        except Exception as error:
            reason = type(error).__name__
        log.warning("%s terputus: %s", path, reason)
        await asyncio.sleep(RESTART_SECONDS)


async def keep_recording(flush: Callable[[], None]) -> None:
    while True:
        await asyncio.sleep(FLUSH_SECONDS)
        await asyncio.to_thread(flush)


class Detection:
    """Satu kamera: deteksi, pelacakan, Re-ID, modul, lalu kotaknya dikirim ke website."""

    def __init__(
        self,
        camera: CameraConfig,
        runners: dict[str, ModuleRunner],
        recorder: Recorder,
        store: StateStore,
        send: Callable[[str, FrameTime, tuple[Box, ...]], None],
    ) -> None:
        from ivs_engine.detect import Detector
        from ivs_engine.reid import Embedder, Gallery, Identifier
        from ivs_engine.track import PersonTracker

        size = os.environ.get("MODEL_SIZE") or "n"
        self._path, self._runners, self._recorder, self._send = camera.path, runners, recorder, send
        self._detector = Detector(MODELS_FOLDER / f"yolo11{size}.onnx")
        # Tidak ikut dibuat ulang saat kamera putus, supaya nomor orang tidak terpakai dua kali.
        self._tracker = PersonTracker(DETECT_FPS)
        self._identifier = Identifier(Embedder(MODELS_FOLDER / "osnet_x0_25.onnx"), Gallery())
        self._memory = Memory(store, camera.id, camera.timezone, camera.day_starts_at, self._identifier)
        self._spent: list[tuple[float, float]] = []
        self._last_ms = 0
        self._worker = LatestWorker(self._work, DETECT_FPS)
        self.put, self.flush = self._worker.put, self._memory.flush
        log.info("deteksi yolo11%s untuk %s", size, camera.path)

    def stop(self) -> None:
        self._worker.stop()
        if (runner := self._runners.get(self._path)) is not None:
            self._memory.keep(self._last_ms, runner, now=True)

    def _work(self, t_ms: int, item: tuple[FrameTime, np.ndarray]) -> None:
        frame, image = item
        runner = self._runners.get(self._path)
        if runner is None:
            return
        started = time.monotonic()
        boxes = self._detector.detect(image)
        detected = time.monotonic()
        tracks = self._tracker.update(t_ms, boxes)
        if self._memory.ready(t_ms, runner):
            tracks = self._identifier.assign(t_ms, image, tracks)
        self._time(detected - started, time.monotonic() - detected)
        self._send(self._path, frame, tuple(track.box for track in tracks))
        records = runner.update(Frame(t_ms, tuple(tracks)))
        self._identifier.learn(records)
        self._recorder.put(records)
        self._last_ms = t_ms
        self._memory.keep(t_ms, runner)

    def _time(self, detect: float, identify: float) -> None:
        self._spent.append((detect, identify))
        if len(self._spent) == TIMED_FRAMES:
            means = (1000 * sum(part) / TIMED_FRAMES for part in zip(*self._spent))
            log.info("rata-rata per frame: deteksi %d ms, pelacakan dan Re-ID %d ms", *means)
            self._spent.clear()


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Gst.init(None)
    backend = os.environ["BACKEND_URL"]
    ingest_token = os.environ["INGEST_TOKEN"]
    media_token = os.environ["MEDIA_TOKEN"]
    mode = os.environ.get("ENGINE_MODE") or "sample"
    if mode not in SOURCES:
        raise ValueError(f"ENGINE_MODE tidak dikenal: {mode}")
    source = SOURCES[mode]
    detect_camera = os.environ.get("DETECT_CAMERA", "")
    if mode == "detect" and not detect_camera:
        raise ValueError("isi DETECT_CAMERA dengan nama aliran kamera, misalnya cam-1")
    offset_ms = int(os.environ.get("DEBUG_OFFSET_MS") or 0)
    log_packets = os.environ.get("LOG_PACKETS") == "1"

    database_url = os.environ["DATABASE_URL"]

    def connect() -> psycopg.Connection:
        return psycopg.connect(database_url, autocommit=True, connect_timeout=5)

    recorder = Recorder(connect, source)
    recorder.close_stale(source)
    # Kotak merah bukan orang, jadi mode marker tidak menjalankan modul.
    specs = load_modules(MODULES_FOLDER) if mode != "marker" else {}
    log.info("modul: %s", ", ".join(specs) or "tidak ada")
    runners: dict[str, ModuleRunner] = {}

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[BoxPacket] = asyncio.Queue(maxsize=QUEUE_SIZE)

    def send(path: str, frame: FrameTime, boxes: tuple[Box, ...]) -> None:
        rtp = (frame.rtp + offset_ms * 90) % 2**32
        packet = BoxPacket(path, frame.t_ms + offset_ms, rtp, boxes, source)
        if log_packets:
            log.info("jeda=%dms %s", time.time() * 1000 - packet.t_ms, packet.to_json())
        loop.call_soon_threadsafe(put_latest, queue, packet)

    # Dibuat setelah kameranya diketahui.
    detection: Detection | None = None

    flushing = threading.Lock()

    def flush() -> None:
        # Saat berhenti, yang rutin mungkin belum selesai ketika yang terakhir dipanggil.
        with flushing:
            recorder.flush()
            if detection is not None:
                detection.flush()

    def pipeline_for(path: str, rtsp_url: str) -> CameraPipeline:
        runner = runners.get(path)

        def on_frame(frame, image) -> None:
            if detection is not None:
                detection.put(frame.t_ms, (frame, image))
                return
            boxes: tuple[Box, ...]
            if mode == "sample":
                tracks = sample_tracks(path, frame.t_ms)
                boxes = tuple(track.box for track in tracks)
                if runner is not None:
                    # Waktu asli, sebelum digeser DEBUG_OFFSET_MS.
                    recorder.put(runner.update(Frame(frame.t_ms, tracks)))
            else:
                box = find_red_square(image)
                boxes = (box,) if box else ()
            send(path, frame, boxes)

        return CameraPipeline(rtsp_url, media_token, mode != "sample", on_frame)

    log.info("mode %s", mode)
    publisher = asyncio.create_task(publish(queue, f"{backend.replace('http', 'ws', 1)}/internal/ingest", ingest_token))
    services = [publisher, asyncio.create_task(keep_recording(flush))]
    # Tanpa ini, Docker mematikan mesin sebelum catatan terakhir tersimpan.
    stopping = asyncio.Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(number, stopping.set)
    stopped = asyncio.create_task(stopping.wait())
    running: dict[str, asyncio.Task] = {}
    while not stopping.is_set() and not any(service.done() for service in services):
        try:
            wanted = await asyncio.to_thread(fetch_cameras, backend, ingest_token)
            zones = await asyncio.to_thread(fetch_zones, backend, ingest_token)
        except (OSError, ValueError) as error:
            # Kamera dan area yang sudah berjalan dibiarkan selama backend mati.
            log.warning("daftar kamera dan zona tidak bisa diambil: %s", type(error).__name__)
        else:
            if mode == "detect":
                if detect_camera not in wanted:
                    log.warning("kamera %s tidak ada atau dimatikan", detect_camera)
                wanted = {path: camera for path, camera in wanted.items() if path == detect_camera}
                if detection is None and wanted:
                    detection = Detection(wanted[detect_camera], runners, recorder, StateStore(connect), send)
            if mode != "marker":
                for path, camera in wanted.items():
                    if path in runners:
                        runners[path].configure(camera.modules, zones.get(path, ()))
                    else:
                        runners[path] = ModuleRunner(specs, camera.modules, zones.get(path, ()), camera.id)
            start, stop = changes(set(running), set(wanted))
            for path in stop:
                log.info("menghentikan %s", path)
                running.pop(path).cancel()
                runners.pop(path, None)
            for path in start:
                url = wanted[path].rtsp_url
                running[path] = asyncio.create_task(
                    watch_camera(path, lambda path=path, url=url: pipeline_for(path, url))
                )
        await asyncio.wait([*services, stopped], timeout=REFRESH_SECONDS, return_when=asyncio.FIRST_COMPLETED)
    log.info("berhenti")
    for task in (*running.values(), *services):
        if not task.done():
            task.cancel()
    await asyncio.wait([*running.values(), *services])
    if detection is not None:
        await asyncio.to_thread(detection.stop)
    await asyncio.to_thread(flush)
    for service in services:
        if not service.cancelled():
            service.result()


if __name__ == "__main__":
    asyncio.run(main())
