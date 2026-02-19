
function mute() {
    var muteIcon = document.getElementById('muteIcon');
    var parentElement = muteIcon.parentNode; 
    var toggleElement = parentElement.querySelector('.toggle'); 

    if (muteIcon.src.includes('microphone.svg')) {
        muteIcon.src = 'assets/image/microphone-off.svg';
        toggleElement.style.backgroundColor = 'red';

    } else {
        muteIcon.src = 'assets/image/microphone.svg';
        toggleElement.style.backgroundColor = '#207F61';
    }
}

function camera() {
    var cameraIcon = document.getElementById('cameraIcon'); 
    var parentElement = cameraIcon.parentNode; 
    var toggleElement = parentElement.querySelector('.toggle'); 

    if (cameraIcon.src.includes('video.svg')) {
        cameraIcon.src = 'assets/image/video-off.svg';
        toggleElement.style.backgroundColor = 'red';
    } else {
        cameraIcon.src = 'assets/image/video.svg';
        toggleElement.style.backgroundColor = '#207F61';
    }
}

function showModal1() {
    var modalBox = document.getElementById('modalBox1');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
}
function hideModal1() {
    var modalBox = document.getElementById('modalBox1');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';
}
function showModal4() {
    var modalBox = document.getElementById('modalBox4');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
}
function hideModal4() {
    var modalBox = document.getElementById('modalBox4');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';
}
function generateInitialsImage(storedUsername) {
    const initials = storedUsername.split(' ').map(word => word[0]).join('');
    const svgContent = `<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
                            <rect width="100%" height="100%" fill="#207F61"/>
                            <text x="50%" y="50%" font-size="40" dy=".3em" text-anchor="middle" fill="#fff  ">${initials}</text>
                        </svg>`;


    const blob = new Blob([svgContent], { type: 'image/svg+xml' });


    return URL.createObjectURL(blob);
}

function updateUsernameAndImage() {
    const userImage = document.getElementById('userImage');


    const storedUsername = localStorage.getItem('username');


    userImage.src = generateInitialsImage(storedUsername);



}


// Trigger za update usernamea
document.addEventListener('usernameUpdated', updateUsernameAndImage);


updateUsernameAndImage();


        let role= localStorage.getItem('role')

        if(role=='host'){

            var title = localStorage.getItem('title');
            var description = localStorage.getItem('description');
            document.getElementById('meetingTitle').innerText = title;
            document.getElementById('meetingDescription').innerText = description;
        }

       

window.addEventListener('DOMContentLoaded', function () {
    const role = localStorage.getItem('role');
    if (role === 'host') {
        document.getElementById('horg').innerText = 'Host';
        document.getElementById('horg').style.color='#207F61';
    } else if (role === 'guest') {
        document.getElementById('horg').innerText = 'Guest';
        document.getElementById('horg').style.color='red';
    }
});


// Function to switch theme based on dark or light
function switchTheme(isDarkMode) {
    const themeStylesheet = document.getElementById('themeStylesheet');
    themeStylesheet.href = isDarkMode ? 'assets/meetdark.css' : 'assets/meet.css';
;
}

// Check if dark mode preference is stored
const storedTheme = localStorage.getItem('theme');
const isDarkMode = storedTheme === 'dark';


switchTheme(isDarkMode);


const themeSwitch = document.getElementById('themeSwitch');
themeSwitch.checked = isDarkMode;


themeSwitch.addEventListener('change', function () {
    const isDarkMode = themeSwitch.checked;
    

    switchTheme(isDarkMode);


    localStorage.setItem('theme', isDarkMode ? 'dark' : 'light');
});

function switchFontSize(selectedValue) {
    if (selectedValue === 'default') {
        // Set font size to the default value (16px)
        document.body.style.fontSize = '16px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '16px';
        });
    } else if (selectedValue === 'large') {
        // Set font size to 20px for body, buttons, and inputs
        document.body.style.fontSize = '18px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '18px';
        });
    } else if (selectedValue === 'small') {
        // Set font size to smaller than default for body, buttons, and inputs
        document.body.style.fontSize = '14px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '14px';
        });
    }
}

// Check if font size preference is stored
const storedFontSize = localStorage.getItem('fontSize');
const selectElement = document.getElementById('fontSizeSelect');
selectElement.value = storedFontSize || 'default';

// Apply the font size on page load
switchFontSize(selectElement.value);

// Event listener for font size changes
selectElement.addEventListener('change', function () {
    var selectedValue = selectElement.value;
    
    // Switch the font size based on the selected value
    switchFontSize(selectedValue);

    // Store the font size preference in local storage
    localStorage.setItem('fontSize', selectedValue);
});

function showModal3() {
    var modalBox = document.getElementById('modalBox3');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
}

function hideModal3() {
    var modalBox = document.getElementById('modalBox3');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';

}


function getTextWidth(text) {
    var canvas = getTextWidth.canvas || (getTextWidth.canvas = document.createElement("canvas"));
    var context = canvas.getContext("2d");
    context.font = "16px Arial"; // You can adjust the font size here
    var metrics = context.measureText(text);
    return metrics.width;
}

function showcode() {
    // Retrieve the value from localStorage
    const storedCode = localStorage.getItem('code');

    // Get the button element
    const btnElement = document.getElementById("btngr");

    // Check if there is a saved value
    if (storedCode) {
        // Check if the button text contains the code
        if (btnElement.textContent.includes(storedCode)) {
            // If the button text contains the code, switch to "Show room code"
            btnElement.textContent = "Click to see code";
        } else {
            // Otherwise, display the code
            btnElement.textContent = "Room code: " + storedCode;
        }
    } else {
        // If there's no saved code, display "Show room code"
        btnElement.textContent = "Show room code";
    }
};

