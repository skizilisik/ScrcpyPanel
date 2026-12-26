# Scrcpy Panel

**Android screen mirroring center** — a custom desktop UI built on top of [scrcpy](https://github.com/Genymobile/scrcpy) (v5.2).

Developer: **MiCR0**

---

## Features

- Automatic scanning of connected devices (USB + wireless/ADB connect)
- Per-device model, Android version, battery and resolution info
- Status badges: **Ready**, **Permission pending**, **Offline**
- Selection: **↑ ↓ / Home / End** keys or mouse; mirror with **Enter** or double-click; **F5** to refresh
- Mirror multiple devices at the same time; bring a running window to front
- Mirroring settings: always on top, stay awake, turn screen off, mute audio, max size, FPS, bitrate
- **MP4 recording** (saved to the `output\recordings` folder)
- **Wireless Connect**: put a USB device into TCP mode, connect via IP:Port, disconnect
- **Restart ADB** to restart the ADB server
- Settings are stored in `scrcpy_panel_ayarlar.json`
- **Update check**: an "Update" button appears in the UI when a newer version is released

## Download

Get the latest release from the [Releases](https://github.com/skizilisik/ScrcpyPanel/releases/latest) page:

- Download `ScrcpyPanel_vX.Y.Z_win64.zip` → extract the folder and run `ScrcpyPanel.exe`.
- The package includes scrcpy 5.2, adb and all required files; no additional setup is needed.

## Requirements

- Windows 10/11 (64-bit)
- **USB debugging** must be enabled on the phone (Developer Options)
- For wireless connections, the phone and the computer must be on the same Wi-Fi network

## Versioning

The version format is `v0.1.N`. **Every successful build automatically increments N by 1**, updates the source, pushes it to GitHub and publishes a new release:

```bash
python build_release.py
```

The script performs the following steps:

1. Increments the version in the `VERSION` file to `v0.1.N+1`
2. Updates `APP_VERSION` in `ScrcpyPanel.pyw` and the contents of `version_info.txt`
3. Builds `ScrcpyPanel.exe` with PyInstaller (rolls back on failure)
4. Commits and pushes the source code
5. Creates the `ScrcpyPanel_vX.Y.Z_win64.zip` package containing the whole folder
6. Publishes a new release tagged `vX.Y.Z` on GitHub (with the zip attached)

## Legal

This UI uses **scrcpy** 5.2, released under the Apache 2.0 license by [Genymobile](https://github.com/Genymobile/scrcpy), and drives its command-line interface. scrcpy itself is not modified.
