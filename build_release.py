# -*- coding: utf-8 -*-
"""
Scrcpy Panel — build / version / release automation
===================================================
Every successful build becomes version v0.1.<N+1>:

1. Increments the version in the VERSION file (e.g. 0.1.0 -> 0.1.1)
2. Updates APP_VERSION in ScrcpyPanel.pyw and version_info.txt
3. Builds ScrcpyPanel.exe with PyInstaller (rolls everything back on failure)
4. Commits and pushes the source code to GitHub
5. Creates the ScrcpyPanel_vX.Y.Z_win64.zip package containing the whole folder
6. Publishes a new release tagged vX.Y.Z on GitHub (zip attached as an asset)

Usage:  python build_release.py
"""
import re
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SRC = BASE / "ScrcpyPanel.pyw"
VERSION_FILE = BASE / "VERSION"
INFO_FILE = BASE / "version_info.txt"
REPO = "skizilisik/ScrcpyPanel"
EXE_NAME = "ScrcpyPanel.exe"
BUILD_DIR = BASE / "_build"
ZIP_EXCLUDE_DIRS = {".git", "_build", "__pycache__", "cikti"}
ZIP_EXCLUDE_FILES = {"scrcpy_panel.log", "scrcpy_panel_ayarlar.json"}


def run(cmd, **kwargs):
    print("$", " ".join(str(c) for c in cmd))
    return subprocess.run([str(c) for c in cmd], **kwargs)


def read_version() -> str:
    return VERSION_FILE.read_text(encoding="utf-8").strip()


def write_version(v: str) -> None:
    VERSION_FILE.write_text(v + "\n", encoding="utf-8")


def bump(v: str) -> str:
    parts = v.split(".")
    parts[-1] = str(int(parts[-1]) + 1)
    return ".".join(parts)


def set_source_version(v: str) -> None:
    text = SRC.read_text(encoding="utf-8")
    new, count = re.subn(r'APP_VERSION = "[^"]+"', f'APP_VERSION = "{v}"', text, count=1)
    if count != 1:
        sys.exit("ERROR: APP_VERSION not found in ScrcpyPanel.pyw.")
    SRC.write_text(new, encoding="utf-8")
    # part01.py'yi de güncelle (kaynak parça dosyası)
    part01 = Path(r"C:\Users\i5\AppData\Local\Temp\opencode\panel_parts\part01.py")
    if part01.exists():
        text = part01.read_text(encoding="utf-8")
        new, count = re.subn(r'APP_VERSION = "[^"]+"', f'APP_VERSION = "{v}"', text, count=1)
        if count == 1:
            part01.write_text(new, encoding="utf-8")


def set_info_version(v: str) -> None:
    text = INFO_FILE.read_text(encoding="utf-8")
    major, minor, patch = (v.split(".") + ["0", "0", "0"])[:3]
    text = re.sub(r"filevers=\(\d+, \d+, \d+, \d+\)", f"filevers=({major}, {minor}, {patch}, 0)", text)
    text = re.sub(r"prodvers=\(\d+, \d+, \d+, \d+\)", f"prodvers=({major}, {minor}, {patch}, 0)", text)
    text = re.sub(r"StringStruct\('FileVersion', '[^']*'\)", f"StringStruct('FileVersion', '{v}.0')", text)
    text = re.sub(r"StringStruct\('ProductVersion', '[^']*'\)", f"StringStruct('ProductVersion', '{v}.0')", text)
    INFO_FILE.write_text(text, encoding="utf-8")


def build_exe() -> None:
    dist = BUILD_DIR / "dist"
    work = BUILD_DIR / "work"
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR)
    dist.mkdir(parents=True, exist_ok=True)
    result = run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onefile", "--windowed",
            "--name", "ScrcpyPanel",
            "--icon", BASE / "scrcpy_panel.ico",
            "--version-file", INFO_FILE,
            "--collect-all", "customtkinter",
            "--distpath", dist,
            "--workpath", work,
            "--specpath", BUILD_DIR,
            SRC,
        ],
        cwd=str(BASE),
    )
    exe = dist / EXE_NAME
    if result.returncode != 0 or not exe.exists():
        raise RuntimeError("PyInstaller build failed.")
    shutil.copy2(exe, BASE / EXE_NAME)
    print(f"Build complete: {BASE / EXE_NAME}")


def make_zip(v: str) -> Path:
    zip_path = BUILD_DIR / f"ScrcpyPanel_v{v}_win64.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(BASE.rglob("*")):
            rel = path.relative_to(BASE)
            if any(part in ZIP_EXCLUDE_DIRS for part in rel.parts):
                continue
            if path.is_file() and (path.name in ZIP_EXCLUDE_FILES or path.name == zip_path.name):
                continue
            if path.is_file():
                zf.write(path, rel)
    print(f"Release package: {zip_path} ({zip_path.stat().st_size} bytes)")
    return zip_path


def git(*args) -> int:
    return run(["git", "-C", BASE, *args]).returncode


def publish(v: str, zip_path: Path) -> None:
    git("add", "-A")
    if git("commit", "-m", f"Build v{v}") == 0:
        git("push", "origin", "HEAD:main")
    else:
        print("Nothing to commit, skipping push.")
    stamp = datetime.now().strftime("%Y-%m-%d")
    notes = (
        f"Scrcpy Panel **v{v}** ({stamp})\n\n"
        f"- Automatic build: version incremented according to the v0.1.N scheme.\n"
        "- Based on: scrcpy 5.2 (Genymobile)\n"
        "- Developer: MiCR0\n\n"
        f"Download: `ScrcpyPanel_v{v}_win64.zip` — extract the folder and run `ScrcpyPanel.exe`."
    )
    result = run(
        [
            "gh", "release", "create", f"v{v}",
            zip_path,
            "--repo", REPO,
            "--title", f"Scrcpy Panel v{v}",
            "--notes", notes,
        ]
    )
    if result.returncode != 0:
        raise RuntimeError("GitHub release could not be created.")


def main() -> int:
    current = read_version()
    new = bump(current)
    print(f"Version: v{current} -> v{new}")

    original_src = SRC.read_bytes()
    original_info = INFO_FILE.read_bytes()
    set_source_version(new)
    set_info_version(new)
    try:
        build_exe()
    except Exception as exc:
        SRC.write_bytes(original_src)
        INFO_FILE.write_bytes(original_info)
        print(f"ERROR: {exc} — source rolled back to v{current}.")
        return 1

    write_version(new)
    zip_path = make_zip(new)
    try:
        publish(new, zip_path)
    except Exception as exc:
        print(f"ERROR: {exc}")
        return 1
    print(f"DONE: v{new} built and release published on GitHub.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
