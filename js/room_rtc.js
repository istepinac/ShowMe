const APP_ID = "6abbaf0af8764680b7291c7b6f5a9dc0";

let roomId = '';


const queryString = window.location.search;
const urlParams = new URLSearchParams(queryString);
roomId = urlParams.get('room');


if (!roomId) {
    roomId = 'main';
}
//9300
let port; 
if(localStorage.getItem("selectedAction") == "SignLanguageTranslate.py"){
     port = 9300; 
    } else {
     port = 9840; 
    } 
let websocket = new WebSocket(`ws://localhost:${port}`); // Create a canvas element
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


websocket.onmessage = function(event) {
    const frameData = JSON.parse(event.data);
    const frameBase64 = frameData.image;

    // Decode the base64 encoded image
    const img = new Image();
    img.onload = function() {
        // Draw the image onto the canvas
        ctx.drawImage(img, 0, 0, canvasWidth, canvasHeight);

        // Dispatch a frameupdate event or do any additional processing here

        // Check if the video track is ready
        if (videoTrack.readyState === 'live') {
            // Dispatch a frameupdate event
            videoTrack.dispatchEvent(new Event('frameupdate'));
        }
    };
    img.src = 'data:image/jpeg;base64,' + frameBase64;
};

// Listen for the frameupdate event and replace the video track
videoTrack.addEventListener('frameupdate', function() {
    // Replace the video track of the local stream with the canvas stream
    localTracks[1].replaceTrack(videoTrack);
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
    localTracks = await AgoraRTC.createMicrophoneAndCameraTracks({}, {
        encoderConfig: {
            width: { min: 640, ideal: 1280, max: 1280 },
            height: { min: 480, ideal: 720, max: 720 }
        }
    });

    let player = `<div class="video__container" id="user-container-${uid}">
                <div class="video-player" id="user-${uid}" style="transform: scaleX(-1);"></div>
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