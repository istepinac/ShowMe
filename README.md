# 📹 ShowMe

### AI-Powered Video Calling with Real-Time Sign Language Translation

**ShowMe** is a desktop video calling application designed to improve communication for deaf and non-verbal users.

In addition to standard video call functionality, ShowMe uses an AI model to recognize sign language gestures and translate them into real-time subtitles during a live call.

This project combines modern web technologies, machine learning, and real-time communication protocols into a single cross-platform desktop application.

---

## 🚀 Features

* 🎥 Real-time video calls
* 🔊 Audio communication
* ✋ Sign language recognition using AI
* 💬 Live subtitle generation
* 🧠 Context-aware sentence correction via AI API
* 🌐 Real-time video stream processing
* 🎨 Clean and intuitive user interface
* 🌙 Light / Dark theme support

---

## 🧠 How Sign Language Recognition Works

ShowMe uses a **Long Short-Term Memory (LSTM)** neural network to analyze sequences of hand movements and facial expressions.

Unlike traditional frame-by-frame models, LSTM:

* Processes entire motion sequences
* Remembers previous frames
* Understands gesture context
* Improves recognition accuracy

The AI pipeline is built using:

* **TensorFlow**
* **TensorBoard**
* **OpenCV**
* **MediaPipe**

---

## 🏗️ Tech Stack

## Local configuration

Electron and the Python scripts read configuration from one root-level `.env`
file. Create it locally (it is intentionally ignored by Git):

```sh
cat > .env <<'EOF'
# Optional: set this only if you need to override automatic Python selection.
# PYTHON_EXECUTABLE=/absolute/path/to/python
SHOWME_DATA_PATH=Data_Frames/IdejaGodine2
SHOWME_MODEL_PATH=h5_files/ideja3.h5
OPENAI_API_KEY=put_a_new_key_here
FIREBASE_API_KEY=your_firebase_web_api_key
# GOOGLE_APPLICATION_CREDENTIALS=/absolute/path/to/google-service-account.json
EOF
```

Edit `.env` and set `OPENAI_API_KEY` for sign language translation. Set
`GOOGLE_APPLICATION_CREDENTIALS` to the path of a Google Cloud service-account
JSON file for speech-to-text. Keep server credentials local: `.env` and
credential JSON files are ignored by Git.

### Getting the Firebase web API key

In the Firebase console, open the existing **showme-4de6e** project, then go to
**Project settings → General → Your apps**. Select the web app and copy the
`apiKey` value from its Firebase SDK configuration. Add it as
`FIREBASE_API_KEY` in the root `.env`. Do not create a new Firebase project
just to obtain this key. If you cannot access the project or its web app
configuration, ask a project administrator to provide the key through the
team's approved secure channel.

The Firebase web API key is loaded by Electron from `FIREBASE_API_KEY` in
`.env`, rather than being hardcoded in `meet.html`. It is still delivered to
the renderer at runtime and is not a secret. Restrict its allowed APIs and
applications in Google Cloud where compatible with the Electron app, and secure
Firestore/Realtime Database with Firebase Security Rules. Never put server
credentials in renderer code.

Then install the Node dependencies with `npm install` and launch with `npm start`.
Python and the dependencies imported by the selected Python script must also be
installed on the machine. By default, the app uses the Python executable in the
repository's `ShowMe/` virtual environment when it exists, then falls back to
the system Python. Set `PYTHON_EXECUTABLE` only when you intentionally need to
override that selection. The app defaults to the included model and data paths;
set `SHOWME_MODEL_PATH` or `SHOWME_DATA_PATH` to override them (relative paths
are from the repository root).

The `.env` file keeps local settings consistent between Electron and Python;
it does not install dependencies or package Python for customer machines.

## Local pre-commit setup

ShowMe uses [pre-commit](https://pre-commit.com/) with
[Gitleaks](https://github.com/gitleaks/gitleaks) to check staged changes for
hardcoded secrets before a commit is created.

### Prerequisites

- Python 3
- [pre-commit](https://pre-commit.com/) 3.0.0 or newer

Go does not need to be installed separately: pre-commit's `golang` hook
environment downloads and manages the required Go toolchain.

### Install the hook

Run these commands from the repository root.

**Windows (PowerShell):**

```powershell
py -m pip install --user pre-commit
pre-commit install
```

**macOS (Homebrew):**

```sh
brew install pre-commit
pre-commit install
```

**Linux:**

Install `pipx` using your distribution's package manager, then run:

```sh
pipx install pre-commit
pre-commit install
```

Using Homebrew or pipx avoids installing packages into an externally managed
Python environment (PEP 668). You can also install pre-commit in a dedicated
Python virtual environment if preferred.

The first run may take a little longer while pre-commit creates the Gitleaks
hook environment. Once installed, the hook runs automatically on staged changes
whenever you run `git commit`. If it detects a secret, the commit is blocked;
remove the secret or replace it with a local environment variable before
committing.

### Run a scan manually

Run the hook against the currently staged changes:

```sh
pre-commit run gitleaks
```

The Gitleaks hook uses `--staged`, so this checks only staged changes.
Passing `--all-files` to pre-commit does not turn this hook into a full
repository scan.

For a full scan, install the [Gitleaks CLI](https://github.com/gitleaks/gitleaks/releases)
and choose the scope you want:

```sh
# Scan files in the current working tree
gitleaks dir . -v

# Scan the repository's Git history
gitleaks git . -v
```

Each developer needs to run `pre-commit install` once in their local clone.
The shared hook configuration is stored in `.pre-commit-config.yaml`; the
installed Git hook itself lives in the local `.git` directory and is not
committed to the repository.
### New modular backend (`Python2/`)

`Python2/` contains a rewritten sign-language backend next to the old
`Python/` scripts (which are unchanged). Choose **"Sign language translate
(new backend)"** on the start screen to use it. It reads the same `.env`.

```sh
pip install -r Python2/requirements.txt        # Python 3.9-3.12; pins mediapipe 0.10.21 + tensorflow 2.19.1
python Python2/main.py --translator dummy       # test camera -> JS without the model
python Python2/main.py                          # real LSTM model
python Python2/main.py --mode speech            # speech to text
```

**Speech to text** uses two models on your own computer: Parakeet writes while
you talk, Whisper corrects the finished sentence. No Google account, no key,
and no audio leaves the machine. The first start downloads both (about
2.3 GB) and needs internet; after that it works offline. In the app choose
**"Speech to text (new backend, local Whisper)"**. Optional settings in `.env`:

```sh
SHOWME_SPEECH_ENGINE=both             # both, parakeet (fastest), whisper
SHOWME_WHISPER_MODEL=large-v3-turbo   # default for hr: a version trained further on Croatian
SHOWME_WHISPER_DEVICE=auto            # auto, cuda (NVIDIA), mps (Apple GPU), cpu
SHOWME_SPEECH_LANGUAGE=hr
```

All changes on this branch, and why, are described in `CHANGES.md`.

---

### Frontend

* HTML
* CSS
* JavaScript

### Desktop Framework

* **Electron**

Electron allows building cross-platform desktop applications using web technologies.

---

### Backend (AI Engine)

* **Python**
* NumPy
* TensorFlow
* OpenCV
* MediaPipe

Python was chosen for its powerful machine learning ecosystem and extensive AI support.

---

### Real-Time Communication

* **WebSocket**
  → Transfers processed video frames from Python to JavaScript

* **WebRTC**
  → Enables low-latency peer-to-peer audio/video streaming

* **Agora**
  → Handles global real-time video call infrastructure

---

## 🖥️ System Architecture

1. User camera captures video input
2. Python processes video using OpenCV & MediaPipe
3. LSTM model analyzes gesture sequences
4. Model outputs translated text
5. Subtitles are rendered over the video frame
6. Processed frames are sent via WebSocket
7. JavaScript forwards the stream using WebRTC
8. Agora distributes the stream to all participants

---

## 📂 Project Structure (Simplified)

```
/frontend
    index.html
    styles.css
    main.js

/backend
    DataCollection.py
    DataTraining.ipynb
    SLRecognition.py

/electron
    main.js
```

---

## 🧪 Model Training Process

1. Gesture data collection (`DataCollection.py`)
2. Saving gesture sequences in `.npy` format
3. Sequence preprocessing
4. LSTM model training
5. Optimization using Adam optimizer
6. Loss function: Categorical Crossentropy
7. Accuracy tracking with Categorical Accuracy
8. Model saved in `.h5` format

---

## 🎨 User Interface

### Home Screen

* Create Meeting
* Join Meeting
* Settings

### Call Screen

* Live video feed
* Real-time subtitles
* Participant list
* Chat
* Microphone & camera controls
* Meeting link sharing

The UI focuses on:

* Simplicity
* Accessibility
* Usability

---

## 🔐 Security & Privacy

* WebRTC encrypted communication
* Scalable infrastructure via Agora
* Local video processing before transmission

---

## 🎯 Project Goal

ShowMe aims to:

* Improve accessibility in digital communication
* Reduce communication barriers
* Integrate AI into meaningful real-world applications
* Combine machine learning with real-time video systems

---
