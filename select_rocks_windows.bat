@echo off
setlocal
cd /d "%~dp0"
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
set "PYTHONPATH=%CD%\src"
python -m cartographia_generator select recipes\rock_formation.json -o build\rock_selection --candidates 20 --keep 5 --evaluation-voxel 0.8 --voxel 0.35 --formats stl,obj,glb
pause
