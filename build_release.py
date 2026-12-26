# -*- coding: utf-8 -*-
"""
Scrcpy Panel — derleme / sürüm / yayın otomasyonu
================================================
Her başarılı derlemede sürüm v0.1.<N+1> olur:

1. VERSION dosyasındaki sürümü bir artırır (ör. 0.1.0 -> 0.1.1)
2. ScrcpyPanel.pyw içindeki APP_VERSION ve version_info.txt'yi günceller
3. PyInstaller ile ScrcpyPanel.exe derler (hata olursa her şeyi geri alır)
4. Kaynak kodu GitHub'a commit + push eder
5. Tüm klasörü içeren ScrcpyPanel_vX.Y.Z_win64.zip paketini oluşturur
6. GitHub'da vX.Y.Z etiketiyle yeni release yayınlar (zip varlık olarak eklenir)

Kullanım:  python build_release.py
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
        sys.exit("HATA: ScrcpyPanel.pyw içinde APP_VERSION bulunamadı.")
    SRC.write_text(new, encoding="utf-8")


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
        raise RuntimeError("PyInstaller derlemesi başarısız oldu.")
    shutil.copy2(exe, BASE / EXE_NAME)
    print(f"Derleme tamam: {BASE / EXE_NAME}")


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
    print(f"Release paketi: {zip_path} ({zip_path.stat().st_size} bayt)")
    return zip_path


def git(*args) -> int:
    return run(["git", "-C", BASE, *args]).returncode


def publish(v: str, zip_path: Path) -> None:
    git("add", "-A")
    if git("commit", "-m", f"Derleme v{v}") == 0:
        git("push", "origin", "HEAD:main")
    else:
        print("Commit edilecek değişiklik yok, push atlanıyor.")
    stamp = datetime.now().strftime("%d.%m.%Y")
    notes = (
        f"Scrcpy Panel **v{v}** ({stamp})\n\n"
        f"- Otomatik derleme: sürüm v0.1.N kuralına göre artırıldı.\n"
        "- Temel: scrcpy 5.2 (Genymobile)\n"
        "- Geliştirici: MiCR0\n\n"
        "İndirme: `ScrcpyPanel_v{v}_win64.zip` — klasörü çıkartıp `ScrcpyPanel.exe` dosyasını çalıştırın."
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
        raise RuntimeError("GitHub release oluşturulamadı.")


def main() -> int:
    current = read_version()
    new = bump(current)
    print(f"Sürüm: v{current} -> v{new}")

    original_src = SRC.read_bytes()
    original_info = INFO_FILE.read_bytes()
    set_source_version(new)
    set_info_version(new)
    try:
        build_exe()
    except Exception as exc:
        SRC.write_bytes(original_src)
        INFO_FILE_bytes = original_info
        INFO_FILE.write_bytes(INFO_FILE_bytes)
        print(f"HATA: {exc} — kaynak v{current} sürümüne geri alındı.")
        return 1

    write_version(new)
    zip_path = make_zip(new)
    try:
        publish(new, zip_path)
    except Exception as exc:
        print(f"HATA: {exc}")
        return 1
    print(f"TAMAM: v{new} derlendi, GitHub'da release yayınlandı.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
