const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const { exec, spawn } = require('child_process');  // Use 'spawn' to manage the process lifecycle

// Load the shared project configuration before starting Python child processes.
// This small parser avoids an extra runtime dependency and supports KEY=value,
// quoted values, and comments in the project's .env file.
function loadEnvFile(filePath) {
    if (!require('fs').existsSync(filePath)) return;

    for (const line of require('fs').readFileSync(filePath, 'utf8').split(/\r?\n/)) {
        const match = line.match(/^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)?\s*$/);
        if (!match || Object.prototype.hasOwnProperty.call(process.env, match[1])) continue;

        let value = (match[2] || '').trim();
        if ((value.startsWith('"') && value.endsWith('"')) || (value.startsWith("'") && value.endsWith("'"))) {
            value = value.slice(1, -1);
        } else {
            value = value.replace(/\s+#.*$/, '').trim();
        }
        process.env[match[1]] = value;
    }
}

loadEnvFile(path.join(__dirname, '.env'));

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

    const allowedScripts = new Set(['SignLanguageTranslate.py', 'SpeechToTextTranscribsion.py']);
    if (!allowedScripts.has(selectedScript)) {
        event.reply('python-script-response', 'Unknown Python script requested.');
        return;
    }

    const pythonScriptPath = path.join(__dirname, 'Python', selectedScript);
    const pythonCommand = process.env.PYTHON_EXECUTABLE || (process.platform === 'win32' ? 'python' : 'python3');

    // Use 'spawn' for better control over the process
    pythonProcess = spawn(pythonCommand, [pythonScriptPath], { cwd: __dirname, env: process.env });

    pythonProcess.on('error', (error) => {
        event.reply('python-script-response', `Could not start Python: ${error.message}`);
        pythonProcess = null;
    });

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
