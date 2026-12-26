#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scrcpy Panel — custom scrcpy launcher
=====================================
Uses scrcpy.exe + adb.exe from D:\\1scrcpy-win64-v5.0.1,
automatically scans devices, keyboard (↑ ↓ / Enter) or mouse selection,
modern desktop interface.

This file does not modify scrcpy itself; it manages it via command-line options.
Source: https://github.com/Genymobile/scrcpy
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
APP_VERSION = "0.1.10"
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
# Colors (dark / light palettes) and appearance
# ---------------------------------------------------------------------------
DARK_PALETTE = {
    "BG": "#0b1017",
    "SURFACE": "#121a24",
    "CARD": "#172230",
    "CARD_HOVER": "#1d2b3c",
    "CARD_SELECTED": "#1b3347",
    "BORDER": "#243447",
    "BORDER_HOVER": "#33485f",
    "ACCENT": "#22d3ee",
    "ACCENT_HOVER": "#06b6d4",
    "ACCENT_SOFT": "#12374a",
    "ACCENT_SOFT_HOVER": "#17475f",
    "ACCENT_BORDER": "#1e526b",
    "ACCENT_BG": "#0f3445",
    "TEXT": "#e8f0f8",
    "MUTED": "#8ea3b8",
    "DIM": "#5f7388",
    "GREEN": "#34d399",
    "GREEN_BG": "#123a2f",
    "AMBER": "#fbbf24",
    "AMBER_BG": "#3b2d10",
    "RED": "#f87171",
    "RED_BG": "#3d1a1e",
    "BLUE": "#60a5fa",
    "BLUE_BG": "#152c4a",
}

LIGHT_PALETTE = {
    "BG": "#eef2f7",
    "SURFACE": "#ffffff",
    "CARD": "#ffffff",
    "CARD_HOVER": "#e9eff7",
    "CARD_SELECTED": "#d9effb",
    "BORDER": "#dbe4ee",
    "BORDER_HOVER": "#bccfe0",
    "ACCENT": "#0891b2",
    "ACCENT_HOVER": "#0e7490",
    "ACCENT_SOFT": "#ddf3fb",
    "ACCENT_SOFT_HOVER": "#c7ebf8",
    "ACCENT_BORDER": "#93d6ec",
    "ACCENT_BG": "#d3effa",
    "TEXT": "#0f1c2b",
    "MUTED": "#52657a",
    "DIM": "#7c8da0",
    "GREEN": "#059669",
    "GREEN_BG": "#d7f3e8",
    "AMBER": "#b45309",
    "AMBER_BG": "#fdeeda",
    "RED": "#dc2626",
    "RED_BG": "#fbe3e4",
    "BLUE": "#2563eb",
    "BLUE_BG": "#e0eaff",
}


def detect_system_dark() -> bool:
    """Windows'ta sistem koyu tema etkin mi? (Varsayılan: koyu)"""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        ) as key:
            value, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
        return value == 0
    except Exception:
        return True


FONT = "Segoe UI"


# ---------------------------------------------------------------------------
# Languages (TR / EN)
# ---------------------------------------------------------------------------
LANG = "tr"

TRANSLATIONS = {
    "en": {
        "app_title": "Scrcpy Panel — Android Screen Mirroring",
        "subtitle": "Android screen mirroring center",
        "developer": "Developer: MiCR0",
        "update_btn": "⬇  Update",
        "update_btn_ver": "⬇  Update  v{version}",
        "update_status": "New version released: v{version} (currently v{current}). Press the 'Update' button.",
        "update_check_failed": "Update check failed.",
        "open_download_failed": "Could not open download page: {url}",
        "updating": "⏳ Updating...",
        "restarting": "🔄 Restarting...",
        "update_failed": "Update failed: {error}",
        "scanning": "● Scanning",
        "adb_ready": "● ADB ready",
        "adb_error": "● ADB error",
        "devices_header": "CONNECTED DEVICES",
        "count": "{n} device(s)",
        "refresh": "Refresh",
        "wireless": "Wireless Connect",
        "restart_adb": "Restart ADB",
        "keys_hint": "↑ ↓  Select     Enter / Double-click  Mirror     F5  Refresh",
        "selected_device": "SELECTED DEVICE",
        "no_device": "No device",
        "no_device_selected": "No device selected",
        "select_prompt": "Select a connected device or connect a new one.",
        "resolution": "Resolution",
        "battery": "Battery",
        "battery_value": "{b}%",
        "battery_sub": "Battery {b}%",
        "mirror_screen": "▶  Mirror Screen",
        "bring_to_front": "Bring Mirroring Window to Front",
        "authorize_btn": "Authorize on the Phone",
        "offline_btn": "Device Offline",
        "unavailable": "Mirroring Unavailable",
        "open_output": "Open Output Folder",
        "disconnect_wireless": "Disconnect Wireless",
        "disconnecting": "Disconnecting...",
        "mirroring_settings": "MIRRORING SETTINGS",
        "always_on_top": "Always on top",
        "stay_awake": "Stay awake",
        "turn_screen_off": "Turn screen off",
        "mute_audio": "Mute audio",
        "max_size": "Max size",
        "fps": "FPS",
        "bitrate": "Bitrate",
        "record_mp4": "Record MP4",
        "rec_path": "→ output\\recordings",
        "language": "Language",
        "theme": "Theme",
        "theme_dark": "Dark",
        "theme_light": "Light",
        "theme_system": "System default",
        "appearance_applied": "Settings saved. The interface has been refreshed.",
        "starting": "Starting...",
        "mirroring_badge": "● Mirroring",
        "connection_usb": "USB connection",
        "connection_wireless": "Wireless (Wi-Fi)",
        "st_device": "Ready",
        "st_unauthorized": "Permission pending",
        "st_offline": "Offline",
        "st_authorizing": "Authorizing",
        "st_connecting": "Connecting",
        "st_recovery": "Recovery",
        "st_sideload": "Sideload",
        "st_bootloader": "Bootloader",
        "st_no_permissions": "No driver permission",
        "st_unknown": "Unknown",
        "pill_no_permission": "● No permission",
        "sub_unauthorized": "Please authorize 'USB debugging' on the phone",
        "sub_offline": "Connection lost — check the cable or reconnect the device",
        "sub_no_permissions": "No driver permission — unplug and replug the device",
        "sub_connecting": "Connecting, please wait...",
        "sub_cannot": "Screen mirroring cannot be started in this mode",
        "hint_unauthorized": "{name}: Please authorize 'USB debugging' on your phone.",
        "hint_offline": "{name} is offline. Check the cable and debugging permission.",
        "hint_no_permissions": "{name}: No driver permission. Unplug and replug the device.",
        "hint_cannot": "{name} cannot be mirrored right now ({state}).",
        "idle_devices": "{n} device(s) connected. Use ↑ ↓ keys or the mouse to select.",
        "idle_none": "Waiting for a connected device... Connect a device via USB.",
        "adb_error_status": "ADB error: {err}",
        "scanning_status": "Scanning devices...",
        "dev_connected": "Device connected: {name}",
        "dev_detected": "Device detected: {name} ({state})",
        "dev_ready": "Device ready: {name}",
        "dev_removed": "Device removed: {serial}",
        "went_offline": "{name} went offline.",
        "unauthorized_status": "{name}: Please authorize USB debugging on the phone.",
        "empty_adb_title": "Cannot access ADB",
        "empty_adb_desc": "Devices could not be scanned: {err}\n\nMake sure ADB is running and try the 'Restart ADB' button.",
        "empty_title": "No connected device found",
        "empty_desc": "Connect your phone to the computer with a USB cable, enable USB debugging in Developer Options, and approve the permission prompt on the phone screen.",
        "mirror_closed": "Mirroring closed: {name}",
        "mirror_ended": "Mirroring ended (code {code}): {name} — {detail}",
        "see_log": "See scrcpy_panel.log for details",
        "window_front": "{name} window brought to front.",
        "already_mirroring": "{name} is already being mirrored.",
        "scrcpy_missing": "scrcpy.exe not found: {path}",
        "adb_missing": "adb.exe not found: {path}",
        "rec_folder_error": "Could not create the recordings folder: {exc}",
        "rec_started": "Recording started: {name} → output\\recordings\\{file}",
        "mirroring_start": "{name} is being mirrored...",
        "scrcpy_start_failed": "scrcpy could not be started: {exc}",
        "output_folder": "Output folder: {path}",
        "folder_failed": "Could not open the folder: {exc}",
        "adb_restart_title": "Restart ADB",
        "adb_restart_q": "Active mirroring sessions will be interrupted. Continue?",
        "restarting_adb": "Restarting ADB...",
        "adb_restart_failed": "ADB could not be restarted: {err}",
        "adb_restarted": "ADB restarted, scanning devices...",
        "wireless_disconnecting": "Disconnecting wireless device: {serial}...",
        "wireless_disconnected": "Wireless connection closed: {serial}",
        "disconnect_failed": "Could not disconnect: {detail}",
        "unknown_error": "unknown error",
        "adb_exit": "adb exit code {code}",
        "fatal_missing": "scrcpy.exe not found:\n{path}\n\nScrcpyPanel must be in the same folder as scrcpy.exe and adb.exe.",
        "fatal_unexpected": "An unexpected error occurred while starting Scrcpy Panel.\nSee scrcpy_panel.log for details.",
        "adb_cmd_failed": "Could not run ADB command: {exc}",
        "tcp_failed": "TCP mode could not be enabled: {detail}",
        "wifi_ip_failed": "Could not get the device's Wi-Fi IP address. Is Wi-Fi on and on the same network?",
        "tcp_connected_failed": "Device put into TCP mode but could not connect ({target}): {msg}",
        "connect_cmd_failed": "Could not run connect command: {exc}",
        "conn_failed": "Connection failed",
        "no_response": "No response",
        "w_title": "Wireless Connect",
        "w_desc": "Connect your phone over Wi-Fi; no USB cable needed.",
        "w_sec1": "1 · Switch USB device to wireless mode",
        "w_sec1_desc": "Select a device connected and authorized via USB. The phone and computer must be on the same Wi-Fi network.",
        "w_no_eligible": "No eligible device — connect via USB first",
        "w_open": "Open Wireless Connection",
        "w_placeholder": "Connection result will appear here when a device is selected.",
        "w_sec2": "2 · Connect via IP address",
        "w_sec2_desc": "Enter the IP address and port shown on the phone's Developer Options > Wireless debugging screen (Android 11+).",
        "w_ip_hint": "Example: 192.168.1.25:5555 — if you omit the port, 5555 is used.",
        "w_connect": "Connect",
        "w_connecting": "Connecting...",
        "w_connecting_target": "Connecting: {target} ...",
        "w_connected": "Connected: {target}",
        "w_connected_wireless": "Wireless device connected: {target}",
        "w_connect_failed": "Could not connect ({target}): {msg}",
        "w_connect_failed_status": "Wireless connection failed: {target} — {msg}",
        "w_invalid": "Enter a valid address. Example: 192.168.1.25:5555",
        "w_foot": "Tip: Once connected, you can unplug the USB cable. Wireless devices appear in the list as IP:PORT.",
        "w_close": "Close",
        "w_preparing": "Preparing...",
        "w_busy": "Putting device into TCP mode and getting its Wi-Fi IP address, please wait...",
        "w_connected_tip": "Connected: {msg} — you can now unplug the USB cable.",
        "w_established": "Wireless connection established: {msg}",
        "w_wireless_failed_exc": "Could not switch device to wireless mode: {exc}",
    },
    "tr": {
        "app_title": "Scrcpy Panel — Android Ekran Yansıtma",
        "subtitle": "Android ekran yansıtma merkezi",
        "developer": "Geliştirici: MiCR0",
        "update_btn": "⬇  Güncelle",
        "update_btn_ver": "⬇  Güncelle  v{version}",
        "update_status": "Yeni sürüm yayınlandı: v{version} (şu an v{current}). 'Güncelle' düğmesine basın.",
        "update_check_failed": "Güncelleme kontrolü yapılamadı.",
        "open_download_failed": "İndirme sayfası açılamadı: {url}",
        "updating": "⏳ Güncelleniyor...",
        "restarting": "🔄 Yeniden başlatılıyor...",
        "update_failed": "Güncelleme başarısız: {error}",
        "scanning": "● Taranıyor",
        "adb_ready": "● ADB hazır",
        "adb_error": "● ADB hatası",
        "devices_header": "BAĞLI CİHAZLAR",
        "count": "{n} cihaz",
        "refresh": "Yenile",
        "wireless": "Kablosuz Bağlan",
        "restart_adb": "ADB Yenile",
        "keys_hint": "↑ ↓  Seçim     Enter / Çift tık  Yansıt     F5  Yenile",
        "selected_device": "SEÇİLİ CİHAZ",
        "no_device": "Cihaz yok",
        "no_device_selected": "Cihaz seçilmedi",
        "select_prompt": "Bağlı bir cihaz seçin veya yeni bir cihaz bağlayın.",
        "resolution": "Çözünürlük",
        "battery": "Pil",
        "battery_value": "%{b}",
        "battery_sub": "Pil %{b}",
        "mirror_screen": "▶  Ekranı Yansıt",
        "bring_to_front": "Yansıtılan Pencereyi Öne Getir",
        "authorize_btn": "Telefonda İzni Onaylayın",
        "offline_btn": "Cihaz Çevrimdışı",
        "unavailable": "Yansıtma Kullanılamıyor",
        "open_output": "Çıktı Klasörünü Aç",
        "disconnect_wireless": "Kablosuz Bağlantıyı Kes",
        "disconnecting": "Bağlantı kesiliyor...",
        "mirroring_settings": "YANSITMA AYARLARI",
        "always_on_top": "Her zaman üstte",
        "stay_awake": "Ekran açık kalsın",
        "turn_screen_off": "Ekranı kapat",
        "mute_audio": "Sesi kapat",
        "max_size": "Maks. boyut",
        "fps": "FPS",
        "bitrate": "Bit hızı",
        "record_mp4": "MP4 kaydı al",
        "rec_path": "→ cikti\\kayitlar",
        "language": "Dil",
        "theme": "Tema",
        "theme_dark": "Koyu",
        "theme_light": "Açık",
        "theme_system": "Sistem varsayılanı",
        "appearance_applied": "Ayarlar kaydedildi. Arayüz yenilendi.",
        "starting": "Başlatılıyor...",
        "mirroring_badge": "● Yansıtılıyor",
        "connection_usb": "USB bağlantısı",
        "connection_wireless": "Kablosuz (Wi-Fi)",
        "st_device": "Hazır",
        "st_unauthorized": "İzin bekliyor",
        "st_offline": "Çevrimdışı",
        "st_authorizing": "Yetkilendiriliyor",
        "st_connecting": "Bağlanıyor",
        "st_recovery": "Recovery",
        "st_sideload": "Sideload",
        "st_bootloader": "Bootloader",
        "st_no_permissions": "Sürücü izni yok",
        "st_unknown": "Bilinmiyor",
        "pill_no_permission": "● İzin yok",
        "sub_unauthorized": "Telefondaki 'USB hata ayıklamaya izin ver' penceresini onaylayın",
        "sub_offline": "Bağlantı koptu — kabloyu kontrol edin veya cihazı yeniden bağlayın",
        "sub_no_permissions": "Sürücü izni yok — cihazı çıkarıp yeniden takın",
        "sub_connecting": "Bağlantı kuruluyor, lütfen bekleyin...",
        "sub_cannot": "Bu modda ekran yansıtma başlatılamaz",
        "hint_unauthorized": "{name}: Telefonunuzdaki 'USB hata ayıklamaya izin ver' penceresini onaylayın.",
        "hint_offline": "{name} çevrimdışı. Kabloyu ve hata ayıklama iznini kontrol edin.",
        "hint_no_permissions": "{name}: Sürücü izni yok. Cihazı çıkarıp yeniden takın.",
        "hint_cannot": "{name} şu anda yansıtılamıyor ({state}).",
        "idle_devices": "{n} cihaz bağlı. Seçmek için ↑ ↓ tuşlarını veya fareyi kullanın.",
        "idle_none": "Bağlı cihaz bekleniyor... USB ile bir cihaz bağlayın.",
        "adb_error_status": "ADB hatası: {err}",
        "scanning_status": "Cihazlar taranıyor...",
        "dev_connected": "Cihaz bağlandı: {name}",
        "dev_detected": "Cihaz algılandı: {name} ({state})",
        "dev_ready": "Cihaz hazır: {name}",
        "dev_removed": "Cihaz ayrıldı: {serial}",
        "went_offline": "{name} çevrimdışı oldu.",
        "unauthorized_status": "{name}: Telefondaki USB hata ayıklama iznini onaylayın.",
        "empty_adb_title": "ADB'ye erişilemedi",
        "empty_adb_desc": "Cihazlar taranamadı: {err}\n\nADB'nin çalıştığından emin olun ve 'ADB Yenile' düğmesini deneyin.",
        "empty_title": "Bağlı cihaz bulunamadı",
        "empty_desc": "Telefonunuzu USB kablosuyla bilgisayara bağlayın, Geliştirici Seçenekleri'nden USB hata ayıklamayı açın ve telefon ekranındaki izin isteğini onaylayın.",
        "mirror_closed": "Yansıtma kapatıldı: {name}",
        "mirror_ended": "Yansıtma sonlandı (kod {code}): {name} — {detail}",
        "see_log": "Ayrıntılar scrcpy_panel.log dosyasında",
        "window_front": "{name} penceresi öne getirildi.",
        "already_mirroring": "{name} zaten yansıtılıyor.",
        "scrcpy_missing": "scrcpy.exe bulunamadı: {path}",
        "adb_missing": "adb.exe bulunamadı: {path}",
        "rec_folder_error": "Kayıt klasörü oluşturulamadı: {exc}",
        "rec_started": "Kayıt başlatıldı: {name} → cikti\\kayitlar\\{file}",
        "mirroring_start": "{name} yansıtılıyor...",
        "scrcpy_start_failed": "scrcpy başlatılamadı: {exc}",
        "output_folder": "Çıktı klasörü: {path}",
        "folder_failed": "Klasör açılamadı: {exc}",
        "adb_restart_title": "ADB'yi Yeniden Başlat",
        "adb_restart_q": "Aktif yansıtma oturumları kesilecek. Devam edilsin mi?",
        "restarting_adb": "ADB yeniden başlatılıyor...",
        "adb_restart_failed": "ADB yeniden başlatılamadı: {err}",
        "adb_restarted": "ADB yeniden başlatıldı, cihazlar taranıyor...",
        "wireless_disconnecting": "Kablosuz bağlantı kesiliyor: {serial}...",
        "wireless_disconnected": "Kablosuz bağlantı kesildi: {serial}",
        "disconnect_failed": "Bağlantı kesilemedi: {detail}",
        "unknown_error": "bilinmeyen hata",
        "adb_exit": "adb çıkış kodu {code}",
        "fatal_missing": "scrcpy.exe bulunamadı:\n{path}\n\nScrcpyPanel, scrcpy.exe ve adb.exe ile aynı klasörde olmalıdır.",
        "fatal_unexpected": "Scrcpy Panel başlatılırken beklenmeyen bir hata oluştu.\nAyrıntılar scrcpy_panel.log dosyasında.",
        "adb_cmd_failed": "ADB komutu çalıştırılamadı: {exc}",
        "tcp_failed": "TCP modu açılamadı: {detail}",
        "wifi_ip_failed": "Cihazın Wi-Fi IP adresi alınamadı. Wi-Fi açık ve aynı ağa bağlı mı?",
        "tcp_connected_failed": "Cihaz TCP moduna alındı ancak bağlanılamadı ({target}): {msg}",
        "connect_cmd_failed": "Bağlantı komutu çalıştırılamadı: {exc}",
        "conn_failed": "Bağlantı kurulamadı",
        "no_response": "Yanıt alınamadı",
        "w_title": "Kablosuz Bağlan",
        "w_desc": "Telefonunuzu Wi-Fi üzerinden bağlayın; USB kablosuna ihtiyacınız kalmaz.",
        "w_sec1": "1 · USB cihazını kablosuz moda al",
        "w_sec1_desc": "USB ile bağlı ve izni verilmiş bir cihaz seçin. Telefon ve bilgisayar aynı Wi-Fi ağında olmalıdır.",
        "w_no_eligible": "Uygun cihaz yok — önce USB ile bağlayın",
        "w_open": "Kablosuz Bağlantıyı Aç",
        "w_placeholder": "Cihaz seçildiğinde bağlantı sonucu burada görünecek.",
        "w_sec2": "2 · IP adresi ile bağlan",
        "w_sec2_desc": "Telefonun Geliştirici Seçenekleri > Kablosuz hata ayıklama ekranındaki IP adresi ve bağlantı noktasını yazın (Android 11+).",
        "w_ip_hint": "Örnek: 192.168.1.25:5555 — port yazmazsanız 5555 kullanılır.",
        "w_connect": "Bağlan",
        "w_connecting": "Bağlanıyor...",
        "w_connecting_target": "Bağlanılıyor: {target} ...",
        "w_connected": "Bağlandı: {target}",
        "w_connected_wireless": "Kablosuz cihaz bağlandı: {target}",
        "w_connect_failed": "Bağlanılamadı ({target}): {msg}",
        "w_connect_failed_status": "Kablosuz bağlanılamadı: {target} — {msg}",
        "w_invalid": "Geçerli bir adres girin. Örnek: 192.168.1.25:5555",
        "w_foot": "İpucu: Bağlandıktan sonra USB kablosunu çıkarabilirsiniz. Kablosuz cihazlar listede IP:PORT olarak görünür.",
        "w_close": "Kapat",
        "w_preparing": "Hazırlanıyor...",
        "w_busy": "Cihaz TCP moduna alınıyor ve Wi-Fi IP adresi alınıyor, lütfen bekleyin...",
        "w_connected_tip": "Bağlandı: {msg} — artık USB kablosunu çıkarabilirsiniz.",
        "w_established": "Kablosuz bağlantı kuruldu: {msg}",
        "w_wireless_failed_exc": "Cihaz kablosuz moda alınamadı: {exc}",
    },
}


def _t(key: str, **kwargs) -> str:
    """Returns the text for the current language (LANG). Supports {placeholders}."""
    text = TRANSLATIONS.get(LANG, {}).get(key) or TRANSLATIONS["en"].get(key, key)
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text


def apply_appearance(settings: dict) -> None:
    """Applies language + theme from settings (palette globals + ctk mode)."""
    global LANG
    theme = settings.get("theme", "dark")
    LANG = "tr" if settings.get("lang", "tr") == "tr" else "en"
    if theme == "light":
        palette, mode = LIGHT_PALETTE, "Light"
    elif theme == "system":
        palette = DARK_PALETTE if detect_system_dark() else LIGHT_PALETTE
        mode = "System"
    else:
        palette, mode = DARK_PALETTE, "Dark"
    globals().update(palette)
    try:
        ctk.set_appearance_mode(mode)
    except Exception:
        pass


def theme_option_labels() -> list[str]:
    return [_t("theme_dark"), _t("theme_light"), _t("theme_system")]


def theme_label_for(theme: str) -> str:
    mapping = {"dark": "theme_dark", "light": "theme_light", "system": "theme_system"}
    return _t(mapping.get(theme, "theme_dark"))


def theme_code_from_label(label: str) -> str:
    for lang_texts in TRANSLATIONS.values():
        for code, key in (("dark", "theme_dark"), ("light", "theme_light"), ("system", "theme_system")):
            if lang_texts.get(key) == label:
                return code
    return "dark"


def lang_label_for(lang: str) -> str:
    return "Türkçe" if lang == "tr" else "English"


def lang_code_from_label(label: str) -> str:
    return "tr" if label == "Türkçe" else "en"


def detect_system_lang() -> str:
    """Windows sistem dili Türkçe ise 'tr', aksi halde 'en' döndürür."""
    try:
        import ctypes

        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        if lang_id in (0x041F, 0x081F):  # tr-TR
            return "tr"
    except Exception:
        pass
    try:
        import locale

        code = (locale.getdefaultlocale()[0] or "").lower()
        if code.startswith("tr"):
            return "tr"
    except Exception:
        pass
    return "en"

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
    log_event(f"ERROR ({where}):\n{traceback.format_exc()}")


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
MAX_SIZE_OPTIONS = ["Original", "1920", "1600", "1280", "1024", "800"]
FPS_OPTIONS = ["Default", "60", "45", "30", "24"]
BITRATE_OPTIONS = ["Default", "16 Mbps", "8 Mbps", "4 Mbps", "2 Mbps"]


def default_settings() -> dict:
    return {
        "always_on_top": False,
        "stay_awake": True,
        "turn_screen_off": False,
        "mute_audio": False,
        "record": False,
        "max_size": "Original",
        "max_fps": "Default",
        "bitrate": "Default",
        "lang": detect_system_lang(),
        "theme": "system",
    }


def _normalize_settings(raw) -> dict:
    settings = default_settings()
    if not isinstance(raw, dict):
        return settings
    for key in ("always_on_top", "stay_awake", "turn_screen_off", "mute_audio", "record"):
        if isinstance(raw.get(key), bool):
            settings[key] = raw[key]
    if raw.get("lang") in ("tr", "en"):
        settings["lang"] = raw["lang"]
    if raw.get("theme") in ("dark", "light", "system"):
        settings["theme"] = raw["theme"]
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
def state_labels() -> dict:
    return {
        "device": _t("st_device"),
        "unauthorized": _t("st_unauthorized"),
        "offline": _t("st_offline"),
        "authorizing": _t("st_authorizing"),
        "connecting": _t("st_connecting"),
        "recovery": _t("st_recovery"),
        "sideload": _t("st_sideload"),
        "bootloader": _t("st_bootloader"),
        "no permissions": _t("st_no_permissions"),
        "unknown": _t("st_unknown"),
    }


STATE_LABELS = state_labels()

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
    """(text, text color, background color)"""
    labels = state_labels()
    if state == "device":
        return (f"● {labels['device']}", GREEN, GREEN_BG)
    if state == "unauthorized":
        return (f"● {labels['unauthorized']}", AMBER, AMBER_BG)
    if state == "offline":
        return (f"● {labels['offline']}", RED, RED_BG)
    if state in ("authorizing", "connecting"):
        return (f"● {labels[state]}", AMBER, AMBER_BG)
    if state == "no permissions":
        return (_t("pill_no_permission"), RED, RED_BG)
    if state in ("recovery", "sideload", "bootloader"):
        return (f"● {labels[state]}", BLUE, BLUE_BG)
    return (f"● {labels.get(state, state)}", DIM, CARD)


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
            parts.append(_t("battery_sub", b=info["battery"]))
        return "  ·  ".join(parts)
    if state == "unauthorized":
        return _t("sub_unauthorized")
    if state == "offline":
        return _t("sub_offline")
    if state == "no permissions":
        return _t("sub_no_permissions")
    if state in ("authorizing", "connecting"):
        return _t("sub_connecting")
    return _t("sub_cannot")


def state_hint(device: dict) -> str:
    state = device["state"]
    name = device_name(device)
    if state == "unauthorized":
        return _t("hint_unauthorized", name=name)
    if state == "offline":
        return _t("hint_offline", name=name)
    if state == "no permissions":
        return _t("hint_no_permissions", name=name)
    return _t("hint_cannot", name=name, state=state_labels().get(state, state))


def sanitize_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name or "device").strip(" .")
    return cleaned[:60] or "device"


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
    if settings.get("max_size", "Original") != "Original":
        args.append(f"--max-size={settings['max_size']}")
    if settings.get("max_fps", "Default") != "Default":
        args.append(f"--max-fps={settings['max_fps']}")
    bitrate = settings.get("bitrate", "Default")
    if bitrate != "Default":
        args.append(f"--video-bit-rate={bitrate.split()[0]}M")
    if record_path is not None:
        args.append(f"--record={record_path}")
    return args


# ---------------------------------------------------------------------------
# Kablosuz bağlantı yardımcıları
# ---------------------------------------------------------------------------
def normalize_connect_target(text: str) -> str | None:
    """Converts the user's address to 'ip:port' format; returns None if invalid."""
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
    message = first_line(text) or (_t("conn_failed") if returncode else _t("no_response"))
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
    """Puts the USB-connected device into TCP mode and connects to IP:5555."""
    try:
        result = run_capture([ADB_EXE, "-s", serial, "tcpip", "5555"], timeout=12)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, _t("adb_cmd_failed", exc=exc)
    out = combined_output(result)
    if result.returncode != 0 or "restarting in tcp mode" not in out.lower():
        return False, _t("tcp_failed", detail=first_line(out) or _t("unknown_error"))
    time.sleep(1.5)
    ip = None
    for _ in range(4):
        ip = get_device_wifi_ip(serial)
        if ip:
            break
        time.sleep(1.0)
    if not ip:
        return False, _t("wifi_ip_failed")
    target = f"{ip}:5555"
    try:
        conn = run_capture([ADB_EXE, "connect", target], timeout=12)
    except (OSError, subprocess.SubprocessError) as exc:
        return False, _t("connect_cmd_failed", exc=exc)
    ok, msg = parse_adb_connect(combined_output(conn), conn.returncode)
    if ok:
        return True, target
    return False, _t("tcp_connected_failed", target=target, msg=msg)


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
    """'v0.1.3' -> (0, 1, 3) etc. returns a comparable tuple."""
    numbers = re.findall(r"\d+", str(text or ""))
    if not numbers:
        return (0,)
    return tuple(int(part) for part in numbers[:3])


def fetch_latest_release(timeout: float = 10.0) -> dict | None:
    """Gets the latest release info from GitHub; returns None on error."""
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
    """Generates a phone icon for device cards."""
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
    """Generates the app logo for the header."""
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
    """Brings the scrcpy window with the given title to the front."""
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
# Device card
# ===========================================================================
class DeviceCard(ctk.CTkFrame):
    """A single row in the device list. Supports mouse and keyboard selection."""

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
            text=_t("mirroring_badge"),
            font=(FONT, 11, "bold"),
            text_color=ACCENT,
            fg_color=ACCENT_BG,
            corner_radius=11,
            height=24,
            width=104,
        )
        # Only visible while mirroring is active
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
# Wireless connection dialog
# ===========================================================================
class WirelessDialog(ctk.CTkToplevel):
    """Dialog for putting a USB device into TCP mode and connecting via IP:PORT."""

    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self._closed = False
        self._connect_busy = False
        self._usb_map: dict[str, str] = {}

        self.title(_t("w_title"))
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

        ctk.CTkLabel(outer, text=_t("w_title"), font=(FONT, 19, "bold"), text_color=TEXT, anchor="w").pack(fill="x")
        ctk.CTkLabel(
            outer,
            text=_t("w_desc"),
            font=(FONT, 12),
            text_color=MUTED,
            anchor="w",
        ).pack(fill="x", pady=(2, 12))

        # ---- Section 1: Put USB device into TCP mode ----
        inner = self._section(
            outer,
            _t("w_sec1"),
            _t("w_sec1_desc"),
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
            placeholder = _t("w_no_eligible")
            self.usb_var = tk.StringVar(value=placeholder)
            self.usb_menu = ctk.CTkOptionMenu(row, values=[placeholder], variable=self.usb_var, state="disabled", **menu_style)
            self.usb_menu.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        self.btn_tcpip = self._accent_button(row, _t("w_open"), self._prepare_wireless, width=240, height=34)
        self.btn_tcpip.grid(row=0, column=1, sticky="ew")
        if not labels:
            self.btn_tcpip.configure(state="disabled", fg_color=CARD, hover_color=CARD, text_color=MUTED)
        self.tcpip_result = ctk.CTkLabel(
            inner,
            text=_t("w_placeholder"),
            font=(FONT, 12),
            text_color=DIM,
            anchor="w",
            justify="left",
            wraplength=478,
        )
        self.tcpip_result.pack(fill="x", pady=(9, 0))

        # ---- Section 2: Connect via IP address ----
        inner2 = self._section(
            outer,
            _t("w_sec2"),
            _t("w_sec2_desc"),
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
        self.btn_connect = self._accent_button(row2, _t("w_connect"), self._connect_by_ip, width=160, height=34)
        self.btn_connect.grid(row=0, column=1, sticky="ew")
        self.ip_result = ctk.CTkLabel(
            inner2,
            text=_t("w_ip_hint"),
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
            text=_t("w_foot"),
            font=(FONT, 11),
            text_color=DIM,
            justify="left",
            anchor="w",
            wraplength=400,
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            foot,
            text=_t("w_close"),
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
            state="disabled", text=_t("w_preparing"), fg_color=CARD, hover_color=CARD, text_color=MUTED
        )
        self._set_result(self.tcpip_result, _t("w_busy"), "busy")
        app = self.app

        def work():
            try:
                ok, msg = enable_wireless(serial)
            except Exception as exc:
                log_exception("prepare_wireless")
                ok, msg = False, _t("w_wireless_failed_exc", exc=exc)

            def done():
                if self._closed or not self.winfo_exists():
                    return
                self.btn_tcpip.configure(
                    state="normal",
                    text=_t("w_open"),
                    fg_color=ACCENT,
                    hover_color=ACCENT_HOVER,
                    text_color="#04222b",
                )
                if ok:
                    self._set_result(self.tcpip_result, _t("w_connected_tip", msg=msg), "ok")
                    app.set_status(_t("w_established", msg=msg), "ok", 7000)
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
            self._set_result(self.ip_result, _t("w_invalid"), "error")
            return
        self._connect_busy = True
        self.btn_connect.configure(
            state="disabled", text=_t("w_connecting"), fg_color=CARD, hover_color=CARD, text_color=MUTED
        )
        self._set_result(self.ip_result, _t("w_connecting_target", target=target), "busy")
        app = self.app

        def work():
            try:
                result = run_capture([ADB_EXE, "connect", target], timeout=12)
                ok, msg = parse_adb_connect(combined_output(result), result.returncode)
            except Exception as exc:
                log_exception("connect_by_ip")
                ok, msg = False, _t("connect_cmd_failed", exc=exc)

            def done():
                self._connect_busy = False
                if self._closed or not self.winfo_exists():
                    return
                self.btn_connect.configure(
                    state="normal",
                    text=_t("w_connect"),
                    fg_color=ACCENT,
                    hover_color=ACCENT_HOVER,
                    text_color="#04222b",
                )
                if ok:
                    self._set_result(self.ip_result, _t("w_connected", target=target), "ok")
                    app.set_status(_t("w_connected_wireless", target=target), "ok", 6000)
                    app.refresh_now()
                else:
                    self._set_result(self.ip_result, _t("w_connect_failed", target=target, msg=msg), "error")
                    app.set_status(_t("w_connect_failed_status", target=target, msg=msg), "error", 9000)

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
        apply_appearance(self.settings)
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
        root.title(_t("app_title"))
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
            header, text=_t("subtitle"), font=(FONT, 12), text_color=MUTED, anchor="w"
        ).grid(row=1, column=1, sticky="nw")
        ctk.CTkLabel(
            header, text=_t("developer"), font=(FONT, 11), text_color=DIM, anchor="w"
        ).grid(row=2, column=1, sticky="nw", pady=(2, 0))

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.grid(row=0, column=2, rowspan=3, sticky="e")

        # --- Üst satır: scrcpy 5.2 | ADB hazır | Güncelle ---
        top_row = ctk.CTkFrame(right, fg_color="transparent")
        top_row.pack(fill="x", pady=(0, 6))

        self.version_label = ctk.CTkLabel(
            top_row, text="scrcpy", font=(FONT, 12), text_color=MUTED,
            fg_color=CARD, corner_radius=14, height=28, width=120,
        )
        self.version_label.pack(side="left", padx=(0, 8))

        self.adb_pill = ctk.CTkLabel(
            top_row, text=_t("scanning"), font=(FONT, 12, "bold"),
            text_color=AMBER, fg_color=AMBER_BG,
            corner_radius=14, height=28, width=126,
        )
        self.adb_pill.pack(side="left", padx=(0, 8))

        self.btn_update = ctk.CTkButton(
            top_row, text=_t("update_btn"), width=140, height=28,
            corner_radius=14, font=(FONT, 12, "bold"),
            fg_color=ACCENT_SOFT, hover_color=ACCENT_SOFT_HOVER,
            border_width=1, border_color=ACCENT_BORDER, text_color=ACCENT,
            command=self._on_update_clicked,
        )
        self.btn_update.pack_forget()  # Yeni sürüm bulunana kadar gizli

        # --- Alt satır: Tema ve Dil seçicileri (yanyana, kesintisiz) ---
        bottom_row = ctk.CTkFrame(right, fg_color="transparent")
        bottom_row.pack(fill="x")

        self.theme_var = tk.StringVar(value=theme_label_for(self.settings.get("theme", "dark")))
        self.lang_var = tk.StringVar(value=lang_label_for(self.settings.get("lang", "tr")))

        self.theme_menu = ctk.CTkOptionMenu(
            bottom_row, values=theme_option_labels(), variable=self.theme_var,
            command=self._on_theme_change, width=170, height=26,
            corner_radius=12, font=(FONT, 11), dropdown_font=(FONT, 12),
            fg_color=CARD, button_color=CARD_HOVER, button_hover_color=BORDER,
            text_color=TEXT, dropdown_fg_color=CARD, dropdown_hover_color=CARD_SELECTED,
            dropdown_text_color=TEXT, dynamic_resizing=False, anchor="w",
        )
        self.theme_menu.pack(side="left", padx=(0, 8))

        self.lang_menu = ctk.CTkOptionMenu(
            bottom_row, values=["Türkçe", "English"], variable=self.lang_var,
            command=self._on_lang_change, width=150, height=26,
            corner_radius=12, font=(FONT, 11), dropdown_font=(FONT, 12),
            fg_color=CARD, button_color=CARD_HOVER, button_hover_color=BORDER,
            text_color=TEXT, dropdown_fg_color=CARD, dropdown_hover_color=CARD_SELECTED,
            dropdown_text_color=TEXT, dynamic_resizing=False, anchor="w",
        )
        self.lang_menu.pack(side="left")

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
        ctk.CTkLabel(toolbar, text=_t("devices_header"), font=(FONT, 11, "bold"), text_color=MUTED).grid(
            row=0, column=0, sticky="w"
        )
        self.count_label = ctk.CTkLabel(toolbar, text=_t("count", n=0), font=(FONT, 11, "bold"), text_color=ACCENT)
        self.count_label.grid(row=0, column=1, sticky="w", padx=(10, 0))
        btns = ctk.CTkFrame(toolbar, fg_color="transparent")
        btns.grid(row=0, column=2, sticky="e")
        self.btn_refresh = self._tool_button(btns, _t("refresh"), self.on_refresh_clicked, width=84)
        self.btn_refresh.pack(side="left", padx=(0, 6))
        self.btn_wireless = self._tool_button(btns, _t("wireless"), self.open_wireless_dialog, width=146, accent=True)
        self.btn_wireless.pack(side="left", padx=(0, 6))
        self.btn_adb = self._tool_button(btns, _t("restart_adb"), self._restart_adb, width=110)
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
            text=_t("keys_hint"),
            font=(FONT, 11),
            text_color=DIM,
            anchor="w",
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))
        ctk.CTkLabel(
            left, text=_t("developer"), font=(FONT, 11), text_color=DIM, anchor="w"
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
        ctk.CTkLabel(top, text=_t("selected_device"), font=(FONT, 11, "bold"), text_color=MUTED).grid(
            row=0, column=0, sticky="w"
        )
        self.detail_pill = ctk.CTkLabel(
            top,
            text=_t("no_device"),
            font=(FONT, 11, "bold"),
            text_color=MUTED,
            fg_color=CARD,
            corner_radius=12,
            height=24,
            width=112,
        )
        self.detail_pill.grid(row=0, column=1, sticky="e")

        self.detail_name = ctk.CTkLabel(
            inner, text=_t("no_device_selected"), font=(FONT, 18, "bold"), text_color=TEXT, anchor="w"
        )
        self.detail_name.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.detail_sub = ctk.CTkLabel(
            inner, text=_t("select_prompt"), font=(FONT, 12), text_color=MUTED, anchor="w"
        )
        self.detail_sub.grid(row=2, column=0, sticky="ew", pady=(1, 0))

        tiles = ctk.CTkFrame(inner, fg_color="transparent")
        tiles.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        self.tile_values: dict[str, ctk.CTkLabel] = {}
        tile_defs = [("android", "Android"), ("resolution", _t("resolution")), ("battery", _t("battery"))]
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
            text=_t("mirror_screen"),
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
            text=_t("open_output"),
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
            text=_t("disconnect_wireless"),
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

        ctk.CTkLabel(inner, text=_t("mirroring_settings"), font=(FONT, 11, "bold"), text_color=MUTED, anchor="w").pack(
            fill="x"
        )

        grid = ctk.CTkFrame(inner, fg_color="transparent")
        grid.pack(fill="x", pady=(8, 0))
        grid.grid_columnconfigure(0, weight=1, uniform="sw")
        grid.grid_columnconfigure(1, weight=1, uniform="sw")
        switch_defs = [
            ("always_on_top", _t("always_on_top")),
            ("stay_awake", _t("stay_awake")),
            ("turn_screen_off", _t("turn_screen_off")),
            ("mute_audio", _t("mute_audio")),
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
            ("max_size", _t("max_size"), MAX_SIZE_OPTIONS),
            ("max_fps", _t("fps"), FPS_OPTIONS),
            ("bitrate", _t("bitrate"), BITRATE_OPTIONS),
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
            text=_t("record_mp4"),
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
        ctk.CTkLabel(rec_row, text=_t("rec_path"), font=(FONT, 11), text_color=DIM).pack(side="right")

    def _build_status_bar(self) -> None:
        bar = ctk.CTkFrame(self.root, fg_color=SURFACE, corner_radius=10, height=34)
        bar.grid(row=2, column=0, sticky="ew", padx=22, pady=(0, 14))
        bar.grid_propagate(False)
        bar.grid_columnconfigure(1, weight=1)
        self.status_dot = ctk.CTkLabel(bar, text="●", font=(FONT, 12), text_color=ACCENT, width=18)
        self.status_dot.grid(row=0, column=0, padx=(12, 2), pady=6)
        self.status_label = ctk.CTkLabel(bar, text=_t("starting"), font=(FONT, 12), text_color=MUTED, anchor="w")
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
        log_event("UI error: " + "".join(traceback.format_exception(exc, val, tb)))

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
            self.set_status(_t("adb_error_status", err=self.devices_error), "error", 0)
            return
        if self.devices:
            msg = _t("idle_devices", n=len(self.devices))
        else:
            msg = _t("idle_none")
        self.set_status(msg, "idle", 0)

    def _apply_adb_pill(self) -> None:
        if self.adb_ok:
            self.adb_pill.configure(text=_t("adb_ready"), text_color=GREEN, fg_color=GREEN_BG)
        else:
            self.adb_pill.configure(text=_t("adb_error"), text_color=RED, fg_color=RED_BG)

    # ------------------------------------------------------------------
    # Language / theme
    # ------------------------------------------------------------------
    def _on_lang_change(self, value: str) -> None:
        code = lang_code_from_label(value)
        if code == self.settings.get("lang", "tr"):
            return
        self.settings["lang"] = code
        save_settings(self.settings)
        self._rebuild_ui()

    def _on_theme_change(self, value: str) -> None:
        code = theme_code_from_label(value)
        if code == self.settings.get("theme", "dark"):
            return
        self.settings["theme"] = code
        save_settings(self.settings)
        self._rebuild_ui()

    def _rebuild_ui(self) -> None:
        """Applies language/theme changes by rebuilding the whole interface."""
        if self._closing:
            return
        for after_id in (self.status_after, self._scrollbar_after):
            if after_id:
                try:
                    self.root.after_cancel(after_id)
                except Exception:
                    pass
        try:
            if self.wireless_dialog is not None:
                self.wireless_dialog.close()
        except Exception:
            pass
        apply_appearance(self.settings)
        for child in self.root.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
        self.cards = {}
        self.empty_state = None
        self._phone_images = {}
        self.status_after = None
        self._scrollbar_after = None
        self._configure_window()
        self._build_ui()
        self._bind_keys()
        self._apply_adb_pill()
        self._rebuild_device_list()
        self._update_detail()
        self._set_count()
        for serial, proc in list(self.procs.items()):
            if self._is_running(serial):
                card = self.cards.get(serial)
                if card is not None:
                    card.set_running(True)
        self.set_status(_t("appearance_applied"), "ok", 4000)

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
        self.set_status(_t("scanning_status"), "info", 1200)
        self.refresh_now()

    def _query_devices(self) -> list[dict]:
        result = run_capture([ADB_EXE, "devices", "-l"], timeout=10)
        if result.returncode != 0:
            raise RuntimeError(first_line(combined_output(result)) or _t("adb_exit", code=result.returncode))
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
        """Checks the latest version on GitHub; shows a button if a newer version exists."""
        try:
            data = fetch_latest_release()
            if not data or self._closing:
                return
            tag = str(data.get("tag_name") or "").strip().lstrip("vV")
            if not tag:
                return
            if parse_version(tag) > parse_version(APP_VERSION):
                # Zip asset URL'sini bul (otomatik güncelleme için)
                assets = data.get("assets") or []
                zip_url = None
                for asset in assets:
                    name = str(asset.get("name") or "")
                    if name.endswith(".zip") and "win64" in name:
                        zip_url = asset.get("browser_download_url")
                        break
                if not zip_url and assets:
                    zip_url = assets[0].get("browser_download_url")
                url = zip_url or data.get("html_url") or GITHUB_RELEASES_URL
                self.post(lambda t=tag, u=url: self._show_update_button(t, u))
        except Exception:
            log_event(_t("update_check_failed"))

    def _show_update_button(self, version: str, url: str) -> None:
        if self._closing:
            return
        try:
            self.btn_update.configure(
                text=_t("update_btn_ver", version=version),
                command=lambda u=url: self._on_update_clicked(u),
            )
            self.btn_update.pack(side="left", padx=(0, 8), before=self.adb_pill)
            self.set_status(
                _t("update_status", version=version, current=APP_VERSION),
                "ok",
                0,
            )
        except Exception:
            log_exception("show_update_button")

    def _on_update_clicked(self, url: str | None = None) -> None:
        """Otomatik güncelleme: indir, kur, yeniden başlat."""
        if not url or url == GITHUB_RELEASES_URL:
            try:
                webbrowser.open(url or GITHUB_RELEASES_URL)
            except Exception:
                log_event(_t("open_download_failed", url=url))
            return

        # Arka planda indir + kur
        threading.Thread(target=self._do_auto_update, args=(url,), daemon=True).start()

    def _do_auto_update(self, url: str) -> None:
        """Zip indir, çıkar, exe'yi değiştir, yeniden başlat."""
        import urllib.request
        import zipfile

        try:
            self.post(lambda: self.set_status(_t("updating"), "warn", 0))
        except Exception:
            pass

        try:
            # 1. Zip indir
            tmp_dir = Path(tempfile.mkdtemp(prefix="scrcpy_update_"))
            zip_path = tmp_dir / "update.zip"
            request = urllib.request.Request(url, headers={"User-Agent": f"{APP_NAME}/{APP_VERSION}"})
            with urllib.request.urlopen(request, timeout=60) as resp:
                with open(zip_path, "wb") as f:
                    shutil.copyfileobj(resp, f)

            # 2. Çıkar
            extract_dir = tmp_dir / "extracted"
            extract_dir.mkdir()
            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(extract_dir)

            # 3. Yeni exe'yi bul
            new_exe = None
            for p in extract_dir.rglob("ScrcpyPanel.exe"):
                new_exe = p
                break
            if not new_exe:
                # exe adı farklı olabilir, ilk .exe dosyasını al
                for p in extract_dir.rglob("*.exe"):
                    new_exe = p
                    break
            if not new_exe or not new_exe.exists():
                raise FileNotFoundError("Yeni exe bulunamadı")

            # 4. Mevcut exe yolunu al
            if getattr(sys, "frozen", False):
                current_exe = Path(sys.executable)
            else:
                current_exe = Path(__file__).resolve().parent / "ScrcpyPanel.exe"

            # 5. Batch dosyası oluştur (exe'yi değiştir + yeniden başlat)
            bat_path = tmp_dir / "update.bat"
            bat_content = f"""@echo off
timeout /t 2 /nobreak >nul
copy /y "{new_exe}" "{current_exe}" >nul 2>&1
if errorlevel 1 (
    timeout /t 3 /nobreak >nul
    copy /y "{new_exe}" "{current_exe}" >nul 2>&1
)
start "" "{current_exe}"
del "{bat_path}"
rmdir /s /q "{tmp_dir}"
"""
            bat_path.write_text(bat_content, encoding="utf-8")

            # 6. Batch'ı çalıştır ve uygulamayı kapat
            self.post(lambda: self.set_status(_t("restarting"), "ok", 0))
            subprocess.Popen(["cmd", "/c", str(bat_path)], creationflags=subprocess.CREATE_NEW_CONSOLE)
            time.sleep(1)
            self._closing = True
            self.root.after(100, self.root.destroy)

        except Exception as e:
            log_exception("auto_update")
            try:
                self.post(lambda: self.set_status(_t("update_failed", error=str(e)), "err", 0))
            except Exception:
                pass
            # Hata olursa browser'da aç
            try:
                webbrowser.open(GITHUB_RELEASES_URL)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Aygıt listesi güncelleme (UI iş parçacığı)
    # ------------------------------------------------------------------
    def _on_devices(self, devices, error) -> None:
        if self._closing:
            return
        if devices is None:
            self.adb_ok = False
            self.devices_error = error or _t("unknown_error")
            self._apply_adb_pill()
            self.devices = []
            self.selected_serial = None
            self._known_serials = set()
            self._known_states = {}
            self._first_scan_done = True
            self._rebuild_device_list()
            self._update_detail()
            self._set_count()
            self.set_status(_t("adb_error_status", err=self.devices_error), "error", 0)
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

        labels = state_labels()
        for dev in devices:
            serial = dev["serial"]
            state = dev["state"]
            name = device_name(dev)
            prev = old_states.get(serial)
            if prev is None:
                if state == "device":
                    self.set_status(_t("dev_connected", name=name), "ok", 5000)
                elif state == "unauthorized":
                    self.set_status(_t("unauthorized_status", name=name), "warn", 7000)
                else:
                    self.set_status(_t("dev_detected", name=name, state=labels.get(state, state)), "info", 5000)
            elif prev != state:
                if state == "device":
                    self.set_status(_t("dev_ready", name=name), "ok", 5000)
                elif state == "unauthorized":
                    self.set_status(_t("unauthorized_status", name=name), "warn", 7000)
                elif state == "offline":
                    self.set_status(_t("went_offline", name=name), "warn", 5000)
        for serial in sorted(old_serials - new_serials):
            self.set_status(_t("dev_removed", serial=serial), "info", 4000)

    def _set_count(self) -> None:
        self.count_label.configure(text=_t("count", n=len(self.devices)))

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
            title = _t("empty_adb_title")
            desc = _t("empty_adb_desc", err=self.devices_error)
            color = RED
        else:
            title = _t("empty_title")
            desc = _t("empty_desc")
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
            text=_t("wireless"),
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
            text=_t("refresh"),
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
            self.detail_pill.configure(text=_t("no_device"), text_color=MUTED, fg_color=CARD)
            self.detail_name.configure(text=_t("no_device_selected"))
            self.detail_sub.configure(text=_t("select_prompt"))
            for label in self.tile_values.values():
                label.configure(text="—")
            self._set_primary(_t("mirror_screen"), enabled=False)
            self.btn_disconnect.grid_remove()
            return

        info = dev.get("info") or {}
        pill_text, pill_fg, pill_bg = state_pill(dev["state"])
        self.detail_pill.configure(text=pill_text, text_color=pill_fg, fg_color=pill_bg)
        self.detail_name.configure(text=device_name(dev))
        connection = _t("connection_wireless") if dev["wireless"] else _t("connection_usb")
        self.detail_sub.configure(text=f"{dev['serial']}  ·  {connection}")

        android = "—"
        if info.get("android"):
            android = f"{info['android']} (API {info['sdk']})" if info.get("sdk") else info["android"]
        resolution = info.get("resolution", "")
        self.tile_values["android"].configure(text=android)
        self.tile_values["resolution"].configure(text=resolution.replace("x", " × ") if resolution else "—")
        self.tile_values["battery"].configure(text=_t("battery_value", b=info["battery"]) if info.get("battery") else "—")

        if self._is_running(dev["serial"]):
            self._set_primary(_t("bring_to_front"), enabled=True)
        elif dev["state"] != "device":
            texts = {"unauthorized": _t("authorize_btn"), "offline": _t("offline_btn")}
            self._set_primary(texts.get(dev["state"], _t("unavailable")), enabled=False)
        else:
            self._set_primary(_t("mirror_screen"), enabled=True)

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
        log_event(f"scrcpy closed: serial={serial} code={code} title={title!r} last_line={tail!r}")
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
            self.set_status(_t("mirror_closed", name=name), "info", 5000)
        else:
            detail = tail or _t("see_log")
            self.set_status(_t("mirror_ended", code=code, name=name, detail=detail), "error", 14000)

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
                self.set_status(_t("window_front", name=name), "info", 3000)
            else:
                self.set_status(_t("already_mirroring", name=name), "info", 4000)
            return
        if dev["state"] != "device":
            self.set_status(state_hint(dev), "warn", 7000)
            return
        self._launch_scrcpy(dev)

    def _launch_scrcpy(self, dev: dict) -> None:
        name = device_name(dev)
        serial = dev["serial"]
        if not SCRCPY_EXE.exists():
            self.set_status(_t("scrcpy_missing", path=SCRCPY_EXE), "error", 10000)
            return
        if not ADB_EXE.exists():
            self.set_status(_t("adb_missing", path=ADB_EXE), "error", 10000)
            return

        title = f"{APP_NAME} - {name} [{serial}]"
        record_path: Path | None = None
        if self.settings.get("record"):
            try:
                RECORD_DIR.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                self.set_status(_t("rec_folder_error", exc=exc), "error", 9000)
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
            self.set_status(_t("scrcpy_start_failed", exc=exc), "error", 10000)
            log_event(f"scrcpy could not be started: {exc} | command: {args}")
            return

        self.procs[serial] = proc
        self.proc_logs[serial] = log_file
        self.proc_log_paths[serial] = session_log
        self.proc_titles[serial] = title
        log_event(f"scrcpy started: serial={serial} pid={proc.pid} command={args}")

        card = self.cards.get(serial)
        if card is not None:
            card.set_running(True)
        self._update_detail()
        if record_path is not None:
            self.set_status(_t("rec_started", name=name, file=record_path.name), "ok", 7000)
        else:
            self.set_status(_t("mirroring_start", name=name), "info", 3500)

    # ------------------------------------------------------------------
    # Çıktı klasörü
    # ------------------------------------------------------------------
    def open_output_dir(self) -> None:
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(str(OUTPUT_DIR))
            else:
                self.set_status(_t("output_folder", path=OUTPUT_DIR), "info", 6000)
        except OSError as exc:
            self.set_status(_t("folder_failed", exc=exc), "error", 7000)

    # ------------------------------------------------------------------
    # ADB yenileme / kablosuz bağlantı
    # ------------------------------------------------------------------
    def _restart_adb(self) -> None:
        if self.adb_busy:
            return
        any_running = any(self._is_running(s) for s in list(self.procs))
        if any_running and not messagebox.askyesno(
            _t("adb_restart_title"),
            _t("adb_restart_q"),
            parent=self.root,
        ):
            return
        self.adb_busy = True
        self.btn_adb.configure(state="disabled")
        self.set_status(_t("restarting_adb"), "info", 0)

        def work():
            err = None
            try:
                run_capture([ADB_EXE, "kill-server"], timeout=10)
                result = run_capture([ADB_EXE, "start-server"], timeout=25)
                if result.returncode != 0:
                    err = first_line(combined_output(result)) or _t("adb_exit", code=result.returncode)
            except Exception as exc:
                err = str(exc)

            def done():
                self.adb_busy = False
                self.btn_adb.configure(state="normal")
                if err:
                    self.set_status(_t("adb_restart_failed", err=err), "error", 9000)
                else:
                    self.set_status(_t("adb_restarted"), "info", 3500)
                    self.refresh_now()

            self.post(done)

        threading.Thread(target=work, daemon=True, name="adb-restart").start()

    def disconnect_wireless(self) -> None:
        dev = self.selected_device()
        if dev is None or not dev["wireless"]:
            return
        serial = dev["serial"]
        self.btn_disconnect.configure(state="disabled", text=_t("disconnecting"))
        self.set_status(_t("wireless_disconnecting", serial=serial), "info", 0)

        def work():
            try:
                result = run_capture([ADB_EXE, "disconnect", serial], timeout=10)
                out = combined_output(result)
            except Exception as exc:
                out = str(exc)

            def done():
                self.btn_disconnect.configure(state="normal", text=_t("disconnect_wireless"))
                if self._closing:
                    return
                low = out.lower()
                if "disconnected" in low or "no such device" in low:
                    self.set_status(_t("wireless_disconnected", serial=serial), "info", 5000)
                else:
                    self.set_status(_t("disconnect_failed", detail=first_line(out) or _t("unknown_error")), "warn", 7000)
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
        log_event("Scrcpy Panel closed.")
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
        _show_fatal(_t("fatal_missing", path=SCRCPY_EXE))
        return 1
    try:
        apply_appearance(load_settings())
        root = ctk.CTk()
        ScrcpyPanel(root)
        root.mainloop()
        return 0
    except Exception:
        log_exception("main")
        _show_fatal(_t("fatal_unexpected"))
        return 1


if __name__ == "__main__":
    sys.exit(main())
