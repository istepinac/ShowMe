// Tests for the Python process lifecycle in renderer.js (Electron main process).
// Electron and child_process are replaced by fakes, so this runs with plain Node:
//     node --test "tests/**/*.test.js"
const test = require('node:test');
const assert = require('node:assert/strict');
const EventEmitter = require('node:events');
const Module = require('node:module');
const path = require('node:path');

const RENDERER = path.join(__dirname, '..', 'renderer.js');

// A fake Python process. Like the real one it keeps "the camera and the port"
// until it has actually exited, which happens a little while AFTER kill().
class FakePython extends EventEmitter {
    constructor(world, script, { ignoreSigterm = false, ignoreSigkill = false, pid } = {}) {
        super();
        this.world = world;
        this.pid = pid;
        this.ignoreSigkill = ignoreSigkill;
        this.scriptPath = script;
        this.script = path.basename(script);
        this.ignoreSigterm = ignoreSigterm;
        this.exitCode = null;
        this.signalCode = null;
        this.signals = [];
        this.stdout = new EventEmitter();
        this.stderr = new EventEmitter();
    }

    kill(signal = 'SIGTERM') {
        this.signals.push(signal);
        if (signal === 'SIGTERM' && this.ignoreSigterm) return true;
        if (signal === 'SIGKILL' && this.ignoreSigkill) return true;  // e.g. stuck in the kernel
        const delay = 5 + Math.floor(this.world.random() * 40);  // exits 5-45 ms later
        this.world.later(delay, () => this.exit(signal));
        return true;
    }

    exit(signal) {
        if (this.exitCode !== null || this.signalCode !== null) return;
        this.signalCode = signal;
        this.world.alive.delete(this);
        this.emit('exit', null, signal);
        this.emit('close', null, signal);
    }
}

// Loads a fresh copy of renderer.js with fake Electron and child_process.
function loadRenderer({ ignoreSigterm = false, ignoreSigkill = false, failSpawn = [], later } = {}) {
    let seed = 42;
    const world = {
        alive: new Set(),
        spawned: [],
        conflicts: [],
        handlers: {},
        invokeHandlers: {},
        appHandlers: {},
        quitCalls: 0,
        windowsCreated: 0,
        errorBoxes: [],
        random: () => ((seed = (seed * 1103515245 + 12345) % 2 ** 31) / 2 ** 31),
        later: later || ((ms, fn) => setTimeout(fn, ms)),
    };
    const fakeElectron = {
        app: {
            whenReady: () => ({ then() {} }),
            on: (name, fn) => { world.appHandlers[name] = fn; },
            quit: () => { world.quitCalls += 1; },
        },
        BrowserWindow: function BrowserWindow() {
            world.windowsCreated += 1;
            this.loadFile = () => {};
            this.on = () => {};
        },
        dialog: { showErrorBox: (title, message) => world.errorBoxes.push({ title, message }) },
        ipcMain: {
            on: (name, fn) => { world.handlers[name] = fn; },
            handle: (name, fn) => { world.invokeHandlers[name] = fn; },
        },
    };
    const fakeChildProcess = {
        spawn: (command, args) => {
            // A new backend must never start while an old one still holds the camera/port.
            if (world.alive.size > 0) {
                world.conflicts.push([...world.alive].map((p) => p.script).join(',') + ' -> ' + path.basename(args[0]));
            }
            const script = path.basename(args[0]);
            if (failSpawn.includes(script)) {
                // Like spawn() with a missing Python: 'error', no pid, and no 'close' afterwards.
                const broken = new FakePython(world, args[0]);
                world.spawned.push(broken);
                world.later(1, () => broken.emit('error', new Error('spawn python3 ENOENT')));
                return broken;
            }
            const child = new FakePython(world, args[0], { ignoreSigterm, ignoreSigkill, pid: 1000 + world.spawned.length });
            child.args = args.slice(1);
            world.alive.add(child);
            world.spawned.push(child);
            return child;
        },
    };

    const originalLoad = Module._load;
    Module._load = function load(request, ...rest) {
        if (request === 'electron') return fakeElectron;
        if (request === 'child_process') return fakeChildProcess;
        return originalLoad.call(this, request, ...rest);
    };
    try {
        delete require.cache[require.resolve(RENDERER)];
        delete process.env.PYTHON_EXECUTABLE;
        require(RENDERER);
    } finally {
        Module._load = originalLoad;
    }

    const replies = [];
    const event = { reply: (_channel, message) => replies.push(message) };
    world.run = (script) => world.handlers['run-python-script'](event, script);
    world.stop = () => world.handlers['stop-python-script'](event);
    world.replies = replies;
    world.quit = () => {
        let prevented = false;
        world.appHandlers['before-quit']({ preventDefault: () => { prevented = true; } });
        return prevented;
    };
    return world;
}

const settle = (ms = 400) => new Promise((resolve) => setTimeout(resolve, ms));

test('Firebase API key is exposed through the IPC handler and missing keys return null', () => {
    const originalKey = process.env.FIREBASE_API_KEY;
    try {
        const world = loadRenderer();
        process.env.FIREBASE_API_KEY = 'test-firebase-key';
        assert.equal(world.invokeHandlers['get-firebase-api-key'](), 'test-firebase-key');

        delete process.env.FIREBASE_API_KEY;
        assert.equal(world.invokeHandlers['get-firebase-api-key'](), null);
    } finally {
        if (originalKey === undefined) delete process.env.FIREBASE_API_KEY;
        else process.env.FIREBASE_API_KEY = originalKey;
    }
});

test('rapid switching never overlaps two Python processes and ends with the last choice', async () => {
    const world = loadRenderer();
    const order = ['main.py', 'SignLanguageTranslate.py', 'SpeechToTextTranscribsion.py'];

    for (let round = 0; round < 12; round += 1) {
        world.run(order[round % order.length]);
        await new Promise((resolve) => setTimeout(resolve, round % 3 === 0 ? 0 : 20));
    }
    await settle();

    assert.deepEqual(world.conflicts, [], 'a new process started while an old one was still running');
    assert.equal(world.alive.size, 1);
    assert.equal([...world.alive][0].script, order[11 % order.length]);
    assert.ok(world.spawned.every((p) => p === [...world.alive][0] || p.signalCode), 'every replaced process exited');
});

test('speech to text starts the same main.py in speech mode', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle();
    world.run('main.py --mode speech');
    await settle();
    assert.deepEqual(world.spawned.map((p) => [p.script, ...p.args]), [['main.py'], ['main.py', '--mode', 'speech']]);
    assert.deepEqual(world.conflicts, []);
});

test('main.py is started from Python2/, the old scripts from Python/', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);
    world.run('SignLanguageTranslate.py');
    await settle();

    assert.equal(world.spawned.length, 2);
    assert.equal(path.basename(path.dirname(world.spawned[0].scriptPath)), 'Python2');
    assert.equal(path.basename(path.dirname(world.spawned[1].scriptPath)), 'Python');
});

test('stop waits for the exit and cancels a start that is still queued', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);
    world.run('SignLanguageTranslate.py');  // queued behind stopping main.py ...
    world.stop();                           // ... and cancelled by this stop
    await settle();

    assert.equal(world.alive.size, 0);
    assert.deepEqual(world.conflicts, []);
    assert.equal(world.spawned.length, 1, 'the cancelled start must not spawn');
});

test('stop sends SIGTERM and replies once Python has exited', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);
    world.stop();
    assert.equal(world.alive.size, 1, 'the reply must wait for the exit');
    await settle();

    assert.deepEqual(world.spawned[0].signals, ['SIGTERM']);
    assert.equal(world.alive.size, 0);
    assert.equal(world.replies.at(-1), 'Python process terminated.');
});

test('an unknown script is rejected and does not stop the running one', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);
    world.run('../../somewhere/else.py');
    await settle();

    assert.equal(world.replies.at(-1), 'Unknown Python script requested.');
    assert.equal(world.alive.size, 1);
    assert.equal([...world.alive][0].script, 'main.py');
});

test('a process that ignores SIGTERM is force-killed before the next one starts', async (t) => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    // Fake processes exit via setImmediate, which is not mocked, so only the
    // renderer's timeouts are under the test's control.
    const world = loadRenderer({ ignoreSigterm: true, later: (_ms, fn) => setImmediate(fn) });
    world.run('main.py');
    await new Promise(setImmediate);
    world.run('SignLanguageTranslate.py');
    await new Promise(setImmediate);

    assert.equal(world.spawned.length, 1, 'must not start while main.py is still running');
    assert.deepEqual(world.spawned[0].signals, ['SIGTERM']);

    t.mock.timers.tick(10000);  // STOP_TIMEOUT_MS
    for (let i = 0; i < 5; i += 1) await new Promise(setImmediate);

    assert.deepEqual(world.spawned[0].signals, ['SIGTERM', 'SIGKILL']);
    assert.equal(world.spawned.length, 2);
    assert.deepEqual(world.conflicts, []);
});

test('quitting the app waits until Python has exited', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);

    let prevented = false;
    world.appHandlers['before-quit']({ preventDefault: () => { prevented = true; } });
    assert.ok(prevented, 'quit must be paused while Python is still running');
    assert.equal(world.quitCalls, 0);

    await settle();
    assert.equal(world.alive.size, 0);
    assert.equal(world.quitCalls, 1);
});

// Lets queued promise callbacks and setImmediate-based fake exits run.
async function flush(rounds = 10) {
    for (let i = 0; i < rounds; i += 1) await new Promise(setImmediate);
}

test('a process that survives SIGKILL blocks the replacement and reports an error', async (t) => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const world = loadRenderer({ ignoreSigterm: true, ignoreSigkill: true, later: (_ms, fn) => setImmediate(fn) });
    world.run('main.py');
    await flush();
    world.run('SignLanguageTranslate.py');
    await flush();

    t.mock.timers.tick(10000);  // STOP_TIMEOUT_MS -> SIGKILL, which is ignored too
    await flush();
    assert.deepEqual(world.spawned[0].signals, ['SIGTERM', 'SIGKILL']);
    assert.equal(world.spawned.length, 1);

    t.mock.timers.tick(5000);   // KILL_TIMEOUT_MS -> give up
    await flush();
    assert.equal(world.spawned.length, 1, 'no replacement while the old process may still hold the camera');
    assert.deepEqual(world.conflicts, []);
    assert.match(world.replies.at(-1), /has not exited even after SIGKILL.*Not starting SignLanguageTranslate\.py/);

    // Once the stuck process finally goes away, starting works again.
    world.spawned[0].exit('SIGKILL');
    world.run('SignLanguageTranslate.py');
    await flush();
    assert.equal(world.spawned.length, 2);
    assert.equal(world.spawned[1].script, 'SignLanguageTranslate.py');
    assert.deepEqual(world.conflicts, []);
});

test('quitting while a stop is still in progress waits for that process', async (t) => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const world = loadRenderer({ ignoreSigterm: true, later: (_ms, fn) => setImmediate(fn) });
    world.run('main.py');
    await flush();
    world.stop();       // SIGTERM is ignored, so the process keeps running for now
    await flush();
    assert.equal(world.alive.size, 1);

    assert.ok(world.quit(), 'quit must be paused although no process is "current" any more');
    await flush();
    assert.equal(world.quitCalls, 0);

    t.mock.timers.tick(10000);  // SIGKILL -> the process exits
    await flush();
    assert.equal(world.alive.size, 0);
    assert.equal(world.quitCalls, 1);
});

test('quitting while a start is queued does not start anything new', async () => {
    const world = loadRenderer();
    world.run('main.py');
    await settle(50);
    world.run('SignLanguageTranslate.py');
    world.quit();
    await settle();

    assert.equal(world.spawned.length, 1);
    assert.equal(world.alive.size, 0);
    assert.equal(world.quitCalls, 1);
});

test('quitting with nothing running quits right away', async () => {
    const world = loadRenderer();
    const prevented = world.quit();
    await settle(50);
    assert.ok(!prevented || world.quitCalls === 1, 'quit must not stay paused');
});

test('a Python that fails to spawn does not block the next start', async () => {
    const world = loadRenderer({ failSpawn: ['main.py'] });
    world.run('main.py');
    await settle(50);
    assert.match(world.replies.at(-1), /Could not start Python/);

    world.run('SignLanguageTranslate.py');
    await settle();
    assert.equal(world.alive.size, 1);
    assert.equal([...world.alive][0].script, 'SignLanguageTranslate.py');
});

test('quitting does not exit while a process survives SIGTERM and SIGKILL', async (t) => {
    t.mock.timers.enable({ apis: ['setTimeout'] });
    const world = loadRenderer({ ignoreSigterm: true, ignoreSigkill: true, later: (_ms, fn) => setImmediate(fn) });
    world.run('main.py');
    await flush();

    assert.ok(world.quit(), 'quit must be paused while Python runs');
    await flush();              // the quit request reaches the front of the queue
    t.mock.timers.tick(10000);  // SIGKILL, ignored too
    await flush();
    t.mock.timers.tick(5000);   // give up: the process could not be confirmed dead
    await flush();

    assert.deepEqual(world.spawned[0].signals, ['SIGTERM', 'SIGKILL']);
    assert.equal(world.quitCalls, 0, 'must not exit while the Python process may still be alive');
    assert.equal(world.alive.size, 1);
    assert.equal(world.errorBoxes.length, 1);
    assert.match(world.errorBoxes[0].message, /has not exited even after SIGKILL/);
    assert.equal(world.windowsCreated, 1, 'the window is reopened so the person sees ShowMe is still running');

    // Once the process is gone, quitting again works.
    world.spawned[0].exit('SIGKILL');
    assert.ok(world.quit());
    await flush();
    assert.equal(world.quitCalls, 1);
});
