"""Run this file from VS Code or Terminal. Installs packages locally on first launch."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def find_python():
    candidates = [sys.executable]
    for version in ("3.12", "3.11", "3.13", "3.10"):
        name = "python" + version
        candidates.extend([shutil.which(name), "/opt/homebrew/bin/" + name,
                           "/Library/Frameworks/Python.framework/Versions/" + version + "/bin/" + name,
                           "/usr/local/bin/" + name])
    check = "import sys; sys.exit(not ((3, 10) <= sys.version_info[:2] <= (3, 13)))"
    for path in candidates:
        if path and os.access(path, os.X_OK) and subprocess.call([path, "-c", check]) == 0:
            return path
    sys.exit("Install Python 3.12 from python.org for your operating system, then run Speed_Slicer.py again.")


def main():
    os.chdir(ROOT)
    if not PYTHON.is_file():
        interpreter = find_python()
        print("Creating a local environment with", interpreter, flush=True)
        subprocess.run([interpreter, "-m", "venv", str(ENV)], check=True)
    marker = ENV / "installed.txt"
    requirements = (ROOT / "requirements.txt").read_text()
    if not marker.exists() or marker.read_text() != requirements:
        pip = [str(PYTHON), "-m", "pip", "install", "--only-binary=:all:"]
        subprocess.run(pip + ["pygame==2.6.1"], check=True)
        result = subprocess.run(pip + ["-r", "requirements.txt"])
        if result.returncode:
            print("Camera setup failed. Mouse play is available. Run again to retry.", flush=True)
        else:
            marker.write_text(requirements)
    # subprocess quotes Windows paths containing spaces and propagates exit status.
    sys.exit(subprocess.call([str(PYTHON), str(ROOT / "play.py")]))


if __name__ == "__main__":
    main()
