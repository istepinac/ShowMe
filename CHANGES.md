# Changes on the `restructure` branch

This document describes **everything** that changed compared with `main`,
**why**, and **how to undo it** if you decide you do not want a change.

The JavaScript changes get the most detail because the JS side is Ivan's area.
Every change has a *keep / remove* suggestion, but the decision is yours.

---

## Summary

| # | What | Files | Can it break existing behaviour? |
|---|---|---|---|
| 1 | New modular Python backend, **in a new folder** | `Python2/` | No. The old `Python/` is untouched. |
| 2 | The video sent into the call comes from Python (with captions), not straight from the camera | `js/room_rtc.js` | Yes, this changes behaviour. See [J1](#j1). |
| 3 | JS reconnects to Python on its own if the connection drops or Python starts late | `js/room_rtc.js` | No |
| 4 | Own preview is not mirrored while a Python script runs | `js/room_rtc.js` | Slightly, see [J3](#j3) |
| 5 | New option "Sign language translate (new backend)" | `strtmeet.html` | No. The default option is unchanged. |
| 6 | Electron may start `Python2/main.py`, finds the venv itself, stops Python on quit | `renderer.js` | No |
| 7 | Python processes never overlap: a new script starts only after the old one has exited | `renderer.js` | No. See [R5](#r5). |
| 8 | Dependencies pinned so they install together: mediapipe 0.10.21 + TensorFlow 2.19.1 | `Python2/requirements.txt` | No. See [P2](#p2). |
| 9 | Tests for `Python2/` and `renderer.js`; CI installs the requirements, lints and tests `Python2/` | `tests/`, `.github/workflows/ci.yml` | No. See [Tests and CI](#tests-and-ci). |
| 10 | `.gitignore` + README | `.gitignore`, `README.md` | No |

**Not changed:** the whole `Python/` folder, Ivan's `.env` system (it is
reused by `Python2/`), `meet.html`, CSS, images, models and data.

---

## How to try it

1. Create `.env` as described in the README (Ivan's system, nothing new).
2. Install the packages into a Python 3.9-3.12 venv:
   `pip install -r Python2/requirements.txt` (see [P2](#p2)).
3. **First without the model**, to check camera → Python → JS:
   `python Python2/main.py --translator dummy`. The log must show
   `Camera 0 opened at ...` and `Sending video on ws://localhost:9300`.
4. `npm start`, then choose **"Sign language translate (new backend)"**.
   The caption "hello this is a test" grows every 1.5 s.
5. Then the real model: leave `TRANSLATOR = "lstm"` (default) in
   `Python2/backend/config.py` and choose the new backend again.

---

# JavaScript and Electron (in detail)

## `js/room_rtc.js`

The biggest JS change. The file went from 216 to 282 lines, in four places.

### <a id="j1"></a>J1. The call gets Python's video, not the raw camera ⚠️ changes behaviour

**Before (`main`):**
```js
localTracks = await AgoraRTC.createMicrophoneAndCameraTracks(...);   // plain camera
...
videoTrack.addEventListener('frameupdate', function() {
    localTracks[1].replaceTrack(videoTrack);
});
```
Python sends processed frames (with captions) to a canvas, and for **every**
frame the code dispatches its own `frameupdate` event, which replaces the camera
in the call with the canvas (`replaceTrack`). Agora 4.20.1 has that method, so
this can work in principle, but it has three weaknesses:
- `replaceTrack` is called **30 times per second**, although once is enough.
- Python starts sending frames before `joinStream` has created `localTracks`.
  For those first frames `localTracks[1]` does not exist, so every frame throws
  (`Cannot read properties of undefined`).
- Agora and Python **open the same camera at the same time**. On macOS that
  usually works; on Windows the camera is often exclusive, so one of them gets no picture.

**Now:**
```js
if (usesProcessingVideo) {
    const microphoneTrack = await AgoraRTC.createMicrophoneAudioTrack();
    const customVideoTrack = AgoraRTC.createCustomVideoTrack({ mediaStreamTrack: videoTrack });
    localTracks = [microphoneTrack, customVideoTrack];
} else {
    localTracks = await AgoraRTC.createMicrophoneAndCameraTracks(...);   // as before
}
```
When a Python script is selected, the canvas (Python's video with captions) is
published from the start as an Agora *custom video track*, Agora's official way
to send your own video. The `frameupdate` / `replaceTrack` block is removed, and
Agora no longer opens the camera: only Python holds it.

**Why:** the other participant reliably sees the captions from the first
moment, without 30 replacements per second and without fighting over the camera.

**Watch out for:**
- Until Python sends its first frame, the other participant sees black. With the
  new backend that is about a second (the model loads in the background while
  video already streams); with the old scripts it lasts until TensorFlow has
  loaded. Before, the other participant saw the camera immediately.
- The camera button (`toggleCamera`) now mutes the canvas track. The other side
  sees no picture, but **Python still holds the camera** (the camera light stays on).
- The canvas is 1180×640 while the camera is 16:9 (1280×720), so the picture is
  slightly stretched. This was already the case; not touched.

**Suggestion:** keep. **To undo:** `git revert` the JS commit, or keep only the
`else` branch in `joinStream` and restore the `frameupdate` block.

### <a id="j2"></a>J2. Automatic reconnect to Python

**Before:** `new WebSocket(...)` once, right when the page loads. If Python is
not ready yet (and it is not: TensorFlow needs a few seconds), the connection
fails and **is never retried**. The canvas stays black until the page is reloaded.

**Now:** `connectProcessingSocket()` connects, and when the connection closes,
`scheduleReconnect()` retries after 1 s, then 2, 4, 8 and every 8 s after that.
A successful connection resets the delay to 1 s. When the page closes
(`beforeunload`) the socket is closed cleanly and reconnecting stops.

It connects **only when a Python script is selected** (`usesProcessingVideo`).

**Suggestion:** keep. J1 is not reliable without it.

### <a id="j3"></a>J3. Own preview is not mirrored while Python runs

**Before:** the own video always had `style="transform: scaleX(-1);"`, mirrored like a selfie.

**Now:**
```js
const selfViewStyle = usesProcessingVideo ? '' : 'transform: scaleX(-1);';
```
- **Plain camera:** mirrored as before.
- **Python video:** not mirrored, because Python draws the **caption text** into
  the picture. A mirrored preview would show the caption **backwards**.

The new backend deliberately **does not mirror** the picture
(`MIRROR_OUTPUT = False`), so everyone (you and the other participant) sees the
real orientation and a readable caption. The old `Python/SignLanguageTranslate.py`
does not mirror either, so it behaves the same.

**Watch out for:** hand movements in your own preview look "reversed" (your left
hand is on the right), unlike a selfie camera. If that bothers you, the fix is to
let **JS draw the caption** (Python already sends a `caption` field); then the
picture can be mirrored without reversing the text. That would be the next change.

**Suggestion:** keep while Python draws the caption.

### <a id="j4"></a>J4. Ports and the list of scripts in one place

**Before:**
```js
if (localStorage.getItem("selectedAction") == "SignLanguageTranslate.py") port = 9300;
else port = 9840;
```

**Now:**
```js
const websocketPorts = {
    "main.py": 9300,                       // new backend (Python2/)
    "SignLanguageTranslate.py": 9300,      // old script (Python/)
    "SpeechToTextTranscribsion.py": 9840,  // old script (Python/)
};
const usesProcessingVideo = <the selected script is in this list>;
```
The speech-to-text name and port are **Ivan's** (`Transcribsion`, 9840), so
`Python/` does not need to change.

**Suggestion:** keep. A new script is one more line.

---

## `strtmeet.html`

One line added to **both** drop-downs (Create and Join):
```html
<option value="main.py">Sign language translate (new backend)</option>
```
The default (first) option is still the old `SignLanguageTranslate.py`, so
nothing changes for existing users until they pick the new backend.

`js/strtmeet.js` is unchanged. It already sends the selected `value` to Electron
and stores it in `localStorage`.

**Suggestion:** keep while the new backend is being tested. Once it proves
itself, remove the old option and make `main.py` the only sign-language choice.

---

## `renderer.js` (Electron main process)

Ivan's `.env` system is **kept completely**. Changes:

### R1. The allow-list knows about `Python2/`
**Before:** `allowedScripts = new Set([...])`, all scripts in `Python/`.
**Now:** `PYTHON_SCRIPTS` maps name → path. The security check (unknown scripts
are rejected) is unchanged.
```js
'main.py': path.join('Python2', 'main.py'),
```
**Without this** Electron refuses to start `main.py` ("Unknown Python script requested").

### R2. Which Python is used
**Before:** `PYTHON_EXECUTABLE` from `.env`, otherwise `python3` (or `python` on Windows).
**Now**, in this order:
1. `PYTHON_EXECUTABLE` from `.env` (as before, still wins),
2. the virtual environment in the folder `ShowMe/` (`ShowMe/bin/python3` or `ShowMe\Scripts\python.exe`), if it exists,
3. `python3` / `python`.

**Why:** without `.env`, Electron would otherwise start the system Python, which
has no TensorFlow. **Suggestion:** keep; harmless when `ShowMe/` does not exist.

### R3. `PYTHONUNBUFFERED=1`
When its output goes to a pipe instead of a terminal, Python prints in large
chunks, so messages reached Electron late. This sends them immediately.

### R4. Python is stopped when the app quits
`app.on('before-quit', ...)` stops the Python process and **pauses quitting
until it has exited**. Before, Python could keep running in the background,
holding the camera and port 9300, so the next start failed ("address already in use").
The app exits **only after every Python process is confirmed exited**: if one
survives even SIGKILL, ShowMe stays open (reopening its window if it was already
closed) and shows an error with the process id; quitting again retries. See [R5](#r5).

### <a id="r5"></a>R5. Python processes never overlap 🐞 (review fix)
**Before:** switching scripts called `kill()` on the old process and then
`spawn()`ed the new one immediately. `kill()` only **sends** a signal; the old
process exits some time later, so for a moment both ran and the new one could
fail with "can't open camera" or "address already in use". The
`pythonProcess === child` check only protected the reference, not the camera or port.

**Now** the start/stop lifecycle is serialized and tracks every process until it has really exited:
- `liveChildren` holds every Python process that has not emitted `close` yet,
  including one that is currently being stopped. A new process is spawned
  **only when it is empty**, so two backends can never overlap.
- All `run-python-script` / `stop-python-script` requests and quitting go
  through one queue (`enqueue`), so they never overlap either.
- Stopping sends SIGTERM and waits for `close`. After `STOP_TIMEOUT_MS` (10 s;
  `main.py` needs up to ~8 s in the worst case) the process gets SIGKILL. If it
  has still not exited `KILL_TIMEOUT_MS` (5 s) later, it is **not** treated as
  stopped: it stays in `liveChildren`, the pending start is aborted and the page
  gets `Error: Python (pid …) has not exited even after SIGKILL. Not starting …`.
  Starting works again as soon as that process finally exits.
- If newer requests arrived meanwhile, the stale ones are skipped, so rapid
  switching ends with only the last choice running.
- An unknown script name is rejected **before** anything is stopped.
- A Python that fails to spawn (e.g. missing interpreter) is not tracked as
  running, so it cannot block the next start.
- **Quitting** always waits in the queue: for requests already in progress
  (including a stop whose process has not exited yet) and for every live process.
  `enqueue()` returns the task's own result, so a failed stop reaches the quit
  handler instead of being swallowed by the queue, and `app.quit()` runs only
  after a successful stop.

Covered by `tests/renderer.test.js` (13 tests: rapid switching 12 times, stop,
SIGKILL fallback, a process that survives SIGKILL, quitting during a stop or a
queued start, quitting while a process survives SIGKILL, spawn failure). Each
review round added tests for its findings, and each earlier implementation
fails exactly those tests.

### R6. Small things
`require('fs')` once at the top instead of twice inside a function; the unused `exec` import is removed.

---

# Python

## `Python/`: untouched
All old scripts work exactly as on `main`.

## `Python2/`: the new backend

| File | Role |
|---|---|
| `main.py` | Starts everything and shuts it down cleanly (on SIGTERM from Electron) |
| `backend/config.py` | All settings; **reads the model path from the same `.env`** (`SHOWME_MODEL_PATH`) |
| `backend/camera.py` | The only code that opens the camera; keeps the newest frame in its own thread |
| `backend/translator.py` | Model slot (`Translator`), `DummyTranslator` for testing, the thread that runs the model |
| `backend/sign/features.py` | MediaPipe Holistic, 1662 numbers per frame (same as training) |
| `backend/sign/sentence.py` | Builds a stable sentence; **fixes a bug** in the stability check |
| `backend/sign/lstm.py` | Model `ideja3.h5` as a `Translator`; no training code |
| `backend/overlay.py` | Draws the caption, scaled to the camera resolution |
| `backend/server.py` | WebSocket on 9300, **same message format** as the old scripts (`{"image": ...}`) plus a `caption` field |

The main difference from the old scripts: camera, model and sending run **at the
same time**, so a slow model no longer slows the video down.

The stability fix in `sentence.py`: the old check
`np.unique(predictions[-10:])[0] == np.argmax(res)` compared only the **smallest**
class index among the last 10 predictions. It accepted unstable runs like
`[0,0,0,2,0,0,0,0,0,0]` and rejected stable ones like `[0,3,3,3,3,3,3,3,3,3]`.
The new check requires all of the last 10 predictions to agree.

### <a id="p1"></a>P1. Logs go to stdout
`renderer.js` shows everything on stderr as "Error: ...", so the new backend
writes normal messages to stdout. Real errors still go to stderr.

### <a id="p2"></a>P2. Pinned dependencies ⚠️ also relevant for the old code (review fix)
- **`mediapipe==0.10.21`.** Since **0.10.30**, `pip install mediapipe` no longer
  ships `mp.solutions` (Holistic), which both the old and the new code use.
  0.10.21 is the last version that has it; it supports Python 3.9-3.12.
- **`tensorflow==2.19.1`.** mediapipe 0.10.21 requires `protobuf>=4.25.3,<5`.
  TensorFlow 2.20+ requires a newer protobuf (2.22: `>=6.31.1`), so those
  versions cannot be installed together with mediapipe. With TensorFlow unpinned,
  pip only succeeded by backtracking to 2.19.1 on its own, which is fragile.
  2.19.1 is the newest TensorFlow that accepts protobuf 4.x.
- `numpy<2` and `protobuf>=4.25.3,<5` are written out explicitly; both pins above already require them.

**Checked:**
- pip's resolver resolves the file on macOS arm64 (Python 3.11 and 3.12),
  Linux x86_64 (3.11 and 3.12) and Windows x86_64 (3.11). Every one gets
  tensorflow 2.19.1, keras 3.16.0, protobuf 4.25.9, numpy 1.26.4.
- In a clean Python 3.11 venv with exactly those versions, `ideja3.h5` loads
  into the architecture in `lstm.py`, and `model(x)` and `model.predict(x)`
  give identical probabilities. Keras 3 warned about `input_shape=` on the
  first LSTM layer, so the model now starts with an `Input` layer (same
  weights, same output, no warning).
- CI installs the file in a clean environment on Python 3.11 and 3.12 on every
  pull request (see below).

---

# Tests and CI

Ivan's CI only linted `Python/` and `tests/` and had no tests for the new
backend, so a green run said nothing about `Python2/`. Now (review fix):

**`.github/workflows/ci.yml`**
- JavaScript job: also runs `node --test "tests/**/*.test.js"`.
- Python job, on Python **3.11 and 3.12**:
  1. installs `libgl1` / `libglib2.0-0` (needed by OpenCV, which mediapipe pulls in),
  2. installs `Python2/requirements.txt` in the fresh environment; this fails
     with `ResolutionImpossible` if the pins ever stop fitting together,
  3. runs Ruff with Ivan's rules on `Python`, **`Python2`** and `tests`,
  4. runs pytest.

**New tests** (`tests/`)

| File | What it checks |
|---|---|
| `renderer.test.js` | The Python lifecycle in `renderer.js` with fake Electron and fake processes that hold "the camera" until they exit: rapid switching, stop, SIGKILL fallback, a process that survives SIGKILL (no replacement, no quit), quitting during a stop or a queued start, spawn failure, unknown scripts |
| `test_backend_config.py` | `.env` parsing rules and model paths |
| `test_backend_sentence.py` | Sentence rules, including the old stability bug |
| `test_backend_camera.py` | Camera on a generated video file: numbering, newest frame wins, looping, retry and fast stop |
| `test_backend_translator.py` | The worker updates the caption, survives a failing frame and a model that cannot load |
| `test_backend_server.py` | Message format, the caption is drawn on a copy, old captions are hidden, streaming over a real WebSocket |
| `test_backend_main.py` | Starts `Python2/main.py` like Electron does, receives video with captions, stops it with SIGTERM, checks the clean exit |
| `test_backend_model.py` | `ideja3.h5` loads with the pinned TensorFlow; MediaPipe has `solutions` and gives 1662 values; the full LSTM translator runs. Skipped where TensorFlow/MediaPipe are not installed |

Locally (Python 3.11, without MediaPipe because it has no Linux ARM build):
Ruff clean, pytest 29 passed and 3 skipped (the MediaPipe ones, which run in CI),
ESLint clean, Node tests 13 passed.

---

# Known limitations and open questions

1. **Not yet tested with a real camera, the real model on live video, inside
   Electron, or in a real Agora call.** See "How to try it".
2. OpenCV cannot draw č, ć, đ, š, ž. For Croatian words JS should draw the caption (the `caption` field already exists).
3. The old `Python/SignLanguageTranslate.py` exits without `OPENAI_API_KEY`
   although it never calls `grammar()`. Suggestion: make the key optional.
4. Nothing sends `stop-python-script` when you leave a call, so Python keeps
   running (and holding the camera) until another script starts or the app quits.
5. Agora's `APP_ID` is in the code and calls run without tokens. Unchanged.
6. `nodeIntegration: true` / `contextIsolation: false` in Electron. Unchanged.
7. If the model processes fewer than ~30 frames per second, the 30-frame window
   covers more than a second and recognition may suffer. The new backend logs
   its speed every 10 s (`Translator speed: X frames/s`).
