# Validación de línea base — 2026-07-22

## Entorno

- Windows 10/11 (entorno Codex de escritorio).
- Python 3.13.13, instalado para el usuario actual.
- NumPy 2.5.1.
- SciPy 1.18.0.
- scikit-image 0.26.0.
- trimesh 4.12.2.

## Resultados

- `compileall`: correcto para `src`, `tests`, `blender`, `houdini` y `unreal`.
- Dependencias: `pip check` no detectó incompatibilidades.
- Pruebas: 5 de 5 correctas.
- Generación `rock_formation` a `voxel_mm = 0.35`: correcta.
- STL validado mediante una carga independiente con trimesh.

Métricas de `CH_RockFormation_8471`:

- dimensiones: 31.5068 × 27.6697 × 14.8538 mm;
- límite de receta: 32 × 28 × 24 mm;
- triángulos: 47 644;
- componentes: 1;
- watertight: sí;
- base inferior: Z mínimo = 0.0 mm;
- volumen: 2831.9407 mm³;
- exportaciones: STL, OBJ y GLB correctas, además de plan e informe JSON.

## Diferencias respecto a `TEST_REPORT_5.0.json`

- El entorno inicial no tenía `py` ni `python` en `PATH`; fue necesario instalar
  Python antes de ejecutar `setup_windows.bat`.
- Las versiones instaladas son posteriores a las mínimas declaradas en
  `pyproject.toml`.
- La suite tarda 6.363 s en este entorno, frente a 1.047 s en el informe 5.0.
- scikit-image emite dos `DeprecationWarning` internos al usar NumPy 2.5 durante
  marching cubes. No causan fallos ni proceden del código de Cartographia.
- La carpeta entregada no contiene metadatos de Git, por lo que no es posible
  consultar estado, ramas ni historial.

Blender, Houdini y Unreal no se ejecutaron durante esta validación.

## Reproducción en Windows

Desde la raíz del proyecto, con Python 3.11 o posterior disponible como `py`:

```bat
setup_windows.bat
.venv\Scripts\python.exe -m compileall -q src tests blender houdini unreal
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m cartographia_generator build recipes\rock_formation.json -o build\rock_standard --voxel 0.35
```

Los resultados de la roca quedan en `build\rock_standard`.
