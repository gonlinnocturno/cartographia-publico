# Cartographia Universal Generator 5.1

Generador procedural en **Python normal** para crear bits y terreno con:

- dimensiones máximas expresadas en milímetros;
- semilla reproducible;
- aleatoriedad limitada por reglas de categoría;
- textura convertida en geometría real;
- una única malla voxelizada;
- salida STL, OBJ, GLB y `plan.json`;
- importación opcional en Blender, Houdini Apprentice y Unreal Engine.

## Categorías implementadas

1. `rock_formation` — formaciones rocosas, cascotes, estratos y grietas.
2. `temple_ruins` — losas, columnas o muros, daños y escombros.
3. `terrain` — terreno rocoso, suelo, desierto agrietado, pavimento y volcánico.
4. `roots` — raíces ramificadas apoyadas en el terreno.
5. `fungi` — grupos de hongos con tallos curvos y sombreros variables.
6. `plants` — rosetas de hojas reforzadas para impresión.
7. `cactus` — troncos y brazos con grosor mínimo controlado.
8. `coral` — crecimiento ramificado tridimensional.
9. `bones` — huesos largos, extremos engrosados y cráneo opcional.
10. `crystals` — grupos facetados con puntas y dirección dominante.
11. `industrial` — placas, cajas, tuberías, válvulas y chatarra.
12. `alien_organic` — masas orgánicas, tentáculos, huevos y poros.

## Instalación en Windows

Descomprime el ZIP y ejecuta:

```text
setup_windows.bat
```

El script crea `.venv` e instala NumPy, SciPy, scikit-image y trimesh.

## Generar las doce categorías

```text
generate_all_windows.bat
```

Las salidas aparecen en:

```text
build/all_categories/<categoria>/
```

## Generar una categoría

```bash
python -m cartographia_generator build recipes/rock_formation.json \
  -o build/rock_formation
```

Calidad rápida:

```bash
python -m cartographia_generator build recipes/rock_formation.json \
  -o build/draft --voxel 1.0
```

Calidad de prueba en resina:

```bash
python -m cartographia_generator build recipes/rock_formation.json \
  -o build/standard --voxel 0.35
```

La resolución `0.20–0.30 mm` produce más detalle, pero requiere mucha más memoria.

## Generar y seleccionar variantes

Para evaluar 20 composiciones reproducibles y exportar las 5 mejor equilibradas
entre imprimibilidad y diversidad:

```bat
select_rocks_windows.bat
```

Comando equivalente:

```bat
.venv\Scripts\python.exe -m cartographia_generator select recipes\rock_formation.json -o build\rock_selection --candidates 20 --keep 5 --evaluation-voxel 0.8 --voxel 0.35 --formats stl,obj,glb
```

Los candidatos se evalúan a una resolución más rápida y sólo los elegidos se
reconstruyen a la resolución final. `selection_report.json` conserva semillas,
métricas, puntuaciones y rutas de los finalistas. La misma receta, opciones y
versiones de dependencias producen la misma selección.

La selección exige límites correctos, una sola componente y malla cerrada antes
de ponderar superficie de apoyo, uso de altura, volumen y un proxy de grosor
medio. Este proxy ayuda a comparar variantes, pero no sustituye un análisis local
de grosor mínimo ni una prueba de impresión.

## Archivos producidos

```text
CH_RockFormation_8471.stl
CH_RockFormation_8471.obj
CH_RockFormation_8471.glb
CH_RockFormation_8471_plan.json
CH_RockFormation_8471_report.json
```

El informe contiene dimensiones, número de triángulos, componentes, volumen y
estado `watertight`.

## Cómo funciona

```text
recipe.json
    ↓
estrategia de categoría
    ↓
plan universal: primitivas + curvas + terreno + assets maestros
    ↓
voxelización y unión
    ↓
detalle geométrico medio y micro
    ↓
parte inferior plana y una sola carcasa
    ↓
STL / OBJ / GLB
```

No se usan materiales Bump para el STL. La rugosidad se incorpora al campo de
distancia antes de reconstruir la malla.

## Usar assets maestros esculpidos

Las estrategias funcionan sin recursos externos, pero la calidad artística final
sube mucho al añadir piezas maestras propias. Una receta puede incluir:

```json
"instances": [
  {
    "source_file": "../masters/rock_master_01.glb",
    "center_mm": [0, 0, 4],
    "rotation_deg": [0, 12, 35],
    "scale_xyz": [0.8, 0.8, 0.8],
    "nominal_size_mm": [18, 14, 10],
    "op": "union"
  }
]
```

El asset se adapta al tamaño nominal y se fusiona con la composición procedural.
Esto permite combinar la automatización con piezas esculpidas en Blender o ZBrush.

## Blender, Houdini y Unreal

- `blender/import_generated.py`: importa la malla y crea un `.blend`.
- `houdini/import_generated.py`: crea una red File/Clean/PolyDoctor/Normal/ROP.
- `unreal/import_generated.py`: importa GLB u OBJ en el Content Browser.

Los tres adaptadores son opcionales; el STL ya se genera directamente en Python.

## Pruebas

```text
run_tests_windows.bat
```

Las pruebas cubren:

- las doce categorías;
- determinismo de semillas;
- cambio de resultado con otra semilla;
- construcción de malla para todas las estrategias;
- importación de un asset maestro externo;
- límites dimensionales y una única componente.

## Muestras incluidas

`samples/generated` contiene STL, OBJ, GLB, planes e informes de las doce
categorías generados con `voxel_mm = 1.0`. Son pruebas técnicas rápidas, no el
nivel de acabado final recomendado para imprimir.

## Alcance real

La infraestructura completa de categorías está implementada. Los resultados
procedurales incluidos son una base técnica. Para aproximarse al acabado de una
línea comercial de bits se necesita además:

- una biblioteca de assets maestros esculpidos;
- recetas artísticas más específicas por colección;
- pruebas reales con la impresora y resina;
- selección o descarte de variantes poco atractivas;
- soportes preparados en el laminador.

Los adaptadores de Blender, Houdini y Unreal no se ejecutaron en este entorno. El
núcleo Python y las doce estrategias sí fueron compilados y probados.
