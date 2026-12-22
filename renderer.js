const { app, BrowserWindow, dialog, ipcMain } = require('electron');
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

// Expose only the Firebase web API key needed by the renderer.
ipcMain.handle('get-firebase-api-key', () => process.env.FIREBASE_API_KEY || null);

let mainWindow;
let pythonProcess = null;  // Store the Python process reference

// Scripts the frontend may start, and where each one lives.
// The old scripts stay in Python/, the new modular backend lives in Python2/.
const PYTHON_SCRIPTS = {
    'SignLanguageTranslate.py': path.join('Python', 'SignLanguageTranslate.py'),
    'SpeechToTextTranscribsion.py': path.join('Python', 'SpeechToTextTranscribsion.py'),
    'main.py': path.join('Python2', 'main.py'),
    'main.py --mode speech': path.join('Python2', 'main.py'),
};

// Extra command line arguments for the choices above that need them.
const PYTHON_SCRIPT_ARGS = {
    'main.py --mode speech': ['--mode', 'speech'],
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
// port (9300 / 9840). kill() only SENDS a signal, so:
//   - every process is tracked in `liveChildren` until it has really exited ('close'),
//     including one that is being stopped;
//   - a new process is spawned only when `liveChildren` is empty;
//   - all start/stop/quit requests run one after another through one queue.

const STOP_TIMEOUT_MS = 10000;  // SIGTERM -> SIGKILL. main.py needs up to ~8 s (translator 5 s + camera 3 s)
const KILL_TIMEOUT_MS = 5000;   // SIGKILL -> give up waiting and report an error

const liveChildren = new Set();      // Python processes that have not emitted 'close' yet
let lifecycle = Promise.resolve();   // queue of start/stop/quit requests
let latestRunRequest = 0;            // only the newest "run" request is carried out
let quitting = false;
let readyToQuit = false;

// Run `task` after every earlier request has finished. The returned promise
// rejects if `task` fails, so the caller can react; the queue itself keeps going.
function enqueue(task) {
    const result = lifecycle.then(task);
    lifecycle = result.catch((error) => console.error('Python lifecycle error:', error));
    return result;
}

// Resolve once `child` has exited. SIGTERM first, SIGKILL after STOP_TIMEOUT_MS.
// Rejects if it still has not exited KILL_TIMEOUT_MS after SIGKILL: it is then
// NOT confirmed dead, it stays in `liveChildren`, and nothing new may start.
function waitForExit(child) {
    if (!liveChildren.has(child)) return Promise.resolve();
    return new Promise((resolve, reject) => {
        const onClose = () => {
            clearTimeout(forceKill);
            clearTimeout(giveUp);
            resolve();
        };
        const forceKill = setTimeout(() => {
            console.warn(`Python (pid ${child.pid}) did not exit within ${STOP_TIMEOUT_MS} ms, sending SIGKILL.`);
            child.kill('SIGKILL');
        }, STOP_TIMEOUT_MS);
        const giveUp = setTimeout(() => {
            child.removeListener('close', onClose);
            reject(new Error(`Python (pid ${child.pid}) has not exited even after SIGKILL`));
        }, STOP_TIMEOUT_MS + KILL_TIMEOUT_MS);
        child.once('close', onClose);
        child.kill();  // SIGTERM: Python2/main.py releases the camera and the port, then exits
    });
}

// Stop every Python process that is still alive (normally at most one).
// Resolves true if there was one; rejects if one could not be confirmed dead.
async function stopPython() {
    pythonProcess = null;
    const children = [...liveChildren];
    await Promise.all(children.map(waitForExit));
    return children.length > 0;
}

function startPython(event, selectedScript) {
    if (liveChildren.size > 0) {
        // Never two backends at once, even if something above went wrong.
        throw new Error(`a previous Python process is still running; not starting ${selectedScript}`);
    }
    const pythonScriptPath = path.join(__dirname, PYTHON_SCRIPTS[selectedScript]);
    const pythonCommand = resolvePythonExecutable();

    // PYTHONUNBUFFERED makes Python print immediately instead of in big chunks.
    const child = spawn(pythonCommand, [pythonScriptPath, ...(PYTHON_SCRIPT_ARGS[selectedScript] || [])], {
        cwd: __dirname,
        env: { ...process.env, PYTHONUNBUFFERED: '1' },
    });
    liveChildren.add(child);
    pythonProcess = child;

    child.on('error', (error) => {
        event.reply('python-script-response', `Could not start Python: ${error.message}`);
        if (child.pid === undefined) liveChildren.delete(child);  // never started, so no 'close' may follow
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
        liveChildren.delete(child);
        console.log(`Python script exited with code ${code}`);
        event.reply('python-script-response', `Process exited with code ${code}`);
        if (pythonProcess === child) pythonProcess = null;  // the process ended by itself
    });
}

// Stop Python when the app quits, so the camera and the WebSocket port are released.
// Quitting always goes through the queue: it waits for requests already in progress
// (including a stop whose process has not exited yet) and for every live process.
// The app exits only once every Python process has been confirmed exited. If one
// cannot be stopped even with SIGKILL, ShowMe stays open (reopening its window if
// it was already closed) and says so; quitting again retries the stop.
app.on('before-quit', (event) => {
    if (readyToQuit) return;
    event.preventDefault();
    if (quitting) return;  // already waiting
    quitting = true;
    enqueue(stopPython).then(
        () => {
            readyToQuit = true;
            app.quit();
        },
        (error) => {
            quitting = false;
            console.error(`Not quitting: ${error.message}`);
            if (!mainWindow) createMainWindow();
            dialog.showErrorBox(
                'ShowMe cannot close yet',
                `${error.message}. It may still be using the camera. ` +
                'Try closing ShowMe again in a moment, or end that process yourself.',
            );
        },
    );
});

// IPC listener for starting a Python script (replaces the one that is running)
ipcMain.on('run-python-script', (event, selectedScript) => {
    if (!Object.prototype.hasOwnProperty.call(PYTHON_SCRIPTS, selectedScript)) {
        event.reply('python-script-response', 'Unknown Python script requested.');
        return;
    }

    const request = ++latestRunRequest;
    enqueue(async () => {
        if (quitting) return;
        try {
            if (await stopPython()) console.log('Previous Python process terminated.');
            // A newer request arrived while we were waiting, or the app is closing:
            // skip this one, so rapid switching ends with only the last choice running.
            if (request !== latestRunRequest || quitting) return;
            startPython(event, selectedScript);
        } catch (error) {
            console.error(error.message);
            event.reply('python-script-response', `Error: ${error.message}. Not starting ${selectedScript}.`);
        }
    });
});

// IPC listener for stopping the Python script
ipcMain.on('stop-python-script', (event) => {
    latestRunRequest++;  // also cancels a start that is still waiting in the queue
    enqueue(async () => {
        try {
            if (await stopPython()) {
                console.log('Python process stopped by user.');
                event.reply('python-script-response', 'Python process terminated.');
            } else {
                event.reply('python-script-response', 'No Python process running.');
            }
        } catch (error) {
            console.error(error.message);
            event.reply('python-script-response', `Error: ${error.message}`);
        }
    });
});
