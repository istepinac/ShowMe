const APP_ID = "6abbaf0af8764680b7291c7b6f5a9dc0";

let roomId = '';


const queryString = window.location.search;
const urlParams = new URLSearchParams(queryString);
roomId = urlParams.get('room');


if (!roomId) {
    roomId = 'main';
}
// Which Python script was chosen on the start screen (strtmeet.html) and which
// WebSocket port that script sends its processed video on.
const selectedAction = localStorage.getItem("selectedAction");
const websocketPorts = {
    "main.py": 9300,                       // new backend (Python2/), sign language
    "main.py --mode speech": 9300,         // new backend (Python2/), speech to text
    "SignLanguageTranslate.py": 9300,      // old sign script (Python/)
    "SpeechToTextTranscribsion.py": 9840,  // old speech script (Python/)
};
const port = websocketPorts[selectedAction] || 9300;
// true = the video sent into the call comes from Python (with captions), not straight from the camera
const usesProcessingVideo = Object.prototype.hasOwnProperty.call(websocketPorts, selectedAction);

// Reconnect state: Python needs a few seconds to start (TensorFlow), so the
// first connection attempts usually fail; we keep retrying with a growing delay.
let websocket = null;
let reconnectTimer = null;
let reconnectDelayMs = 1000;
const maxReconnectDelayMs = 8000;
let pageIsClosing = false;

const canvas = document.createElement('canvas');
const ctx = canvas.getContext('2d');

// Set the canvas dimensions
const canvasWidth = 1180; // Set the width of the canvas
const canvasHeight = 640; // Set the height of the canvas
canvas.width = canvasWidth;
canvas.height = canvasHeight;

// Create a MediaStream object
const stream = canvas.captureStream();

// Access the video track from the MediaStream
const videoTrack = stream.getVideoTracks()[0];

let scheduleReconnect = () => {
    if (pageIsClosing) {
        return;
    }

    if (reconnectTimer) {
        return;
    }

    reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connectProcessingSocket();
    }, reconnectDelayMs);
    reconnectDelayMs = Math.min(reconnectDelayMs * 2, maxReconnectDelayMs);
};

let connectProcessingSocket = () => {
    websocket = new WebSocket(`ws://localhost:${port}`);

    websocket.onopen = () => {
        reconnectDelayMs = 1000;
        console.log(`Connected to processing websocket on port ${port}.`);
    };

    websocket.onmessage = async (event) => {
        const frameData = JSON.parse(event.data);
        const frameBase64 = frameData.image;

        // Decode the base64 encoded image
        const img = new Image();
        img.onload = function() {
            // Draw the image onto the canvas
            ctx.drawImage(img, 0, 0, canvasWidth, canvasHeight);
        };
        img.src = 'data:image/jpeg;base64,' + frameBase64;
    };

    websocket.onerror = (error) => {
        console.error('WebSocket error:', error);
    };

    websocket.onclose = () => {
        if (pageIsClosing) {
            return;
        }

        console.warn(`Processing websocket on port ${port} closed; retrying...`);
        scheduleReconnect();
    };
};

if (usesProcessingVideo) {
    connectProcessingSocket();
}

window.addEventListener('beforeunload', () => {
    pageIsClosing = true;

    if (reconnectTimer) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
    }

    if (websocket && websocket.readyState < WebSocket.CLOSING) {
        websocket.close();
    }
});


let uid = sessionStorage.getItem('uid')

if(!uid){
    uid = String(Math.floor(Math.random() * 10000))
    sessionStorage.setItem('uid', uid)
}


document.getElementById('userName').textContent = localStorage.getItem('username');
let username= localStorage.getItem('username')
 

let token = null;
let client;

let rtmClient;
let channel;


let localTracks = [];
let remoteUsers = {};


let joinRoomInit = async () => {
 
    rtmClient = await AgoraRTM.createInstance(APP_ID) 
    await rtmClient.login({uid,token})

    await rtmClient.addOrUpdateLocalUserAttributes({'name':username})

    channel = await rtmClient.createChannel(roomId)
    await channel.join()


    channel.on('ChannelMessage', handleChannelMessage);
    channel.on('MemberJoined', handleMemberJoined)
    channel.on('MemberLeft', handleMemberLeft)
 
    addBotMessageToDom(`🤖Welcome to the meet ${username}! 👋`)

    getMembers()

    client = AgoraRTC.createClient({ mode: 'rtc', codec: 'vp8' });
    await client.join(APP_ID, roomId, token, uid);

    client.on('user-published', handleUserPublished);
    client.on('user-left', handleUserLeft);

    joinStream();
};

let joinStream = async () => {
    // With a Python script running, publish the canvas (Python's video with captions)
    // instead of the raw camera, so the other people in the call see the captions.
    if (usesProcessingVideo) {
        const microphoneTrack = await AgoraRTC.createMicrophoneAudioTrack();
        const customVideoTrack = AgoraRTC.createCustomVideoTrack({
            mediaStreamTrack: videoTrack,
        });
        localTracks = [microphoneTrack, customVideoTrack];
    } else {
        localTracks = await AgoraRTC.createMicrophoneAndCameraTracks({}, {
            encoderConfig: {
                width: { min: 640, ideal: 1280, max: 1280 },
                height: { min: 480, ideal: 720, max: 720 }
            }
        });
    }

    // Own camera preview is mirrored like a selfie. The processed video from Python is
    // NOT mirrored, otherwise the captions drawn into it would read backwards.
    const selfViewStyle = usesProcessingVideo ? '' : 'transform: scaleX(-1);';
    let player = `<div class="video__container" id="user-container-${uid}">
                <div class="video-player" id="user-${uid}" style="${selfViewStyle}"></div>
              </div>`;

    

    document.getElementById('streams__container').insertAdjacentHTML('beforeend', player);
    document.getElementById(`user-container-${uid}`).addEventListener('click', expandVideoFrame);

    localTracks[1].play(`user-${uid}`);
    await client.publish([localTracks[0], localTracks[1]]);
};

let handleUserPublished = async (user, mediaType) => {
   
    remoteUsers[user.uid] = user;

    await client.subscribe(user, mediaType);

    let player = document.getElementById(`user-container-${user.uid}`);

    if (player === null) {
        player = `<div class="video__container" id="user-container-${user.uid}">
                    <div class="video-player" id="user-${user.uid}"></div>
                </div>`;

        document.getElementById('streams__container').insertAdjacentHTML('beforeend', player);
        document.getElementById(`user-container-${user.uid}`).addEventListener('click', expandVideoFrame);
    }

    if (displayFrame.style.display) {
        let videoFrame = document.getElementById(`user-container-${user.uid}`);
        videoFrame.style.height = '100px';
        videoFrame.style.width = '100px';
    }

    if (mediaType === 'video') {
        user.videoTrack.play(`user-${user.uid}`);
    }

    if (mediaType === 'audio') {
        user.audioTrack.play();
    }

};

let handleUserLeft = async (user) => {
    delete remoteUsers[user.uid];
    document.getElementById(`user-container-${user.uid}`).remove();
    decrementUserCount()

    if (userIdInDisplayFrame === `user-container-${user.uid}`) {
        displayFrame.style.display = null;

        

        let videoFrames = document.getElementsByClassName('video__container');
        for (let i = 0; videoFrames.length > i; i++) {
            videoFrames[i].style.height = '300px';
            videoFrames[i].style.width = '300px';
        }
    }
};

let toggleCamera = async (e) => {
    let button = e.currentTarget;

    if (localTracks[1].muted) {
        await localTracks[1].setMuted(false);
        button.classList.add('active');
    } else {
        await localTracks[1].setMuted(true);
        button.classList.remove('active');
    }
};

let toggleMic = async (e) => {
    let button = e.currentTarget;

    if (localTracks[0].muted) {
        await localTracks[0].setMuted(false);
        button.classList.add('active');
    } else {
        await localTracks[0].setMuted(true);
        button.classList.remove('active');
    }
};

document.getElementById('cameraButton').addEventListener('click', toggleCamera);
document.getElementById('muteButton').addEventListener('click', toggleMic);

joinRoomInit();
