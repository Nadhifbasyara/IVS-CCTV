"""Satu sambungan GStreamer ke satu kamera."""

import asyncio
import time
from collections.abc import Callable

import gi

gi.require_version("Gst", "1.0")
gi.require_version("GstApp", "1.0")
from gi.repository import Gst, GstApp  # noqa: E402, F401
import numpy as np  # noqa: E402

from ivs_engine.clock import FrameTime, PtsClock, rtp_timestamp  # noqa: E402

NO_FRAME_SECONDS = 5

DECODED = "avdec_h264 ! videoconvert ! video/x-raw,format=RGB"
NOT_DECODED = "video/x-h264,stream-format=byte-stream,alignment=au"

# Dipanggil dari thread GStreamer. Gambar bernilai None jika video tidak di-decode.
OnFrame = Callable[[FrameTime, np.ndarray | None], None]


class CameraPipeline:
    """Dibuat ulang setiap kali kamera putus."""

    def __init__(self, rtsp_url: str, password: str, decode: bool, on_frame: OnFrame):
        self._decode = decode
        self._on_frame = on_frame
        self._clock = PtsClock()
        self._ntp_caps = Gst.Caps.from_string("timestamp/x-ntp")
        self._last_frame = time.monotonic()

        self._pipeline = Gst.parse_launch(
            "rtspsrc name=src protocols=tcp latency=100 add-reference-timestamp-meta=true "
            f"! rtph264depay name=depay ! h264parse ! {DECODED if decode else NOT_DECODED} "
            "! appsink name=sink sync=false max-buffers=2 drop=true emit-signals=true"
        )
        source = self._pipeline.get_by_name("src")
        source.set_property("location", rtsp_url)
        source.set_property("user-id", "engine")
        source.set_property("user-pw", password)
        self._pipeline.get_by_name("depay").get_static_pad("sink").add_probe(
            Gst.PadProbeType.BUFFER, self._on_rtp_packet
        )
        self._pipeline.get_by_name("sink").connect("new-sample", self._on_sample)

    async def run(self) -> str:
        """Berjalan sampai kamera bermasalah, lalu mengembalikan alasannya."""
        self._pipeline.set_state(Gst.State.PLAYING)
        try:
            while True:
                await asyncio.sleep(0.2)
                if error := self._error():
                    return error
                if time.monotonic() - self._last_frame > NO_FRAME_SECONDS:
                    return f"{NO_FRAME_SECONDS} detik tanpa frame"
        finally:
            self._pipeline.set_state(Gst.State.NULL)

    def _error(self) -> str | None:
        message = self._pipeline.get_bus().pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
        if message is None:
            return None
        if message.type == Gst.MessageType.EOS:
            return "aliran berakhir"
        return message.parse_error()[0].message

    def _on_rtp_packet(self, _pad, info):
        buffer = info.get_buffer()
        meta = buffer.get_reference_timestamp_meta(self._ntp_caps)
        rtp = rtp_timestamp(buffer.extract_dup(0, 8))
        self._clock.record(buffer.pts, meta.timestamp if meta else None, rtp)
        return Gst.PadProbeReturn.OK

    def _on_sample(self, sink):
        sample = sink.emit("pull-sample")
        self._last_frame = time.monotonic()
        buffer = sample.get_buffer()
        frame = self._clock.lookup(buffer.pts)
        # Lebih baik tanpa kotak daripada kotak di frame yang salah.
        if frame is not None:
            image = self._to_rgb(sample.get_caps(), buffer) if self._decode else None
            self._on_frame(frame.not_after(time.time() * 1000), image)
        return Gst.FlowReturn.OK

    @staticmethod
    def _to_rgb(caps, buffer) -> np.ndarray:
        size = caps.get_structure(0)
        width, height = size.get_value("width"), size.get_value("height")
        stride = (width * 3 + 3) // 4 * 4
        data = np.frombuffer(buffer.extract_dup(0, buffer.get_size()), np.uint8)
        return data.reshape(height, stride)[:, : width * 3].reshape(height, width, 3)
