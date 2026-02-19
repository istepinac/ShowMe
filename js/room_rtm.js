
let handleMemberJoined = async (MemberID) => {
    console.log("A new member has joined: ", MemberID);
    let { name } = await rtmClient.getUserAttributesByKeys(MemberID, ['name']);
    addMemberToDom(MemberID, name);
    addBotMessageToDom(`🤖 Welcome to the meet ${name}! 👋`);
    
};
let addMemberToDom = async (MemberID) => {
    let { name } = await rtmClient.getUserAttributesByKeys(MemberID, ['name']);

    let membersWrapper = document.getElementById('members');
    let userImage = generateInitialsImage(name);

    let memberItem = `<div class="partip" id="member-${MemberID}">
        <img src="${userImage}" alt="" class="memberimage" id="userImage-${MemberID}">
        <span class="member_name">${name}</span>


    </div>`;

    membersWrapper.insertAdjacentHTML('beforeend', memberItem);
}




let handleMemberLeft= async (MemberID) => {

    removeMemberFromDom(MemberID)

}

let removeMemberFromDom = async  (MemberID) => {
    let memberWrapper = document.getElementById(`member-${MemberID}`)
    let name = memberWrapper.getElementsByClassName('member_name')[0].textContent
    addBotMessageToDom(`🤖 ${name} has left the meet.`)
    memberWrapper.remove() 
}

let getMembers = async () => {
    let members = await channel.getMembers()
    for(let i=0; members.length > i; i++){
        addMemberToDom(members[i])


    }
}

let handleChannelMessage = async (messageData, MemberID) => {
    let data = JSON.parse(messageData.text);
    console.log('message', data);
    addMessageToDom(data.username, data.message);
};
let sendMessage = async (e) => {
    e.preventDefault();

    // Get the message input value
    let message = e.target.message.value.trim();

    // Check if the message is not empty
    if (message !== "") {
        // Send the message
        channel.sendMessage({ text: JSON.stringify({ 'type': 'chat', 'message': message, 'username': username }) });
        // Add the message to the DOM
        addMessageToDom(username, message);
    }

    // Reset the form
    e.target.reset();
};

let addMessageToDom = async (name,message) => {
    let messagesWrapper = document.getElementById('chatbox');

    let newMessage = `<div class="msgstyle"> <strong>${name}</strong>

    <p>${message}</p>
    </div>`;
    messagesWrapper.insertAdjacentHTML('beforeend', newMessage);

    // Scroll to the bottom of the chatbox
    messagesWrapper.scrollTop = messagesWrapper.scrollHeight;
};


let addBotMessageToDom = async (botMessage) => {
    let messagesWrapper = document.getElementById('chatbox');

    let newMessage = `<b class="msgstyle"> ${botMessage} <b>`;
    messagesWrapper.insertAdjacentHTML('beforeend', newMessage);

    // Scroll to the bottom of the chatbox
    messagesWrapper.scrollTop = messagesWrapper.scrollHeight;
};


let leaveChannel = async () => {
    await channel.leave()
    await rtmClient.logout()
}


window.addEventListener('beforeunload',leaveChannel)

let messageForm = document.getElementById('message__form')
messageForm.addEventListener('submit',sendMessage)

