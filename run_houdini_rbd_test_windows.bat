@echo off
setlocal
set "REPO=%~dp0"

if defined CARTOGRAPHIA_HYTHON (
    set "HYTHON=%CARTOGRAPHIA_HYTHON%"
) else (
    set "HYTHON=C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe"
)

if not exist "%HYTHON%" (
    echo [ERROR] No se encontro hython en:
    echo %HYTHON%
    echo Define CARTOGRAPHIA_HYTHON con la ruta de tu hython.exe.
    exit /b 1
)

pushd "%REPO%"
"%HYTHON%" tools\houdini_rbd_rubble_test.py -- ^
    --bits build\fracture_sol ^
    --out build\rbd_rubble_test %*
if errorlevel 1 (
    popd
    exit /b 1
)

.venv\Scripts\python.exe tools\score_bits.py build\rbd_rubble_test --label rbd-rubble
set "RESULT=%ERRORLEVEL%"
echo.
echo Salidas: %REPO%build\rbd_rubble_test
popd
exit /b %RESULT%
