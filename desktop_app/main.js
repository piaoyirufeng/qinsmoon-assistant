const { app, BrowserWindow, Tray, Menu, dialog, nativeImage, shell, ipcMain } = require('electron');
const fs = require('fs');
const http = require('http');
const path = require('path');
const { spawn } = require('child_process');

const APP_TITLE = '秦时明月小助手';
const APP_ROOT = path.resolve(__dirname, '..');
const LOG_DIR = path.join(APP_ROOT, 'logs');
const DEBUG_LOG = path.join(LOG_DIR, 'electron-debug.log');
const PANEL_URL = path.join(LOG_DIR, 'panel_url.txt');
const START_PORT = 8877;

let mainWindow = null;
let tray = null;
let backend = null;
let quitting = false;

function debug(msg) {
  try {
    fs.mkdirSync(LOG_DIR, { recursive: true });
    fs.appendFileSync(DEBUG_LOG, `[electron] ${new Date().toISOString()} ${msg}\n`);
  } catch (_) {}
}

function findPython() {
  const candidates = [
    path.join(APP_ROOT, 'python', 'pythonw.exe'),
    path.join(APP_ROOT, 'python', 'python.exe'),
    path.join(process.env.USERPROFILE || '', 'Desktop', 'AzurLaneAutoScript', 'toolkit', 'pythonw.exe'),
    path.join(process.env.USERPROFILE || '', 'Desktop', 'AzurLaneAutoScript', 'toolkit', 'python.exe'),
  ];
  return candidates.find((p) => p && fs.existsSync(p)) || 'pythonw.exe';
}

function readUrl() {
  try { return fs.readFileSync(PANEL_URL, 'utf8').trim(); } catch (_) { return ''; }
}

function probe(url) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: 800 }, (res) => {
      res.resume();
      resolve(res.statusCode >= 200 && res.statusCode < 500);
    });
    req.on('error', () => resolve(false));
    req.on('timeout', () => { req.destroy(); resolve(false); });
  });
}

async function waitForPanel(timeoutMs = 25000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const url = readUrl();
    if (url && await probe(url)) return url;
    await new Promise((r) => setTimeout(r, 250));
  }
  return '';
}

function killBackend() {
  if (!backend || backend.killed) return;
  const pid = backend.pid;
  backend = null;
  try {
    if (process.platform === 'win32') {
      spawn('taskkill', ['/PID', String(pid), '/T', '/F'], { windowsHide: true });
    } else {
      process.kill(-pid, 'SIGTERM');
    }
  } catch (_) {
    try { process.kill(pid); } catch (_) {}
  }
}

function startBackend() {
  const log = fs.createWriteStream(path.join(LOG_DIR, 'electron-python.log'), { flags: 'a' });
  try { fs.rmSync(PANEL_URL, { force: true }); } catch (_) {}
  backend = spawn(findPython(), ['control_panel.py', '--no-browser', '--port', String(START_PORT)], {
    cwd: APP_ROOT,
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  backend.stdout.pipe(log);
  backend.stderr.pipe(log);
  backend.on('exit', (code) => {
    backend = null;
    if (!quitting && mainWindow) {
      dialog.showErrorBox(APP_TITLE, `控制台后台已退出（code=${code}）。\n请查看 logs/electron-python.log。`);
      app.quit();
    }
  });
}

function createWindow(url) {
  const icon = path.join(APP_ROOT, 'assets', 'favicon.ico');
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 1000,
    minWidth: 1100,
    minHeight: 720,
    show: false,
    frame: false,
    titleBarStyle: 'hidden',
    hasShadow: true,
    backgroundColor: '#f2f5fa',
    title: APP_TITLE,
    icon: fs.existsSync(icon) ? icon : undefined,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  Menu.setApplicationMenu(null);
  mainWindow.loadURL(url);
  mainWindow.once('ready-to-show', () => mainWindow.show());
  mainWindow.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  mainWindow.webContents.on('will-navigate', (event, target) => {
    if (!target.startsWith('http://127.0.0.1:') && !target.startsWith('https://127.0.0.1:')) {
      event.preventDefault();
    }
  });
  mainWindow.on('closed', () => { mainWindow = null; });
}

function createTray() {
  const icon = path.join(APP_ROOT, 'assets', 'favicon.ico');
  if (!fs.existsSync(icon)) return;
  try {
    tray = new Tray(nativeImage.createFromPath(icon));
    tray.setToolTip(APP_TITLE);
    tray.setContextMenu(Menu.buildFromTemplate([
      { label: '显示主窗口', click: () => { if (mainWindow) { mainWindow.show(); mainWindow.focus(); } } },
      { label: '打开日志目录', click: () => shell.openPath(LOG_DIR) },
      {
        label: '开机自启',
        type: 'checkbox',
        checked: app.getLoginItemSettings().openAtLogin,
        click: (item) => {
          app.setLoginItemSettings({
            openAtLogin: item.checked,
            path: process.execPath,
            args: [path.join(__dirname, 'main.js')],
          });
        },
      },
      { type: 'separator' },
      { label: '退出', click: () => app.quit() },
    ]));
    tray.on('double-click', () => { if (mainWindow) { mainWindow.show(); mainWindow.focus(); } });
  } catch (err) {
    debug('tray failed: ' + err);
  }
}

ipcMain.on('window-minimize', () => { if (mainWindow) mainWindow.minimize(); });
ipcMain.on('window-toggle-maximize', () => {
  if (!mainWindow) return;
  if (mainWindow.isMaximized()) mainWindow.unmaximize();
  else mainWindow.maximize();
});
ipcMain.on('window-close', () => { if (mainWindow) mainWindow.close(); });

const gotLock = app.requestSingleInstanceLock();
debug(`start lock=${gotLock}`);
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    }
  });
  app.on('before-quit', () => { quitting = true; killBackend(); });
  app.on('window-all-closed', () => app.quit());

  app.whenReady().then(async () => {
    debug('ready');
    app.setAppUserModelId('com.qinsmoon.assistant');
    startBackend();
    const url = await waitForPanel();
    if (!url) {
      const err = fs.existsSync(path.join(LOG_DIR, 'electron-python.log'))
        ? fs.readFileSync(path.join(LOG_DIR, 'electron-python.log'), 'utf8').slice(-3000) : '';
      dialog.showErrorBox(APP_TITLE, `控制台启动失败。\n\n${err}`);
      app.quit();
      return;
    }
    debug('panel ready: ' + url);
    createWindow(url);
    createTray();
  }).catch((err) => {
    debug('fatal: ' + (err && err.stack || err));
    dialog.showErrorBox(APP_TITLE, String(err && err.stack || err));
    app.quit();
  });
}
