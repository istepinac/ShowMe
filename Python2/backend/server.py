"""WebSocket server that sends the video (+ caption) to the JS frontend.

Message format is the same one the old Python/ scripts send, so room_rtc.js reads both:
    {"image": "<base64 JPEG>", "caption": "<current caption or empty>"}
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import time

import cv2
import websockets

from . import config
from .camera import Camera, Frame
from .overlay import draw_caption
from .translator import TranslatorWorker

log = logging.getLogger(__name__)


class VideoServer:
    def __init__(self, camera: Camera, worker: TranslatorWorker,
                 host: str = config.WS_HOST, port: int = config.WS_PORT):
        self._camera = camera
        self._worker = worker
        self.host = host
        self.port = port

    def visible_caption(self) -> str:
        caption = self._worker.caption
        if caption.text and time.monotonic() - caption.updated_at < config.CAPTION_HIDE_AFTER_S:
            return caption.text
        return ""

    def build_message(self, frame: Frame) -> str:
        # Never draw on frame.image itself: the translator reads the same array.
        image = cv2.flip(frame.image, 1) if config.MIRROR_OUTPUT else frame.image.copy()
        caption = self.visible_caption()
        if config.DRAW_CAPTIONS and caption:
            draw_caption(image, caption)

        ok, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, config.JPEG_QUALITY])
        if not ok:
            raise RuntimeError("JPEG encoding failed")
        return json.dumps({
            "image": base64.b64encode(buffer).decode("ascii"),
            "caption": caption,
        })

    async def handler(self, websocket, path=None) -> None:  # `path` keeps older websockets versions happy
        log.info("Frontend connected")
        last_id = 0
        try:
            while True:
                frame = await asyncio.to_thread(self._camera.wait_for_frame, last_id, 1.0)
                if frame is None:
                    continue
                last_id = frame.frame_id
                message = await asyncio.to_thread(self.build_message, frame)
                await websocket.send(message)
        except websockets.ConnectionClosed:
            pass
        finally:
            log.info("Frontend disconnected")

    async def serve(self, stop: asyncio.Event) -> None:
        async with websockets.serve(self.handler, self.host, self.port, max_size=None):
            log.info("Sending video on ws://%s:%d", self.host, self.port)
            await stop.wait()
