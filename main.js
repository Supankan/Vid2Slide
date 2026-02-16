const { app, BrowserWindow, ipcMain, shell, dialog } = require('electron');
const path = require('path');
const { PythonShell } = require('python-shell');
const os = require('os');

let mainWindow;

function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1000,
        height: 750,
        minWidth: 800,
        minHeight: 600,
        frame: false,
        backgroundColor: '#0f0f13',
        webPreferences: {
            nodeIntegration: true,
            contextIsolation: false
        },
        icon: path.join(__dirname, 'assets', 'icon3.jpeg')
    });

    mainWindow.loadFile('index.html');
}

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
});

ipcMain.on('minimize-window', () => mainWindow.minimize());
ipcMain.on('close-window', () => mainWindow.close());

ipcMain.on('open-folder', (event, folderPath) => {
    shell.openPath(path.dirname(folderPath));
});

// --- 1. EXTRACTION HANDLER ---
ipcMain.on('start-extraction', (event, videoPath) => {
    const outputDir = path.join(os.homedir(), 'Documents', 'LectureSlides', path.parse(videoPath).name);

    runPython(['extract', videoPath, outputDir], event);
});

// --- 2. PDF DIALOG HANDLER ---
ipcMain.handle('show-save-pdf-dialog', async (event, defaultName) => {
    const { filePath } = await dialog.showSaveDialog({
        title: 'Save PDF',
        defaultPath: path.join(os.homedir(), 'Documents', 'LectureSlides', defaultName + ".pdf"),
        filters: [{ name: 'PDF Document', extensions: ['pdf'] }]
    });
    return filePath;
});

// --- 3. PDF CREATION HANDLER ---
ipcMain.on('create-pdf', (event, { sourceDir, outputPdf }) => {
    runPython(['pdf', sourceDir, outputPdf], event);
});

// --- HELPER: Run Python Script ---
function runPython(args, event) {
    let options = {
        mode: 'text',
        pythonPath: path.join(__dirname, '.venv', 'Scripts', 'python.exe'), // Use venv python
        pythonOptions: ['-u'],
        scriptPath: __dirname,
        args: args
    };

    const pyshell = new PythonShell('extractor.py', options);

    pyshell.on('message', function (message) {
        try {
            const parsed = JSON.parse(message);
            event.sender.send('python-update', parsed);
        } catch (e) {
            console.log("PY LOG:", message);
        }
    });

    pyshell.on('stderr', function (stderr) {
        console.error("PY ERR:", stderr);
    });

    pyshell.end(function (err) {
        if (err) event.sender.send('python-error', err.message);
    });
}