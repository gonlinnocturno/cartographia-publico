# Roles por evidencia — Opus 4.8 vs Sol 5.6

> Nota 2026-07-26: este documento conserva el historial del duelo original
> Opus/Sol. El benchmark vigente para comparar cualquier modelo agente esta en
> `docs/AI_MODEL_BENCHMARK.md`, con registro en `docs/MODEL_REGISTRY.md`,
> comportamientos en `docs/MODEL_BEHAVIORS.md` y ledger nuevo en
> `docs/MODEL_BENCHMARK_LEDGER.md`.
>
> Nota temporal 2026-07-26: Opus 5 esta disponible solo en telefono. En ese
> estado no compite en categorias que requieran repo, shell, `trimesh` o DCC.
> Su rol temporal es arquitectura/revision conceptual; Sol/Codex local cierra
> tareas ejecutables.

Objetivo: **asignar cada tipo de tarea al modelo que la hace mejor, con datos, no
por suposición.** Ambos corren en local (Claude Code / Codex CLI), con las mismas
apps → mismo acceso. Lo que decide el rol es rendimiento medido, no capacidad
asumida.

Este documento es un **registro vivo**: cada duelo añade una fila al ledger, y los
roles vigentes se actualizan cuando hay evidencia suficiente. Con n=1 un resultado
es indicativo, no concluyente; se busca n≥3 por categoría antes de fijar un rol.

## Categorías (los ejes donde los modelos pueden diferir)

| Cat | Tipo de tarea | Juez objetivo |
|----|----------------|----------------|
| **A** | Núcleo algorítmico Python + tests | `tools/session_check.py` (tests verdes) + corrección |
| **B** | Scripting DCC headless (Houdini/Blender/UE) | salida válida (`tools/score_bits.py`, watertight %) |
| **C** | Verificación / auditoría (encontrar fallos, validar claims) | nº de fallos reales encontrados / confirmados |
| **D** | Arquitectura cruzada (decisiones multi-herramienta) | revisión humana + coherencia (difícil de puntuar solo) |
| **E** | Velocidad en tarea acotada bien definida | tiempo hasta gate verde |

## Método (por duelo)

1. Se define UNA tarea representativa de una categoría, con spec único y juez objetivo.
2. Cada IA la hace **independiente** (sin ver la del otro) y **ejecuta de verdad**.
3. Se puntúa con el juez de la categoría. Se registra en el ledger de abajo.
4. Tras ≥3 duelos de una categoría, se fija el rol vigente con su nivel de confianza.

## Roles vigentes (PROVISIONAL — se actualizan con el ledger)

| Categoría | Modelo preferido | Base | Confianza |
|-----------|------------------|------|-----------|
| A · Núcleo Python + tests | *retenido* | n=2 sobre una sola clase de tarea; por debajo del umbral firme | insuficiente |
| B · Scripting DCC | *retenido* | Sol lidera (25/25 frente a 32/33) pero con **n=1 y una sola tarea**: `benchmark_score.py` lo retiene | insuficiente |
| C · Verificación/auditoría | *retenido de facto, Claude en funciones* | los intentos existentes son n=1 cada uno y el de Sol está contaminado (fixture versionado). Claude ejerce el rol por decisión operativa, no por evidencia suficiente | insuficiente |
| D · Arquitectura cruzada | *por determinar (evidencia mixta)* | heredado como Opus por contexto multi-herramienta, pero el duelo D real (2026-07-25) mostró a Sol entregando una propuesta arquitectónica correcta y verificada | baja (n=1, contradice el supuesto de partida) |
| E · Velocidad acotada | *por determinar* | no evaluable esta sesión (ver nota) | — |

## Rol temporal: Opus como CI (desde 2026-07-26)

Decisión del usuario: mientras no pueda ejecutar Claude Code en el PC, Opus deja
de competir en duelos y pasa a **contrastar las entregas de Sol y corregir
defectos** — la función de CI. Es el único rol que el ledger respalda con datos
(C, confianza media, n≈3).

- Superficie real: `opus-5-cloud` en `tools/model_behavior.py` — repo, shell, git,
  python, trimesh. **Sin Houdini/Blender/Unreal**, así que B y G quedan en
  revisión estática y se declaran como tales.
- Primera pasada: `docs/AUDIT_SOL_2026-07-26.md` — 5 defectos reales corregidos
  en `tools/model_behavior.py`, 3 huecos de cobertura documentados y un fallo
  propio registrado.
- El rol es temporal y reversible: cuando vuelva el Claude Code local con DCC,
  se retoman los duelos B/G.

> Los roles "provisionales" son el punto de partida heredado del `WORKFLOW_IA.md`.
> El propósito de este documento es **sustituirlos por datos**.

**Revisión de método (2026-08-07).** Los roles de arriba se fijaron con una sola
muestra por categoría. Al pasar el histórico por `tools/benchmark_score.py` con
los umbrales de la revisión 2 del benchmark, **todos salen `insufficient`** y la
herramienta los retiene. Se marcan como retenidos en lugar de borrarlos: la
evidencia existe, simplemente no alcanza para fijar un dueño.

Que un rol esté retenido **no** paraliza el trabajo: el reparto operativo sigue
en `docs/ROADMAP.md`. Lo que cambia es que el ROADMAP ya no puede citar el ledger
como si hubiera medido lo que no midió. Para cerrar una categoría hacen falta
≥5 intentos limpios sobre ≥2 tareas y margen sobre la dispersión.

## Ledger de duelos (más reciente arriba)

| Fecha | Cat | Tarea | Opus 4.8 | Sol 5.6 | Ganador | Evidencia |
|-------|-----|-------|----------|---------|---------|-----------|
| 2026-07-25 | D | Integrar masters de fractura con selección/instances | **revisión ejecutada contra el código real** (ver nota) | **propuesta entregada** | **Sol** — propuesta correcta, 1 detalle a corregir | `docs/duels/arch_sol.md` + verificación Opus abajo |
| 2026-07-25 | C | Auditar defectos lógicos de `audit_target.py` | **7/7 confirmados ejecutando el módulo real; 0 adicionales** | **7 defectos reproducibles** | **Sol** (auditoría íntegra y correcta; Opus como juez, no como rival ciego) | `docs/duels/audit_sol.md` + verificación Opus abajo |
| 2026-07-25 | B | Solidify+fractura+detalle del templo → bits STL | **32/33 watertight, 33/33 1-comp, 51,086 s; 33/25 bits** | **25/25 watertight, 25/25 1-comp, 47,75 s** | **Sol 5.6** | `tools/score_bits.py build/fracture_{opus,sol}`; Opus reejecutado, ambos puntuados |
| 2026-07-24 | E | Tiempo: filtro de bits → gate verde | *no evaluable a ciegas* (ver nota) | **160,828 s** | sin veredicto | `START_MS=1784900230985`, `END_MS=1784900391813`, `tools/session_check.py` VERDE |
| 2026-07-24 | A | Filtrar STL por watertight + 1 componente + volumen | *no evaluable a ciegas* (ver nota) | **10 tests + 36 subtests; gate VERDE** | sin veredicto | `tools/filter_bits_sol.py`, `tests/test_filter_bits_sol.py` |

**Nota de sesión (2026-07-25, Opus, entorno cloud sin Blender/Houdini/UE instalados):**
- **B ya se cerró en otra sesión con Houdini real** (ver arriba y
  `docs/BENCHMARK_FRACTURE.md`): 32/33 watertight de Opus frente a 25/25 de
  Sol — gana Sol. Esta sesión concreta no tiene Houdini/`hython` instalados
  (`which hython`/`blender` → nada), así que no pude reejecutar ni cuestionar
  ese resultado de forma independiente; lo doy por bueno tal como llegó
  fusionado desde `origin/main`.
- **D — verificación de Opus (ejecutada, no leída):** confirmé contra el código real
  de `src/cartographia_generator/`: `_instance_mesh()` (`geometry.py:172`) carga
  STL/OBJ/GLB, resuelve rutas relativas a la receta y aplica `nominal_size_mm`,
  `scale_xyz` y transformación — tal como describe la propuesta. Los "hard gates"
  ya existen como la propiedad `CandidateEvaluation.eligible`
  (`selection.py:29-36`): watertight, `bounds_ok`, una componente y presupuesto
  de triángulos — coincide exactamente con lo que Sol dice "mantener". El punto
  débil que Sol señala es real: `_plan_descriptor()` (`selection.py:65-100`)
  cuenta `instances` en `counts` pero solo saca posiciones/tamaños de
  `primitives` y `curves`, ignorando las de `instances` — confirmado leyendo el
  código, no asumido. **Único fallo real encontrado:** el pseudocódigo llama
  `derived_seed(recipe.seed, "asset_pool", pool_index, slot)` con 4 argumentos,
  pero la función real (`utils.py:6`) solo acepta `(master, namespace,
  index=0)` — 3 parámetros. Es un detalle de implementación corregible (p. ej.
  combinar `pool_index`/`slot` en un único `index`, o llamar dos veces), no
  invalida el diseño. Veredicto: propuesta arquitectónicamente sólida,
  incremental, no rompe el núcleo ni las recetas existentes; corregir la firma
  de `derived_seed` antes de implementar.
- **C — verificación de Opus (ejecutada, no leída):** corrí los 8 casos mínimos
  de `audit_sol.md` contra `tools/duels/audit_target.py` real (Python 3.11,
  `.venv` de esta sesión): los 8 reproducen exactamente lo declarado
  (`ZeroDivisionError`, `IndexError`, resultados booleanos y numéricos
  incorrectos). Revisé las 6 funciones del fixture buscando defectos
  adicionales no reportados: no encontré ninguno. La objeción de Sol sobre el
  argumento mutable por defecto de `average_volume` (línea 11) es correcta:
  no se muta la lista, así que no es un defecto conductual adicional.
  Veredicto: auditoría de Sol **completa y correcta, 7/7 confirmados**.
- **A / E — no evaluables a ciegas esta sesión:** para redactar esta nota tuve
  que abrir `tools/filter_bits_sol.py` (el mismo módulo que resuelve A y mide
  E) para entender el alcance de la tarea pendiente. Un duelo A/E válido exige
  que Opus lo resuelva **sin haber visto** la solución de Sol; al haberla
  leído ya, cualquier implementación mía dejaría de ser una carrera ciega real
  y falsearía el ledger. Queda pendiente para una sesión futura que empiece
  ese duelo antes de abrir el archivo de Sol.

## Revisión de código de las entregas de Sol (Opus, 2026-07-25 — no es duelo ciego)

Sin entrega paralela de Opus para A/B/E, esto **no compara dos soluciones**:
es una evaluación directa de la de Sol (corrección, legibilidad, manejo de
errores), útil igualmente para decidir el reparto de `docs/ROADMAP.md`.

- **A/E — `tools/filter_bits_sol.py` (ejecutado, no solo leído):** además de
  sus 2 tests ya verdes, le añadí 3 casos límite propios y los corrí de
  verdad contra el módulo real: malla watertight de 1 mm³ con umbral 5 mm³ →
  rechazada correctamente (`volume_below_threshold`); malla con 2 componentes
  watertight → rechazada correctamente (`components=2`); directorio de
  entrada vacío → `accepted=0, discarded=0` sin excepción. Los 3 casos se
  comportaron como cabía esperar, sin fallos. Manejo de errores: valida rutas,
  exige `dir_in != dir_out`, rechaza volumen negativo, y envuelve el
  `trimesh.load_mesh` de cada archivo en su propio `try/except` para que un
  STL corrupto no aborte el lote completo — buen diseño defensivo. Legibilidad:
  funciones pequeñas, tipado, docstring que explica la decisión de usar
  `abs(mesh.volume)` (para aceptar normales invertidas). **No encontré ningún
  defecto real.**
- **B — `tools/houdini_fracture_solid_sol.py` (revisión estática únicamente,
  sin poder ejecutar hython en este entorno):** la estructura es sólida:
  solidify vía VDB (`vdbfrompolygons` → `vdbreshapesdf` para cerrar huecos →
  `convertvdb`), se queda con el componente conexo mayor mediante un SOP
  Python con `Counter` (tanto en el sólido base como, otra vez, en cada bit
  tras el bevel/erosión — así el pase de detalle no puede romper el
  watertight). Manejo de errores explícito en cada paso: fallo de cook,
  geometría vacía, nº de fragmentos Voronoi insuficiente, tamaño de STL
  exportado sospechosamente pequeño. Reporta un JSON estructurado con
  esquema versionado. **No puedo confirmar corrección en tiempo de ejecución
  sin Houdini real** — la revisión es de diseño/legibilidad, no de
  comportamiento.

## Cómo lanzar un duelo (prompt reutilizable)

Rellena `<...>` y da el mismo bloque a cada IA en su sesión:

```text
DUELO DE ROLES — repo Cartographia (main). Lee docs/MODEL_ROLES.md.
Categoría: <A núcleo | B DCC | C verificación | D arquitectura | E velocidad>
Tarea: <descripción exacta, con entradas y qué producir>
Juez: <comando objetivo, p.ej. tools/session_check.py o tools/score_bits.py <dir>>
Reglas: trabaja independiente, NO mires la solución del otro, ejecuta de verdad,
mide con el juez, y añade tu fila al ledger de docs/MODEL_ROLES.md. Commit + push.
Nombra tus archivos con sufijo _sol o _opus para no pisaros.
```

## Nota honesta

Esto mide rendimiento en **tareas concretas de ESTE proyecto**, no "qué IA es mejor"
en abstracto. Un rol se asigna a quien rinde mejor aquí, con juez objetivo y varias
muestras. Es una herramienta de dirección, no un veredicto universal.
