# Fábrica de bits por fractura (Fase 2 — track arquitectónico)

Alternativa al esculpido a mano para categorías "duras" (temple_ruins, industrial,
bones, crystals): generar escombros con **fractura Voronoi** y exportar
**cada trozo como STL suelto**, para usarlos como maestras (`instances`) o como
piezas imprimibles directas.

> **Actualización 2026-08-08 — leer esto antes que lo de abajo.** La fractura ya
> no está atada a Houdini. Hay un **puerto** (`cartographia_generator.fracture`)
> con un contrato único y un proveedor propio, `voxel`, que no necesita ninguna
> aplicación instalada. Los scripts de Houdini que se describen más abajo siguen
> siendo válidos, pero ahora son **un adaptador entre varios**:
>
> ```bash
> .venv/bin/python tools/fracture.py --list          # qué proveedores hay
> .venv/bin/python tools/fracture.py \
>     --source samples/generated/temple_ruins/CH_TempleRuins_8471.obj \
>     -o build/bits --pieces 25 --seed 7 --voxel 0.35
> ```
>
> Salga de donde salga, el informe es el mismo
> (`cartographia.fracture-report/1`). El porqué está en
> [ADR-0013](adr/0013-puerto-de-fractura.md); la forma, en
> [ARCHITECTURE.md](ARCHITECTURE.md) §"Nivel 3 bis".

## Estado: modelo real probado (2026-07-25)

Arnés: `tools/houdini_fracture.py` (hython). PoC sobre un bloque de prueba:
`--pieces 18 --seed 7` → **18/18 bits exportados, 18/18 watertight, 1 componente**
(validado con trimesh). El mecanismo funciona: fuente → Voronoi → trozos sueltos → STL.

```bash
"<Houdini>/bin/hython.exe" tools/houdini_fracture.py -- --out build/fracture_demo --pieces 18 --seed 7
# con modelo real:
"<Houdini>/bin/hython.exe" tools/houdini_fracture.py -- --source assets/masters/_source/temple.obj --out build/fracture_demo
```

## Hallazgo honesto (verificar, no imaginar)

Fracturar un **primitivo liso** produce trozos **facetados limpios** (aristas de
corte planas), no los escombros erosionados de un pack comercial. El render del
PoC lo muestra: son sólidos poliédricos, imprimibles pero sin detalle de piedra.

El realismo del pack de referencia ("Temple Rubble") viene de dos cosas que el
PoC aún no tiene:

1. **Fuente detallada.** Hay que fracturar un **templo modelado** (columnas
   estriadas, capiteles, frisos), no una caja. El detalle arquitectónico viaja a
   los trozos.
2. **Pase de detalle por bit.** Tras fracturar: ruido/erosión de superficie
   (`mountain`/noise VOP) + astillado de aristas (`polybevel`), cuidando no
   romper la estanqueidad (revalidar con el gate `--geometry`).

## Pase de detalle (2F.2) — HECHO (2026-07-24)

`--detail` añade por bit: `remesh` (resolución) → `mountain` (erosión de ruido)
→ `polybevel` (astillado de aristas). Aplicado **por pieza** para no re-soldar
los trozos.

```bash
"<Houdini>/bin/hython.exe" tools/houdini_fracture.py -- --out build/fracture_detail --pieces 18 --seed 7 --detail --erosion 0.06
```

Resultado verificado: **18/18 siguen watertight y 1 componente**; triángulos por
bit pasan de unas pocas facetas planas a **3.296–16.124**. Visualmente el bit deja
de ser una faceta limpia y se lee como **piedra desgastada** con aristas
astilladas (render en `build/renders/fracture_detail_bit03/`).

## Modelo real (2F.3) — HECHO (2026-07-25)

Fuente: `assets/masters/_source/objTemple.obj`, una sopa de 7.541 superficies.
`tools/houdini_fracture_solid_sol.py` la solidifica mediante VDB SDF, conserva
el sólido principal, fractura con semilla y vuelve a sellar cada bit después del
pase de erosión y bevel.

```bash
"<Houdini>/bin/hython.exe" tools/houdini_fracture_solid_sol.py -- --source assets/masters/_source/objTemple.obj --out build/fracture_sol --pieces 25 --seed 7 --voxel 0.03 --detail
.venv/Scripts/python.exe tools/score_bits.py build/fracture_sol --label sol
```

Resultado revalidado: **25/25 watertight, 25/25 una componente**, exactamente
25 bits, con 10.490–71.820 triángulos por pieza. El benchmark simétrico y su
comparación con la variante Opus están en `docs/BENCHMARK_FRACTURE.md`.

## Asentamiento físico (2F.4) — HECHO (2026-07-25)

`tools/houdini_rbd_rubble_test.py` usa los 25 bits como cuerpos rígidos de piedra,
los deja caer con Bullet y congela el montón cuando se detiene. Después añade
una base y fusiona los contactos con VDB para producir una sola carcasa.

Resultado ejecutado en Houdini 22.0.368, semilla 7 y fotograma 144: **25/25
cuerpos inmóviles (`v=w=0`)**, velocidad máxima 0,0; STL final de **65,03 mm**, 352.090
triángulos, watertight y una componente según trimesh. Dos corridas dieron el
mismo SHA-256.

El lanzador y la comparación razonada con Unreal Chaos están en
`docs/PHYSICS_RUBBLE_TEST.md`.

## Siguiente

La siguiente tarea activa vuelve al carril principal, **2.2**: crear de una a
tres maestras artísticas de `temple_ruins`, cablearlas en la receta y compararlas
con el resultado procedural. Los bits validados de 2F.3 ya pueden alimentar
`assets/masters/temple_ruins/` como fábrica offline.

## Encaje con el núcleo

Sigue siendo **fábrica offline**: Houdini genera la librería de bits (no
determinista), se validan y versionan, y el generador Python determinista los
compone vía `instances`. El núcleo no depende de Houdini en runtime.
