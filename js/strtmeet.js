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

function showModal2() {
    var modalBox = document.getElementById('modalBox2');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
}

function hideModal2() {
    var modalBox = document.getElementById('modalBox2');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';
}

function showModal3() {
    var modalBox = document.getElementById('modalBox3');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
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

function hideModal3() {
    var modalBox = document.getElementById('modalBox3');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';
}

function showModal5() {
    var modalBox = document.getElementById('modalBox5');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
}
function hideModal5() {
    var modalBox = document.getElementById('modalBox5');
    modalBox.style.opacity = '0';
    modalBox.style.pointerEvents = 'none';
}

function updateUserNameAndImage() {
    const inputUserName = document.getElementById('inputUserName').value;
    const userImage = document.getElementById('userImage');
    const userName = document.getElementById('userName');


    userImage.src = generateInitialsImage(inputUserName);

    // Postavlja username na meet.html
    userName.textContent = inputUserName;


    const event = new Event('usernameUpdated');
    document.dispatchEvent(event);

    checkInputs(); 
}


function updateUserNameAndImage2() {
    const inputUserName = document.getElementById('inputUserName2').value;
    const userImage = document.getElementById('userImage2');
    const userName = document.getElementById('userName2');


    userImage.src = generateInitialsImage(inputUserName);

    userName.textContent = inputUserName;

    const event = new Event('usernameUpdated');
    document.dispatchEvent(event);

    checkInputs2(); 
}


function generateInitialsImage(username) {
    const initials = username.split(' ').map(word => word[0]).join('');
    const svgContent = `<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" viewBox="0 0 100 100">
                            <rect width="100%" height="100%" fill="#207F61"/>
                            <text x="50%" y="50%" font-size="40" dy=".3em" text-anchor="middle" fill="#fff">${initials}</text>
                        </svg>`;

    // Kreiranje Bloba iz svga
    const blob = new Blob([svgContent], { type: 'image/svg+xml' });
    localStorage.setItem('username', username);
    
    //Kreiranje blob URL-a
    return URL.createObjectURL(blob);
}

function navigatetomeet() {
    const idInput = document.querySelector('input[placeholder="ID or Personal Link"]');
    const nameInput1 = document.getElementById('inputUserName');
    const titleInput = document.getElementById('titleInput');
    const descInput = document.getElementById('descInput');
    const nameInput2 = document.getElementById('inputUserName2');
    const joinButton = document.getElementById('joinButton');
    const startButton = document.getElementById('startButton');

    if (joinButton && !joinButton.disabled) {
        //display guest u spanu
        localStorage.setItem('role', 'guest');
    } else if (startButton && !startButton.disabled) {
        // display host u spanu
        localStorage.setItem('role', 'host');
    }


    var title = titleInput.value;
    var description = descInput.value;

    localStorage.setItem('title', title);
    localStorage.setItem('description', description);

  


    idInput.value = '';
    nameInput1.value = '';
    titleInput.value = '';
    descInput.value = '';
    nameInput2.value = '';
}



function checkInputs() {
    const idInput = document.querySelector('input[placeholder="ID or Personal Link"]');
    const nameInput = document.getElementById('inputUserName');
    const joinButton = document.getElementById('joinButton');


    joinButton.disabled = idInput.value.trim() === '' || nameInput.value.trim() === '';
}

function checkInputs2() {
    const titleInput = document.getElementById('titleInput');
    const descInput = document.getElementById('descInput');
    const nameInput = document.getElementById('inputUserName2');
    const startButton = document.getElementById('startButton');

    startButton.disabled = titleInput.value.trim() === '' || descInput.value.trim() === '' || nameInput.value.trim() === '';
}

window.onload = function () {
    checkInputs();
    checkInputs2();

    sendvalue=localStorage.getItem('fontSize') || 'default';
    if (sendvalue === 'default') {
        // Set font size to the default value (16px)
        document.body.style.fontSize = '16px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '16px';
        });
    } else if (sendvalue === 'large') {
        // Set font size to 18px for body, buttons, and inputs
        document.body.style.fontSize = '18px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '18px';
        });
    } else if (sendvalue === 'small') {
        // Set font size to 14px for body, buttons, and inputs

        document.body.style.fontSize = '14px';
        document.querySelectorAll('button, input, select').forEach(element => {
            element.style.fontSize = '14px';
        });
    }
    selectElement = document.getElementById('fontSizeSelect');
    selectElement.value=sendvalue;
    localStorage.setItem('fontSize', sendvalue);
};


document.addEventListener('input', function () {
    checkInputs();
    checkInputs2();
});


//LIGHT AND DARK MODE

const themeSwitch = document.getElementById('themeSwitch');
const themeStylesheet = document.getElementById('themeStylesheet');


//provjerava ima li spremljen theme preference
const storedTheme = localStorage.getItem('theme');

//postavi zadnju zapamcenu temu, ako je nema stavi light mode
themeStylesheet.href = storedTheme === 'dark' ? 'assets/strtmeetdark.css' : 'assets/strtmeet.css';

//postavi stanje checkboxa na temelju teme
themeSwitch.checked = storedTheme === 'dark';


themeSwitch.addEventListener('change', function () {
    const isDarkMode = themeSwitch.checked;


    themeStylesheet.href = isDarkMode ? 'assets/strtmeetdark.css' : 'assets/strtmeet.css';

    localStorage.setItem('theme', isDarkMode ? 'dark' : 'light');
});

setTimeout(() => {
    updateUserNameAndImage2();
}, 0);

updateUserNameAndImage();




function changefontsize() {
        const selectElement = document.getElementById('fontSizeSelect');
        var selectedValue=selectElement.value;
        if (selectedValue === 'default') {
            // Set font size to the default value (16px)
            document.body.style.fontSize = '16px';
            document.querySelectorAll('button, input, select').forEach(element => {
                element.style.fontSize = '16px';
            });
        } else if (selectedValue === 'large') {
            // Set font size to 18px for body, buttons, and inputs
            document.body.style.fontSize = '18px';
            document.querySelectorAll('button, input, select').forEach(element => {
                element.style.fontSize = '18px';
            });
        } else if (selectedValue === 'small') {
            // Set font size to 14px for body, buttons, and inputs
            document.body.style.fontSize = '14px';
            document.querySelectorAll('button, input, select').forEach(element => {
                element.style.fontSize = '14px';
            });
        }
        localStorage.setItem('fontSize', selectedValue);
    
    }
    

function generateRoomCode() {
    const characters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    let code = '';
    for (let i = 0; i < 4; i++) {
        code += characters.charAt(Math.floor(Math.random() * characters.length));
    }
    return code;
  
}



function createroom(){
    var modalBox = document.getElementById('loading');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
    setTimeout(() => {
        let roomCode= generateRoomCode()
        navigatetomeet()
        localStorage.setItem('role', 'host');
        localStorage.setItem('code',roomCode);
        window.location.href = `meet.html?room=${roomCode}`;
    }, 6000);
}

function joinroom(){
    var modalBox = document.getElementById('loading');
    modalBox.style.opacity = '1';
    modalBox.style.pointerEvents = 'auto';
    modalBox.style.transition='0.1s'
    setTimeout(() => {
        let  code = document.getElementById("joincode").value;
        const idInput = document.querySelector('input[placeholder="ID or Personal Link"]');
        const nameInput1 = document.getElementById('inputUserName');


            localStorage.setItem('role', 'guest');
            localStorage.setItem('code',code);
    
        window.location.href = `meet.html?room=${code}`;
        idInput.value = '';
        nameInput1.value = '';
    }, 6000);
}