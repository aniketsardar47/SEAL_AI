const { app, BrowserWindow, dialog, shell } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const http = require('http');

let mainWindow = null;
let backendProcess = null;
let startedBackendHere = false;

const CLIENT_DIR = path.resolve(__dirname, '..');
const APP_ROOT = path.resolve(CLIENT_DIR, '..');
const BACKEND_PORT = Number(process.env.SEAL_BACKEND_PORT || 8000);
const BACKEND_HOST = '127.0.0.1';
const BACKEND_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}`;
const HEALTH_URL = `${BACKEND_URL}/api/health`;
const DEV_URL = process.env.SEAL_ELECTRON_DEV_URL || 'http://127.0.0.1:5173';

function checkBackend() {
  return new Promise((resolve) => {
    const req = http.get(HEALTH_URL, (res) => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 500);
    });
    req.on('error', () => resolve(false));
    req.setTimeout(1200, () => { req.destroy(); resolve(false); });
  });
}

function startBackend() {
  if (backendProcess) return;

  const python = process.env.SEAL_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  const runPy = path.join(APP_ROOT, 'run.py');

  backendProcess = spawn(python, [runPy], {
    cwd: APP_ROOT,
    windowsHide: true,
    env: {
      ...process.env,
      PYTHONUTF8: '1',
      PYTHONIOENCODING: 'utf-8',
      SEAL_BACKEND_PORT: String(BACKEND_PORT),
    },
  });
  startedBackendHere = true;

  backendProcess.stdout?.on('data', (data) => console.log(`[SEAL backend] ${data}`));
  backendProcess.stderr?.on('data', (data) => console.error(`[SEAL backend] ${data}`));
  backendProcess.on('error', (error) => console.error('[SEAL] Backend start error:', error));
  backendProcess.on('exit', (code, signal) => {
    console.log(`[SEAL backend] exited code=${code} signal=${signal}`);
    backendProcess = null;
    startedBackendHere = false;
  });
}

async function ensureBackend(timeoutMs = 30000) {
  if (await checkBackend()) {
    console.log(`[SEAL] Existing backend detected at ${BACKEND_URL}; reusing it.`);
    return;
  }

  console.log('[SEAL] No backend detected; starting local Python backend.');
  startBackend();

  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    if (await checkBackend()) {
      console.log('[SEAL] Backend ready.');
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 400));
  }

  throw new Error(`SEAL backend did not become ready at ${HEALTH_URL}.`);
}

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1000,
    minHeight: 700,
    backgroundColor: '#000000',
    icon: path.join(CLIENT_DIR, 'assets', 'IMG_1200.ico'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });

  // If Vite is running (npm run dev), use it. Otherwise load the built
  // React application directly from dist for the desktop build.
  const viteRunning = await new Promise((resolve) => {
    const req = http.get(DEV_URL, (res) => { res.resume(); resolve(true); });
    req.on('error', () => resolve(false));
    req.setTimeout(700, () => { req.destroy(); resolve(false); });
  });

  if (viteRunning) {
    await mainWindow.loadURL(DEV_URL);
  } else {
    const indexPath = path.join(CLIENT_DIR, 'dist', 'index.html');
    await mainWindow.loadFile(indexPath);
  }

  mainWindow.on('closed', () => { mainWindow = null; });
}

app.whenReady().then(async () => {
  try {
    await ensureBackend();
    await createWindow();
  } catch (error) {
    console.error(error);
    dialog.showErrorBox('SEAL AI startup error', error.message);
    app.quit();
  }
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});

app.on('before-quit', () => {
  // Only terminate the backend if Electron started it. Never kill a backend
  // that was already running before the desktop application opened.
  if (startedBackendHere && backendProcess && !backendProcess.killed) {
    backendProcess.kill();
  }
});
