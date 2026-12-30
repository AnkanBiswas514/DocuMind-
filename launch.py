#!/usr/bin/env python3
"""
DocuMind — One-Click Launcher
Zero-config startup for users who only have Python installed.
Auto-installs Node.js, Ollama, sets up everything, opens browser.
"""
import os
import sys
import subprocess
import time
import signal
import threading
import webbrowser
import platform
import shutil
import socket
from pathlib import Path

# ── Colors ──────────────────────────────────────────────────────────────
class C:
    G = '\033[0;32m'   # Green
    B = '\033[0;34m'   # Blue
    Y = '\033[1;33m'   # Yellow
    R = '\033[0;31m'   # Red
    C = '\033[0;36m'   # Cyan
    M = '\033[0;35m'   # Magenta
    N = '\033[0m'      # Reset
    BOLD = '\033[1m'

# ── Globals ─────────────────────────────────────────────────────────────
PROJECT_DIR = Path(__file__).parent.absolute()
BACKEND_DIR = PROJECT_DIR / "backend"
FRONTEND_DIR = PROJECT_DIR / "frontend"
PROCESSES = []
IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

# ── Pretty Output ───────────────────────────────────────────────────────
def log(msg, color=C.N):
    print(f"{color}{msg}{C.N}")

def step(msg):
    print(f"\n{C.BOLD}{C.B}▶ {msg}{C.N}")

def ok(msg):
    print(f"  {C.G}✓{C.N} {msg}")

def warn(msg):
    print(f"  {C.Y}⚠{C.N} {msg}")

def err(msg):
    print(f"  {C.R}✗{C.N} {msg}")

def info(msg):
    print(f"  {C.C}ℹ{C.N} {msg}")

# ── Utilities ───────────────────────────────────────────────────────────
def run(cmd, cwd=None, shell=True, check=True, capture=False, env=None, background=False):
    """Run command with nice error handling."""
    if capture:
        return subprocess.run(cmd, shell=shell, cwd=cwd, env=env, capture_output=True, text=True, check=check)
    if background:
        if IS_WINDOWS:
            proc = subprocess.Popen(cmd, shell=shell, cwd=cwd, env=env, creationflags=subprocess.CREATE_NEW_CONSOLE)
        else:
            proc = subprocess.Popen(cmd, shell=shell, cwd=cwd, env=env, start_new_session=True)
        return proc
    return subprocess.run(cmd, shell=shell, cwd=cwd, env=env, check=check)

def check_port(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('localhost', port)) == 0

def wait_for(url, name, timeout=60):
    print(f"  {C.Y}⏳ Waiting for {C.B}{name}{C.N}...", end="", flush=True)
    for _ in range(60):
        try:
            urllib.request.urlopen(url, timeout=2)
            print(f" {C.G}✓{C.N}")
            return True
        except:
            time.sleep(1)
            sys.stdout.write(".")
            sys.stdout.flush()
    print(f" {C.R}✗ Timeout{C.N}")
    return False

# ── Prerequisite Checks & Auto-Install ──────────────────────────────────
def check_python():
    """Verify Python 3.9+"""
    v = sys.version_info
    if v.major < 3 or (v.major == 3 and v.minor < 9):
        err(f"Python 3.9+ required (found {v.major}.{v.minor})")
        sys.exit(1)
    ok(f"Python {v.major}.{v.minor}.{v.micro}")

def find_package_manager():
    """Detect available package manager"""
    for pm in ["brew", "apt", "apt-get", "dnf", "yum", "pacman", "choco", "winget", "scoop"]:
        if shutil.which(pm):
            return pm
    return None

def install_nodejs():
    """Install Node.js 18+ via available package manager"""
    if shutil.which("node"):
        v = subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip()
        if tuple(map(int, v.lstrip('v').split('.'))) >= (18, 0, 0):
            ok(f"Node.js {v} already installed")
            return True
    
    pm = find_package_manager()
    if not pm:
        err("No package manager found. Please install Node.js 18+ manually from nodejs.org")
        return False
    
    step(f"Installing Node.js via {pm}...")
    cmds = {
        "brew": ["brew", "install", "node@20"],
        "apt": ["sudo", "apt", "update", "&&", "sudo", "apt", "install", "-y", "nodejs", "npm"],
        "apt-get": ["sudo", "apt-get", "update", "&&", "sudo", "apt-get", "install", "-y", "nodejs", "npm"],
        "dnf": ["sudo", "dnf", "install", "-y", "nodejs", "npm"],
        "yum": ["sudo", "yum", "install", "-y", "nodejs", "npm"],
        "pacman": ["sudo", "pacman", "-S", "--noconfirm", "nodejs", "npm"],
        "choco": ["choco", "install", "-y", "nodejs"],
        "winget": ["winget", "install", "OpenJS.NodeJS"],
        "scoop": ["scoop", "install", "nodejs"],
    }
    cmd = cmds.get(pm)
    if not cmd:
        err(f"Unsupported package manager: {pm}")
        return False
    
    try:
        run(" ".join(cmd) if isinstance(cmd, list) else cmd, shell=True)
        ok("Node.js installed")
        return True
    except subprocess.CalledProcessError:
        err("Failed to install Node.js automatically")
        return False

def install_ollama():
    """Install Ollama if not present"""
    if shutil.which("ollama"):
        ok("Ollama already installed")
        return True
    
    step("Installing Ollama...")
    try:
        if IS_MAC:
            run("brew install ollama", shell=True)
        elif IS_LINUX:
            run("curl -fsSL https://ollama.com/install.sh | sh", shell=True)
        elif IS_WINDOWS:
            run("winget install Ollama.Ollama", shell=True)
        ok("Ollama installed")
        return True
    except subprocess.CalledProcessError:
        err("Failed to install Ollama. Please install manually from ollama.com")
        return False

def ensure_ollama_model():
    """Pull llama3.1:8b if not present"""
    result = subprocess.run(["ollama", "list"], capture_output=True, text=True)
    if "llama3.1:8b" not in result.stdout:
        info("Pulling llama3.1:8b model (first run, ~4.7 GB)...")
        subprocess.run(["ollama", "pull", "llama3.1:8b"], check=True)
        ok("Model ready")
    else:
        ok("Model already available")

# ── Core Services ───────────────────────────────────────────────────────
def start_ollama():
    """Start Ollama server if not running"""
    if check_port(11434):
        info("Ollama already running on port 11434")
        return None
    proc = subprocess.Popen(
        ["ollama", "serve"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=not IS_WINDOWS,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0
    )
    time.sleep(2)
    info("Ollama server started")
    return proc

def setup_backend():
    """Create venv, install deps, return python path"""
    venv_dir = BACKEND_DIR / "venv"
    if not venv_dir.exists():
        info("Creating virtual environment...")
        subprocess.run([sys.executable, "-m", "venv", "venv"], cwd=BACKEND_DIR, check=True)
    
    if IS_WINDOWS:
        python = venv_dir / "Scripts" / "python.exe"
        pip = venv_dir / "Scripts" / "pip.exe"
    else:
        python = venv_dir / "bin" / "python"
        pip = venv_dir / "bin" / "pip"
    
    if not (FRONTEND_DIR / "node_modules").exists():
        info("Installing Python dependencies...")
        subprocess.run([str(pip), "install", "-q", "-r", "requirements.txt"], cwd=BACKEND_DIR, check=True)
    
    return str(python)

def start_backend(python_exe):
    """Start FastAPI backend"""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(BACKEND_DIR)
    proc = subprocess.Popen(
        [str(python_exe), "-m", "uvicorn", "app.main:app", "--reload"],
        cwd=BACKEND_DIR,
        start_new_session=not IS_WINDOWS,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0
    )
    return proc

def start_frontend():
    """Start Vite dev server"""
    if not (FRONTEND_DIR / "node_modules").exists():
        info("Installing frontend dependencies...")
        subprocess.run(["npm", "install", "--prefer-offline"], cwd=FRONTEND_DIR, check=True)
    
    proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=FRONTEND_DIR,
        start_new_session=not IS_WINDOWS,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if IS_WINDOWS else 0
    )
    return proc

# ── Cleanup ─────────────────────────────────────────────────────────────
def cleanup():
    for proc in PROCESSES:
        try:
            if IS_WINDOWS:
                proc.terminate()
            else:
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except:
            pass

def signal_handler(sig, frame):
    print(f"\n{C.Y}🛑 Shutting down...{C.N}")
    cleanup()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# ── Main Launcher ───────────────────────────────────────────────────────
def main():
    print(f"\n{C.BOLD}{C.M}╔══════════════════════════════════════════╗{C.N}")
    print(f"{C.BOLD}{C.M}║  {C.C}DocuMind — One-Click Launcher{C.M}  ║{C.N}")
    print(f"{C.BOLD}{C.M}╚══════════════════════════════════════════╝{C.N}\n")

    # Pre-flight checks
    step("Pre-flight checks")
    check_python()
    
    # Check/install Node.js
    if not shutil.which("node") or tuple(map(int, subprocess.run(["node", "-v"], capture_output=True, text=True).stdout.strip().lstrip('v').split('.'))) < (18, 0, 0):
        if not install_nodejs():
            sys.exit(1)
    else:
        ok("Node.js 18+ available")

    # Check/install Ollama
    if not shutil.which("ollama"):
        if not install_ollama():
            sys.exit(1)
    else:
        ok("Ollama available")

    # Start services
    step("Starting services")
    
    ollama_proc = start_ollama()
    if ollama_proc:
        PROCESSES.append(ollama_proc)
    
    ensure_ollama_model()
    
    python_exe = setup_backend()
    backend_proc = start_backend(python_exe)
    PROCESSES.append(backend_proc)
    
    frontend_proc = start_frontend()
    PROCESSES.append(frontend_proc)

    # Wait for services
    step("Waiting for services to start")
    if not wait_for("http://localhost:8000/api/health", "Backend (port 8000)"):
        err("Backend failed to start. Check backend/backend.log")
        cleanup()
        sys.exit(1)
    
    if not wait_for("http://localhost:5173", "Frontend (port 5173)"):
        err("Frontend failed to start. Check frontend/frontend.log")
        cleanup()
        sys.exit(1)

    # Open browser
    step("Opening browser")
    webbrowser.open("http://localhost:5173")
    ok("Browser opened")

    # Success banner
    print(f"\n{C.G}{C.BOLD}╔══════════════════════════════════════════╗{C.N}")
    print(f"{C.G}{C.BOLD}║  {C.C}DocuMind is ready! 🎉{C.G}             ║{C.N}")
    print(f"{C.G}{C.BOLD}╚══════════════════════════════════════════╝{C.N}\n")
    print(f"  {C.C}Frontend:{C.N}  http://localhost:5173")
    print(f"  {C.C}Backend API:{C.N} http://localhost:8000/docs")
    print(f"  {C.C}Ollama:{C.N}      http://localhost:11434")
    print(f"\n  {C.Y}Press Ctrl+C to stop all services{C.N}\n")

    # Keep alive
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup()


if __name__ == "__main__":
    import urllib.request
    main()