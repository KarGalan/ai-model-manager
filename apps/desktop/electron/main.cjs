const { app, BrowserWindow, ipcMain } = require('electron');
const { spawn } = require('node:child_process');
const { randomBytes } = require('node:crypto');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');

const backendDir = path.resolve(__dirname, '../../backend');
const backendToken = randomBytes(32).toString('hex');
let backendPort = null;
let backendProcess = null;
let backendError = 'Python Backend is starting';
let mainWindow = null;
let quitting = false;

function findPython() {
  if (process.env.NEXUS_PYTHON) return process.env.NEXUS_PYTHON;

  const root = path.resolve(__dirname, '../../..');
  const venvPython = process.platform === 'win32'
    ? path.join(root, '.venv', 'Scripts', 'python.exe')
    : path.join(root, '.venv', 'bin', 'python');

  return fs.existsSync(venvPython) ? venvPython : 'python';
}

function findFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      server.close(() => resolve(address.port));
    });
  });
}

function startBackend() {
  backendError = 'Python Backend is starting';
  backendProcess = spawn(findPython(), ['-u', 'api.py'], {
    cwd: backendDir,
    env: {
      ...process.env,
      NEXUS_BACKEND_PORT: String(backendPort),
      NEXUS_BACKEND_TOKEN: backendToken,
    },
    stdio: ['ignore', 'pipe', 'pipe'],
    windowsHide: true,
  });

  const child = backendProcess;
  child.stdout.on('data', data => process.stdout.write(`[python] ${data}`));
  child.stderr.on('data', data => process.stderr.write(`[python] ${data}`));
  child.on('error', error => {
    backendError = `Could not launch Python: ${error.message}`;
    console.error(backendError);
  });
  child.on('exit', (code, signal) => {
    backendError = `Python Backend stopped (code ${code}, signal ${signal})`;
    if (backendProcess === child) backendProcess = null;
  });
}

async function backendRequest(method, endpoint, payload = undefined, timeout = 10000) {
  if (!backendPort) throw new Error(backendError);

  const headers = { Authorization: `Bearer ${backendToken}` };
  if (payload !== undefined) headers['Content-Type'] = 'application/json';

  const response = await fetch(`http://127.0.0.1:${backendPort}${endpoint}`, {
    method,
    headers,
    body: payload === undefined ? undefined : JSON.stringify(payload),
    signal: AbortSignal.timeout(timeout),
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = data.detail;
    const message = typeof detail === 'string'
      ? detail
      : detail?.message
        ? [detail.message, ...(detail.errors || []), ...(detail.warnings || [])].join('; ')
        : `Backend HTTP ${response.status}`;
    throw new Error(message);
  }
  return data;
}

function validModelId(modelId) {
  if (typeof modelId !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(modelId)) {
    throw new Error('Invalid model ID');
  }
  return encodeURIComponent(modelId);
}

function validChatId(chatId) {
  if (!Number.isSafeInteger(chatId) || chatId <= 0) {
    throw new Error('Invalid chat ID');
  }
  return chatId;
}

function verifySender(event) {
  if (!mainWindow || event.sender !== mainWindow.webContents ||
      event.senderFrame !== mainWindow.webContents.mainFrame) {
    throw new Error('Untrusted IPC sender');
  }
}

function registerIpcHandlers() {
  ipcMain.handle('ping', () => 'pong from main process');
  ipcMain.handle('get-app-version', () => app.getVersion());

  ipcMain.handle('backend:status', async event => {
    verifySender(event);
    try {
      const result = await backendRequest('GET', '/health', undefined, 2500);
      return { connected: result.status === 'ok', service: result.service };
    } catch (error) {
      return {
        connected: false,
        error: backendProcess ? error.message : backendError,
      };
    }
  });

  ipcMain.handle('backend:models', async event => {
    verifySender(event);
    return backendRequest('GET', '/models');
  });

  ipcMain.handle('backend:hardware', async event => {
    verifySender(event);
    return backendRequest('GET', '/hardware', undefined, 35000);
  });

  ipcMain.handle('backend:compatibility', async (event, modelId, action) => {
    verifySender(event);
    if (action !== 'run' && action !== 'install') throw new Error('Invalid action');
    return backendRequest('GET', `/models/${validModelId(modelId)}/compatibility?action=${action}`, undefined, 35000);
  });

  ipcMain.handle('backend:runtime', async event => {
    verifySender(event);
    return backendRequest('GET', '/runtime');
  });

  ipcMain.handle('backend:install', async (event, modelId, allowWarnings) => {
    verifySender(event);
    return backendRequest('POST', `/models/${validModelId(modelId)}/install`, {
      allow_warnings: allowWarnings === true,
    }, 35000);
  });

  ipcMain.handle('backend:launch', async (event, modelId, allowWarnings) => {
    verifySender(event);
    return backendRequest('POST', `/models/${validModelId(modelId)}/launch`, {
      allow_warnings: allowWarnings === true,
    }, 35000);
  });

  ipcMain.handle('backend:chats', async event => {
    verifySender(event);
    return backendRequest('GET', '/chats');
  });

  ipcMain.handle('backend:chat-messages', async (event, chatId) => {
    verifySender(event);
    return backendRequest('GET', `/chats/${validChatId(chatId)}/messages?limit=500`);
  });

  ipcMain.handle('backend:chat-send', async (event, chatId, content) => {
    verifySender(event);
    if (typeof content !== 'string' || !content.trim() || content.length > 4000) {
      throw new Error('Message must contain 1–4000 characters');
    }
    return backendRequest('POST', '/chat/send', {
      chat_id: chatId == null ? null : validChatId(chatId),
      content,
    }, 240000);
  });

  ipcMain.handle('backend:stop', async event => {
    verifySender(event);
    return backendRequest('POST', '/runtime/stop');
  });
}

function createWindow() {
  const win = new BrowserWindow({
    width: 1280,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  });

  mainWindow = win;
  win.on('closed', () => { if (mainWindow === win) mainWindow = null; });

  if (!app.isPackaged) {
    win.loadURL('http://localhost:5173');
    win.webContents.openDevTools();
  } else {
    win.loadFile(path.join(__dirname, '../dist/index.html'));
  }
}

app.whenReady().then(async () => {
  registerIpcHandlers();

  try {
    backendPort = await findFreePort();
    startBackend();
  } catch (error) {
    backendError = `Could not prepare Python Backend: ${error.message}`;
    console.error(backendError);
  }

  createWindow();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

// Stop llama.cpp before closing Python so it does not remain listening on port 8080.
app.on('before-quit', event => {
  if (quitting || !backendProcess) return;
  event.preventDefault();
  quitting = true;
  const child = backendProcess;
  backendRequest('POST', '/runtime/stop', undefined, 7000)
    .catch(error => console.warn(`Backend stop on exit: ${error.message}`))
    .finally(() => {
      if (child && child.exitCode === null) child.kill();
      app.quit();
    });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') app.quit();
});