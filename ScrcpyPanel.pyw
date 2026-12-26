#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scrcpy Panel — özel scrcpy başlatıcısı
======================================
D:\\1scrcpy-win64-v5.0.1 içindeki scrcpy.exe + adb.exe dosyalarını kullanan,
cihazları otomatik tarayan, klavye (↑ ↓ / Enter) veya fare ile seçim yapılan
modern bir masaüstü arayüzü.

Bu dosya scrcpy'nin kendisini değiştirmez; onu komut satırı seçenekleriyle
yönetir. Kaynak: https://github.com/Genymobile/scrcpy
"""
from __future__ import annotations

import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import webbrowser
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from tkinter import messagebox
import tkinter as tk

import customtkinter as ctk
from PIL import Image, ImageDraw

APP_NAME = "Scrcpy Panel"
APP_VERSION = "0.1.1"
APP_REPO = "skizilisik/ScrcpyPanel"
GITHUB_LATEST_API = f"https://api.github.com/repos/{APP_REPO}/releases/latest"
GITHUB_RELEASES_URL = f"https://github.com/{APP_REPO}/releases/latest"

# ---------------------------------------------------------------------------
# Yollar
# ---------------------------------------------------------------------------
def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = _base_dir()
SCRCPY_EXE = BASE_DIR / "scrcpy.exe"
ADB_EXE = BASE_DIR / "adb.exe"
if not SCRCPY_EXE.exists():
    _found = shutil.which("scrcpy")
    if _found:
        SCRCPY_EXE = Path(_found)
if not ADB_EXE.exists():
    _found = shutil.which("adb")
    if _found:
        ADB_EXE = Path(_found)

SETTINGS_PATH = BASE_DIR / "scrcpy_panel_ayarlar.json"
OUTPUT_DIR = BASE_DIR / "cikti"
RECORD_DIR = OUTPUT_DIR / "kayitlar"
APP_LOG = BASE_DIR / "scrcpy_panel.log"
ICON_PATH = BASE_DIR / "scrcpy_panel.ico"
TEMP_DIR = Path(tempfile.gettempdir()) / "ScrcpyPanel"

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

# ---------------------------------------------------------------------------
# Renkler
# ---------------------------------------------------------------------------
BG = "#0b1017"
SURFACE = "#121a24"
CARD = "#172230"
CARD_HOVER = "#1d2b3c"
CARD_SELECTED = "#1b3347"
BORDER = "#243447"
BORDER_HOVER = "#33485f"
ACCENT = "#22d3ee"
ACCENT_HOVER = "#06b6d4"
ACCENT_SOFT = "#12374a"
ACCENT_SOFT_HOVER = "#17475f"
ACCENT_BORDER = "#1e526b"
ACCENT_BG = "#0f3445"
TEXT = "#e8f0f8"
MUTED = "#8ea3b8"
DIM = "#5f7388"
GREEN = "#34d399"
GREEN_BG = "#123a2f"
AMBER = "#fbbf24"
AMBER_BG = "#3b2d10"
RED = "#f87171"
RED_BG = "#3d1a1e"
BLUE = "#60a5fa"
BLUE_BG = "#152c4a"

FONT = "Segoe UI"

# ---------------------------------------------------------------------------
# Günlük (log)
# ---------------------------------------------------------------------------
_log_lock = threading.Lock()


def log_event(message: str) -> None:
    try:
        with _log_lock:
            with open(APP_LOG, "a", encoding="utf-8") as fh:
                fh.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {message}\n")
    except OSError:
        pass


def log_exception(where: str) -> None:
    log_event(f"HATA ({where}):\n{traceback.format_exc()}")


# ---------------------------------------------------------------------------
# Alt süreç yardımcıları
# ---------------------------------------------------------------------------
def run_capture(args, timeout: float = 10.0, binary: bool = False):
    """Sessiz pencereli subprocess.run sarmalayıcısı."""
    kwargs = dict(
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
    )
    if binary:
        kwargs["text"] = False
    else:
        kwargs.update(text=True, encoding="utf-8", errors="replace")
    return subprocess.run([str(a) for a in args], **kwargs)


def combined_output(result) -> str:
    out = (result.stdout or "") + "\n" + (result.stderr or "")
    return "\n".join(line.strip() for line in out.splitlines() if line.strip()).strip()


def first_line(text: str, limit: int = 170) -> str:
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line[:limit]
    return ""


# ---------------------------------------------------------------------------
# Ayarlar
# ---------------------------------------------------------------------------
MAX_SIZE_OPTIONS = ["Orijinal", "1920", "1600", "1280", "1024", "800"]
FPS_OPTIONS = ["Varsayılan", "60", "45", "30", "24"]
BITRATE_OPTIONS = ["Varsayılan", "16 Mbps", "8 Mbps", "4 Mbps", "2 Mbps"]


def default_settings() -> dict:
    return {
        "always_on_top": False,
        "stay_awake": True,
        "turn_screen_off": False,
        "mute_audio": False,
        "record": False,
        "max_size": "Orijinal",
        "max_fps": "Varsayılan",
        "bitrate": "Varsayılan",
    }


def _normalize_settings(raw) -> dict:
    settings = default_settings()
    if not isinstance(raw, dict):
        return settings
    for key in ("always_on_top", "stay_awake", "turn_screen_off", "mute_audio", "record"):
        if isinstance(raw.get(key), bool):
            settings[key] = raw[key]
    if raw.get("max_size") in MAX_SIZE_OPTIONS:
        settings["max_size"] = raw["max_size"]
    if raw.get("max_fps") in FPS_OPTIONS:
        settings["max_fps"] = raw["max_fps"]
    if raw.get("bitrate") in BITRATE_OPTIONS:
        settings["bitrate"] = raw["bitrate"]
    return settings


def load_settings(path: Path = SETTINGS_PATH) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return _normalize_settings(json.load(fh))
    except (OSError, ValueError):
        return default_settings()


def save_settings(settings: dict, path: Path = SETTINGS_PATH) -> None:
    try:
        tmp = path.with_suffix(".json.tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(settings, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    except OSError:
        log_exception("save_settings")


# ---------------------------------------------------------------------------
# ADB çıktı ayrıştırma
# ---------------------------------------------------------------------------
STATE_LABELS = {
    "device": "Hazır",
    "unauthorized": "İzin bekliyor",
    "offline": "Çevrimdışı",
    "authorizing": "Yetkilendiriliyor",
    "connecting": "Bağlanıyor",
    "recovery": "Recovery",
    "sideload": "Sideload",
    "bootloader": "Bootloader",
    "no permissions": "Sürücü izni yok",
    "unknown": "Bilinmiyor",
}

_KNOWN_STATES = set(STATE_LABELS)

# Tek ADB çağrısında cihaz bilgilerini toplayan kabuk komutu (echo key=value)
DEVICE_INFO_CMD = (
    "echo manufacturer=$(getprop ro.product.manufacturer); "
    "echo model=$(getprop ro.product.model); "
    "echo release=$(getprop ro.build.version.release); "
    "echo sdk=$(getprop ro.build.version.sdk); "
    "echo size=$(wm size | grep -m1 -o '[0-9]*x[0-9]*'); "
    "echo battery=$(dumpsys battery | grep -m1 ' level:' | tr -dc '0-9')"
)


def is_wireless_serial(serial: str) -> bool:
    return ":" in serial or "._adb-tls-connect._tcp" in serial


def parse_adb_devices(output: str) -> list[dict]:
    """`adb devices -l` çıktısını cihaz sözlüklerine çevirir."""
    devices: list[dict] = []
    seen = set()
    for raw in (output or "").splitlines():
        line = raw.strip()
        if not line or line.startswith(("List of devices", "*")):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial = parts[0]
        if parts[1] == "no" and len(parts) > 2 and parts[2].startswith("permissions"):
            state = "no permissions"
            rest = parts[3:]
        else:
            state = parts[1]
            rest = parts[2:]
        attrs = {}
        for token in rest:
            if ":" in token and not token.startswith("("):
                key, value = token.split(":", 1)
                attrs[key] = value
        if state not in _KNOWN_STATES and not attrs:
            continue
        if serial in seen:
            continue
        seen.add(serial)
        devices.append(
            {
                "serial": serial,
                "state": state,
                "model": attrs.get("model", "").replace("_", " "),
                "product": attrs.get("product", ""),
                "device": attrs.get("device", ""),
                "transport_id": attrs.get("transport_id", ""),
                "wireless": is_wireless_serial(serial),
                "info": {},
            }
        )
    devices.sort(key=lambda d: (d["wireless"], d["serial"].lower()))
    return devices


def parse_device_info(output: str) -> dict:
    """DEVICE_INFO_CMD çıktısını ayrıştırır."""
    raw = {}
    for line in (output or "").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            raw[key.strip()] = value.strip()
    size = raw.get("size", "")
    if not re.fullmatch(r"\d{3,5}x\d{3,5}", size):
        size = ""
    battery = raw.get("battery", "")
    if not re.fullmatch(r"\d{1,3}", battery) or not (0 <= int(battery) <= 100):
        battery = ""
    model = raw.get("model", "")
    if model.lower() in ("unknown", "none"):
        model = ""
    return {
        "manufacturer": raw.get("manufacturer", ""),
        "model": model,
        "android": raw.get("release", ""),
        "sdk": raw.get("sdk", ""),
        "resolution": size,
        "battery": battery,
    }


def prettify_model(name: str) -> str:
    return " ".join((name or "").replace("_", " ").split())


def device_name(device: dict | None) -> str:
    if not device:
        return ""
    info = device.get("info") or {}
    return prettify_model(info.get("model") or device.get("model") or "") or device["serial"]


def state_pill(state: str) -> tuple[str, str, str]:
    """(metin, yazı rengi, arka plan rengi)"""
    if state == "device":
        return ("● Hazır", GREEN, GREEN_BG)
    if state == "unauthorized":
        return ("● İzin bekliyor", AMBER, AMBER_BG)
    if state == "offline":
        return ("● Çevrimdışı", RED, RED_BG)
    if state in ("authorizing", "connecting"):
        return (f"● {STATE_LABELS[state]}", AMBER, AMBER_BG)
    if state == "no permissions":
        return ("● İzin yok", RED, RED_BG)
    if state in ("recovery", "sideload", "bootloader"):
        return (f"● {STATE_LABELS[state]}", BLUE, BLUE_BG)
    return (f"● {STATE_LABELS.get(state, state)}", DIM, CARD)


def phone_color_for_state(state: str) -> str:
    if state == "device":
        return ACCENT
    if state in ("unauthorized", "authorizing", "connecting", "no permissions"):
        return AMBER
    if state == "offline":
        return RED
    if state in ("recovery", "sideload", "bootloader"):
        return BLUE
    return DIM


def device_subline(device: dict) -> str:
    state = device["state"]
    serial = device["serial"]
    info = device.get("info") or {}
    if state == "device":
        parts = [serial]
        if info.get("android"):
            parts.append(f"Android {info['android']}")
        if info.get("battery"):
            parts.append(f"Pil %{info['battery']}")
        return "  ·  ".join(parts)
    if state == "unauthorized":
        return "Telefondaki 'USB hata ayıklamaya izin ver' penceresini onaylayın"
    if state == "offline":
        return "Bağlantı koptu — kabloyu kontrol edin veya cihazı yeniden bağlayın"
    if state == "no permissions":
        return "Sürücü izni yok — cihazı çıkarıp yeniden takın"
    if state in ("authorizing", "connecting"):
        return "Bağlantı kuruluyor, lütfen bekleyin..."
    return "Bu modda ekran yansıtma başlatılamaz"


def state_hint(device: dict) -> str:
    state = device["state"]
    name = device_name(device)
    if state == "unauthorized":
        return f"{name}: Telefonunuzdaki 'USB hata ayıklamaya izin ver' penceresini onaylayın."
    if state == "offline":
        return f"{name} çevrimdışı. Kabloyu ve hata ayıklama iznini kontrol edin."
    if state == "no permissions":
        return f"{name}: Sürücü izni yok. Cihazı çıkarıp yeniden takın."
    return f"{name} şu anda yansıtılamıyor ({STATE_LABELS.get(state, state)})."


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name or "cihaz").strip(" .")
    return cleaned[:60] or "cihaz"


# ---------------------------------------------------------------------------
# scrcpy komutu
# ---------------------------------------------------------------------------
def build_scrcpy_command(
    settings: dict,
    serial: str,
    title: str,
    record_path: Path | None = None,
    scrcpy_exe: Path | None = None,
) -> list[str]:
    exe = scrcpy_exe or SCRCPY_EXE
    args: list[str] = [str(exe), "-s", serial, f"--window-title={title}"]
    if settings.get("always_on_top"):
        args.append("--always-on-top")
    if settings.get("stay_awake"):
        args.append("--stay-awake")
    if settings.get("turn_screen_off"):
        args.append("--turn-screen-off")
    if settings.get("mute_audio"):
        args.append("--no-audio")
    if settings.get("max_size", "Orijinal") != "Orijinal":
        args.append(f"--max-size={settings['max_size']}")
    if settings.get("max_fps", "Varsayılan") != "Varsayılan":
        args.append(f"--max-fps={settings['max_fps']}")
    bitrate = settings.get("bitrate", "Varsayılan")
    if bitrate != "Varsayılan":
        args.append(f"--video-bit-rate={bitrate.split()[0]}M")
    if record_path is not None:
        args.append(f"--record={record_path}")
    return args


# ---------------------------------------------------------------------------
# Kablosuz bağlantı yardımcıları
# ---------------------------------------------------------------------------
def normalize_connect_target(text: str) -> str | None:
    """Kullanıcının yazdığı adresi 'ip:port' biçimine getirir; geçersizse None."""
    value = (text or "").strip()
    if not value:
        return None
    value = re.sub(r"^(?:adb\s+connect\s+)", "", value, flags=re.IGNORECASE).strip()
    value = re.sub(r"^[a-z]+://", "", value, flags=re.IGNORECASE).strip()
    value = value.strip("/").strip()
    if not value or any(ch.isspace() for ch in value):
        return None
    if ":" in value:
        host, port = value.rsplit(":", 1)
        if not re.fullmatch(r"\d{1,5}", port) or not (1 <= int(port) <= 65535):
            return None
    else:
        host, port = value, "5555"
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
        if any(int(part) > 255 for part in host.split(".")):
            return None
    elif not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.\-]{0,253}[A-Za-z0-9])?", host):
        return None
    return f"{host}:{port}"


def parse_adb_connect(output: str, returncode: int = 0) -> tuple[bool, str]:
    text = (output or "").strip()
    low = text.lower()
    message = first_line(text) or ("Bağlantı kurulamadı" if returncode else "Yanıt alınamadı")
    if "connected to" in low:
        return True, message
    return False, message


def parse_wifi_ip(route_output: str = "", addr_output: str = "") -> str | None:
    """`ip route` veya `ip addr` çıktısından Wi-Fi IP adresini seçer."""
    candidates: list[tuple[int, str]] = []
    for line in (route_output or "").splitlines():
        match = re.search(r"\bsrc\s+(\d{1,3}(?:\.\d{1,3}){3})\b", line)
        if match:
            ip = match.group(1)
            if ip.startswith(("127.", "0.")):
                continue
            priority = 0 if " wlan" in line or "dev wlan" in line else 1
            candidates.append((priority, ip))
    if not candidates:
        for line in (addr_output or "").splitlines():
            match = re.search(r"\binet\s+(\d{1,3}(?:\.\d{1,3}){3})/", line)
            if match:
                ip = match.group(1)
                if not ip.startswith(("127.", "0.")):
                    candidates.append((0, ip))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    return candidates[0][1]


def get_device_wifi_ip(serial: str) -> str | None:
    for cmd in (["ip", "route"], ["ip", "-f", "inet", "addr", "show", "wlan0"], ["getprop", "dhcp.wlan0.ipaddress"]):
        try:
            result = run_capture([ADB_EXE, "-s", serial, "shell", *cmd], timeout=6)
        except (OSError, subprocess.SubprocessError):
            continue
        if result.returncode != 0:
            continue
        out = result.stdout or ""
        ip = parse_wifi_ip(out, out)
        if ip:
            return ip
    return None


def enable_wireless(serial: str) -> tuple[bool, str]:
    """USB ile bağlı cihazı TCP moduna alır ve IP:5555 adresine bağlanır."""
    try:
        result = run_capture([ADB_EXE, "-s", serial, "tcpip", "5555"], timeout=12)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"ADB komutu çalıştırılamadı: {exc}"
    out = combined_output(result)
    if result.returncode != 0 or "restarting in tcp mode" not in out.lower():
        return False, f"TCP modu açılamadı: {first_line(out) or 'bilinmeyen hata'}"
    time.sleep(1.5)
    ip = None
    for _ in range(4):
        ip = get_device_wifi_ip(serial)
        if ip:
            break
        time.sleep(1.0)
    if not ip:
        return False, "Cihazın Wi-Fi IP adresi alınamadı. Wi-Fi açık ve aynı ağa bağlı mı?"
    target = f"{ip}:5555"
    try:
        conn = run_capture([ADB_EXE, "connect", target], timeout=12)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Bağlantı komutu çalıştırılamadı: {exc}"
    ok, msg = parse_adb_connect(combined_output(conn), conn.returncode)
    if ok:
        return True, target
    return False, f"Cihaz TCP moduna alındı ancak bağlanılamadı ({target}): {msg}"


def detect_scrcpy_version() -> str:
    try:
        result = run_capture([SCRCPY_EXE, "--version"], timeout=6)
        match = re.search(r"scrcpy\s+([0-9][^\s]*)", result.stdout or "")
        if match:
            return match.group(1)
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


# ---------------------------------------------------------------------------
# Güncelleme kontrolü (GitHub)
# ---------------------------------------------------------------------------
def parse_version(text: str) -> tuple:
    """'v0.1.3' -> (0, 1, 3) gibi karşılaştırılabilir demet döndürür."""
    numbers = re.findall(r"\d+", str(text or ""))
    if not numbers:
        return (0,)
    return tuple(int(part) for part in numbers[:3])


def fetch_latest_release(timeout: float = 10.0) -> dict | None:
    """GitHub'daki en son release bilgisini getirir; hata olursa None döner."""
    try:
        import urllib.request

        request = urllib.request.Request(
            GITHUB_LATEST_API,
            headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                return None
            return json.loads(response.read().decode("utf-8"))
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Görsel üretimi (PIL)
# ---------------------------------------------------------------------------
@lru_cache(maxsize=32)
def make_phone_pil(color: str, size: int) -> Image.Image:
    """Cihaz kartları için telefon simgesi üretir."""
    s = size * 4
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # gövde
    d.rounded_rectangle((s * 0.24, s * 0.05, s * 0.76, s * 0.95), radius=s * 0.13, fill=color)
    # ekran
    screen = "#0c1a27"
    d.rounded_rectangle((s * 0.295, s * 0.115, s * 0.705, s * 0.885), radius=s * 0.085, fill=screen)
    # hoparlör çentiği
    d.rounded_rectangle((s * 0.43, s * 0.082, s * 0.57, s * 0.100), radius=s * 0.012, fill=screen)
    # ana ekran çizgisi
    d.rounded_rectangle((s * 0.43, s * 0.905, s * 0.57, s * 0.925), radius=s * 0.010, fill=screen)
    # oynat üçgeni
    d.polygon([(s * 0.435, s * 0.395), (s * 0.435, s * 0.605), (s * 0.615, s * 0.500)], fill=color)
    return img.resize((size, size), Image.LANCZOS)


@lru_cache(maxsize=1)
def make_logo_pil() -> Image.Image:
    """Başlık için uygulama logosu üretir."""
    s = 384
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((3, 3, s - 4, s - 4), radius=92, fill="#102b3f", outline="#22d3ee", width=9)
    d.rounded_rectangle((122, 52, 262, 332), radius=36, fill="#22d3ee")
    d.rounded_rectangle((139, 76, 245, 308), radius=23, fill="#0a1622")
    d.rounded_rectangle((170, 62, 214, 69), radius=3, fill="#0a1622")
    d.polygon([(172, 146), (172, 238), (236, 192)], fill="#ecfeff")
    d.rounded_rectangle((170, 314, 214, 321), radius=3, fill="#0a1622")
    return img.resize((42, 42), Image.LANCZOS)


def focus_scrcpy_window(title: str) -> bool:
    """Verilen başlıklı scrcpy penceresini öne getirir."""
    if os.name != "nt":
        return False
    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        user32.FindWindowW.restype = wintypes.HWND
        hwnd = user32.FindWindowW(None, title)
        if not hwnd:
            return False
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


# ===========================================================================
# Cihaz kartı
# ===========================================================================
class DeviceCard(ctk.CTkFrame):
    """Cihaz listesindeki tek bir satır. Fare ve klavye seçimini destekler."""

    def __init__(self, master, app, device: dict):
        super().__init__(master, fg_color=CARD, corner_radius=12, border_width=1, border_color=BORDER)
        self.app = app
        self.device = device
        self.serial = device["serial"]
        self.selected = False
        self.hovered = False
        self.running = False

        self.grid_columnconfigure(1, weight=1)

        color = phone_color_for_state(device["state"])
        self.icon_label = ctk.CTkLabel(self, text="", image=app.phone_image(color, 44), width=44, height=44)
        self.icon_label.grid(row=0, column=0, rowspan=2, padx=(14, 10), pady=11)

        self.name_label = ctk.CTkLabel(
            self, text=device_name(device), font=(FONT, 15, "bold"), text_color=TEXT, anchor="w"
        )
        self.name_label.grid(row=0, column=1, sticky="sew", pady=(12, 0))

        sub_color = MUTED
        if device["state"] == "unauthorized":
            sub_color = AMBER
        elif device["state"] in ("offline", "no permissions"):
            sub_color = RED
        self.sub_label = ctk.CTkLabel(
            self, text=device_subline(device), font=(FONT, 12), text_color=sub_color, anchor="w"
        )
        self.sub_label.grid(row=1, column=1, sticky="new", pady=(1, 12))

        self.badges = ctk.CTkFrame(self, fg_color="transparent")
        self.badges.grid(row=0, column=2, rowspan=2, sticky="e", padx=(8, 12))

        pill_text, pill_fg, pill_bg = state_pill(device["state"])
        self.state_label = ctk.CTkLabel(
            self.badges,
            text=pill_text,
            font=(FONT, 11, "bold"),
            text_color=pill_fg,
            fg_color=pill_bg,
            corner_radius=11,
            height=24,
            width=108,
        )
        self.state_label.pack(side="left")

        self.run_label = ctk.CTkLabel(
            self.badges,
            text="● Yansıtılıyor",
            font=(FONT, 11, "bold"),
            text_color=ACCENT,
            fg_color=ACCENT_BG,
            corner_radius=11,
            height=24,
            width=104,
        )
        # Yalnızca yansıtma aktifken görünür
        self._bind_tree(self, "<Button-1>", self._on_click)
        self._bind_tree(self, "<Double-Button-1>", self._on_double_click)
        self._bind_tree(self, "<Enter>", self._on_enter)
        self._bind_tree(self, "<Leave>", self._on_leave)
        self._set_cursor(self)
        self._apply_style()

    # -- olaylar ------------------------------------------------------------
    def _bind_tree(self, widget, sequence: str, handler) -> None:
        if isinstance(widget, ctk.CTkBaseClass):
            try:
                widget.bind(sequence, handler, add="+")
            except Exception:
                pass
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkBaseClass):
                self._bind_tree(child, sequence, handler)

    def _set_cursor(self, widget) -> None:
        for attr in ("_canvas", "_label"):
            target = getattr(widget, attr, None)
            if target is not None:
                try:
                    target.configure(cursor="hand2")
                except Exception:
                    pass
        for child in widget.winfo_children():
            if isinstance(child, ctk.CTkBaseClass):
                self._set_cursor(child)

    def _on_click(self, _event=None):
        self.app.select_device(self.serial)

    def _on_double_click(self, _event=None):
        self.app.select_device(self.serial)
        self.app.on_primary()

    def _on_enter(self, _event=None):
        if not self.hovered:
            self.hovered = True
            self._apply_style()

    def _on_leave(self, _event=None):
        try:
            self.after(25, self._check_hover)
        except tk.TclError:
            pass

    def _check_hover(self) -> None:
        try:
            if not self.winfo_exists():
                return
            inside = self._pointer_inside()
            if inside != self.hovered:
                self.hovered = inside
                self._apply_style()
        except tk.TclError:
            pass

    def _pointer_inside(self) -> bool:
        px, py = self.winfo_pointerxy()
        x, y = self.winfo_rootx(), self.winfo_rooty()
        return x <= px < x + self.winfo_width() and y <= py < y + self.winfo_height()

    # -- görünüm ------------------------------------------------------------
    def _apply_style(self) -> None:
        if self.selected:
            fg, border, width = CARD_SELECTED, ACCENT, 2
        elif self.hovered:
            fg, border, width = CARD_HOVER, BORDER_HOVER, 1
        else:
            fg, border, width = CARD, BORDER, 1
        self.configure(fg_color=fg, border_color=border, border_width=width)

    def set_selected(self, selected: bool) -> None:
        if self.selected != selected:
            self.selected = selected
            self._apply_style()

    def set_running(self, running: bool) -> None:
        if running == self.running:
            return
        self.running = running
        if running:
            self.run_label.pack(side="left", padx=(6, 0))
        else:
            self.run_label.pack_forget()


# ===========================================================================
# Kablosuz bağlantı penceresi
# ===========================================================================
class WirelessDialog(ctk.CTkToplevel):
    """USB cihazını TCP moduna alma ve IP:PORT ile bağlanma penceresi."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self._closed = False
        self._connect_busy = False
        self._usb_map: dict[str, str] = {}

        self.title("Kablosuz Bağlan")
        self.configure(fg_color=BG)
        self.resizable(False, False)
        self.transient(app.root)
        try:
            if ICON_PATH.exists():
                self.iconbitmap(str(ICON_PATH))
        except Exception:
            pass
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda _e: self.close())

        self._build()

        self.update_idletasks()
        w = max(self.winfo_reqwidth(), 560)
        h = self.winfo_reqheight()
        px, py = app.root.winfo_rootx(), app.root.winfo_rooty()
        pw, ph = app.root.winfo_width(), app.root.winfo_height()
        x = max(0, px + (pw - w) // 2)
        y = max(0, py + (ph - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.after(60, self._activate)

    def _activate(self) -> None:
        try:
            if not self.winfo_exists():
                return
            self.lift()
            self.focus_force()
            self.grab_set()
        except Exception:
            pass

    # -- arayüz -------------------------------------------------------------
    def _accent_button(self, master, text: str, command, width: int = 160, height: int = 32):
        return ctk.CTkButton(
            master,
            text=text,
            command=command,
            width=width,
            height=height,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#04222b",
            text_color_disabled=MUTED,
        )

    def _section(self, parent, title: str, desc: str, pady=(0, 0)) -> ctk.CTkFrame:
        box = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=14, border_width=1, border_color=BORDER)
        box.pack(fill="x", pady=pady)
        inner = ctk.CTkFrame(box, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)
        ctk.CTkLabel(inner, text=title, font=(FONT, 14, "bold"), text_color=TEXT, anchor="w").pack(fill="x")
        ctk.CTkLabel(
            inner,
            text=desc,
            font=(FONT, 12),
            text_color=MUTED,
            anchor="w",
            justify="left",
            wraplength=478,
        ).pack(fill="x", pady=(3, 10))
        return inner

    def _build(self) -> None:
        app = self.app
        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.pack(fill="both", expand=True, padx=20, pady=18)

        ctk.CTkLabel(outer, text="Kablosuz Bağlan", font=(FONT, 19, "bold"), text_color=TEXT, anchor="w").pack(fill="x")
        ctk.CTkLabel(
            outer,
            text="Telefonunuzu Wi-Fi üzerinden bağlayın; USB kablosuna ihtiyacınız kalmaz.",
            font=(FONT, 12),
            text_color=MUTED,
            anchor="w",
        ).pack(fill="x", pady=(2, 12))

        # ---- 1. bölüm: USB cihazını TCP moduna al ----
        inner = self._section(
            outer,
            "1 · USB cihazını kablosuz moda al",
            "USB ile bağlı ve izni verilmiş bir cihaz seçin. Telefon ve bilgisayar aynı Wi-Fi ağında olmalıdır.",
        )
        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(0, weight=1)

        authorized_usb = [d for d in app.devices if d["state"] == "device" and not d["wireless"]]
        labels: list[str] = []
        for dev in authorized_usb:
            label = f"{device_name(dev)}  ({dev['serial']})"
            labels.append(label)
            self._usb_map[label] = dev["serial"]

        menu_style = dict(
            height=34,
            corner_radius=9,
            font=(FONT, 13),
            dropdown_font=(FONT, 13),
            fg_color=CARD,
            button_color=CARD_HOVER,
            button_hover_color=BORDER,
            text_color=TEXT,
            text_color_disabled=DIM,
            dropdown_fg_color=CARD,
            dropdown_hover_color=CARD_SELECTED,
            dropdown_text_color=TEXT,
            dynamic_resizing=False,
            anchor="w",
        )
        if labels:
            default = labels[0]
            for dev in authorized_usb:
                if dev["serial"] == app.selected_serial:
                    default = f"{device_name(dev)}  ({dev['serial']})"
            self.usb_var = tk.StringVar(value=default)
            self.usb_menu = ctk.CTkOptionMenu(row, values=labels, variable=self.usb_var, **menu_style)
            self.usb_menu.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        else:
            placeholder = "Uygun cihaz yok — önce USB ile bağlayın"
            self.usb_var = tk.StringVar(value=placeholder)
            self.usb_menu = ctk.CTkOptionMenu(row, values=[placeholder], variable=self.usb_var, state="disabled", **menu_style)
            self.usb_menu.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.btn_tcpip = self._accent_button(row, "Kablosuz Bağlantıyı Aç", self._prepare_wireless, width=170, height=34)
        self.btn_tcpip.grid(row=0, column=1)
        if not labels:
            self.btn_tcpip.configure(state="disabled", fg_color=CARD, hover_color=CARD, text_color=MUTED)
        self.tcpip_result = ctk.CTkLabel(
            inner,
            text="Cihaz seçildiğinde bağlantı sonucu burada görünecek.",
            font=(FONT, 12),
            text_color=DIM,
            anchor="w",
            justify="left",
            wraplength=478,
        )
        self.tcpip_result.pack(fill="x", pady=(9, 0))

        # ---- 2. bölüm: IP adresi ile bağlan ----
        inner2 = self._section(
            outer,
            "2 · IP adresi ile bağlan",
            "Telefonun Geliştirici Seçenekleri > Kablosuz hata ayıklama ekranındaki IP adresi ve bağlantı noktasını yazın (Android 11+).",
            pady=(10, 0),
        )

        row2 = ctk.CTkFrame(inner2, fg_color="transparent")
        row2.pack(fill="x")
        row2.grid_columnconfigure(0, weight=1)
        self.ip_entry = ctk.CTkEntry(
            row2,
            placeholder_text="192.168.1.25:5555",
            height=34,
            corner_radius=9,
            font=(FONT, 13),
            fg_color=CARD,
            border_color=BORDER,
            border_width=1,
            text_color=TEXT,
            placeholder_text_color=DIM,
        )
        self.ip_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.ip_entry.bind("<Return>", lambda _e: self._connect_by_ip())
        self.btn_connect = self._accent_button(row2, "Bağlan", self._connect_by_ip, width=110, height=34)
        self.btn_connect.grid(row=0, column=1)
        self.ip_result = ctk.CTkLabel(
            inner2,
            text="Örnek: 192.168.1.25:5555 — port yazmazsanız 5555 kullanılır.",
            font=(FONT, 12),
            text_color=DIM,
            anchor="w",
            justify="left",
            wraplength=478,
        )
        self.ip_result.pack(fill="x", pady=(9, 0))

        # ---- alt bilgi ----
        foot = ctk.CTkFrame(outer, fg_color="transparent")
        foot.pack(fill="x", pady=(12, 0))
        foot.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            foot,
            text="İpucu: Bağlandıktan sonra USB kablosunu çıkarabilirsiniz. Kablosuz cihazlar listede IP:PORT olarak görünür.",
            font=(FONT, 11),
            text_color=DIM,
            justify="left",
            anchor="w",
            wraplength=400,
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            foot,
            text="Kapat",
            width=92,
            height=32,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=CARD,
            hover_color=CARD_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
            command=self.close,
        ).grid(row=0, column=1, sticky="e", padx=(10, 0))

    # -- işlemler -----------------------------------------------------------
    def _set_result(self, label, text: str, kind: str = "info") -> None:
        if self._closed:
            return
        try:
            if not self.winfo_exists():
                return
            colors = {"info": MUTED, "busy": ACCENT, "ok": GREEN, "error": RED}
            label.configure(text=text, text_color=colors.get(kind, MUTED))
        except tk.TclError:
            pass

    def _prepare_wireless(self) -> None:
        serial = self._usb_map.get(self.usb_var.get())
        if not serial:
            return
        self.btn_tcpip.configure(
            state="disabled", text="Hazırlanıyor...", fg_color=CARD, hover_color=CARD, text_color=MUTED
        )
        self._set_result(self.tcpip_result, "Cihaz TCP moduna alınıyor ve Wi-Fi IP adresi alınıyor, lütfen bekleyin...", "busy")
        app = self.app

        def work():
            try:
                ok, msg = enable_wireless(serial)
            except Exception as exc:
                log_exception("prepare_wireless")
                ok, msg = False, f"Cihaz kablosuz moda alınamadı: {exc}"

            def done():
                if self._closed or not self.winfo_exists():
                    return
                self.btn_tcpip.configure(
                    state="normal",
                    text="Kablosuz Bağlantıyı Aç",
                    fg_color=ACCENT,
                    hover_color=ACCENT_HOVER,
                    text_color="#04222b",
                )
                if ok:
                    self._set_result(self.tcpip_result, f"Bağlandı: {msg} — artık USB kablosunu çıkarabilirsiniz.", "ok")
                    app.set_status(f"Kablosuz bağlantı kuruldu: {msg}", "ok", 7000)
                    app.refresh_now()
                else:
                    self._set_result(self.tcpip_result, msg, "error")
                    app.set_status(msg, "error", 9000)

            app.post(done)

        threading.Thread(target=work, daemon=True, name="wireless-tcpip").start()

    def _connect_by_ip(self) -> None:
        if self._connect_busy:
            return
        target = normalize_connect_target(self.ip_entry.get())
        if not target:
            self._set_result(self.ip_result, "Geçerli bir adres girin. Örnek: 192.168.1.25:5555", "error")
            return
        self._connect_busy = True
        self.btn_connect.configure(
            state="disabled", text="Bağlanıyor...", fg_color=CARD, hover_color=CARD, text_color=MUTED
        )
        self._set_result(self.ip_result, f"Bağlanılıyor: {target} ...", "busy")
        app = self.app

        def work():
            try:
                result = run_capture([ADB_EXE, "connect", target], timeout=12)
                ok, msg = parse_adb_connect(combined_output(result), result.returncode)
            except Exception as exc:
                log_exception("connect_by_ip")
                ok, msg = False, f"Bağlantı komutu çalıştırılamadı: {exc}"

            def done():
                self._connect_busy = False
                if self._closed or not self.winfo_exists():
                    return
                self.btn_connect.configure(
                    state="normal",
                    text="Bağlan",
                    fg_color=ACCENT,
                    hover_color=ACCENT_HOVER,
                    text_color="#04222b",
                )
                if ok:
                    self._set_result(self.ip_result, f"Bağlandı: {target}", "ok")
                    app.set_status(f"Kablosuz cihaz bağlandı: {target}", "ok", 6000)
                    app.refresh_now()
                else:
                    self._set_result(self.ip_result, f"Bağlanılamadı ({target}): {msg}", "error")
                    app.set_status(f"Kablosuz bağlanılamadı: {target} — {msg}", "error", 9000)

            app.post(done)

        threading.Thread(target=work, daemon=True, name="wireless-connect").start()

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        try:
            self.grab_release()
        except Exception:
            pass
        if getattr(self.app, "wireless_dialog", None) is self:
            self.app.wireless_dialog = None
        try:
            self.destroy()
        except Exception:
            pass


# ===========================================================================
# Ana uygulama
# ===========================================================================
class ScrcpyPanel:
    def __init__(self, root: ctk.CTk):
        self.root = root
        self.settings = load_settings()
        self.devices: list[dict] = []
        self.selected_serial: str | None = None
        self.cards: dict[str, DeviceCard] = {}
        self.empty_state: ctk.CTkFrame | None = None
        self.devices_error: str | None = None
        self.adb_ok = True
        self.wireless_dialog: WirelessDialog | None = None
        self._phone_images: dict = {}

        self._closing = False
        self._first_scan_done = False
        self._known_serials: set[str] = set()
        self._known_states: dict[str, str] = {}

        # poll thread'e ait veriler
        self._info_cache: dict[str, dict] = {}
        self._info_fail_until: dict[str, float] = {}
        self._last_sig = None
        self._wake = threading.Event()
        self._stop = threading.Event()

        # UI olay kuyruğu
        self._events: queue.Queue = queue.Queue()
        self.status_after = None
        self._scrollbar_after = None
        self.adb_busy = False

        # çalışan scrcpy süreçleri
        self.procs: dict[str, subprocess.Popen] = {}
        self.proc_logs: dict = {}
        self.proc_log_paths: dict[str, Path] = {}
        self.proc_titles: dict[str, str] = {}

        self._configure_window()
        self._build_ui()
        self._bind_keys()

        threading.Thread(target=self._poll_loop, daemon=True, name="device-poller").start()
        threading.Thread(target=self._watch_loop, daemon=True, name="scrcpy-watcher").start()
        threading.Thread(target=self._version_loop, daemon=True, name="version-check").start()
        threading.Thread(target=self._update_check, daemon=True, name="update-check").start()

        self.root.after(80, self._drain_events)
        self._set_idle_status()

    # ------------------------------------------------------------------
    # Pencere
    # ------------------------------------------------------------------
    def _configure_window(self) -> None:
        root = self.root
        root.title(f"{APP_NAME} — Android Ekran Yansıtma")
        root.configure(fg_color=BG)
        try:
            if ICON_PATH.exists():
                root.iconbitmap(str(ICON_PATH))
        except Exception:
            pass
        width, height = 1100, 730
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        x = max(0, (sw - width) // 2)
        y = max(0, (sh - height) // 2 - 24)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.minsize(1000, 690)
        root.protocol("WM_DELETE_WINDOW", self._on_close)

    def phone_image(self, color: str, size: int):
        key = (color, size)
        if key not in self._phone_images:
            img = make_phone_pil(color, size)
            self._phone_images[key] = ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
        return self._phone_images[key]

    def _tool_button(self, master, text: str, command, width: int = 100, accent: bool = False):
        if accent:
            return ctk.CTkButton(
                master,
                text=text,
                command=command,
                width=width,
                height=32,
                corner_radius=9,
                font=(FONT, 12, "bold"),
                fg_color=ACCENT_SOFT,
                hover_color=ACCENT_SOFT_HOVER,
                border_width=1,
                border_color=ACCENT_BORDER,
                text_color=ACCENT,
            )
        return ctk.CTkButton(
            master,
            text=text,
            command=command,
            width=width,
            height=32,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=CARD,
            hover_color=CARD_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
        )

    # ------------------------------------------------------------------
    # Arayüz kurulumu
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        root = self.root
        root.grid_columnconfigure(0, weight=1)
        root.grid_rowconfigure(1, weight=1)
        self._build_header()
        self._build_body()
        self._build_status_bar()

    def _build_header(self) -> None:
        header = ctk.CTkFrame(self.root, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 8))
        header.grid_columnconfigure(1, weight=1)

        logo = make_logo_pil()
        self._logo_image = ctk.CTkImage(light_image=logo, dark_image=logo, size=(42, 42))
        ctk.CTkLabel(header, text="", image=self._logo_image, width=42, height=42).grid(
            row=0, column=0, rowspan=2, padx=(0, 12)
        )
        ctk.CTkLabel(header, text=f"{APP_NAME}  v{APP_VERSION}", font=(FONT, 21, "bold"), text_color=TEXT, anchor="w").grid(
            row=0, column=1, sticky="sw"
        )
        ctk.CTkLabel(
            header, text="Android ekran yansıtma merkezi", font=(FONT, 12), text_color=MUTED, anchor="w"
        ).grid(row=1, column=1, sticky="nw")
        ctk.CTkLabel(
            header, text="Geliştirici: MiCR0", font=(FONT, 11), text_color=DIM, anchor="w"
        ).grid(row=2, column=1, sticky="nw", pady=(2, 0))

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=2, rowspan=2, sticky="e")
        self.btn_update = ctk.CTkButton(
            right,
            text="⬇  Güncelle",
            width=150,
            height=28,
            corner_radius=14,
            font=(FONT, 12, "bold"),
            fg_color=ACCENT_SOFT,
            hover_color=ACCENT_SOFT_HOVER,
            border_width=1,
            border_color=ACCENT_BORDER,
            text_color=ACCENT,
            command=self._on_update_clicked,
        )
        self.adb_pill = ctk.CTkLabel(
            right,
            text="● Taranıyor",
            font=(FONT, 12, "bold"),
            text_color=AMBER,
            fg_color=AMBER_BG,
            corner_radius=14,
            height=28,
            width=126,
        )
        self.adb_pill.pack(side="left", padx=(0, 8))
        self.version_label = ctk.CTkLabel(
            right,
            text="scrcpy",
            font=(FONT, 12),
            text_color=MUTED,
            fg_color=CARD,
            corner_radius=14,
            height=28,
            width=96,
        )
        self.version_label.pack(side="left")

    def _build_body(self) -> None:
        body = ctk.CTkFrame(self.root, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=22, pady=(4, 8))
        body.grid_rowconfigure(0, weight=1)
        body.grid_columnconfigure(0, weight=1, minsize=560)
        body.grid_columnconfigure(1, weight=0, minsize=384)

        # ---------------- sol sütun: cihaz listesi ----------------
        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        toolbar = ctk.CTkFrame(left, fg_color="transparent")
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        toolbar.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(toolbar, text="BAĞLI CİHAZLAR", font=(FONT, 11, "bold"), text_color=MUTED).grid(
            row=0, column=0, sticky="w"
        )
        self.count_label = ctk.CTkLabel(toolbar, text="0 cihaz", font=(FONT, 11, "bold"), text_color=ACCENT)
        self.count_label.grid(row=0, column=1, sticky="w", padx=(10, 0))
        btns = ctk.CTkFrame(toolbar, fg_color="transparent")
        btns.grid(row=0, column=2, sticky="e")
        self.btn_refresh = self._tool_button(btns, "Yenile", self.on_refresh_clicked, width=84)
        self.btn_refresh.pack(side="left", padx=(0, 6))
        self.btn_wireless = self._tool_button(btns, "Kablosuz Bağlan", self.open_wireless_dialog, width=146, accent=True)
        self.btn_wireless.pack(side="left", padx=(0, 6))
        self.btn_adb = self._tool_button(btns, "ADB Yenile", self._restart_adb, width=100)
        self.btn_adb.pack(side="left")

        self.list_frame = ctk.CTkScrollableFrame(
            left,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=BORDER,
            scrollbar_button_hover_color=DIM,
            scrollbar_fg_color=SURFACE,
            label_text="",
        )
        self.list_frame.grid(row=1, column=0, sticky="nsew")
        self.list_frame._parent_canvas.bind("<Configure>", lambda _e: self._schedule_scrollbar_update(), add="+")

        ctk.CTkLabel(
            left,
            text="↑ ↓  Seçim     Enter / Çift tık  Yansıt     F5  Yenile",
            font=(FONT, 11),
            text_color=DIM,
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))
        ctk.CTkLabel(
            left, text="Geliştirici: MiCR0", font=(FONT, 11), text_color=DIM, anchor="w"
        ).grid(row=3, column=0, sticky="w", pady=(4, 0))

        # ---------------- sağ sütun: seçili cihaz + ayarlar ----------------
        right = ctk.CTkFrame(body, fg_color="transparent", width=384)
        right.grid(row=0, column=1, sticky="new")
        self._build_detail_card(right)
        self._build_settings_card(right)

    def _build_detail_card(self, parent) -> None:
        card = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=14, border_width=1, border_color=BORDER)
        card.pack(fill="x")
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)
        inner.grid_columnconfigure(0, weight=1)

        top = ctk.CTkFrame(inner, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(top, text="SEÇİLİ CİHAZ", font=(FONT, 11, "bold"), text_color=MUTED).grid(
            row=0, column=0, sticky="w"
        )
        self.detail_pill = ctk.CTkLabel(
            top,
            text="Cihaz yok",
            font=(FONT, 11, "bold"),
            text_color=MUTED,
            fg_color=CARD,
            corner_radius=12,
            height=24,
            width=112,
        )
        self.detail_pill.grid(row=0, column=1, sticky="e")

        self.detail_name = ctk.CTkLabel(
            inner, text="Cihaz seçilmedi", font=(FONT, 18, "bold"), text_color=TEXT, anchor="w"
        )
        self.detail_name.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.detail_sub = ctk.CTkLabel(
            inner, text="Bağlı bir cihaz seçin veya yeni bir cihaz bağlayın.", font=(FONT, 12), text_color=MUTED, anchor="w"
        )
        self.detail_sub.grid(row=2, column=0, sticky="ew", pady=(1, 0))

        tiles = ctk.CTkFrame(inner, fg_color="transparent")
        tiles.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.tile_values: dict[str, ctk.CTkLabel] = {}
        tile_defs = [("android", "Android"), ("resolution", "Çözünürlük"), ("battery", "Pil")]
        for idx, (key, caption) in enumerate(tile_defs):
            tiles.grid_columnconfigure(idx, weight=1, uniform="tile")
            tile = ctk.CTkFrame(tiles, fg_color=CARD, corner_radius=10)
            tile.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 6, 0))
            ctk.CTkLabel(tile, text=caption.upper(), font=(FONT, 9, "bold"), text_color=DIM, anchor="w").pack(
                fill="x", padx=10, pady=(7, 0)
            )
            value = ctk.CTkLabel(tile, text="—", font=(FONT, 12, "bold"), text_color=TEXT, anchor="w")
            value.pack(fill="x", padx=10, pady=(1, 8))
            self.tile_values[key] = value

        self.btn_primary = ctk.CTkButton(
            inner,
            text="▶  Ekranı Yansıt",
            height=44,
            corner_radius=10,
            font=(FONT, 15, "bold"),
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#04222b",
            text_color_disabled=MUTED,
            command=self.on_primary,
        )
        self.btn_primary.grid(row=4, column=0, sticky="ew", pady=(12, 0))

        self.btn_folder = ctk.CTkButton(
            inner,
            text="Çıktı Klasörünü Aç",
            command=self.open_output_dir,
            height=32,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=CARD,
            hover_color=CARD_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
        )
        self.btn_folder.grid(row=5, column=0, sticky="ew", pady=(8, 0))

        self.btn_disconnect = ctk.CTkButton(
            inner,
            text="Kablosuz Bağlantıyı Kes",
            height=30,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color="transparent",
            hover_color=RED_BG,
            border_width=1,
            border_color="#5b2a30",
            text_color=RED,
            command=self.disconnect_wireless,
        )
        self.btn_disconnect.grid(row=6, column=0, sticky="ew", pady=(8, 0))
        self.btn_disconnect.grid_remove()

    def _build_settings_card(self, parent) -> None:
        card = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=14, border_width=1, border_color=BORDER)
        card.pack(fill="x", pady=(12, 0))
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=16, pady=14)

        ctk.CTkLabel(inner, text="YANSITMA AYARLARI", font=(FONT, 11, "bold"), text_color=MUTED, anchor="w").pack(
            fill="x"
        )

        grid = ctk.CTkFrame(inner, fg_color="transparent")
        grid.pack(fill="x", pady=(8, 0))
        grid.grid_columnconfigure(0, weight=1, uniform="sw")
        grid.grid_columnconfigure(1, weight=1, uniform="sw")
        switch_defs = [
            ("always_on_top", "Her zaman üstte"),
            ("stay_awake", "Ekran açık kalsın"),
            ("turn_screen_off", "Ekranı kapat"),
            ("mute_audio", "Sesi kapat"),
        ]
        self.switch_vars: dict[str, tk.IntVar] = {}
        for idx, (key, label) in enumerate(switch_defs):
            var = tk.IntVar(value=1 if self.settings.get(key) else 0)
            sw = ctk.CTkSwitch(
                grid,
                text=label,
                variable=var,
                onvalue=1,
                offvalue=0,
                font=(FONT, 13),
                text_color=TEXT,
                progress_color=ACCENT,
                button_color="#e6f7fb",
                button_hover_color="#ffffff",
                fg_color="#33485f",
                switch_width=36,
                switch_height=19,
                width=150,
                command=lambda k=key: self._on_switch_toggle(k),
            )
            sw.grid(row=idx // 2, column=idx % 2, sticky="w", pady=3)
            self.switch_vars[key] = var

        opts = ctk.CTkFrame(inner, fg_color="transparent")
        opts.pack(fill="x", pady=(10, 0))
        opts.grid_columnconfigure(0, weight=11, uniform="opt")
        opts.grid_columnconfigure(1, weight=8, uniform="opt")
        opts.grid_columnconfigure(2, weight=8, uniform="opt")
        opt_defs = [
            ("max_size", "Maks. boyut", MAX_SIZE_OPTIONS),
            ("max_fps", "FPS", FPS_OPTIONS),
            ("bitrate", "Bit hızı", BITRATE_OPTIONS),
        ]
        self.option_vars: dict[str, tk.StringVar] = {}
        for idx, (key, label, values) in enumerate(opt_defs):
            cell = ctk.CTkFrame(opts, fg_color="transparent")
            cell.grid(row=0, column=idx, sticky="ew", padx=(0 if idx == 0 else 8, 0))
            ctk.CTkLabel(cell, text=label, font=(FONT, 12), text_color=MUTED, anchor="w").pack(fill="x")
            var = tk.StringVar(value=self.settings[key])
            menu = ctk.CTkOptionMenu(
                cell,
                values=values,
                variable=var,
                command=lambda value, k=key: self._on_option_change(k, value),
                width={"max_size": 112, "max_fps": 84, "bitrate": 84}.get(key, 90),
                height=30,
                corner_radius=8,
                font=(FONT, 12),
                dropdown_font=(FONT, 12),
                fg_color=CARD,
                button_color=CARD_HOVER,
                button_hover_color=BORDER,
                text_color=TEXT,
                dropdown_fg_color=CARD,
                dropdown_hover_color=CARD_SELECTED,
                dropdown_text_color=TEXT,
                dynamic_resizing=False,
                anchor="w",
            )
            menu.pack(fill="x")
            self.option_vars[key] = var

        rec_row = ctk.CTkFrame(inner, fg_color="transparent")
        rec_row.pack(fill="x", pady=(8, 0))
        rec_var = tk.IntVar(value=1 if self.settings.get("record") else 0)
        self.switch_vars["record"] = rec_var
        ctk.CTkSwitch(
            rec_row,
            text="MP4 kaydı al",
            variable=rec_var,
            onvalue=1,
            offvalue=0,
            font=(FONT, 13),
            text_color=TEXT,
            progress_color=ACCENT,
            button_color="#e6f7fb",
            button_hover_color="#ffffff",
            fg_color="#33485f",
            switch_width=36,
            switch_height=19,
            width=160,
            command=lambda: self._on_switch_toggle("record"),
        ).pack(side="left")
        ctk.CTkLabel(rec_row, text="→ cikti\\kayitlar", font=(FONT, 11), text_color=DIM).pack(side="right")

    def _build_status_bar(self) -> None:
        bar = ctk.CTkFrame(self.root, fg_color=SURFACE, corner_radius=10, height=34)
        bar.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 14))
        bar.grid_propagate(False)
        bar.grid_columnconfigure(1, weight=1)
        self.status_dot = ctk.CTkLabel(bar, text="●", font=(FONT, 12), text_color=ACCENT, width=18)
        self.status_dot.grid(row=0, column=0, padx=(12, 2), pady=6)
        self.status_label = ctk.CTkLabel(bar, text="Başlatılıyor...", font=(FONT, 12), text_color=MUTED, anchor="w")
        self.status_label.grid(row=0, column=1, sticky="ew", padx=(0, 12), pady=6)

    def _bind_keys(self) -> None:
        root = self.root
        root.bind("<Up>", lambda _e: self._move_selection(-1))
        root.bind("<Down>", lambda _e: self._move_selection(1))
        root.bind("<Home>", lambda _e: self._jump_selection(0))
        root.bind("<End>", lambda _e: self._jump_selection(-1))
        root.bind("<Return>", self._on_enter_key)
        root.bind("<KP_Enter>", self._on_enter_key)
        root.bind("<F5>", lambda _e: self.on_refresh_clicked())


    # ------------------------------------------------------------------
    # Olay kuyruğu ve durum çubuğu
    # ------------------------------------------------------------------
    def post(self, fn) -> None:
        self._events.put(fn)

    def _drain_events(self) -> None:
        if self._closing:
            return
        while True:
            try:
                fn = self._events.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                log_exception("event")
        if not self._closing:
            self.root.after(80, self._drain_events)

    def _report_callback_exception(self, exc, val, tb) -> None:
        log_event("UI hatası: " + "".join(traceback.format_exception(exc, val, tb)))

    def set_status(self, text: str, kind: str = "info", timeout: int = 6000) -> None:
        if self._closing:
            return
        try:
            if self.status_after:
                self.root.after_cancel(self.status_after)
        except Exception:
            pass
        self.status_after = None
        colors = {"idle": MUTED, "info": ACCENT, "ok": GREEN, "warn": AMBER, "error": RED}
        color = colors.get(kind, ACCENT)
        self.status_dot.configure(text_color=color)
        self.status_label.configure(text=text, text_color=MUTED if kind == "idle" else color)
        if timeout and timeout > 0:
            self.status_after = self.root.after(timeout, self._reset_status_after_timeout)

    def _reset_status_after_timeout(self) -> None:
        self.status_after = None
        if self._closing:
            return
        if self.devices_error:
            return
        self._set_idle_status()

    def _set_idle_status(self) -> None:
        if self.devices_error:
            self.set_status(f"ADB hatası: {self.devices_error}", "error", 0)
            return
        if self.devices:
            msg = f"{len(self.devices)} cihaz bağlı. Seçmek için ↑ ↓ tuşlarını veya fareyi kullanın."
        else:
            msg = "Bağlı cihaz bekleniyor... USB ile bir cihaz bağlayın."
        self.set_status(msg, "idle", 0)

    def _apply_adb_pill(self) -> None:
        if self.adb_ok:
            self.adb_pill.configure(text="● ADB hazır", text_color=GREEN, fg_color=GREEN_BG)
        else:
            self.adb_pill.configure(text="● ADB hatası", text_color=RED, fg_color=RED_BG)

    # ------------------------------------------------------------------
    # Seçim
    # ------------------------------------------------------------------
    def selected_device(self) -> dict | None:
        for dev in self.devices:
            if dev["serial"] == self.selected_serial:
                return dev
        return None

    def select_device(self, serial: str, scroll: bool = False) -> None:
        if serial not in self.cards:
            return
        self.selected_serial = serial
        for key, card in self.cards.items():
            card.set_selected(key == serial)
        self._update_detail()
        if scroll:
            self._scroll_to_card(self.cards[serial])

    def _move_selection(self, delta: int):
        if not self.devices:
            return "break"
        serials = [d["serial"] for d in self.devices]
        if self.selected_serial in serials:
            idx = serials.index(self.selected_serial) + delta
        else:
            idx = 0 if delta >= 0 else len(serials) - 1
        idx = max(0, min(len(serials) - 1, idx))
        self.select_device(serials[idx], scroll=True)
        return "break"

    def _jump_selection(self, index: int):
        if not self.devices:
            return "break"
        serials = [d["serial"] for d in self.devices]
        self.select_device(serials[0] if index == 0 else serials[-1], scroll=True)
        return "break"

    def _on_enter_key(self, _event=None):
        self.on_primary()
        return "break"

    def _scroll_to_card(self, card) -> None:
        try:
            self.root.update_idletasks()
            canvas = self.list_frame._parent_canvas
            inner = self.list_frame
            content_h = inner.winfo_height()
            view_h = canvas.winfo_height()
            if content_h <= view_h + 1:
                return
            y = card.winfo_y()
            h = card.winfo_height()
            top = canvas.canvasy(0)
            bottom = top + view_h
            target = None
            if y < top:
                target = y - 6
            elif y + h > bottom:
                target = y + h - view_h + 6
            if target is not None:
                canvas.yview_moveto(max(0.0, min(1.0, target / content_h)))
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Aygıt tarama (arka plan iş parçacığı)
    # ------------------------------------------------------------------
    def refresh_now(self) -> None:
        self._wake.set()

    def on_refresh_clicked(self) -> None:
        self.set_status("Cihazlar taranıyor...", "info", 1200)
        self.refresh_now()

    def _query_devices(self) -> list[dict]:
        result = run_capture([ADB_EXE, "devices", "-l"], timeout=10)
        if result.returncode != 0:
            raise RuntimeError(first_line(combined_output(result)) or f"adb çıkış kodu {result.returncode}")
        return parse_adb_devices(result.stdout or "")

    def _fetch_info(self, serial: str) -> dict | None:
        try:
            result = run_capture([ADB_EXE, "-s", serial, "shell", DEVICE_INFO_CMD], timeout=8)
        except (OSError, subprocess.SubprocessError):
            return None
        if result.returncode != 0:
            return None
        info = parse_device_info(result.stdout or "")
        if info.get("model") or info.get("android"):
            return info
        return None

    def _poll_loop(self) -> None:
        force = True
        while not self._stop.is_set():
            devices = None
            error = None
            try:
                devices = self._query_devices()
            except Exception as exc:
                error = first_line(str(exc)) or exc.__class__.__name__

            if devices is not None:
                for dev in devices:
                    serial = dev["serial"]
                    if dev["state"] == "device":
                        info = self._info_cache.get(serial)
                        if info is None and time.monotonic() >= self._info_fail_until.get(serial, 0.0):
                            fetched = self._fetch_info(serial)
                            if fetched:
                                self._info_cache[serial] = fetched
                                info = fetched
                            else:
                                self._info_fail_until[serial] = time.monotonic() + 6.0
                        dev["info"] = dict(info) if info else {}
                    else:
                        self._info_cache.pop(serial, None)
                        self._info_fail_until.pop(serial, None)
                        dev["info"] = {}
                live = {d["serial"] for d in devices}
                for serial in list(self._info_cache):
                    if serial not in live:
                        self._info_cache.pop(serial, None)

            if devices is not None:
                sig = (
                    "ok",
                    tuple(
                        (
                            d["serial"],
                            d["state"],
                            d["model"],
                            tuple(sorted((k, str(v)) for k, v in d["info"].items())),
                        )
                        for d in devices
                    ),
                )
            else:
                sig = ("err", error)

            if self._stop.is_set():
                break
            if force or sig != self._last_sig:
                self._last_sig = sig
                if devices is not None:
                    self.post(lambda d=devices: self._on_devices(d, None))
                else:
                    self.post(lambda e=error: self._on_devices(None, e))

            force = False
            if self._wake.wait(1.5):
                self._wake.clear()
                force = True

    def _version_loop(self) -> None:
        try:
            version = detect_scrcpy_version()
            if version and not self._closing:
                self.post(lambda v=version: self.version_label.configure(text=f"scrcpy {v}"))
        except Exception:
            log_exception("version_loop")

    def _update_check(self) -> None:
        """GitHub'daki en son sürümü kontrol eder; yeni sürüm varsa buton gösterir."""
        try:
            data = fetch_latest_release()
            if not data or self._closing:
                return
            tag = str(data.get("tag_name") or "").strip().lstrip("vV")
            if not tag:
                return
            if parse_version(tag) > parse_version(APP_VERSION):
                url = data.get("html_url") or GITHUB_RELEASES_URL
                self.post(lambda t=tag, u=url: self._show_update_button(t, u))
        except Exception:
            log_event("Güncelleme kontrolü yapılamadı.")

    def _show_update_button(self, version: str, url: str) -> None:
        if self._closing:
            return
        try:
            self.btn_update.configure(
                text=f"⬇  Güncelle  v{version}",
                command=lambda u=url: self._on_update_clicked(u),
            )
            self.btn_update.pack(side="left", padx=(0, 8), before=self.adb_pill)
            self.set_status(
                f"Yeni sürüm yayınlandı: v{version} (şu an v{APP_VERSION}). 'Güncelle' düğmesine basın.",
                "ok",
                0,
            )
        except Exception:
            log_exception("show_update_button")

    @staticmethod
    def _on_update_clicked(url: str | None = None) -> None:
        try:
            webbrowser.open(url or GITHUB_RELEASES_URL)
        except Exception:
            log_event("İndirme sayfası açılamadı: " + str(url))

    # ------------------------------------------------------------------
    # Aygıt listesi güncelleme (UI iş parçacığı)
    # ------------------------------------------------------------------
    def _on_devices(self, devices, error) -> None:
        if self._closing:
            return
        if devices is None:
            self.adb_ok = False
            self.devices_error = error or "bilinmeyen hata"
            self._apply_adb_pill()
            self.devices = []
            self.selected_serial = None
            self._known_serials = set()
            self._known_states = {}
            self._first_scan_done = True
            self._rebuild_device_list()
            self._update_detail()
            self._set_count()
            self.set_status(f"ADB hatası: {self.devices_error}", "error", 0)
            return

        had_error = self.devices_error is not None
        self.adb_ok = True
        self.devices_error = None
        self._apply_adb_pill()

        first_scan = not self._first_scan_done
        self._first_scan_done = True
        old_serials = self._known_serials
        old_states = self._known_states
        new_serials = {d["serial"] for d in devices}
        new_states = {d["serial"]: d["state"] for d in devices}
        serials = [d["serial"] for d in devices]

        self.devices = devices
        if self.selected_serial not in serials:
            preferred = next((d["serial"] for d in devices if d["state"] == "device"), None)
            self.selected_serial = preferred or (serials[0] if serials else None)
        self._known_serials = new_serials
        self._known_states = new_states

        self._rebuild_device_list()
        self._update_detail()
        self._set_count()

        if first_scan or had_error:
            self._set_idle_status()
            return

        for dev in devices:
            serial = dev["serial"]
            state = dev["state"]
            name = device_name(dev)
            prev = old_states.get(serial)
            if prev is None:
                if state == "device":
                    self.set_status(f"Cihaz bağlandı: {name}", "ok", 5000)
                elif state == "unauthorized":
                    self.set_status(f"{name}: Telefondaki USB hata ayıklama iznini onaylayın.", "warn", 7000)
                else:
                    self.set_status(f"Cihaz algılandı: {name} ({STATE_LABELS.get(state, state)})", "info", 5000)
            elif prev != state:
                if state == "device":
                    self.set_status(f"Cihaz hazır: {name}", "ok", 5000)
                elif state == "unauthorized":
                    self.set_status(f"{name}: Telefondaki USB hata ayıklama iznini onaylayın.", "warn", 7000)
                elif state == "offline":
                    self.set_status(f"{name} çevrimdışı oldu.", "warn", 5000)
        for serial in sorted(old_serials - new_serials):
            self.set_status(f"Cihaz ayrıldı: {serial}", "info", 4000)

    def _set_count(self) -> None:
        self.count_label.configure(text=f"{len(self.devices)} cihaz")

    def _rebuild_device_list(self) -> None:
        for card in self.cards.values():
            try:
                card.destroy()
            except Exception:
                pass
        self.cards.clear()
        if self.empty_state is not None:
            try:
                self.empty_state.destroy()
            except Exception:
                pass
            self.empty_state = None
        if not self.devices:
            self._show_empty_state()
            self._schedule_scrollbar_update()
            return
        for dev in self.devices:
            card = DeviceCard(self.list_frame, self, dev)
            card.pack(fill="x", pady=(0, 8))
            card.set_running(self._is_running(dev["serial"]))
            card.set_selected(dev["serial"] == self.selected_serial)
            self.cards[dev["serial"]] = card
        self._schedule_scrollbar_update()

    # -- liste kaydırma çubuğu: yalnızca gerekliyse görünür -----------------
    def _schedule_scrollbar_update(self) -> None:
        if self._closing:
            return
        try:
            if self._scrollbar_after:
                self.root.after_cancel(self._scrollbar_after)
        except Exception:
            pass
        self._scrollbar_after = self.root.after(40, self._update_list_scrollbar)

    def _update_list_scrollbar(self) -> None:
        self._scrollbar_after = None
        try:
            canvas = self.list_frame._parent_canvas
            scrollbar = self.list_frame._scrollbar
            content_h = self.list_frame.winfo_height()
            view_h = canvas.winfo_height()
            if content_h > view_h + 1:
                scrollbar.grid()
            else:
                scrollbar.grid_remove()
        except Exception:
            pass

    def _show_empty_state(self) -> None:
        frame = ctk.CTkFrame(self.list_frame, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        frame.pack(fill="x", pady=(6, 8))
        inner = ctk.CTkFrame(frame, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=34)

        if self.devices_error:
            title = "ADB'ye erişilemedi"
            desc = (
                f"Cihazlar taranamadı: {self.devices_error}\n\n"
                "ADB'nin çalıştığından emin olun ve 'ADB Yenile' düğmesini deneyin."
            )
            color = RED
        else:
            title = "Bağlı cihaz bulunamadı"
            desc = (
                "Telefonunuzu USB kablosuyla bilgisayara bağlayın, Geliştirici Seçenekleri'nden "
                "USB hata ayıklamayı açın ve telefon ekranındaki izin isteğini onaylayın."
            )
            color = DIM

        ctk.CTkLabel(inner, text="", image=self.phone_image(color, 68)).pack()
        ctk.CTkLabel(inner, text=title, font=(FONT, 17, "bold"), text_color=TEXT).pack(pady=(12, 4))
        ctk.CTkLabel(
            inner, text=desc, font=(FONT, 12), text_color=MUTED, justify="center", wraplength=430
        ).pack()

        row = ctk.CTkFrame(inner, fg_color="transparent")
        row.pack(pady=(16, 0))
        ctk.CTkButton(
            row,
            text="Kablosuz Bağlan",
            command=self.open_wireless_dialog,
            width=140,
            height=32,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=ACCENT_SOFT,
            hover_color=ACCENT_SOFT_HOVER,
            border_width=1,
            border_color=ACCENT_BORDER,
            text_color=ACCENT,
        ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            row,
            text="Yenile",
            command=self.on_refresh_clicked,
            width=90,
            height=32,
            corner_radius=9,
            font=(FONT, 12, "bold"),
            fg_color=CARD_HOVER,
            hover_color=BORDER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
        ).pack(side="left")
        self.empty_state = frame

    # ------------------------------------------------------------------
    # Seçili cihaz paneli
    # ------------------------------------------------------------------
    def _set_primary(self, text: str, enabled: bool) -> None:
        if enabled:
            self.btn_primary.configure(
                state="normal", text=text, fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#04222b"
            )
        else:
            self.btn_primary.configure(
                state="disabled", text=text, fg_color=CARD, hover_color=CARD, text_color=MUTED
            )

    def _update_detail(self) -> None:
        dev = self.selected_device()
        if dev is None:
            self.detail_pill.configure(text="Cihaz yok", text_color=MUTED, fg_color=CARD)
            self.detail_name.configure(text="Cihaz seçilmedi")
            self.detail_sub.configure(text="Bağlı bir cihaz seçin veya yeni bir cihaz bağlayın.")
            for label in self.tile_values.values():
                label.configure(text="—")
            self._set_primary("▶  Ekranı Yansıt", enabled=False)
            self.btn_disconnect.grid_remove()
            return

        info = dev.get("info") or {}
        pill_text, pill_fg, pill_bg = state_pill(dev["state"])
        self.detail_pill.configure(text=pill_text, text_color=pill_fg, fg_color=pill_bg)
        self.detail_name.configure(text=device_name(dev))
        connection = "Kablosuz (Wi-Fi)" if dev["wireless"] else "USB bağlantısı"
        self.detail_sub.configure(text=f"{dev['serial']}  ·  {connection}")

        android = "—"
        if info.get("android"):
            android = f"{info['android']} (API {info['sdk']})" if info.get("sdk") else info["android"]
        resolution = info.get("resolution", "")
        self.tile_values["android"].configure(text=android)
        self.tile_values["resolution"].configure(text=resolution.replace("x", " × ") if resolution else "—")
        self.tile_values["battery"].configure(text=f"%{info['battery']}" if info.get("battery") else "—")

        if self._is_running(dev["serial"]):
            self._set_primary("Yansıtılan Pencereyi Öne Getir", enabled=True)
        elif dev["state"] != "device":
            texts = {"unauthorized": "Telefonda İzni Onaylayın", "offline": "Cihaz Çevrimdışı"}
            self._set_primary(texts.get(dev["state"], "Yansıtma Kullanılamıyor"), enabled=False)
        else:
            self._set_primary("▶  Ekranı Yansıt", enabled=True)

        if dev["wireless"]:
            self.btn_disconnect.grid()
        else:
            self.btn_disconnect.grid_remove()

    # ------------------------------------------------------------------
    # scrcpy süreçleri
    # ------------------------------------------------------------------
    def _is_running(self, serial: str) -> bool:
        proc = self.procs.get(serial)
        if proc is None:
            return False
        try:
            return proc.poll() is None
        except Exception:
            return False

    def _watch_loop(self) -> None:
        while not self._stop.wait(0.35):
            for serial, proc in list(self.procs.items()):
                try:
                    code = proc.poll()
                except Exception:
                    code = -1
                if code is not None:
                    self._handle_proc_exit(serial, code)

    def _handle_proc_exit(self, serial: str, code: int) -> None:
        proc = self.procs.pop(serial, None)
        if proc is None:
            return
        log_file = self.proc_logs.pop(serial, None)
        if log_file is not None:
            try:
                log_file.close()
            except Exception:
                pass
        log_path = self.proc_log_paths.pop(serial, None)
        title = self.proc_titles.pop(serial, None)
        tail = ""
        if log_path is not None:
            try:
                if log_path.exists():
                    data = log_path.read_text(encoding="utf-8", errors="replace").strip()
                    if data:
                        tail = data.splitlines()[-1].strip()[:200]
            except OSError:
                pass
        log_event(f"scrcpy kapandı: serial={serial} kod={code} başlık={title!r} son_satır={tail!r}")
        if self._closing:
            return
        self.post(lambda: self._on_scrcpy_exit(serial, code, tail))

    def _on_scrcpy_exit(self, serial: str, code: int, tail: str) -> None:
        if self._closing:
            return
        dev = next((d for d in self.devices if d["serial"] == serial), None)
        name = device_name(dev) if dev else serial
        card = self.cards.get(serial)
        if card is not None:
            card.set_running(False)
        self._update_detail()
        if code == 0:
            self.set_status(f"Yansıtma kapatıldı: {name}", "info", 5000)
        else:
            detail = tail or "Ayrıntılar scrcpy_panel.log dosyasında"
            self.set_status(f"Yansıtma sonlandı (kod {code}): {name} — {detail}", "error", 14000)

    # ------------------------------------------------------------------
    # Eylemler
    # ------------------------------------------------------------------
    def on_primary(self) -> None:
        dev = self.selected_device()
        if dev is None:
            return
        serial = dev["serial"]
        name = device_name(dev)
        if self._is_running(serial):
            title = self.proc_titles.get(serial, "")
            if title and focus_scrcpy_window(title):
                self.set_status(f"{name} penceresi öne getirildi.", "info", 3000)
            else:
                self.set_status(f"{name} zaten yansıtılıyor.", "info", 4000)
            return
        if dev["state"] != "device":
            self.set_status(state_hint(dev), "warn", 7000)
            return
        self._launch_scrcpy(dev)

    def _launch_scrcpy(self, dev: dict) -> None:
        name = device_name(dev)
        serial = dev["serial"]
        if not SCRCPY_EXE.exists():
            self.set_status(f"scrcpy.exe bulunamadı: {SCRCPY_EXE}", "error", 10000)
            return
        if not ADB_EXE.exists():
            self.set_status(f"adb.exe bulunamadı: {ADB_EXE}", "error", 10000)
            return

        title = f"{APP_NAME} - {name} [{serial}]"
        record_path: Path | None = None
        if self.settings.get("record"):
            try:
                RECORD_DIR.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                self.set_status(f"Kayıt klasörü oluşturulamadı: {exc}", "error", 9000)
                return
            record_path = RECORD_DIR / f"{sanitize_filename(name)}_{datetime.now():%Y%m%d_%H%M%S}.mp4"

        args = build_scrcpy_command(self.settings, serial, title, record_path)
        env = os.environ.copy()
        env["ADB"] = str(ADB_EXE)
        session_log: Path | None = None
        log_file = None
        try:
            TEMP_DIR.mkdir(parents=True, exist_ok=True)
            session_log = TEMP_DIR / f"scrcpy_{sanitize_filename(serial)}.log"
            log_file = open(session_log, "wb")
            stamp = f"[{datetime.now():%Y-%m-%d %H:%M:%S}]"
            log_file.write((stamp + " " + " ".join(args) + "\n").encode("utf-8"))
            log_file.flush()
            proc = subprocess.Popen(
                args,
                cwd=str(BASE_DIR),
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                creationflags=CREATE_NO_WINDOW,
            )
        except OSError as exc:
            if log_file is not None:
                try:
                    log_file.close()
                except Exception:
                    pass
            self.set_status(f"scrcpy başlatılamadı: {exc}", "error", 10000)
            log_event(f"scrcpy başlatılamadı: {exc} | komut: {args}")
            return

        self.procs[serial] = proc
        self.proc_logs[serial] = log_file
        self.proc_log_paths[serial] = session_log
        self.proc_titles[serial] = title
        log_event(f"scrcpy başlatıldı: serial={serial} pid={proc.pid} komut={args}")

        card = self.cards.get(serial)
        if card is not None:
            card.set_running(True)
        self._update_detail()
        if record_path is not None:
            self.set_status(f"Kayıt başlatıldı: {name} → cikti\\kayitlar\\{record_path.name}", "ok", 7000)
        else:
            self.set_status(f"{name} yansıtılıyor...", "info", 3500)

    # ------------------------------------------------------------------
    # Çıktı klasörü
    # ------------------------------------------------------------------
    def open_output_dir(self) -> None:
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(OUTPUT_DIR))
            else:
                self.set_status(f"Çıktı klasörü: {OUTPUT_DIR}", "info", 6000)
        except OSError as exc:
            self.set_status(f"Klasör açılamadı: {exc}", "error", 7000)

    # ------------------------------------------------------------------
    # ADB yenileme / kablosuz bağlantı
    # ------------------------------------------------------------------
    def _restart_adb(self) -> None:
        if self.adb_busy:
            return
        any_running = any(self._is_running(s) for s in list(self.procs))
        if any_running and not messagebox.askyesno(
            "ADB'yi Yeniden Başlat",
            "Aktif yansıtma oturumları kesilecek. Devam edilsin mi?",
            parent=self.root,
        ):
            return
        self.adb_busy = True
        self.btn_adb.configure(state="disabled")
        self.set_status("ADB yeniden başlatılıyor...", "info", 0)

        def work():
            err = None
            try:
                run_capture([ADB_EXE, "kill-server"], timeout=10)
                result = run_capture([ADB_EXE, "start-server"], timeout=25)
                if result.returncode != 0:
                    err = first_line(combined_output(result)) or f"çıkış kodu {result.returncode}"
            except Exception as exc:
                err = str(exc)

            def done():
                self.adb_busy = False
                self.btn_adb.configure(state="normal")
                if err:
                    self.set_status(f"ADB yeniden başlatılamadı: {err}", "error", 9000)
                else:
                    self.set_status("ADB yeniden başlatıldı, cihazlar taranıyor...", "info", 3500)
                    self.refresh_now()

            self.post(done)

        threading.Thread(target=work, daemon=True, name="adb-restart").start()

    def disconnect_wireless(self) -> None:
        dev = self.selected_device()
        if dev is None or not dev["wireless"]:
            return
        serial = dev["serial"]
        self.btn_disconnect.configure(state="disabled", text="Bağlantı kesiliyor...")
        self.set_status(f"Kablosuz bağlantı kesiliyor: {serial}...", "info", 0)

        def work():
            try:
                result = run_capture([ADB_EXE, "disconnect", serial], timeout=10)
                out = combined_output(result)
            except Exception as exc:
                out = str(exc)

            def done():
                self.btn_disconnect.configure(state="normal", text="Kablosuz Bağlantıyı Kes")
                if self._closing:
                    return
                low = out.lower()
                if "disconnected" in low or "no such device" in low:
                    self.set_status(f"Kablosuz bağlantı kesildi: {serial}", "info", 5000)
                else:
                    self.set_status(f"Bağlantı kesilemedi: {first_line(out) or 'bilinmeyen hata'}", "warn", 7000)
                self.refresh_now()

            self.post(done)

        threading.Thread(target=work, daemon=True, name="wireless-disconnect").start()

    def open_wireless_dialog(self) -> None:
        dlg = self.wireless_dialog
        if dlg is not None:
            try:
                if dlg.winfo_exists():
                    dlg.lift()
                    dlg.focus_force()
                    return
            except Exception:
                pass
            self.wireless_dialog = None
        self.wireless_dialog = WirelessDialog(self)

    # ------------------------------------------------------------------
    # Ayarlar
    # ------------------------------------------------------------------
    def _on_switch_toggle(self, key: str) -> None:
        var = self.switch_vars.get(key)
        if var is None:
            return
        self.settings[key] = bool(var.get())
        save_settings(self.settings)

    def _on_option_change(self, key: str, value: str) -> None:
        self.settings[key] = value
        save_settings(self.settings)

    # ------------------------------------------------------------------
    # Kapanış
    # ------------------------------------------------------------------
    def _on_close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._stop.set()
        self._wake.set()
        if self.status_after:
            try:
                self.root.after_cancel(self.status_after)
            except Exception:
                pass
        dlg = self.wireless_dialog
        if dlg is not None:
            try:
                dlg.close()
            except Exception:
                pass
        for proc in list(self.procs.values()):
            try:
                if proc.poll() is None:
                    proc.terminate()
            except Exception:
                pass
        deadline = time.monotonic() + 1.5
        for proc in list(self.procs.values()):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                proc.wait(timeout=remaining)
            except Exception:
                pass
        for proc in list(self.procs.values()):
            try:
                if proc.poll() is None:
                    proc.kill()
            except Exception:
                pass
        for log_file in list(self.proc_logs.values()):
            try:
                log_file.close()
            except Exception:
                pass
        log_event("Scrcpy Panel kapatıldı.")
        try:
            self.root.destroy()
        except Exception:
            pass


# ===========================================================================
# Giriş noktası
# ===========================================================================
def _show_fatal(message: str) -> None:
    try:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, message, parent=root)
        root.destroy()
    except Exception:
        pass


def main() -> int:
    try:
        if APP_LOG.exists() and APP_LOG.stat().st_size > 2_000_000:
            try:
                os.replace(APP_LOG, APP_LOG.with_name("scrcpy_panel.old.log"))
            except OSError:
                pass
    except OSError:
        pass
    if not SCRCPY_EXE.exists():
        _show_fatal(
            f"scrcpy.exe bulunamadı:\n{SCRCPY_EXE}\n\n"
            "ScrcpyPanel, scrcpy.exe ve adb.exe ile aynı klasörde olmalıdır."
        )
        return 1
    try:
        ctk.set_appearance_mode("dark")
        root = ctk.CTk()
        ScrcpyPanel(root)
        root.mainloop()
        return 0
    except Exception:
        log_exception("main")
        _show_fatal(
            "Scrcpy Panel başlatılırken beklenmeyen bir hata oluştu.\n"
            "Ayrıntılar scrcpy_panel.log dosyasında."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
