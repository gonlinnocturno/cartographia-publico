# Formato de plan universal

Cada receta se traduce a `cartographia.plan/2`.

```json
{
  "schema": "cartographia.plan/2",
  "category": "roots",
  "bounds_mm": {"width": 36, "depth": 32, "height": 12},
  "instances": [],
  "primitives": [],
  "curves": [],
  "terrain": [],
  "surface": {},
  "finish": {}
}
```

## Instances

Mallas externas STL, OBJ, PLY, GLB o GLTF. Admiten posición, rotación, escala,
tamaño nominal y operación `union`/`difference`.

## Primitives

Tipos implementados: `sphere`, `ellipsoid`, `box`, `cylinder`, `cone`, `torus`,
`crystal` y `leaf`.

## Curves

Lista de puntos en milímetros y radios. Cada segmento se convierte en un tubo con
radio variable. Puede ser aditivo o sustractivo.

## Terrain

Campo de alturas cerrado con base inferior.

Este JSON puede interpretarse en otro programa sin depender del generador de
malla de Cartographia.
