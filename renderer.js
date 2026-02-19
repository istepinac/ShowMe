const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { exec, spawn } = require('child_process');  // Use 'spawn' to manage the process lifecycle

let mainWindow;
let pythonProcess = null;  // Store the Python process reference

function createMainWindow() {
    mainWindow = new BrowserWindow({
        title: 'ShowMe',
        fullscreen: true,
        resizable: false,
        webPreferences: {
            nodeIntegration: true,
            contextIsolation: false,
        }
    });

    const startUrl = path.join(__dirname, 'strtmeet.html');
    mainWindow.loadFile(startUrl);

    mainWindow.on('closed', () => {
        mainWindow = null;
        app.quit();
    });
}

app.whenReady().then(createMainWindow);

app.on('activate', () => {
    if (mainWindow === null) {
        createMainWindow();
    }
});

app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') {
        app.quit();
    }
});

// IPC listener for starting Python script
ipcMain.on('run-python-script', (event, selectedScript) => {
    if (pythonProcess) {
        pythonProcess.kill(); // Kill any existing Python process before starting a new one
        console.log('Previous Python process terminated.');
    }

    const pythonScriptPath = path.join(__dirname, 'python', selectedScript);
    const pythonCommand = 'python3';  // Modify if necessary (e.g., full path)

    // Use 'spawn' for better control over the process
    pythonProcess = spawn(pythonCommand, [pythonScriptPath]);

    pythonProcess.stdout.on('data', (data) => {
        console.log(`Python script output: ${data}`);
        event.reply('python-script-response', data.toString());
    });

    pythonProcess.stderr.on('data', (data) => {
        console.error(`Python script error: ${data}`);
        event.reply('python-script-response', `Error: ${data.toString()}`);
    });

    pythonProcess.on('close', (code) => {
        console.log(`Python script exited with code ${code}`);
        event.reply('python-script-response', `Process exited with code ${code}`);
        pythonProcess = null;  // Reset the reference after the process ends
    });
});

// IPC listener for stopping the Python script
ipcMain.on('stop-python-script', (event) => {
    if (pythonProcess) {
        pythonProcess.kill();  // Terminate the Python process
        console.log('Python process stopped by user.');
        event.reply('python-script-response', 'Python process terminated.');
        pythonProcess = null;  // Clear the reference
    } else {
        event.reply('python-script-response', 'No Python process running.');
    }
});