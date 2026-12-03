# Validación de assets — TODAS las categorías (2026-07-23)

Prueba **real** (ejecutada, no descrita) de que las 12 categorías producen un
asset que carga y es estanco en una herramienta DCC. Complementa a
`docs/VALIDATION_DCC_2026-07-23.md` (que probó los tres adaptadores sobre
`rock_formation`); esto extiende la cobertura a **todas** las categorías.

## Método

- Arnés: `tools/dcc_blender_smoketest.py`, ejecutado una sola vez en Blender 5.2
  headless (`--background`). Para cada categoría toma el primer mesh disponible
  de `samples/generated/<cat>/` (prioridad STL > OBJ > GLB), lo importa en una
  escena limpia y mide dimensiones, vértices, caras y aristas no-manifold
  (vía `bmesh`).
- Informe consolidado: `build/dcc_smoketest/blender_smoketest.json` (en `build/`,
  ignorado por git; regenerable con un comando).
- **Aviso de alcance:** las muestras actuales son borradores a `voxel_mm = 1.0`.
  Esto valida que **cada categoría carga y es estanca en un DCC real**, no la
  calidad final. La validación a resolución final `0.35 mm` es la tarea abierta
  para Codex (ver `docs/TAREA_CODEX_2026-07-23.md`).

## Resultado: 12/12 OK — todas cerradas (0 aristas no-manifold)

Comando: `blender --background --python tools/dcc_blender_smoketest.py -- --samples samples/generated --out build/dcc_smoketest`

| Categoría | Fuente | Verts | Caras | No-manifold | Cerrada | Dim (mm) |
|---|---|---:|---:|---:|:---:|---|
| alien_organic | STL | 2652 | 5308 | 0 | ✅ | 35.0 × 31.0 × 7.04 |
| bones | STL | 2526 | 5048 | 0 | ✅ | 35.0 × 31.0 × 6.00 |
| cactus | STL | 2740 | 5476 | 0 | ✅ | 31.0 × 27.0 × 23.0 |
| coral | STL | 3222 | 6440 | 0 | ✅ | 35.04 × 31.03 × 21.01 |
| crystals | STL | 3070 | 6136 | 0 | ✅ | 31.0 × 27.0 × 21.0 |
| fungi | STL | 3442 | 6888 | 0 | ✅ | 31.04 × 27.01 × 16.02 |
| industrial | STL | 3952 | 7908 | 0 | ✅ | 39.0 × 34.0 × 9.02 |
| plants | STL | 2714 | 5424 | 0 | ✅ | 31.02 × 27.0 × 8.01 |
| rock_formation | STL | 2990 | 5976 | 0 | ✅ | 31.0 × 27.06 × 15.08 |
| roots | STL | 2166 | 4328 | 0 | ✅ | 35.0 × 31.0 × 4.02 |
| temple_ruins | STL | 4566 | 9132 | 0 | ✅ | 39.0 × 34.01 × 18.99 |
| terrain | STL | 2304 | 4604 | 0 | ✅ | 31.01 × 31.03 × 3.01 |

Todas las dimensiones caen en rango de peana (31–39 mm de ancho). Ninguna
categoría produjo malla abierta ni error de importación.

## Pendiente para cubrir del todo "pruebas reales de todos los assets"

1. **Resolución final:** repetir sobre los STL a `0.35 mm` cuando Codex los
   genere (tarea del núcleo). Las cifras de aquí son a voxel 1.0.
2. **Houdini y Unreal en lote:** el patrón ya está verificado sobre
   `rock_formation` (`docs/VALIDATION_DCC_2026-07-23.md`). Extender a las 12 con
   arneses equivalentes (`hython` para Houdini, `UnrealEditor-Cmd` para UE) es
   mecánico; se hará si se quiere cobertura DCC completa por categoría.
3. **Impresión física** en resina: fuera del alcance automatizable.
