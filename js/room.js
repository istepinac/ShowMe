let displayFrame = document.getElementById('stream__box');
let videoFrames = document.getElementsByClassName('video__container');
let userIdInDisplayFrame = null;
let lastClickedUserId = null; // Keep track of the last clicked user ID

let expandVideoFrame = (e) => {
  let child = displayFrame.children[0];
  if (child) {
    document.getElementById('streams__container').append(child);
  }

  displayFrame.style.display = 'block';
  displayFrame.appendChild(e.currentTarget);
  userIdInDisplayFrame = e.currentTarget.id;
  lastClickedUserId = userIdInDisplayFrame; // Update last clicked user ID

  for (let i = 0; i < videoFrames.length; i++) {
    if (videoFrames[i].id != userIdInDisplayFrame) {
      videoFrames[i].style.height = '170px';
      videoFrames[i].style.width = '170px';
    }
  }
};

for (let i = 0; i < videoFrames.length; i++) {
  videoFrames[i].addEventListener('click', expandVideoFrame);
}

let hideDisplayFrame = () => {
  userIdInDisplayFrame = null;
  displayFrame.style.display = null;

  let child = displayFrame.children[0];
  document.getElementById('streams__container').append(child);

  for (let i = 0; i < videoFrames.length; i++) {
    if (videoFrames[i].id !== lastClickedUserId) { // Only reset size if it's not the last clicked user
      videoFrames[i].style.height = '300px';
      videoFrames[i].style.width = '300px';
    }
  }
};

displayFrame.addEventListener('click', hideDisplayFrame);
