@echo off
REM ============================================================
REM  Cartographia · Orquestador de pipeline (Blender + Unreal)
REM ============================================================
REM  1) Ajusta BLENDER_BIN a tu instalacion de Blender.
REM  2) (Opcional) Abre tu proyecto en Unreal con los plugins
REM     'Remote Control API' y 'Python Editor Script Plugin'.
REM  3) Ejecuta este .bat y abre http://127.0.0.1:8765
REM ============================================================

setlocal
set "BLENDER_BIN=C:\Program Files\Blender Foundation\Blender 4.2\blender.exe"

if not exist ".venv\Scripts\python.exe" (
    echo [Cartographia] Creando entorno virtual...
    python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    python -m pip install fastapi "uvicorn[standard]"
) else (
    call .venv\Scripts\activate.bat
)

echo [Cartographia] BLENDER_BIN=%BLENDER_BIN%
echo [Cartographia] Abriendo orquestador en http://127.0.0.1:8765
start "" http://127.0.0.1:8765
python -m uvicorn orchestrator.app:app --port 8765 --host 127.0.0.1
endlocal
