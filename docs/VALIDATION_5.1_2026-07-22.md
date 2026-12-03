# Validación 5.1 — 2026-07-22

La versión 5.1.0 compila y supera 7 de 7 pruebas. `pip check` no detecta
dependencias incompatibles.

Se ejecutó el flujo real de selección con:

```bat
.venv\Scripts\python.exe -m cartographia_generator select recipes\rock_formation.json -o build\rock_selection --candidates 20 --keep 5 --evaluation-voxel 0.8 --voxel 0.35 --formats stl,obj,glb
```

Los 20 candidatos fueron elegibles. Los 5 finalistas tienen una componente,
son watertight, respetan el límite 32 × 28 × 24 mm y exportaron correctamente
STL, OBJ y GLB. El proceso tardó 17,5 segundos en este entorno y generó 24,8 MB.

| Rango | Candidato | Semilla | Calidad | Triángulos | Dimensiones mm |
|---:|---:|---:|---:|---:|---|
| 1 | 18 | 3074622176 | 96,393 | 51000 | 31,508 × 27,681 × 15,409 |
| 2 | 14 | 809858497 | 88,617 | 41414 | 31,527 × 27,670 × 11,185 |
| 3 | 1 | 603661209 | 93,530 | 46296 | 31,527 × 27,836 × 13,335 |
| 4 | 16 | 2148941146 | 92,844 | 45248 | 31,532 × 27,671 × 14,474 |
| 5 | 4 | 3774697419 | 95,684 | 51758 | 31,505 × 27,825 × 14,819 |

La lista no está ordenada exclusivamente por calidad: después del primer
candidato, el algoritmo incorpora distancia respecto al conjunto ya elegido.

Blender, Houdini, Unreal y la impresión física no se ejecutaron. El proxy de
grosor medio no equivale a una medición local del grosor mínimo.
