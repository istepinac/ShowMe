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
