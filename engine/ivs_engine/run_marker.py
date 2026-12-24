"""Mesin analitik untuk laptop: mencari kotak merah di satu kamera."""

import asyncio
import logging
import os
import time
from collections.abc import Callable
from urllib.parse import quote

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import Gst, GstApp  # noqa: E402, F401
import numpy as np  # noqa: E402

from ivs_engine.clock import PtsClock, rtp_timestamp  # noqa: E402
from ivs_engine.marker import find_red_square  # noqa: E402
from ivs_engine.packet import BoxPacket  # noqa: E402
from ivs_engine.publish import QUEUE_SIZE, publish, put_latest  # noqa: E402

NO_FRAME_SECONDS = 5
RESTART_SECONDS = 1

log = logging.getLogger("ivs_engine")


class MarkerPipeline:
    """Satu sambungan ke kamera. Dibuat ulang setiap kali kamera putus."""

    def __init__(self, camera: str, rtsp_url: str, offset_ms: int, emit: Callable[[BoxPacket], None]):
        self._camera = camera
        self._offset_ms = offset_ms
        self._emit = emit
        self._clock = PtsClock()
        self._ntp_caps = Gst.Caps.from_string("timestamp/x-ntp")
        self.last_frame = time.monotonic()

        self._pipeline = Gst.parse_launch(
            "rtspsrc name=src protocols=tcp latency=100 add-reference-timestamp-meta=true "
            "! rtph264depay name=depay ! h264parse ! avdec_h264 ! videoconvert "
            "! video/x-raw,format=RGB ! appsink name=sink sync=false max-buffers=2 drop=true emit-signals=true"
        )
        self._pipeline.get_by_name("src").set_property("location", rtsp_url)
        self._pipeline.get_by_name("depay").get_static_pad("sink").add_probe(
            Gst.PadProbeType.BUFFER, self._on_rtp_packet
        )
        self._pipeline.get_by_name("sink").connect("new-sample", self._on_frame)

    def start(self) -> None:
        self._pipeline.set_state(Gst.State.PLAYING)

    def stop(self) -> None:
        self._pipeline.set_state(Gst.State.NULL)

    def error(self) -> str | None:
        message = self._pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
        if message is None:
            return None
        if message.type == Gst.MessageType.EOS:
            return "aliran berakhir"
        return message.parse_error()[0].message

    def _on_rtp_packet(self, _pad, info):
        buffer = info.get_buffer()
        meta = buffer.get_reference_timestamp_meta(self._ntp_caps)
        self._clock.record(buffer.pts, meta.timestamp if meta else None, rtp_timestamp(buffer.extract_dup(0, 8)))
        return Gst.PadProbeReturn.OK

    def _on_frame(self, sink):
        sample = sink.emit("pull-sample")
        self.last_frame = time.monotonic()
        buffer = sample.get_buffer()
        frame = self._clock.lookup(buffer.pts)
        # Lebih baik tanpa kotak daripada kotak di frame yang salah.
        if frame is not None:
            t_ms = frame.not_after(time.time() * 1000).t_ms + self._offset_ms
            rtp = (frame.rtp + self._offset_ms * 90) % 2**32
            box = find_red_square(self._to_rgb(sample.get_caps(), buffer))
            self._emit(BoxPacket(self._camera, t_ms, rtp, (box,) if box else ()))
        return Gst.FlowReturn.OK

    @staticmethod
    def _to_rgb(caps, buffer) -> np.ndarray:
        size = caps.get_structure(0)
        width, height = size.get_value("width"), size.get_value("height")
        stride = (width * 3 + 3) // 4 * 4
        data = np.frombuffer(buffer.extract_dup(0, buffer.get_size()), np.uint8)
        return data.reshape(height, stride)[:, : width * 3].reshape(height, width, 3)


async def watch(pipeline: MarkerPipeline) -> str:
    """Menunggu sampai pipeline bermasalah, lalu mengembalikan alasannya."""
    while True:
        await asyncio.sleep(0.2)
        if error := pipeline.error():
            return error
        if time.monotonic() - pipeline.last_frame > NO_FRAME_SECONDS:
            return f"{NO_FRAME_SECONDS} detik tanpa frame"


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    Gst.init(None)
    camera = os.environ["CAMERA"]
    url = f"{os.environ['BACKEND_URL']}?token={quote(os.environ['INGEST_TOKEN'])}"
    offset_ms = int(os.environ.get("DEBUG_OFFSET_MS") or 0)
    log_packets = os.environ.get("LOG_PACKETS") == "1"

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[BoxPacket] = asyncio.Queue(maxsize=QUEUE_SIZE)

    def emit(packet: BoxPacket) -> None:
        if log_packets:
            log.info("jeda=%dms %s", time.time() * 1000 - packet.t_ms, packet.to_json())
        loop.call_soon_threadsafe(put_latest, queue, packet)

    publisher = asyncio.create_task(publish(queue, url))
    try:
        while not publisher.done():
            pipeline = MarkerPipeline(camera, os.environ["RTSP_URL"], offset_ms, emit)
            pipeline.start()
            log.info("membuka kamera %s", camera)
            reason = await watch(pipeline)
            pipeline.stop()
            log.warning("kamera %s terputus: %s", camera, reason)
            await asyncio.sleep(RESTART_SECONDS)
        publisher.result()
    finally:
        publisher.cancel()


if __name__ == "__main__":
    asyncio.run(main())
