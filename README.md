# Brakion Hunter

Windows 10/11 x64 local screen-analysis prototype.

## Scope

This repository starts with a local visual-analysis companion. It captures visible desktop pixels, lets the operator define normalized screen regions, reads countdown text locally, and records cooldowns manually.

It does not access or modify game memory, inject code, inspect network traffic, or send game input. It is intended for visual analysis and testing in software environments the operator owns or is authorized to test.

## Features

- Per-monitor screen detection and capture
- Resolution-independent regions stored as normalized coordinates
- Local OCR and countdown parsing
- Local profile storage under `%LOCALAPPDATA%\BrakionHunter`
- Skill cooldown tracking
- Windows EXE build through GitHub Actions

## Development

- Python 3.11 x64
- Windows 10/11 x64
- `python -m pip install -r requirements.txt`
- `python main.py`

## Build

Run `build_windows.bat` on Windows, or manually trigger the **Build Windows EXE** workflow.

The workflow uploads `BrakionHunter.exe` as a GitHub Actions artifact.

## Tests

Run `python -m unittest discover -s tests -v`.