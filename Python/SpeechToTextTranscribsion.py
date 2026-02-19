from collections import deque
import cv2
import json
import base64
import threading
import asyncio
import websockets
import queue
import re
import sys
import time
from google.cloud import speech
import pyaudio

# Audio recording parameters
STREAMING_LIMIT = 240000  # 4 minutes
SAMPLE_RATE = 16000
CHUNK_SIZE = int(SAMPLE_RATE / 10)  # 100ms

# Shared deque to store the last 7 transcription results
transcriptions = deque(maxlen=7)




RED = "\033[0;31m"
GREEN = "\033[0;32m"
YELLOW = "\033[0;33m"

def get_current_time() -> int:
    return int(round(time.time() * 1000))

class ResumableMicrophoneStream:
    def __init__(self, rate: int, chunk_size: int) -> None:
        self._rate = rate
        self.chunk_size = chunk_size
        self._num_channels = 1
        self._buff = queue.Queue()
        self.closed = True
        self.start_time = get_current_time()
        self.restart_counter = 0
        self.audio_input = []
        self.last_audio_input = []
        self.result_end_time = 0
        self.is_final_end_time = 0
        self.final_request_end_time = 0
        self.bridging_offset = 0
        self.last_transcript_was_final = False
        self.new_stream = True
        self._audio_interface = pyaudio.PyAudio()
        self._audio_stream = self._audio_interface.open(
            format=pyaudio.paInt16,
            channels=self._num_channels,
            rate=self._rate,
            input=True,
            frames_per_buffer=self.chunk_size,
            stream_callback=self._fill_buffer,
        )

    def __enter__(self) -> object:
        self.closed = False
        return self

    def __exit__(self, type, value, traceback) -> None:
        self._audio_stream.stop_stream()
        self._audio_stream.close()
        self.closed = True
        self._buff.put(None)
        self._audio_interface.terminate()

    def _fill_buffer(self, in_data, *args, **kwargs):
        self._buff.put(in_data)
        return None, pyaudio.paContinue

    def generator(self):
        while not self.closed:
            data = []

            if self.new_stream and self.last_audio_input:
                chunk_time = STREAMING_LIMIT / len(self.last_audio_input)
                if chunk_time != 0:
                    if self.bridging_offset < 0:
                        self.bridging_offset = 0

                    if self.bridging_offset > self.final_request_end_time:
                        self.bridging_offset = self.final_request_end_time

                    chunks_from_ms = round(
                        (self.final_request_end_time - self.bridging_offset) / chunk_time
                    )

                    self.bridging_offset = round(
                        (len(self.last_audio_input) - chunks_from_ms) * chunk_time
                    )

                    for i in range(chunks_from_ms, len(self.last_audio_input)):
                        data.append(self.last_audio_input[i])

                self.new_stream = False

            chunk = self._buff.get()
            self.audio_input.append(chunk)

            if chunk is None:
                return
            data.append(chunk)

            while True:
                try:
                    chunk = self._buff.get(block=False)
                    if chunk is None:
                        return
                    data.append(chunk)
                    self.audio_input.append(chunk)
                except queue.Empty:
                    break

            yield b"".join(data)


def listen_print_loop(responses, stream):
    """Processes the responses from the Google Speech API and updates the subtitles."""
    for response in responses:
        if get_current_time() - stream.start_time > STREAMING_LIMIT:
            stream.start_time = get_current_time()
            break

        if not response.results:
            continue

        result = response.results[0]
        transcript = result.alternatives[0].transcript

        # Extract the last word from the transcript
        last_word = transcript.split()[-1] if transcript.split() else ""

        # Check if the last word is the same as the most recent word in the deque
        if not transcriptions or transcriptions[-1] != last_word:
            transcriptions.append(last_word)  # Append the last word if it's not a duplicate

            # Keep only the last 7 words in the deque
            while len(transcriptions) > 7:
                transcriptions.popleft()

            # Print the last word for debugging
            print("Last word added:", last_word)


def stream_audio():
    client = speech.SpeechClient()
    config = speech.RecognitionConfig(
        encoding=speech.RecognitionConfig.AudioEncoding.LINEAR16,
        sample_rate_hertz=SAMPLE_RATE,
        language_code="en-US",
        max_alternatives=1,
    )
    streaming_config = speech.StreamingRecognitionConfig(
        config=config, interim_results=True
    )

    mic_manager = ResumableMicrophoneStream(SAMPLE_RATE, CHUNK_SIZE)

    with mic_manager as stream:
        audio_generator = stream.generator()
        requests = (
            speech.StreamingRecognizeRequest(audio_content=content)
            for content in audio_generator
        )

        responses = client.streaming_recognize(streaming_config, requests)
        listen_print_loop(responses, stream)


async def stream_video(websocket, path):
    """Streams video with live subtitles to a websocket."""
    cap = cv2.VideoCapture(0)

    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # Combine the last 7 words for the subtitles
        combined_subtitles = " ".join(list(transcriptions))
        sentence_length = len(combined_subtitles)

        title_width = sentence_length * 17

        # Frame dimensions
        height, width, channels = frame.shape
        middle_x = width // 2

        # Define background color and position
        title_background_color = (100, 200, 50)  # BGR format
        left_side_x = middle_x - (title_width // 2)
        right_side_x = middle_x + (title_width // 2)

        # Create a blank image for the background
        blank_image = frame.copy()

        cv2.rectangle(blank_image, (left_side_x, 600), (right_side_x, 640), title_background_color, -1)
        result = cv2.addWeighted(frame, 1, blank_image, 0.5, 0)
        cv2.putText(result, combined_subtitles, (left_side_x + 5, 630), 
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2, cv2.LINE_AA)

        # Encode the result image
        _, buffer = cv2.imencode('.jpg', result)
        frame_base64 = base64.b64encode(buffer).decode('utf-8')

        frame_data = {
            'image': frame_base64
        }

        await websocket.send(json.dumps(frame_data))

    cap.release()



def start_audio_thread():
    audio_thread = threading.Thread(target=stream_audio)
    audio_thread.start()
    return audio_thread


async def main_logic(websocket, path):
    audio_thread = threading.Thread(target=stream_audio)
    audio_thread.start()  # Start the audio processing in a separate thread
    await stream_video(websocket, path)  # Continue with video streaming in the main thread
    audio_thread.join()  # Wait for the audio thread to finish (in case it terminates)



start_server = websockets.serve(main_logic, "localhost", 9840)

asyncio.get_event_loop().run_until_complete(start_server)
asyncio.get_event_loop().run_forever()
