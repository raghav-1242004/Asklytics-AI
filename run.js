import { spawn } from 'child_process';
import path from 'path';
import fs from 'fs';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const isWin = process.platform === 'win32';
const venvPython = path.join(__dirname, 'backend', '.venv', isWin ? 'Scripts' : 'bin', isWin ? 'python.exe' : 'python');
const pythonExe = fs.existsSync(venvPython) ? venvPython : (isWin ? 'python' : 'python3');
const npmCmd = isWin ? 'npm.cmd' : 'npm';

console.log('==================================================');
console.log('  Starting Asklytics AI (Backend + Frontend)...');
console.log('==================================================');

if (!fs.existsSync(venvPython)) {
  console.warn('NOTICE: backend virtual environment was not found.');
  console.warn('Using system Python. For a clean setup, run setup_windows.bat first.');
}

const backend = spawn(pythonExe, ['-m', 'uvicorn', 'app.main:app', '--reload', '--host', '127.0.0.1', '--port', '8000'], {
  cwd: path.join(__dirname, 'backend'),
  stdio: 'inherit',
  shell: false
});
const frontend = spawn(npmCmd, ['run', 'dev', '--', '--host', '127.0.0.1'], {
  cwd: path.join(__dirname, 'frontend'),
  stdio: 'inherit',
  shell: isWin
});

let shuttingDown = false;
const cleanup = () => {
  if (shuttingDown) return;
  shuttingDown = true;
  backend.kill();
  frontend.kill();
};
backend.on('error', (err) => {
  console.error(`Backend could not start using "${pythonExe}": ${err.message}`);
  console.error('Run setup_windows.bat, or create backend\\.venv and install backend\\requirements.txt.');
});
frontend.on('error', (err) => {
  console.error(`Frontend could not start: ${err.message}`);
  console.error('Run "cd frontend && npm install" before starting the application.');
});
backend.on('exit', (code) => {
  if (code && !shuttingDown) console.error(`Backend exited with code ${code}. Check Python dependencies and port 8000.`);
});
frontend.on('exit', (code) => {
  if (code && !shuttingDown) console.error(`Frontend exited with code ${code}. Check npm dependencies and port 5173.`);
});
console.log(`Backend:  http://127.0.0.1:8000 (Docs: http://127.0.0.1:8000/docs)`);
console.log(`Frontend: http://localhost:5173`);
console.log('Press Ctrl+C to stop both servers.');

process.on('SIGINT', () => { cleanup(); process.exit(0); });
process.on('SIGTERM', () => { cleanup(); process.exit(0); });
