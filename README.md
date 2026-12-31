# Brakion Hunter

Windows 10/11 x64 local visual-analysis starter.

## Current scope

This repository contains a desktop screen-analysis companion. It captures visible monitor pixels, stores normalized screen regions, performs local OCR on a selected region, parses countdown strings, and records skill cooldowns manually.

It does not read or modify game memory, inject code, intercept packets, change game files, or send game input. Use it only in software environments you own or are authorized to test.

## Features

- Monitor enumeration and screen capture with MSS
- Resolution-independent region profiles
- Local OCR through RapidOCR
- Countdown parsing for `mm:ss`, Korean minute/second text, and seconds-only values
- Local cooldown timers for Rampage and Full Bloom
- Windows 10/11 build through GitHub Actions

## Run from source

Install Python 3.11 x64, then run:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

## Build EXE

Run `build_windows.bat` on Windows, or use Actions → Build Windows EXE. The workflow uploads `BrakionHunter.exe` as an artifact.

## Tests

```powershell
python -m unittest discover -s tests -v
```

## Notes

Profiles are stored under `%LOCALAPPDATA%\BrakionHunter`. The first release is an analysis prototype; actual UI recognition must be calibrated against screenshots from the target application.