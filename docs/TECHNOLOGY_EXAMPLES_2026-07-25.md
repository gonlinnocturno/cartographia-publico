# Banco de tecnologías 3D — 2 ejemplos por categoría

Fecha: 2026-07-25.

## Alcance

Este banco materializa la selección técnica anterior: **dos variantes por cada
categoría usando su tecnología principal recomendada**, 24 STL en total. No es
el producto cartesiano de todas las tecnologías contra todas las categorías:
RBD Metal no aporta valor a una seta y HeightField Erode no es un generador de
huesos. Cada fila declara el sistema y algoritmo realmente ejecutados.

Son prototipos técnicos para decidir pipeline, no sustitutos de assets maestros
esculpidos ni de una prueba física de impresión.

![Hoja de contacto de los 24 ejemplos](images/technology_examples/contact_sheet.png)

## Matriz ejecutada

| Categoría | Tecnología principal | Algoritmo | Triángulos (2 variantes) |
|---|---|---|---:|
| `rock_formation` | Houdini VDB + Mountain | masas implícitas, erosión geométrica y cierre SDF | 23.460–24.188 |
| `temple_ruins` | RBD Material Fracture (Concrete) | módulos fracturados y reunidos por VDB | 17.600–17.668 |
| `terrain` | HeightField Erode | ruido, erosión hidráulica, extrusión y conversión | 8.076–9.294 |
| `roots` | L-system + VDB | reescritura ramificada horizontal y tubos | 8.538–8.576 |
| `fungi` | Copy to Points + VDB | maestra paramétrica distribuida con escala | 12.662–14.534 |
| `plants` | L-system | reescritura botánica tubular | 5.906–6.034 |
| `cactus` | curves/sweep + VDB | esqueleto paramétrico, PolyWire y fusión | 11.708–12.532 |
| `coral` | L-system + VDB | crecimiento recursivo y cierre implícito | 12.498–15.004 |
| `bones` | procedural master composition | diáfisis y epífisis paramétricas compuestas | 11.310–12.804 |
| `crystals` | Copy to Points | maestra facetada con escala/orientación por punto | 13.736–15.994 |
| `industrial` | RBD Material Fracture (Metal) | panel fracturado + módulos hard-surface | 13.242–15.818 |
| `alien_organic` | implicit VDB growth | masas/tentáculos, pliegues y cierre SDF | 18.228–19.870 |

## Resultado medido

Ejecución final:

- Houdini: 22.0.368.
- Resolución SDF final: 0,35 mm.
- Tiempo del lote Houdini: 41,704 s.
- STL: 24/24.
- Watertight: 24/24.
- Una componente: 24/24.
- Dentro de los límites de la receta: 24/24.
- Triángulos totales: 329.280.
- Volumen total firmado positivo: 43.970,2132 mm³.
- Fallos del juez: 0.
- Renders: Blender 5.2, 24/24 PNG a 720×576 px.
- Hoja: 1 PNG de 1.440×1.884 px.

Informes completos, con SHA-256, dimensiones y volumen por STL:

- `TECHNOLOGY_EXAMPLES_HOUDINI_2026-07-25.json`
- `TECHNOLOGY_EXAMPLES_TRIMESH_2026-07-25.json`

## Reproducción

Desde la raíz del repo:

```bat
"C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe" ^
  tools\houdini_technology_examples.py -- ^
  --out build\technology_examples --voxel 0.35
```

```bat
.venv\Scripts\python.exe tools\validate_technology_examples.py ^
  build\technology_examples
```

```bat
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" ^
  --background --python tools\dcc_blender_render_technology_examples.py -- ^
  --input build\technology_examples ^
  --out build\technology_examples\png --res 720
```

```bat
.venv\Scripts\python.exe tools\make_technology_contact_sheet.py ^
  build\technology_examples\png
```

## Notas técnicas

- RBD Material Fracture Metal trabaja en metros. El arnés convierte el panel
  `mm → m`, fractura con celdas de 3 mm y vuelve `m → mm`. Sin esta conversión,
  Houdini interpreta una pieza de 20 mm como 20 m y el coste se dispara.
- El STL final se vuelve a cerrar con VDB, conserva la componente mayor, fija
  `Z min = 0` y orienta las caras hacia fuera antes de exportar.
- La base común facilita comparar algoritmos y garantiza contacto de impresión;
  no representa el diseño final de peana.
- Los PNG individuales están en `docs/images/technology_examples/`, con nombre
  `<categoria>__v01.png` y `<categoria>__v02.png`.
