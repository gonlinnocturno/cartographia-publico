@echo off
setlocal
cd /d "%~dp0\.."
set "BLENDER=C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
"%BLENDER%" --background --python blender\import_generated.py -- --input samples\generated\rock_formation\CH_RockFormation_8471.stl --output build\blender\CH_RockFormation_8471.blend
pause
