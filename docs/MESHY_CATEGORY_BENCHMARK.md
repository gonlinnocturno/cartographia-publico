# Benchmark Meshy por categorías — 2026-07-27

Evaluación artística y geométrica de Meshy 6 sobre las doce categorías de
Cartographia. Se generaron dos variantes por categoría en modo `preview`, con
objetivo de unas 25.000 caras y prompts orientados a bits compactos para
miniaturas de 28 mm.

## Alcance

- 12 categorías × 2 variantes = 24 modelos.
- Formatos descargados: STL, GLB y PNG.
- Presentación conjunta:
  `docs/images/meshy_category_examples/meshy_category_catalog.png`.
- Informe completo de `trimesh`:
  `docs/meshy_category_validation_report.json`.
- Los STL y GLB crudos permanecen en `build/meshy/category_examples/` y no se
  versionan porque son salidas regenerables.

## Resultado medido

Comando de validación: carga de los 24 STL con `trimesh.load_mesh(...,
process=True)`, seguida de `is_watertight`, `split`, dimensiones y recuento de
caras.

- 24/24 tareas de Meshy terminaron correctamente.
- 616.292 triángulos totales.
- 25.168–26.094 triángulos por modelo.
- 0/24 mallas watertight.
- 0/24 mallas de una sola componente.
- 5–212 componentes por modelo.
- Altura estimada al escalar la huella XY máxima a 28 mm: 4,395–33,540 mm.

Las candidatas con menos componentes fueron `coral_A` (5),
`temple_ruins_A` (14), `temple_ruins_B` (21), `crystals_A` (26) y
`bones_B` (34).

## Valoración

Meshy resulta útil para ideación y generación rápida de siluetas. Las categorías
de ruinas, coral, cristales, hongos e industrial produjeron conceptos
reconocibles. Sin embargo, el prompt no controló de forma fiable la topología,
la escala ni la petición de evitar discos de peana.

Ninguna salida se considera asset maestro imprimible en su estado actual. El
flujo recomendado es:

`Meshy → selección artística → reparación/voxelización Houdini → escala y base
plana → validación trimesh → asset maestro`

Este benchmark no cierra ROADMAP 2.2: primero hay que seleccionar y reparar
entre una y tres candidatas de `temple_ruins`, cablearlas mediante `instances`
y ejecutar la comparación híbrida de 2.3.
