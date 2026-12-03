@echo off
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
set "PYTHONPATH=%CD%\src"
python -m cartographia_generator build recipes\rock_formation.json -o build\rock_formation
pause
