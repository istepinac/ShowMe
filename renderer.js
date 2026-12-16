const { app, BrowserWindow, ipcMain } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn } = require('child_process');  // Use 'spawn' to manage the process lifecycle

// Load the shared project configuration before starting Python child processes.
// This small parser avoids an extra runtime dependency and supports KEY=value,
// quoted values, and comments in the project's .env file.
function loadEnvFile(filePath) {
    if (!fs.existsSync(filePath)) return;

    for (const line of fs.readFileSync(filePath, 'utf8').split(/\r?\n/)) {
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

// Scripts the frontend may start, and where each one lives.
// The old scripts stay in Python/, the new modular backend lives in Python2/.
const PYTHON_SCRIPTS = {
    'SignLanguageTranslate.py': path.join('Python', 'SignLanguageTranslate.py'),
    'SpeechToTextTranscribsion.py': path.join('Python', 'SpeechToTextTranscribsion.py'),
    'main.py': path.join('Python2', 'main.py'),
};

// Which Python to use: PYTHON_EXECUTABLE from .env first, then the project's
// virtual environment folder "ShowMe" (if it exists), then the system Python.
function resolvePythonExecutable() {
    if (process.env.PYTHON_EXECUTABLE) {
        return process.env.PYTHON_EXECUTABLE;
    }

    const venvCandidates = process.platform === 'win32'
        ? [path.join(__dirname, 'ShowMe', 'Scripts', 'python.exe')]
        : [path.join(__dirname, 'ShowMe', 'bin', 'python3'), path.join(__dirname, 'ShowMe', 'bin', 'python')];

    for (const candidate of venvCandidates) {
        if (fs.existsSync(candidate)) {
            return candidate;
        }
    }

    return process.platform === 'win32' ? 'python' : 'python3';
}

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

// Stop Python when the app quits, so the camera and the WebSocket port are released.
app.on('before-quit', () => {
    if (pythonProcess) {
        pythonProcess.kill();
        pythonProcess = null;
    }
});

// IPC listener for starting Python script
ipcMain.on('run-python-script', (event, selectedScript) => {
    if (pythonProcess) {
        pythonProcess.kill(); // Kill any existing Python process before starting a new one
        console.log('Previous Python process terminated.');
    }

    if (!Object.prototype.hasOwnProperty.call(PYTHON_SCRIPTS, selectedScript)) {
        event.reply('python-script-response', 'Unknown Python script requested.');
        return;
    }

    const pythonScriptPath = path.join(__dirname, PYTHON_SCRIPTS[selectedScript]);
    const pythonCommand = resolvePythonExecutable();

    // Use 'spawn' for better control over the process.
    // PYTHONUNBUFFERED makes Python print immediately instead of in big chunks.
    const child = spawn(pythonCommand, [pythonScriptPath], {
        cwd: __dirname,
        env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });
    pythonProcess = child;

    child.on('error', (error) => {
        event.reply('python-script-response', `Could not start Python: ${error.message}`);
        if (pythonProcess === child) pythonProcess = null;
    });

    child.stdout.on('data', (data) => {
        console.log(`Python script output: ${data}`);
        event.reply('python-script-response', data.toString());
    });

    child.stderr.on('data', (data) => {
        console.error(`Python script error: ${data}`);
        event.reply('python-script-response', `Error: ${data.toString()}`);
    });

    child.on('close', (code) => {
        console.log(`Python script exited with code ${code}`);
        event.reply('python-script-response', `Process exited with code ${code}`);
        // Only clear the reference if it still points to THIS process: when the user
        // switches scripts, the old process closes after the new one has started.
        if (pythonProcess === child) pythonProcess = null;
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
