@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto :error
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
if errorlevel 1 goto :error
python -m pip install -r requirements.txt
if errorlevel 1 goto :error
python -m unittest discover -s tests -v
if errorlevel 1 goto :error
python -m brakion_hunter.icon assets\app.ico
if errorlevel 1 goto :error
python -m PyInstaller --noconfirm --clean --onefile --windowed --name BrakionHunter --icon assets\app.ico --collect-all rapidocr_onnxruntime --collect-all onnxruntime main.py
if errorlevel 1 goto :error
echo Build complete: dist\BrakionHunter.exe
pause
exit /b 0
:error
echo Build failed. Review the error above.
pause
exit /b 1