# Duelo D — propuesta Sol: assets maestros → composición seleccionable

## Principio

No crear otro pipeline. `geometry._instance_mesh()` ya carga STL/OBJ/GLB,
resuelve rutas relativas a la receta y aplica `nominal_size_mm`, `scale_xyz`,
rotación, traslación y `union`/`difference`; después la voxelización fusiona
instances, primitivas y terreno. La integración debe terminar en
`plan.instances`, manteniendo el núcleo sin dependencia de Houdini/Blender.

## 1. Catálogo reproducible

Añadir `assets/masters/catalog.json` (generado, versionado) con una entrada por
bit:

```json
{
  "asset_id": "temple/rubble/sol7/bit_03@1",
  "path": "temple/rubble/sol7/bit_03.stl",
  "sha256": "...",
  "category": "temple_ruins",
  "tags": ["masonry", "corner", "hero"],
  "dimensions_mm": [18.2, 11.4, 8.1],
  "volume_mm3": 420.3,
  "support_area_mm2": 61.0,
  "watertight": true,
  "components": 1
}
```

Un indexador recorre `assets/masters/`, valida con trimesh y ordena por
`asset_id`; rechaza duplicados, rutas fuera de la biblioteca y mallas no
imprimibles. `sha256` detecta cambios silenciosos. El catálogo guarda métricas,
no geometría derivada ni rutas absolutas.

## 2. Receta: consulta, no archivos concretos

Extender `rules` con `asset_pools`, sin romper `instances` manuales:

```json
"asset_pools": [{
  "query": {"category": "temple_ruins", "tags_any": ["rubble"]},
  "count": [4, 7], "weight_by": "support_area_mm2",
  "scale": [0.85, 1.15], "yaw_deg": [0, 360], "max_tilt_deg": 8,
  "unique": true
}]
```

La estrategia de categoría consulta el catálogo ordenado y usa
`derived_seed(recipe.seed, "asset_pool", pool_index, slot)` para elegir asset y
transformación. El plan resultante contiene instances concretas con
`source_file`, `asset_id`, `center_mm`, `rotation_deg`, `scale_xyz` y
`nominal_size_mm`. Así el plan es auditable y reproducible aunque la consulta
sea de alto nivel.

## 3. Composición de peana

Colocar primero un bit *hero* y luego secundarios. Cada propuesta se proyecta
al plano XY usando su caja/huella catalogada; se acepta solo si queda dentro de
`bounds_mm`, respeta separación mínima y aporta contacto con base u otra pieza.
Se limita inclinación, se apoya `z_min` en la superficie y se permite un solape
controlado para que la unión voxel produzca una carcasa, no islas. Tras N
intentos fallidos se reduce el recuento y se registra en `plan.metadata`, nunca
se coloca fuera de límites.

## 4. Selección de buenas composiciones

Mantener los *hard gates* actuales: watertight, una componente, bounds y
presupuesto de triángulos. Añadir al `evaluate_mesh`/descriptor:

- apoyo inferior y centro de masa dentro de la huella;
- cobertura de peana y uso de altura, evitando vacío o saturación;
- solape conectado suficiente, penalizando interpenetración excesiva;
- diversidad de `asset_id`, silueta y transformaciones (penaliza repetición);
- grosor mínimo local aproximado y piezas desconectadas.

Calidad sigue ponderando imprimibilidad; diversidad compara además histograma
de assets, posiciones y escalas. Actualmente `_plan_descriptor()` cuenta
instances pero ignora sus posiciones/tamaños: debe incorporarlos antes de
aplicar el 65% calidad / 35% diversidad.

## Entrega incremental

1. Catálogo + validador y tests deterministas. 2. Un `asset_pool` opcional en
`temple_ruins`, traducido a `instances`. 3. Métricas/descriptor y tests de misma
semilla/mismo plan, semilla distinta/composición distinta. 4. Comparar
primitivas frente a masters con `select`; solo después extender a categorías.
