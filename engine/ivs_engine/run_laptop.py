"""Mesin analitik untuk laptop tanpa GPU.

ENGINE_MODE=sample  orang buatan, video tidak di-decode (bawaan)
ENGINE_MODE=marker  mencari kotak merah, untuk mengukur sinkronisasi
"""

import asyncio
import logging
import os
import time
from collections.abc import Callable
from pathlib import Path

import psycopg

from ivs_engine.cameras import changes, fetch_cameras, fetch_zones
from ivs_engine.marker import find_red_square
from ivs_engine.modules import Frame, ModuleRunner, Track, load_modules
from ivs_engine.packet import Box, BoxPacket
from ivs_engine.pipeline import CameraPipeline, Gst
from ivs_engine.publish import QUEUE_SIZE, publish, put_latest
from ivs_engine.recorder import Recorder
from ivs_engine.sample import sample_boxes

REFRESH_SECONDS = 10
RESTART_SECONDS = 1
FLUSH_SECONDS = 1
MODULES_FOLDER = Path(__file__).parent.parent / "modules"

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


async def keep_recording(recorder: Recorder) -> None:
    while True:
        await asyncio.sleep(FLUSH_SECONDS)
        await asyncio.to_thread(recorder.flush)


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Gst.init(None)
    backend = os.environ["BACKEND_URL"]
    ingest_token = os.environ["INGEST_TOKEN"]
    media_token = os.environ["MEDIA_TOKEN"]
    mode = os.environ.get("ENGINE_MODE") or "sample"
    if mode not in ("sample", "marker"):
        raise ValueError(f"ENGINE_MODE tidak dikenal: {mode}")
    offset_ms = int(os.environ.get("DEBUG_OFFSET_MS") or 0)
    log_packets = os.environ.get("LOG_PACKETS") == "1"

    database_url = os.environ["DATABASE_URL"]
    recorder = Recorder(lambda: psycopg.connect(database_url, autocommit=True, connect_timeout=5), mode)
    recorder.close_stale(mode)
    # Kotak merah bukan orang, jadi mode marker tidak menjalankan modul.
    specs = load_modules(MODULES_FOLDER) if mode == "sample" else {}
    log.info("modul: %s", ", ".join(specs) or "tidak ada")
    runners: dict[str, ModuleRunner] = {}

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[BoxPacket] = asyncio.Queue(maxsize=QUEUE_SIZE)

    def pipeline_for(path: str, rtsp_url: str) -> CameraPipeline:
        runner = runners.get(path)

        def on_frame(frame, image) -> None:
            boxes: tuple[Box, ...]
            if mode == "sample":
                boxes = sample_boxes(path, frame.t_ms)
            else:
                box = find_red_square(image)
                boxes = (box,) if box else ()
            # Waktu asli, sebelum digeser DEBUG_OFFSET_MS.
            if runner is not None:
                tracks = tuple(Track(box.track_id, box, None, False) for box in boxes)
                recorder.put(runner.update(Frame(frame.t_ms, tracks)))
            rtp = (frame.rtp + offset_ms * 90) % 2**32
            packet = BoxPacket(path, frame.t_ms + offset_ms, rtp, boxes, mode)
            if log_packets:
                log.info("jeda=%dms %s", time.time() * 1000 - packet.t_ms, packet.to_json())
            loop.call_soon_threadsafe(put_latest, queue, packet)

        return CameraPipeline(rtsp_url, media_token, mode == "marker", on_frame)

    log.info("mode %s", mode)
    publisher = asyncio.create_task(publish(queue, f"{backend.replace('http', 'ws', 1)}/internal/ingest", ingest_token))
    services = [publisher, asyncio.create_task(keep_recording(recorder))]
    running: dict[str, asyncio.Task] = {}
    while not any(service.done() for service in services):
        try:
            wanted = await asyncio.to_thread(fetch_cameras, backend, ingest_token)
            zones = await asyncio.to_thread(fetch_zones, backend, ingest_token)
        except (OSError, ValueError) as error:
            # Kamera dan area yang sudah berjalan dibiarkan selama backend mati.
            log.warning("daftar kamera dan zona tidak bisa diambil: %s", type(error).__name__)
        else:
            if mode == "sample":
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
        await asyncio.wait(services, timeout=REFRESH_SECONDS, return_when=asyncio.FIRST_COMPLETED)
    for service in services:
        if service.done():
            service.result()


if __name__ == "__main__":
    asyncio.run(main())
