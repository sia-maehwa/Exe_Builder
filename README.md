# Brakion Hunter

Windows 10/11 x64 local screen-analysis prototype.

## Current features

- Monitor enumeration and full-monitor capture fallback
- Window enumeration and per-window capture through Windows Graphics Capture (WGC)
- Background capture worker; analysis can continue while the main window is hidden to the system tray
- System-tray controls to reopen or exit the app
- Resolution-independent normalized screen regions
- Local OCR of the boss name and countdown regions
- Optional boss appearance template matching from a user-selected screenshot crop
- Visual health-bar fill estimation from a tightly cropped bar interior
- Combat-state analysis: boss found, tracking, observed health decrease, target lost, and possible defeat
- Manual cooldown records for Rampage (E) and Full Bloom (T)
- User-configurable global shortcuts for starting/stopping screen analysis and emergency-stopping all analysis
- Optional always-on-top window setting, persisted locally between launches
- PC-specific local profiles under `%LOCALAPPDATA%\\BrakionHunter`
- GitHub Actions Windows EXE build

## Important limitations

All combat data is estimated from visible pixels. A 2D screen position alone cannot prove 3D range, facing, or whether a dash will connect. A disappearing health bar is not treated as a confirmed kill. The app does not access or change game memory, inject code, inspect network traffic, or send game input.

## Calibrate

1. Select the display where the authorized test application is visible.
2. Capture a frame.
3. Mark the boss-name OCR region.
4. Mark the boss-health bar's colored interior only (exclude border, icons, and text).
5. Mark a distinctive boss model crop as a template. Choose a stable visual part, not a large animated effect.
6. Start combat monitoring and review the state and confidence values.

## Run from source

Install Python 3.11 x64, then:

```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\activate
python -m pip install -r requirements.txt
python main.py
```

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Build

Push to `main` or manually trigger Actions → Build Windows EXE. The workflow uploads `BrakionHunter.exe` as an artifact.

## Global shortcuts

Default shortcuts (editable from **단축키 설정**):

- \`Ctrl+Alt+F6\`: start combat-screen analysis
- \`Ctrl+Alt+F7\`: stop combat-screen analysis
- \`Ctrl+Alt+F8\`: emergency stop all screen analysis and preview

These shortcuts control Brakion Hunter only. They do not send keystrokes to the target application.


## Always on top

Use the **항상 위에 표시** checkbox in the main toolbar to keep Brakion Hunter above other windows. The choice is saved in `%LOCALAPPDATA%\\BrakionHunter\\ui_settings.json` and restored on the next launch. It is off by default.


## Window capture and background mode (0.3.0)

1. Select **창 단위** and press **창 새로 검색**.
2. Select the target application window from **대상 창**. Window capture uses Windows Graphics Capture (WGC), so the capture is tied to the selected window rather than the full desktop.
3. Capture a frame and configure the recognition regions. Window profiles are stored separately by window title and captured resolution; existing monitor profiles remain unchanged.
4. Start **전투 감시**. The capture worker runs on a background thread. Live preview is optional; turning it off avoids unnecessary UI updates.
5. Press **트레이로 숨기기** or close the main window. The app continues analysis in the system tray. Use the tray icon to reopen or exit.

WGC requires Windows 10 version 1903 (build 18362) or later and 64-bit Python. On unsupported systems, select **모니터 전체** to use the original MSS capture path. A minimized or closed target window cannot provide current frames; restore it and search/select it again if capture stops.

The application remains screen-analysis-only. It does not send keystrokes, mouse events, or other input to the target application.


## Design and icon

The window uses a compact dark theme (`brakion_hunter/theme.py`) shared by the main window, the shortcut dialog, and the region picker. The combat state is colour-coded and the boss health estimate is also shown as a bar. The app, tray, and EXE icons are drawn in code (`brakion_hunter/icon.py`), so they always match. `python -m brakion_hunter.icon assets/app.ico` regenerates the multi-size `.ico` used by the EXE build.
