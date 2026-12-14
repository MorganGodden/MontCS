"""Writes requirements.lock: every package the engine build installs (requirements-build.txt), pinned to the exact file and its sha256, so a
release can only ever contain what was locked. Run after changing requirements.txt or requirements-build.txt: .venv/bin/python scripts/lock.py
(pip lock cannot do this yet: it stops at packages only published as source, like segment-anything)."""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

with tempfile.TemporaryDirectory() as tmp:
    subprocess.run([sys.executable, "-m", "pip", "download", "-q", "-r", str(ROOT / "requirements-build.txt"), "-d", tmp], check=True)
    pins = []
    for file in sorted(Path(tmp).iterdir(), key=lambda f: f.name.lower()):
        name, version = re.match(r"(.+?)-(\d[^-]*?)(?:-|\.tar\.gz$|\.zip$)", file.name).groups()
        pins.append(f"{name}=={version} --hash=sha256:{hashlib.sha256(file.read_bytes()).hexdigest()}")
indexes = [line for line in (ROOT / "requirements.txt").read_text().splitlines() if line.startswith("--")]
(ROOT / "requirements.lock").write_text(
    f"# Made by scripts/lock.py from requirements-build.txt, for Linux x86_64 and Python {sys.version_info.major}.{sys.version_info.minor}"
    " (the engine build). Do not edit.\n" + "\n".join(indexes + pins) + "\n")
print(f"requirements.lock: {len(pins)} packages")
