"""End to end: start Python2/main.py like Electron does, receive video, stop it with SIGTERM."""
import asyncio
import json
import os
import signal
import subprocess
import sys

import pytest
import websockets

from backend_helpers import PYTHON2_DIR, free_port, write_test_video


@pytest.mark.skipif(sys.platform == "win32", reason="SIGTERM handling is POSIX-only")
def test_main_streams_video_with_captions_and_exits_cleanly_on_sigterm(tmp_path):
    video = write_test_video(tmp_path / "test.avi", frames=30)
    port = free_port()
    process = subprocess.Popen(
        [sys.executable, str(PYTHON2_DIR / "main.py"), "--translator", "dummy",
         "--camera", str(video), "--port", str(port)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
    )

    async def receive(count):
        for _ in range(100):
            try:
                client = await websockets.connect(f"ws://localhost:{port}")
                break
            except OSError:
                await asyncio.sleep(0.1)
        else:
            raise AssertionError("main.py never started listening")
        async with client:
            return [json.loads(await asyncio.wait_for(client.recv(), 10)) for _ in range(count)]

    try:
        messages = asyncio.run(receive(60))  # ~2 s of video: the dummy adds a word after 1.5 s
    finally:
        process.send_signal(signal.SIGTERM)
        output, _ = process.communicate(timeout=15)

    assert all(m["image"] for m in messages)
    assert any(m["caption"] == "hello" for m in messages), output
    assert process.returncode == 0, output
    assert "Shutting down" in output
    assert "Camera stopped" in output
