"""ShowMe backend - the one file that starts everything.

    python Python2/main.py                      # real LSTM model, webcam 0
    python Python2/main.py --translator dummy   # test the pipeline without AI
    python Python2/main.py --camera test.mp4    # use a video file instead of the webcam
    python Python2/main.py --mode speech        # speech to text (local Whisper) instead of signs

Electron starts it when one of the "(new backend)" options is chosen.

Flow:
    Sign mode:
    Camera (thread) --newest frame--> TranslatorWorker (thread) --caption text--+
       |                                                                       |
       +--newest frame--> VideoServer (asyncio) <-------------------------------+
                              |  draw caption + JPEG (+ mirror if enabled)
                              v
                          JS frontend (ws://localhost:9300)

    Speech mode is the same, except that SpeechTranscriber (thread) takes the
    place of TranslatorWorker and listens to the microphone.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import sys

from backend import config
from backend.camera import Camera
from backend.server import VideoServer
from backend.translator import TranslatorWorker, create_translator

log = logging.getLogger("backend")


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="ShowMe backend")
    p.add_argument("--mode", default="sign", choices=["sign", "speech"],
                   help="where the captions come from: sign language or speech")
    p.add_argument("--translator", default=config.TRANSLATOR, choices=["lstm", "dummy"])
    p.add_argument("--camera", default=str(config.CAMERA_SOURCE),
                   help="webcam index (0, 1, ...) or path to a video file")
    p.add_argument("--microphone", default=None,
                   help="speech mode: microphone number or name (default: the system microphone)")
    p.add_argument("--port", type=int, default=config.WS_PORT)
    p.add_argument("--debug", action="store_true", help="more detailed logs")
    return p.parse_args()


def create_worker(args: argparse.Namespace, camera: Camera):
    if args.mode == "speech":
        from backend.speech.transcriber import create_transcriber

        microphone = args.microphone
        return create_transcriber(int(microphone) if microphone and microphone.isdigit() else microphone)
    return TranslatorWorker(camera, lambda: create_translator(args.translator))


async def run(args: argparse.Namespace) -> None:
    source = int(args.camera) if args.camera.isdigit() else args.camera
    camera = Camera(source, config.CAMERA_WIDTH, config.CAMERA_HEIGHT, config.CAMERA_FPS).start()
    worker = create_worker(args, camera).start()
    server = VideoServer(camera, worker, config.WS_HOST, args.port)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):  # SIGTERM = Electron closing the app
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:  # Windows: Ctrl+C still works via KeyboardInterrupt
            pass

    try:
        await server.serve(stop)
    finally:
        log.info("Shutting down")
        worker.stop()
        camera.stop()


def main() -> None:
    args = parse_args()
    logging.basicConfig(
        stream=sys.stdout,  # stdout: Electron shows stderr as "Error:", so normal logs go to stdout
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
