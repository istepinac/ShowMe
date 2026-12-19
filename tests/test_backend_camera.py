import time

from backend_helpers import wait_until, write_test_video
from backend.camera import Camera


def test_camera_reads_a_video_file_and_numbers_frames(tmp_path):
    video = write_test_video(tmp_path / "test.avi", frames=10)
    camera = Camera(str(video), fps=100).start()
    try:
        first = camera.wait_for_frame(0, timeout=5)
        assert first is not None
        assert first.image.shape == (240, 320, 3)
        second = camera.wait_for_frame(first.frame_id, timeout=5)
        assert second.frame_id > first.frame_id
    finally:
        camera.stop()


def test_wait_for_frame_returns_the_newest_frame_and_skips_old_ones(tmp_path):
    video = write_test_video(tmp_path / "test.avi", frames=10)
    camera = Camera(str(video), fps=200).start()
    try:
        assert camera.wait_for_frame(0, timeout=5) is not None
        time.sleep(0.2)  # many frames arrive meanwhile
        newest = camera.latest()
        frame = camera.wait_for_frame(1, timeout=5)
        assert frame.frame_id >= newest.frame_id
        assert frame.frame_id > 2, "frames in between must be skipped"
    finally:
        camera.stop()


def test_video_file_loops(tmp_path):
    video = write_test_video(tmp_path / "test.avi", frames=5)
    camera = Camera(str(video), fps=200).start()
    try:
        assert wait_until(lambda: camera.latest() is not None and camera.latest().frame_id > 12)
    finally:
        camera.stop()


def test_wait_for_frame_times_out_without_a_new_frame():
    camera = Camera("does-not-exist.avi")  # never started: no frames at all
    start = time.monotonic()
    assert camera.wait_for_frame(0, timeout=0.2) is None
    assert time.monotonic() - start < 1


def test_a_camera_that_cannot_open_keeps_retrying_and_stops_quickly(tmp_path):
    camera = Camera(str(tmp_path / "missing.avi")).start()
    time.sleep(0.2)
    start = time.monotonic()
    camera.stop()
    assert time.monotonic() - start < 2, "stop must not wait for the 2 s retry pause"
    assert not camera._thread.is_alive()
