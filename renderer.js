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

// --- Python process lifecycle -----------------------------------------------
// Only one Python backend may run at a time: it owns the camera and a WebSocket
// port (9300 / 9840). kill() only SENDS a signal, so before starting another
// script we wait until the old process has really exited ('close'), and run all
// start/stop requests one after another so they can never overlap.

// How long a process gets to exit after SIGTERM before it is force-killed.
// Python2/main.py needs up to ~8 s in the worst case (translator 5 s + camera 3 s).
const STOP_TIMEOUT_MS = 10000;

let lifecycle = Promise.resolve();   // queue of start/stop requests
let latestRunRequest = 0;            // only the newest "run" request is carried out
let quitting = false;

// Run `task` after every earlier request has finished.
function enqueue(task) {
    lifecycle = lifecycle.then(task).catch((error) => console.error('Python lifecycle error:', error));
    return lifecycle;
}

// Stop the running Python process and resolve once it has exited.
function stopPython() {
    const child = pythonProcess;
    pythonProcess = null;
    if (!child || child.exitCode !== null || child.signalCode !== null) {
        return Promise.resolve(Boolean(child));
    }
    return new Promise((resolve) => {
        const forceKill = setTimeout(() => {
            console.warn(`Python did not exit within ${STOP_TIMEOUT_MS} ms, sending SIGKILL.`);
            child.kill('SIGKILL');
        }, STOP_TIMEOUT_MS);
        // Last resort, so the queue can never hang forever on a process that does not report back.
        const giveUp = setTimeout(() => {
            console.error('Python still has not exited after SIGKILL; continuing anyway.');
            resolve(true);
        }, STOP_TIMEOUT_MS + 2000);
        child.once('close', () => {
            clearTimeout(forceKill);
            clearTimeout(giveUp);
            resolve(true);
        });
        child.kill();  // SIGTERM: Python2/main.py releases the camera and the port, then exits
    });
}

function startPython(event, selectedScript) {
    const pythonScriptPath = path.join(__dirname, PYTHON_SCRIPTS[selectedScript]);
    const pythonCommand = resolvePythonExecutable();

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
        if (pythonProcess === child) pythonProcess = null;  // the process ended by itself
    });
}

// Stop Python when the app quits, so the camera and the WebSocket port are released.
// Quitting is paused until Python has really exited.
app.on('before-quit', (event) => {
    if (quitting) return;
    quitting = true;
    if (!pythonProcess) return;
    event.preventDefault();
    enqueue(stopPython).then(() => app.quit());
});

// IPC listener for starting a Python script (replaces the one that is running)
ipcMain.on('run-python-script', (event, selectedScript) => {
    if (!Object.prototype.hasOwnProperty.call(PYTHON_SCRIPTS, selectedScript)) {
        event.reply('python-script-response', 'Unknown Python script requested.');
        return;
    }

    const request = ++latestRunRequest;
    enqueue(async () => {
        if (pythonProcess && await stopPython()) {
            console.log('Previous Python process terminated.');
        }
        // A newer request arrived while we were waiting, or the app is closing:
        // skip this one, so rapid switching ends with only the last choice running.
        if (request !== latestRunRequest || quitting) return;
        startPython(event, selectedScript);
    });
});

// IPC listener for stopping the Python script
ipcMain.on('stop-python-script', (event) => {
    latestRunRequest++;  // also cancels a start that is still waiting in the queue
    enqueue(async () => {
        if (await stopPython()) {
            console.log('Python process stopped by user.');
            event.reply('python-script-response', 'Python process terminated.');
        } else {
            event.reply('python-script-response', 'No Python process running.');
        }
    });
});
