import asyncio
import base64
import json
import time

import cv2
import numpy as np
import websockets

from backend_helpers import FakeCamera, free_port
from backend import config
from backend.camera import Frame
from backend.server import VideoServer
from backend.translator import Caption


class FixedCaptions:
    def __init__(self, text="", age=0.0):
        self.caption = Caption(text, time.monotonic() - age)


def decode(message):
    data = json.loads(message)
    image = cv2.imdecode(np.frombuffer(base64.b64decode(data["image"]), np.uint8), cv2.IMREAD_COLOR)
    return data, image


def test_message_has_the_format_room_rtc_js_expects():
    server = VideoServer(FakeCamera(), FixedCaptions("hello"))
    frame = Frame(np.zeros((240, 320, 3), np.uint8), 1, time.monotonic())
    data, image = decode(server.build_message(frame))
    assert set(data) == {"image", "caption"}
    assert data["caption"] == "hello"
    assert image.shape == (240, 320, 3)


def test_caption_is_drawn_on_a_copy_not_on_the_shared_frame():
    server = VideoServer(FakeCamera(), FixedCaptions("hello"))
    frame = Frame(np.zeros((240, 320, 3), np.uint8), 1, time.monotonic())
    _, image = decode(server.build_message(frame))
    assert frame.image.max() == 0, "the translator reads the same frame; it must stay untouched"
    assert image.max() > 50, "the caption box should be visible in the sent picture"


def test_old_caption_is_hidden(monkeypatch):
    monkeypatch.setattr(config, "CAPTION_HIDE_AFTER_S", 5.0)
    server = VideoServer(FakeCamera(), FixedCaptions("hello", age=6.0))
    frame = Frame(np.zeros((240, 320, 3), np.uint8), 1, time.monotonic())
    data, image = decode(server.build_message(frame))
    assert data["caption"] == ""
    assert image.max() < 10


def test_server_streams_frames_over_a_real_websocket_and_stops():
    port = free_port()

    async def scenario():
        stop = asyncio.Event()
        server = VideoServer(FakeCamera(), FixedCaptions("hi"), "localhost", port)
        task = asyncio.create_task(server.serve(stop))
        for _ in range(50):  # wait until the server listens
            try:
                client = await websockets.connect(f"ws://localhost:{port}")
                break
            except OSError:
                await asyncio.sleep(0.05)
        async with client:
            messages = [json.loads(await asyncio.wait_for(client.recv(), 5)) for _ in range(5)]
        stop.set()
        await asyncio.wait_for(task, 5)
        return messages

    messages = asyncio.run(scenario())
    assert len(messages) == 5
    assert all(m["caption"] == "hi" and m["image"] for m in messages)
