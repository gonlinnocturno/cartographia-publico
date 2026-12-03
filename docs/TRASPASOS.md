## Traspaso — 2026-10-17 — Migración a equipo exclusivamente Claude (ADR-0014)

**De / A:** coordinador Claude -> usuario / siguiente sesión Claude

**Qué cambió:** el flujo pasa a un coordinador Claude con subagentes Claude
(`core-implementer`, `studio-implementer`, `dcc-specialist` en `standby`,
`quality-reviewer`, `devsecops-guardian`). Los perfiles de otros proveedores
quedan `retired` (inertes, conservados). Nuevos: `tools/guard_writer.py` (hook de
contención + `--audit-diff`), `tools/agent_frontmatter.py`, ADR-0014,
`docs/PROMPTS_SUSTITUIDOS_2026-10-17.md`, `tests/test_claude_only_flow.py`,
`tests/test_guard_writer.py`; `.claude/settings.json` con deny-list ampliada.
Un solo esquema de manifiestos y una sola cola. `main` no se tocó; un PR.

**Qué se verificó y cómo:**

- `python tools/session_check.py --geometry`: VERDE, 326 tests, 12/12 geometrías
  estancas y de un componente. Ruff (`E9,F63,F7,F82`) y `compileall`: OK.
- Auditoría DevSecOps del diseño (read-only) y revisión del diff por otra
  instancia Claude (read-only): 3 hallazgos altos y 8 medios, corregidos con test.
  Es una relectura de la misma familia, **menos independiente que otro proveedor**.
- Delegación real: 2 pruebas de humo con `core-implementer`.

**Lo que NO funcionó (importante):**

- **El hook `PreToolUse` del escritor no se disparó en ninguna de las dos pruebas.**
  Los worktrees de subagente salen de `origin/main`, no de la rama del coordinador,
  así que ni siquiera contenían el guard. Los bloqueos que hubo los puso el
  clasificador del modo auto, no el guard, y en la segunda prueba un `Edit` sobre
  `.claude/settings.json` se aplicó en el worktree. **La escritura delegada queda
  suspendida** (ADR-0014, `SESSION_PROTOCOL.md`, ROADMAP 7.9 en 🔄 y 7.10 activa).
- La segunda prueba intentó `git push origin HEAD`: el hook `pre-push` lo abortó
  porque el gate salía rojo. Nada llegó al remoto (`origin/main` sigue en `d11e3b7`).
- Ese gate rojo destapó un **defecto previo**: `tests/test_agents_check.py` corría
  `git init` con el `GIT_DIR` heredado del hook y dejó el repo real con
  `core.bare=true` (el checkout figuraba como `(bare)`). Restauré `core.bare=false`
  y corregí el test (entorno `GIT_*` limpio, comprobado con `GIT_DIR` exportado).

**Pendiente / residuos:** el worktree
`.claude/worktrees/agent-abb45b2d91ef469fa` (ignorado por git) conserva un
`tools/guard_writer.py` de prueba (`# smoke`) y `build/m1_smoke.txt`; no lo he
borrado (regla: nada de borrar worktrees por iniciativa propia). `.vscode/` sigue
sin versionar y no es mío. Dependencias de `gate`/`security` por ver en la CI.

**Siguiente tarea (una sola): ROADMAP 7.10.** Tras fusionar, repetir la prueba de
humo del escritor (ya con el guard en `origin/main`) y exigir un bloqueo con prefijo
`guard_writer:`; si el hook de frontmatter no funciona en Claude Code 2.1.296,
mover el control a otro mecanismo o mantener la escritura suspendida.

## Traspaso — 2026-08-09 — ROADMAP 7.4 Agent Control Plane

**De / A:** Sol (Codex) -> usuario / siguiente agente

**Qué cambió:** se recuperó y rebasó el PoC sobre el `main` que ya contiene
Studio 5.3. El coordinador prepara worktrees, lanza únicamente adaptadores
permitidos explícitamente, comprueba alcance y jueces, monitoriza cambios de
otros agentes y produce `report.json`, `summary.md` y `worktree_state.json`.
Las reacciones se enrutan por rol y no conceden merge, push a `main`, deploy ni
DCC no confiable.

**Defectos corregidos durante la revisión:** Claude arquitecto estaba declarado
como solo lectura pero usaba `acceptEdits`; ahora usa `plan`. Un agente podía
hacer commit y dejar el worktree limpio sin disparar reacción; ahora se compara
`HEAD` y se incorporan las rutas del intervalo. El comando registrado podía
persistir el prompt completo; ahora guarda `<PROMPT_REDACTED>`. También se
admite una ejecución de revisor sin lanzar un escritor.

**Verificación ejecutada:**

- `python -m unittest discover -s tests -v`: **259 tests OK en 35,906 s** antes
  de la última regresión; el gate final ejecutó **261 tests OK en 35,236 s**.
- `python tools/session_check.py --geometry`: **VERDE**, 12/12 categorías
  watertight y de un componente.
- Tests específicos finales: **17 OK en 0,064 s**.
- Ruff sobre coordinador y regresiones: `All checks passed!`.
- `git diff --check`: OK.

**Límite declarado:** `claude` no está instalado en PATH. La revisión Grok de
solo lectura se intentó, pero fue bloqueada antes de enviar datos porque el repo
es privado y faltaba autorización explícita del payload para xAI. No se lanzó
ningún modelo externo ni se afirma revisión cruzada.

**Siguiente tarea:** 5.4 + 7.5, paquete Windows de desarrollo y release
simulado. Antes de tocar release debe actuar el guardián DevSecOps de solo
lectura o quedar documentada su indisponibilidad.

---

## Traspaso — 2026-08-09 (comprobar a los demás agentes, y lo que encontré al hacerlo)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Regla nueva del usuario:** cada vez que se abra un PR o se detecten cambios en
git, comprobar a los demás agentes. Escrita en `CLAUDE.md` y `AGENTS.md`, y
convertida en herramienta: `tools/agents_check.py`.

**Lo primero, porque es un fallo mío:** la comprobación manual que hice al
recibir la regla **dio 13 colisiones con Sol cuando las reales eran 3**. Causa:
`git diff main HEAD` con dos puntos incluye lo que `main` ganó después de la
bifurcación, así que atribuye a tu rama ficheros que no has tocado. La
herramienta usa siempre la base de fusión, como GitHub.

**Y un segundo fallo, de la primera versión de la herramienta:** con la ventana
de actividad en 48 h aparecían seis ramas mías de hace 26–46 horas cuyo trabajo
llevaba fusionado desde entonces, y una **inventó una colisión de código** en
`docs/README.md`. No se detectan por diff —la fusión con squash cambia el parche,
así que siguen "por delante" para siempre— pero sí por el reloj. Ventana a 12 h.

**Qué distingue la herramienta, y es lo que la hace legible:** colisión de
coordinación (`CHANGELOG.md`, `docs/ROADMAP.md`, `docs/TRASPASOS.md` — esperada,
se resuelve rebasando) frente a colisión de código (dos agentes editando lo
mismo). Señalarlas igual haría que nadie leyera el aviso.

**Lo que encontró al estrenarla, que es el motivo de que la regla sea buena:**

1. **Sol está trabajando ahora**: tres ramas activas, la última de hace 12
   minutos (`codex/roadmap-7-4-agent-control-plane`, +6 commits).
2. **El PR #19 ya estaba fusionado** y `main` había avanzado con dos PR suyos
   (#18 Studio MVP y #20 plano de control multiagente) sin que yo lo supiera.
3. **La publicación de los mapas de grosor no entró en #19**: la empujé después
   de que saltara el auto-merge. Estaba en la rama y no en `main`, y sin esta
   comprobación se habría quedado ahí.
4. Colisión real con Sol: **solo `CHANGELOG.md`**. Ninguna de código.

**Límite declarado:** la herramienta ve ramas empujadas, **no PR abiertos**.
Funciona sin red a propósito. Al abrir un PR hay que mirar además la lista de PR
en GitHub, cosa que hago yo con el MCP.

**Qué se verificó:** 267 tests (6 nuevos), gate VERDE, Ruff de CI limpio, y la
herramienta ejecutada de verdad sobre el estado real del repositorio.

---

## Traspaso - 2026-08-06 (7.4: reacciones por rol)

**De / A:** Sol (Codex) -> usuario / agentes headless

**Hecho:** el monitor clasifica cambios de worktrees por dominio (`core`, `dcc`,
`architecture`, `security`) y construye reacciones para writer, worker,
architect, reviewer y DevSecOps. La cola queda en `worktree_state.json`,
`report.json` y `summary.md`.

Las reacciones requieren aprobación humana. Los roles de arquitectura y revisión
son solo lectura; siguen bloqueados merge, push a `main`, deploy y DCC no
confiable.

**Terminología:** una **fase** agrupa trabajo del producto; una **tarea** es la
unidad asignable (por ejemplo `7.4`); una **subtarea** es interna; la **cola
activa** ordena tareas `ready`; el **gate** es la verificación ejecutable. No se
usa "etapa" como término operativo.

**Verificación pendiente de cierre:** suite completa, compileall, Ruff,
`git diff --check` y smoke headless.

---

## Traspaso - 2026-08-07 (ROADMAP 5.3: Cartographia Studio MVP tecnico)

**De / A:** Sol (Codex) -> usuario / Claude Code / DevSecOps guardian

**Que cambio:**
- El editor local carga el catalogo real de recetas desde `/api/recipes` y mantiene la edicion JSON.
- La revisión previa a fusión corrigió la carga del frontend: al cambiar de categoría conserva `rules`, `surface` y `finish` reales, y distingue geometría fallida de geometría todavía no medida.
- La prueba en navegador detectó y corrigió que faltaban `vendor/three/build/three.module.min.js` y su dependencia `three.core.min.js`; una regresión exige ahora ambos módulos locales de Three.js.
- El orquestador expone historial durable (`/api/jobs`), procedencia y metricas del resultado del nucleo.
- `/api/compare` compara entre 2 y 5 trabajos por watertight, componentes, bounds, triangulos, volumen, dimensiones y voxel.
- La interfaz incorpora cola/historial, visor GLB y comparador de variantes.
- `orchestrator/store.py` añade `list_jobs`; no se modifican el nucleo ni los adaptadores DCC.

**Que se verifico (y como):**
- `python -m unittest discover -s tests`: 46 tests OK en 3.818 s.
- `python -m compileall -q orchestrator tests`: OK.
- `python -m ruff check orchestrator/app.py orchestrator/store.py tests/test_studio_mvp.py`: All checks passed.
- `git diff --check`: OK.
- Se verifico el pipeline API con targets vacios y se generaron metricas reales del nucleo; no se ejecutaron Blender, Houdini ni Unreal en esta tarea.

**Que queda pendiente:** revision cruzada externa/DevSecOps y PR; despues la siguiente tarea tecnica de la cola es el coordinador multiagente 7.4 ya implementado en rama aislada, sujeto a integracion.

---

## Traspaso — 2026-08-06 — estado vivo entre agentes

**Hecho:** el coordinador escribe `worktree_state.json` en cada ejecución. El
agente recibe su ruta absoluta y el monitor lo actualiza mientras el proceso
headless sigue activo. Solo contiene ramas, rutas modificadas y marcas de tiempo;
no copia contenidos entre worktrees.

**Verificación histórica:** proceso headless real de dos segundos, exit 0,
cuatro eventos vivos, cuatro eventos de estado y nueve worktrees.

---

## Traspaso — 2026-08-06 — adaptador Claude Code Opus

**Hecho:** se añadió `claude-code-opus` al coordinador para invocar Claude Code
local de forma no interactiva, con salida estructurada, límite de turnos y el
mismo monitor cruzado de worktrees.

**Verificación histórica:** suite, compilación y Ruff en verde. En aquella
sesión `claude` no estaba en PATH y no se ejecutó una sesión Opus real.

**Siguiente:** comprobar la CLI instalada y revalidar sus permisos antes de
promover el adaptador desde standby.

---

## Traspaso — 2026-08-06 — monitor cruzado de agentes

**Hecho:** el coordinador headless toma snapshots read-only de todos los
worktrees Git y los compara al terminar. Mientras un proveedor externo está
activo, captura eventos periódicos configurables. El resultado queda en
`worktree_monitor` de `report.json` y en `summary.md`.

**Verificación histórica:** nueve worktrees descubiertos sin errores; seis tests
específicos y 48 tests totales en verde. No se lanzaron agentes externos durante
esa modificación.

**Siguiente:** revisar el informe de cambios cruzados antes de aceptar cualquier
trabajo de otro agente.

---

## Traspaso — 2026-08-06 — 7.4 Agent Control Plane

**Hecho:** PoC local de coordinador multiagente con planificación segura,
proveedores permitidos explícitamente, jueces, control de alcance, redacción de
secretos e informes estructurados. Se registró `grok-build-cli` como superficie
candidata verificada.

**Estado:** pendiente de revalidar todos los jueces sobre `main`, revisión
cruzada y publicación por PR. El coordinador no puede hacer commit, push, merge,
deploy ni DCC sensible por sí solo.

**Siguiente:** ejecutar los tests del coordinador y `session_check`, revisar los
permisos efectivos de cada adaptador y cerrar ROADMAP 7.4 solo si el gate queda
verde.

---

# Traspasos — Proyecto Cartographia

Un bloque por sesión, más reciente arriba. Formato definido en `WORKFLOW_IA.md`.

---

## Traspaso — 2026-08-09 (imprimibilidad integrada en `select`; mapas empaquetados)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué se pidió:** dónde ver las muestras, un zip con los mapas, e integrar.

**Un fallo mío de entrega.** Los mapas de grosor se escriben en `build/`, que
está en `.gitignore`, así que **no llegaban al PC con `git pull`**. Se han
enviado aparte y empaquetados en un zip con un `LEEME.txt` que lleva la leyenda,
cómo abrirlos y el aviso de que el umbral no está calibrado. Las mallas fuente sí
están versionadas, en `samples/generated/<categoría>/`.

**Integración (ROADMAP 4.5), y obligó a un movimiento de arquitectura.** La
medida vivía en `tools/printability.py`, pero `selection.py` es núcleo y **no
puede importar de `tools/`** — lo comprueba `tests/test_core_layering.py`. Así
que la medida se ha movido al núcleo como paquete
`src/cartographia_generator/printability/`, con `tools/` reducido a interfaz de
línea de comandos (118 líneas). Es el mismo patrón que el puerto de fractura.

**Qué cambia en `select`:** `CandidateEvaluation.eligible` añade `printable`.
Hasta ahora el único juicio de grosor era `thickness_score`, un **proxy**
—volumen partido por área— que no distingue una pieza maciza de una con una
cavidad cerrada dentro: un candidato con resina atrapada podía ganar la selección
con buena nota.

**Por qué `screen()` y no `analyse()`:** el cribado mide solo lo que sirve para
descartar y se salta el mapa de grosor, que es la parte cara. **0,34 s frente a
16 s.** Con eso 20 candidatos cuestan unos 7 s extra en vez de cinco minutos. Un
criterio que nadie usaría por lento no descarta nada.

**Una decisión de diseño que merece verse:** si el cribado falla, el candidato
**no** se descarta — se marca `printability_screened: false` y sigue. Descartar
por un error de la herramienta haría desaparecer candidatos en silencio, que es
peor que no cribar.

**Qué se verificó:** 238 tests (12 nuevos), gate VERDE, Ruff de CI limpio, y
`select` ejecutado de punta a punta sobre `rock_formation`: 4 candidatos, los 4
cribados, uno con 0,18 mm3 de resina atrapada detectada.

**Sobre los tests, que se preguntó:** todo el proyecto usa `unittest` de la
biblioteca estándar, no pytest. 238 tests en 22 ficheros, uno por módulo. Los
tres mayores son `benchmark_score` (36), `harness_duel` (33) y `printability`
(32). El gate (`tools/session_check.py`) los ejecuta enteros y la CI también.

**Qué queda pendiente:**
1. **2F.7** — `tools/blender_fracture.py`, bloqueada por no tener Blender aquí.
2. **7.8** — ejecutar el duelo de arnés, bloqueada por tener un solo arnés.
3. Ninguna de las dos depende de más trabajo mío: dependen de superficie.

---

## Traspaso — 2026-08-09 (mapa de color, y una corrección del informe anterior)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué se pidió:** un mapa de color para ver *dónde* está el material fino, y
fusionar lo pendiente. PR #15 se fusionó solo con el auto-merge (`7a7b4f2`).

**Lo primero, porque invalida lo que dije ayer.** Construir el mapa destapó que el
titular del informe anterior era **falso**. `bones` no tiene el 67,7 % del
material por debajo de 0,8 mm: tiene el **1,2 %**. `cactus` no tiene el 39,8 %:
tiene el 0,8 %. Ninguna categoría pasa del 2,3 %.

La causa no es "poca resolución". El mapa de grosor asigna a cada vóxel el mayor
radio **de una lista** cuya esfera lo cubre, y el resultado **salta** según dónde
caiga un radio respecto al umbral: sobre `bones`, 14 radios → 0,012, **18 radios
→ 0,677**, 27 → 0,012, 64 → 0,011. Con 18 uno de ellos cae justo por debajo del
radio del umbral y arrastra media pieza. Un número que se mueve así no es una
medida, y yo lo publiqué como hallazgo.

**Arreglo:** `thin_mask()` responde *"¿cabe una esfera del tamaño del umbral que
cubra este vóxel?"* con una sola transformada de distancia, sin discretizar el
radio. Exacta y 60 veces más rápida (0,18 s frente a 9 s). El mapa de grosor
queda solo para teñir, con los campos marcados como cuantizados.

**Qué se entregó además:** `tools/thickness_map.py`, que exporta la pieza con
color por vértice en `.glb` y `.ply`. Rojo bajo el umbral, gris en él, azul con
margen, y el corte lo decide la misma `thin_mask()` que el informe — el mapa no
puede contradecir al número.

**Una distinción que conviene no mezclar:** la fracción del mapa es de
**superficie** y la del informe es de **volumen**. La primera es mayor por
definición, porque el material fino tiene mucha piel para poca masa: `industrial`
tiene el 18 % de la piel sobre material fino y el 2,3 % de la masa. Probé
suavizar para acercarlas y era peor — borraba del mapa justo lo que se quiere ver.

**Qué se verificó:** 226 tests (4 nuevos), gate VERDE, Ruff de CI limpio, mapas
generados para las doce muestras.

**Consecuencias de proceso:**

1. **ROADMAP 4.4 anulada.** Pedía al usuario decidir si `bones` y `cactus` se
   rehacían. Nació de un número que no existía.
2. Queda **4.5** (integrar el análisis en el gate o en `select`) y la nueva
   **4.6** cerrada.

**Lo que me llevo de esto, y creo que el proceso debería:** los siete casos de
respuesta conocida que usé para validar **no cazaron este fallo**, porque todos
eran piezas de grosor uniforme. El fallo necesita geometría con rango de grosores
—bloque grueso más aleta fina—, y ese fixture es el que ahora está en la
regresión. Validar contra respuestas conocidas no basta si las respuestas
conocidas son todas del mismo tipo.
---

## Traspaso — 2026-08-09 (hotfix del gate de Windows)

**De / A:** Sol (Codex) → CI / usuario

**Qué cambió:** se hicieron compatibles con una consola CP1252 las salidas del
duelo de arneses y se volvió determinista el fixture que comprueba la muerte del
árbol de procesos DCC. No cambia el algoritmo del benchmark ni los workers.

**Qué se verificó (y cómo):** el gate de `main` actualizado reprodujo 4 fallos
en 222 tests. Tras el arreglo, los 38 tests afectados pasaron en 2,303 s y
`tools/session_check.py --geometry` quedó VERDE: 222 tests en 18,456 s,
compileall correcto y 12/12 muestras watertight de una componente.

**Qué queda pendiente:** CI y fusión protegida del PR. Las ramas Studio,
control-plane, dashboard y `plan/2` deben rebasarse sobre el nuevo `main` antes
de decidir qué partes siguen vigentes.

**Siguiente tarea única:** reconciliar ramas pendientes empezando por Studio
5.3, sin fusionar automáticamente código que haya quedado sustituido por los
PR de Claude.

---

## Traspaso — 2026-08-08 (imprimibilidad sin impresora, y una calibración viciada)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué se pidió:** herramientas que ayuden al desarrollo, dónde estamos, y
continuar.

**Dónde estamos:** 52 tareas en el ROADMAP, 29 cerradas, 4 bloqueadas por
hardware o certificado, 3 aplazadas (arte). De las tres marcadas activas, **dos
estaban bloqueadas para mí**: 2F.7 necesita Blender (no instalado aquí, y escribir
un script DCC sin poder ejecutarlo va contra la regla del propio proyecto) y 7.8
necesita dos arneses. Así que la que podía moverse era 4.3.

**Qué se entregó:** `tools/printability.py` — grosor local por esfera inscrita,
voladizos, volumen atrapado, islas y cuellos. Es la mitigación declarada de R-02,
no su cierre.

**Cómo se validó, que es la parte que importa:** no contra impresiones —no hay—
sino contra **geometría de respuesta conocida**. Losa de 2 mm → 2,20. Cubo de
10 mm → 10,20. Esfera hueca de radio interior 5 → 1 cavidad, 441 mm³ frente a 524
teóricos (se queda corto a propósito). Dos cajas separadas en Z → 1 isla. Siete
casos, todos en `tests/test_printability.py`.

**Cuatro defectos propios, todos encontrados ejecutando y no razonando:**

1. El origen de la rejilla se tomaba de `mesh.bounds` en vez de la retícula de los
   vóxeles: una caja de 10 mm a vóxel 0,4 perdía **1.801 de 15.625** vóxeles y su
   grosor medía 7,2 mm en vez de 10.
2. `voxelized().fill()` rellenaba las cavidades — justo lo que había que detectar.
3. La sección mínima era siempre la punta de la pieza. El primer resultado real
   informó un "cuello" que era la cima del templo.
4. Al corregir que la primera capa contase como isla, me llevé por delante un
   positivo verdadero. Lo que distingue a la base es ser la primera, no tener
   vacío debajo.

**Y una consecuencia que no esperaba, que hay que leer entera.** El defecto 1
también estaba en `fracture/grid.py`, del PR anterior. Corregirlo dejó al
descubierto que **la calibración de `SURFACE_BIAS` estaba viciada**: se hizo con
una caja, y la caja era justo la geometría afectada. Con la rejilla arreglada, la
caja dice que la corrección empeora el resultado y la esfera y el templo dicen que
lo mejora. Se mantiene 0,5 —lo que el proyecto genera son mallas de marching
cubes— y el caso de la caja queda escrito como peor caso conocido en un test
nuevo. La salida real de la fractura no cambia: 25/25 estancas, relación 1,180.

Dicho sin rodeos: en el PR anterior dije que `SURFACE_BIAS` estaba «medido, no
ajustado a ojo». Estaba medido, pero **contra la geometría equivocada**.

**Primer hallazgo real sobre las 12 muestras** (vóxel 0,2, umbral 0,8):
`bones` tiene el **67,7 %** del material por debajo del umbral y `cactus` el
39,8 %. Las doce pasan el gate de geometría, así que es un eje que ninguna prueba
anterior miraba. `temple_ruins` tiene 3 islas, `industrial` 1.

**Lo que NO se puede concluir de eso:** que `bones` sea inimprimible. El número es
una medida; que sea un problema depende de un umbral **sin calibrar**, porque no
hay impresora. Nueva tarea **4.4**, y es del usuario.

**Qué se verificó:** 222 tests (23 nuevos), gate VERDE, Ruff de CI limpio, 12
muestras analizadas en 68 s.

**Qué queda pendiente:**
1. **4.4** — decisión del usuario sobre `bones` y `cactus`.
2. **4.5** — integrar el análisis en el gate o en `select` como criterio de
   descarte. Hoy es una herramienta suelta.
3. **2F.7** y **7.8** siguen bloqueadas por falta de superficie, no de trabajo.

**Sobre herramientas y multiagente**, que se preguntó: lo que falta no son más
modelos —el registro ya tiene cinco candidatos sin una sola fila de evidencia—
sino **un segundo arnés** y **una segunda identidad de GitHub** (R-04). Sin lo
primero, 7.8 no se puede ejecutar; sin lo segundo, no hay revisión cruzada real.

---

## Traspaso — 2026-08-08 (duelo de arnés preparado, no ejecutado)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué se pidió:** «prepara» — montar el duelo que sustituya el
`CROSS_HARNESS_MARGIN = 0.05` del benchmark, hoy una política prudente tomada de
un dato ajeno, por un número medido en este repo.

**Qué hay listo:** `tools/duels/harness_duel.py`, con dos subcomandos.

- `plan` genera fixtures descontaminados, sus claves y un **esqueleto de
  resultados con `harness` ya puesto**. Así el campo obligatorio no se puede
  olvidar ni rellenar de memoria al terminar.
- `check` valida el **diseño**, no el resultado. Es el paso que importa: un duelo
  mal diseñado da una cifra igual de convincente que uno bien diseñado. Rechaza
  dos modelos distintos, un solo brazo, brazos que hicieron tareas distintas,
  reparto desigual de intentos por tarea, contaminación asimétrica e intentos sin
  juez declarado.

**El diseño sale de un cálculo, y de un conflicto que no había previsto.** La
puntuación de auditoría avanza a saltos de `0,5 / defectos`: con los 7 por defecto
del generador, un intento salta 0,071 y **no distingue** el efecto de 0,05 que se
quiere medir. Subí a los 12 del catálogo… y al inspeccionar el material generado vi
que `build()` muestrea del catálogo, así que pedir 12 de 12 devuelve **el mismo
conjunto barajado**: las dos tareas dejaban de ser dos tareas. Eso lo encontré
mirando los ficheros, no razonando.

Con 6 por tarea caben dos conjuntos **disjuntos** en el catálogo y la media del
brazo avanza a saltos de 0,0139. `--disjoint` busca la primera semilla sin un solo
defecto común —1002 partiendo de 1000— y `plan` imprime el solapamiento real y
avisa si las tareas son la misma barajada.

**Qué se verificó:** circuito completo con datos simulados —`check` conforme y
`harness_effects` midiendo una diferencia de 0,250— más 33 tests nuevos, 198 en
total, gate VERDE y Ruff limpio. El fichero simulado se borró: no es evidencia.

**Comando para arrancar:**

```bash
.venv/bin/python tools/duels/harness_duel.py plan --model <id> \
    --harness <brazo-A> --harness <brazo-B> --seed 1000 --disjoint
```

**Qué falta, y es lo único que falta:** ejecutar los dos brazos. **No lo puedo
hacer yo**: solo tengo un arnés en esta sesión (`claude-code-web`). La pareja
viable hoy es `codex-cli` frente a `codex-cloud` para Sol —las dos superficies
existen y se diferencian en el acceso a DCC, que estas tareas no usan— o
`claude-code-web` frente a `claude-code` local para Claude cuando esa superficie
esté disponible.

**Dos límites que ningún test cubre, y quiero que se lean antes de ejecutar:**

1. **La ceguera entre brazos.** Si el segundo brazo lo corre la misma sesión que el
   primero, ya sabe las respuestas y el duelo mide memoria. Va escrito en el
   esqueleto; comprobarlo no se puede.
2. **La dispersión manda sobre la granularidad.** Los 0,0139 son el límite
   aritmético. Si al ejecutar la dispersión entre intentos sale mayor que el
   efecto, el duelo **no concluye**, y entonces hacen falta más intentos, no una
   lectura más generosa.

**Estado del recargo:** sigue siendo 0,05 y sigue siendo política. Preparar el
experimento no lo convierte en medición, y `harness_effects` sigue vacía a
propósito.

**Qué no se ha tocado:** riesgos, geometría, bits, ni el puerto de fractura.

---

## Traspaso — 2026-08-08 (lectura de Kimi K3 y el arnés como variable del benchmark)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué se pidió:** abrir y analizar `MoonshotAI/Kimi-K3`, y después las dos cosas
que salieron de ahí: el campo `harness` en el benchmark y el informe en `docs/`.

**Lo primero que hay que saber del repo ajeno:** es **documentación, no
software**. README, licencia, logo y un informe de 47 páginas. Ni pesos, ni
código de inferencia, ni configuración. No hay nada que reutilizar.

**Y una aclaración que el usuario pidió explícitamente:** no, no se puede *usar*
K3 como agente aquí. Los subagentes de Claude Code corren sobre modelos Claude.
Usar K3 exigiría una clave de API del usuario —tráfico saliente hacia un
tercero— o alojar 2,8 T de pesos. Queda escrito en el registro para que ninguna
sesión futura lo dé por hecho.

**El hallazgo que importa, y va contra este repo, no contra Moonshot.** El
informe de K3 publica el mismo modelo con **72,9 y 73,7 en el mismo benchmark**
según el andamiaje. Aquí pasaba lo mismo sin estar escrito: los duelos de
categoría B comparaban **Sol en Codex CLI contra Opus en Claude Code** y
atribuían la diferencia al modelo. El margen fue de 0,030.

**Qué cambió en el benchmark:**

- `harness` es **campo obligatorio** por intento; vacío se rechaza.
- `summarize()` **falla** si un grupo mezcla arneses. Un modelo con dos
  andamiajes son dos filas, no una media.
- `CROSS_HARNESS_MARGIN = 0.05` se exige de más cuando líder y rival no comparten
  arnés. No prohíbe la comparación —aquí es lo normal— la encarece.
- `harness_effects` mide el andamiaje aislado. **Hoy sale vacía**: ese duelo no
  se ha hecho, y esa lista vacía es el dato honesto.
- Histórico migrado leyendo la columna "Superficie" del ledger. Efecto inmediato:
  el margen de 0,030 del duelo B queda por debajo del recargo.

**Un defecto propio encontrado al implementarlo.** Como el arnés parte los
grupos, un mismo modelo puede ocupar dos puestos del ranking, y el rival era "el
segundo puesto". Es decir: un modelo podía **ganarse una categoría compitiendo
contra sí mismo**. No era un fallo visible antes del cambio, pero el cambio lo
habría activado. Corregido con regresión.

**Dónde soy explícitamente débil, y quiero que se lea:** los 0,05 del recargo son
**una política prudente, no una medición**. El único dato es el 0,008 de K3, una
sola observación en un solo benchmark ajeno. Está escrito así en el código, en
`docs/AI_MODEL_BENCHMARK.md` y en la lista de "lo que este benchmark todavía no
hace".

**Qué se verificó:** 165 tests OK (12 nuevos), gate VERDE, Ruff de CI limpio.
Puntuador ejecutado sobre el histórico migrado, con el bloqueo nuevo saltando
sobre datos reales.

**Qué queda pendiente:**

1. **Medir el efecto del arnés en este repo** para sustituir los 0,05: un modelo,
   dos andamiajes, las mismas dos tareas, tres intentos. No necesita ningún
   modelo nuevo — se puede hacer con Sol o conmigo.
2. Decidir si interesa anotar K3 como **referencia externa** en el ledger. Hoy
   está registrado pero sin una sola fila de evidencia propia, que es lo correcto.

**Lo que no se ha tocado:** riesgos, geometría, bits, ni el puerto de fractura
del bloque anterior.

---

## Traspaso — 2026-08-08 (puerto de fractura, para que cambiar de herramienta no se propague)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué pidió el usuario:** *"la parte técnica, de infraestructura va antes. No
toques nada de los riesgos. Déjalo modular en caso de que se tenga que cambiar,
que no afecte."*

Así que no se ha tocado `docs/RISKS.md`. Lo que se ha atacado es la petición
real: **que un cambio futuro no se propague**. El sitio donde eso duele es la
fractura, porque es la única operación del proyecto que se puede hacer de tres
maneras incompatibles y donde la elección está condicionada por una licencia.

**El problema que había.** Tres scripts de fractura —`houdini_fracture.py`,
`houdini_fracture_solid.py`, `houdini_fracture_solid_sol.py`— sin nada en común:
distintos parámetros, distinto informe, distinta forma de decir si una pieza
salió bien. Y los tres exigen Houdini instalado, así que la fractura no corría
ni en CI ni en una sesión en la nube. Cambiar de herramienta significaba
reescribir también todo lo que consume la salida.

**Qué cambió:**

- **Puerto** `src/cartographia_generator/fracture/`: petición, pieza, resultado
  y un informe único, `cartographia.fracture-report/1`. Todo proveedor emite el
  mismo, así que validadores y catálogo futuro no se enteran de con qué se hizo.
- **Proveedor `voxel`**, sin ninguna aplicación externa: solidifica en rejilla,
  siembra por punto más lejano, reparte por Voronoi con KD-tree y reconstruye
  cada región con marching cubes. Solo numpy, scipy, scikit-image y trimesh, que
  ya eran dependencias.
- **Adaptadores fuera del núcleo** (`tools/fracture_adapters.py`). Houdini pasa a
  ser un adaptador que envuelve el script existente **sin reescribirlo**.
  Blender queda como hueco declarado: `available()` responde `False` y el
  resolutor pasa al siguiente, así que existir no rompe nada. El día que se
  escriba `tools/blender_fracture.py`, empieza a funcionar sin tocar nada más.
- **CLI** `tools/fracture.py`, con `--provider`, `--prefer` y `--list`.

**Qué se verificó, ejecutando:**

- 25 piezas del templo generado, vóxel 0,35: **25/25 estancas, 25/25 de una sola
  componente, 3,8 s** (`tools/score_bits.py`: 100% imprimibles).
- **Determinismo**: dos ejecuciones con la misma semilla → 25 STL idénticos byte
  a byte. Semilla distinta → composición distinta.
- **153 tests OK** (25 nuevos), `compileall` limpio, Ruff limpio, gate VERDE.

**Dos cosas que se midieron y cambiaron la implementación** (las dos son
resultado de ejecutar, no de razonar):

1. `SURFACE_BIAS`. Voxelizar es conservador y engorda el sólido. Corregir medio
   vóxel baja la relación de volumen piezas/original de 1,493 / 1,273 / 1,118 a
   1,297 / 1,180 / 1,067 (vóxel 0,7 / 0,35 / 0,2), sin bajar nunca de 1.
   Quedarse corto habría sido peor que pasarse: adelgazar paredes finas es lo
   que rompe una pieza al imprimir.
2. Un intento propio que salió mal. Condicioné el cierre morfológico a que la
   fuente ya fuera estanca, con el argumento de que solo hace falta para soldar
   sopa de superficies. Medido, era peor: la relación caía de 1,118 a **0,839**
   a vóxel 0,2, porque las paredes finas se perforan al voxelizar y los trozos
   sueltos se descartan. Lo que parecía fidelidad era pérdida de material.
   Revertido, y el motivo queda escrito en el código para que no se repita.

**Un agujero que se tapó de paso.** Las reglas de capa de
`tests/test_core_layering.py` solo miraban ficheros sueltos del núcleo, así que
el paquete `fracture/` habría entrado **sin que ninguna regla le aplicara**.
Ahora cubren subpaquetes y, sobre todo, fallan si un módulo nuevo no declara
capa: el fallo no era la regla, era que se podía añadir código fuera de su
alcance sin que nadie lo notara.

**Qué queda pendiente:**

1. **`tools/blender_fracture.py`**: es el hueco declarado. Escribirlo es la
   opción recomendada de R-01, y ahora cuesta un fichero.
2. **Comparar proveedores sobre el mismo modelo** cuando haya una máquina con
   Houdini: mismo `seed`, mismo número de piezas, `score_bits.py` a los dos. El
   contrato ya hace que la comparación sea justa.
3. **ROADMAP 4.3** (análisis de imprimibilidad) sigue activo y no depende de
   esto.

**Lo que no se ha tocado, a propósito:** los riesgos. R-01, R-13 y R-14 siguen
como estaban. Lo único que cambia es que ahora existe una salida que no depende
de Houdini, así que la decisión del usuario deja de estar bloqueada por el
código.

---

## Traspaso — 2026-08-08 (decisión de producto y tres riesgos de licencia)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Decisión del usuario:** Cartographia es para uso propio, **venta de catálogo
de bits online** y, en el futuro, **venta del programa**. Las dos preguntas que
bloqueaban el charter quedan cerradas (ADR-0012).

**Consecuencia inmediata, y no es buena:** tres riesgos latentes pasan a activos
y **se apilan sobre las mismas 25 piezas del templo**, que son el activo más
avanzado del proyecto.

- **R-01** — se generaron con Houdini **Apprentice**, licencia **no comercial**.
- **R-13** (nuevo) — el modelo fuente tiene licencia **sin verificar**;
  `assets/masters/_source/README.md` dice "licencias variables de paquetes
  free/comerciales". Los bits son obra derivada. **Independiente de R-01**:
  resolver uno no resuelve el otro.
- **R-14** (nuevo) — el repositorio **no tiene `LICENSE`** ni lo declara en
  `pyproject.toml`, y no atribuye dependencias.

Ninguno lo detecta una prueba técnica. Los tres se documentan con **opciones y
contrapartidas**, no con una recomendación única: son decisiones del usuario.

**Segunda aclaración del usuario:** no tiene impresora y no la tendrá pronto —
por eso construye la infraestructura ahora. R-02 se reclasifica de descuido a
**restricción declarada**: "imprime una pieza" deja de ser mitigación válida.

**Qué cambió:**
- `docs/PRODUCT_CHARTER.md` §4 y §5 pasan a DECIDIDO; queda una sola sección
  pendiente (la definición de "terminado", que es una propuesta a aceptar).
- `docs/RISKS.md`: R-01 y R-02 revisados, R-13 y R-14 nuevos.
- ROADMAP: **Fase 8 nueva — Licencias y procedencia**, que bloquea la venta pero
  no el desarrollo. Fase 4 marcada 🔒 y nueva tarea **4.3 activa**: análisis de
  imprimibilidad sobre la malla como sustituto declarado de imprimir.
- `tests/test_planning_docs.py`: el test exigía la palabra literal "Mitigación",
  lo que obligaba a fingir una respuesta única donde solo hay opciones. Ahora
  acepta mitigación, opciones o recomendación — sin dejar de exigir que el
  riesgo declare qué se hace.

**Qué se verificó:** 128 tests OK, gate VERDE, Ruff limpio.

**Qué queda pendiente:**
1. **8.1 — decidir sobre Houdini**: Indie (comercial por debajo de ~100 000 USD
   de ingresos brutos anuales), Core (sin límite, ~4 500 USD/año) o **mover la
   fractura a Blender** (gratis, GPL, sin restricción sobre lo que produce, ya
   integrado aquí). Verificar términos vigentes en SideFX antes de comprar.
2. **8.2 y 8.3** — licencia del modelo fuente, y licencia del propio software.
3. **4.3 — análisis de imprimibilidad**, la tarea activa de Claude.

---

## Traspaso — 2026-08-08 (contrato de la pizarra y compensaciones)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Decisión del usuario** tras explorar ocho patrones multiagente: mantener el
híbrido actual y cerrar los tres huecos, empezando por el contrato de la pizarra.

**Hallazgo de diseño:** los huecos 1 y 3 —saber quién tiene una tarea, y
detectar a un agente caído— **son el mismo mecanismo**. Un permiso con caducidad
resuelve los dos. Por eso se eligió permiso y no candado: un candado que no
caduca convierte cualquier agente caído en un bloqueo eterno.

**Qué cambió:**
- `tools/task_claim.py` — tomar, renovar, liberar y cosechar permisos. TTL de
  tres horas. `--reap` devuelve a la cola lo que quedó abandonado.
- `tools/agent_compensate.py` — detecta permisos caducados, worktrees sin
  directorio, ramas fusionadas y ramas estancadas, con el comando que compensa
  cada caso. **Detecta, no ejecuta.**
- `tests/test_task_claim.py` — 16 tests.
- ADR-0011 y sección nueva en `docs/MULTI_AGENT_AUTOMATION.md`.

**Qué se verificó (y cómo) — ejecutado:**
- Ciclo completo real: tomar `roadmap-5.3` como `sol-5.6` → aparece en
  `--status` → `claude-devsecops` intenta tomarla y **es rechazado con código 2**
  → liberar.
- **128 tests OK**, gate VERDE, Ruff limpio.
- **Defecto propio, encontrado ejecutando:** la primera versión del detector
  proponía borrar *la rama actual*, porque una rama recién creada no tiene
  commits propios y git la da por fusionada. Corregido, con test de regresión.

**Qué queda pendiente:**
1. Que Sol adopte el ciclo: tomar la tarea antes de empezar, renovar si tarda
   más de tres horas, liberar al cerrar.
2. Sigue sin decidir el hueco de topología más profundo: si algún día hay
   exclusión entre máquinas distintas, los permisos habría que versionarlos y
   dejar que git arbitre la carrera.
3. Las dos preguntas del charter siguen abiertas: **para quién** es Cartographia
   y **modelo de negocio** (riesgo R-01, Houdini Apprentice no comercial).

---

## Traspaso — 2026-08-07 (capa de planificación: producto, C4, decisiones, riesgos)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Petición del usuario:** falta la planificación que hacen las empresas antes de
la parte técnica. Ordenar el repositorio con arquitectura C4, definir producto,
y basarse en buenas prácticas de desarrollo sostenible, escalable y seguro.

**Hallazgo de partida:** el repositorio tenía 42 documentos y **ninguna
descripción de arquitectura**. Tampoco registro de decisiones ni de riesgos. Se
buscó C4 en todo el repo y no había ni una mención: si Codex lo estableció, fue
en un chat que nunca llegó aquí.

**Qué se añadió:**
- `docs/PRODUCT_CHARTER.md` — qué es, qué no es, atributos de calidad
  priorizados y propuesta de MVP-1. Con `[DECIDIDO]` / `[PENDIENTE]` marcados:
  las preguntas de negocio se dejan abiertas con opciones, no inventadas.
- `docs/ARCHITECTURE.md` — C4 niveles 1–3 en Mermaid.
- `docs/adr/` — plantilla, índice y nueve ADR de decisiones ya tomadas.
- `docs/RISKS.md` — diez riesgos abiertos, tres cerrados.
- `docs/README.md` — índice con orden de lectura y regla de mantenimiento.
- `tests/test_planning_docs.py` — 9 invariantes.

**Qué se verificó (y cómo):**
- **108 tests OK** (9 nuevos), gate VERDE, Ruff limpio.
- La regla arquitectónica número uno se comprueba contra el código: ningún
  fichero de `src/` importa `bpy`, `hou` ni `unreal`.
- Los tests fallan si un ADR pierde una sección, si se repite un número, si el
  índice se queda incompleto o si un riesgo abierto se queda sin dueño.

**Corrección registrada:** `/inicio` y `/cierre` son disparadores de **Codex**,
no comandos de Claude Code. Anotado en `CLAUDE.md`.

**Qué queda pendiente — dos decisiones del usuario que bloquean lo demás:**
1. **Para quién es Cartographia** (§4 del charter): uso propio, producto
   distribuible o generación de catálogos para vender. El ROADMAP 5.4 y 7.6
   (paquete Windows, firma, distribución) solo tienen sentido en las dos
   últimas.
2. **Modelo de negocio y licencia** (§5): si se vende algo, **Houdini Apprentice
   es licencia no comercial** y los 25 bits del templo se generaron con ella.
   Riesgo R-01, el más grave del registro.

**Y una recomendación técnica que no depende de esas decisiones:** imprimir una
pieza (riesgo R-02). Cero piezas impresas hasta hoy; todo el juicio de calidad
es sobre pantalla y el producto es un objeto físico.

---

## Traspaso — 2026-08-07 (benchmark de agentes, revisión 2)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Petición del usuario:** revisar el benchmark que decide los roles, hacerlo más
exigente tomando ejemplos de benchmarks reales, y registrar que Grok —integrado
headless en Codex para DevSecOps— pasa a otro papel, porque ese rol lo ocupa
Claude.

**El defecto de fondo, y lo delataban nuestros propios datos:** la revisión 1
asignaba roles con **n=1**. "B → Sol" y "C → Opus" se fijaron con una sola
muestra cada uno, mientras `docs/MODEL_ROLES.md` pedía n≥3 en su propio texto.
Una regla que nada hace cumplir no es una regla.

**Qué cambió:**
- `tools/benchmark_score.py`: umbrales ejecutables. Emite `[RETENER]` con los
  bloqueos concretos y no hay forma de fijar un rol por debajo del umbral.
- `tools/duels/seed_audit_fixture.py`: fixture nuevo por duelo, clave aparte,
  catálogo de 12 defectos. Resuelve la contaminación de la categoría C.
- `docs/AI_MODEL_BENCHMARK.md` revisión 2: umbrales, rúbrica de 5 ejes para D/I,
  formato de resultados, penalización de falsos positivos y una sección honesta
  de lo que el benchmark **no** hace.
- `benchmarks/results/`: los duelos históricos recodificados como evidencia.
- Grok registrado como `grok-headless` y reasignado a **revisor independiente**.

**De dónde sale cada endurecimiento** (práctica externa, no intuición):
Terminal-Bench ejecuta cada combinación ≥5 veces para controlar varianza;
SWE-Bench Verified quedó contaminado y OpenAI recomendó SWE-Bench Pro, y
SWE-rebench automatiza evaluación descontaminada; CyberSOCEval señala que ningún
benchmark previo reportaba tasa de falsos positivos, "la métrica que determina la
usabilidad real"; Terminal-Bench añadió contabilidad de tokens y coste, y valida
su juez LLM contra 120 trazas humanas. Fuentes citadas en el documento.

**Qué se verificó (y cómo) — ejecutado:**
- El puntuador pasado por el histórico **retiene A, B y C**: es el
  comportamiento correcto y la razón de la revisión.
- Generador de fixtures: determinista con la misma semilla, distinto con otra
  (semillas 4711 y 99 comparten 3 defectos de 7), y el módulo generado compila.
- **99 tests OK** (24 nuevos), gate VERDE, Ruff limpio.
- Contrato de `grok-headless` en categoría I: `standby_pending`, `can_execute`
  false, cero comandos — correcto mientras no se comprueben sus herramientas.

**Qué queda pendiente:**
1. **Comprobar qué le expone Codex a Grok** (repo, shell, git, ¿puede correr el
   gate?) con evidencia ejecutada, y pasarlo de `standby` a `online`. Sin eso no
   puede puntuar en un duelo ni cerrar tareas.
2. **Primer duelo de categoría I: Claude frente a Grok.** Es lo que decidirá con
   datos si el rol DevSecOps sigue en Claude. Hasta entonces, Claude lo ejerce por
   decisión operativa, no por evidencia suficiente, y así queda escrito.
3. **Cruce externo de Grok** sobre los cambios de permisos del 2026-08-07: es el
   primer trabajo donde aporta lo que ni Sol ni Claude pueden dar solos.
4. Sobre multiagente y automatización desde GitHub: es la Fase 7.4 y sigue
   pendiente. Este benchmark mide agentes de uno en uno; no mide coordinación.

---

## Traspaso — 2026-08-07 (cierre: PR #1 fusionado y trampa de protección documentada)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué pasó:** el PR #1 quedó bloqueado con `gate` y `security` en verde, sin
reviews, sin hilos sin resolver y con la base al día. El intento de fusión por
API devolvía *"At least 1 approving review is required by reviewers with write
access."* La causa: **una regla clásica de protección de rama** en Settings →
Branches, independiente del ruleset que sí se había ajustado. El usuario la
localizó y quitó el requisito; el PR se fusionó (squash, `main` = `2b33e14`).

**Qué cambió en este PR:**
- `docs/MULTI_AGENT_AUTOMATION.md`, `docs/CI_SECURITY.md` y `AGENTS.md`
  documentan los dos sistemas de protección, el síntoma que delata el problema y
  la recomendación de conservar solo el ruleset.
- Se deja escrito que el **auto-merge se arma por PR**, no por repositorio.

**Qué se verificó (y cómo) — ejecutado:**
- PR #1 `merged: true`, `main` = `2b33e14`. **Diff entre la rama fusionada y
  `main`: vacío** — el squash no perdió nada.
- CI de `main` sobre `2b33e14`: **los dos jobs en verde**, con los tres pasos de
  seguridad (Ruff, `pip-audit`, Gitleaks) correctos.
- Gate local sobre `main` fusionada: **VERDE**, 75 tests.
- Vigilancia del PR cerrada y chequeo periódico eliminado.

**Qué queda pendiente:**
1. **Usuario:** borrar la regla clásica de `main` en Settings → Branches y dejar
   solo el ruleset. Mientras coexistan, un ajuste del ruleset puede quedar
   anulado en silencio.
2. Cruce externo de Sol sobre los cambios de permisos del 2026-08-07 (fue Claude
   modificando el rol de Claude).
3. Siguiente tarea de la cola: **5.3 Studio MVP**, dueño Sol.

---

## Traspaso — 2026-08-07 (la CI pasa a ser el único gate de fusión)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Decisión del usuario:** la fusión depende solo de `gate` y `security`. Sin
requisito de revisión, con auto-merge: los PR entran automáticamente al ponerse
verde la CI. Claude había recomendado conservar la revisión obligatoria en las
rutas sensibles; el usuario decidió lo contrario conociendo el análisis, y queda
así registrado.

**Por qué el esquema de dos niveles no servía:** comprobado en la interfaz que
GitHub deshabilita "Approve" en tus propios PR. Como todos los PR del repo
—también los de Sol— salen de `gonlinnocturno`, el requisito no aportaba una
segunda lectura: solo obligaba a un bypass de administrador cada vez.

**Qué cambió:**
- Política reescrita en `docs/MULTI_AGENT_AUTOMATION.md`, con tabla de qué se
  pierde y qué lo compensa. Puntero actualizado en `AGENTS.md`.
- `tests/test_ci_workflow_integrity.py` (nuevo, 6 tests): degradar la CI rompe
  la CI — jobs presentes, permisos de solo lectura, actions fijadas a SHA,
  `--require-hashes`, escáneres cableados.
- `tests/test_devsecops_assignment.py`: invariantes nuevos del deny-list de
  secretos y de `.gitignore`; CODEOWNERS pasa a declaración de propiedad.
- `docs/CI_SECURITY.md` ya exigía que ambos jobs fueran obligatorios.

**Qué se verificó (y cómo):**
- Suite completa y gate: ver cierre. `tests/test_devsecops_assignment.py` 12/12,
  `tests/test_ci_workflow_integrity.py` 6/6.
- Un test propio falló al principio por una coincidencia literal frágil ante el
  ajuste de línea del Markdown; corregido normalizando espacios, no relajando la
  comprobación.

**Lo que se pierde, dicho sin adornos:** nadie ve necesariamente el diff antes de
que entre. Los cambios en `.claude/agents/`, `.github/`, los locks y los
contratos `AGENTS.md`/`CLAUDE.md` pueden fusionarse sin lectura humana previa.
Eso no se recupera con automatización. Lo que sí se hizo fue convertir en fallo
de CI cada degradación concreta que preocupaba.

**Regla que se deriva, y que Sol debe respetar:** al añadir un control de
seguridad, añadir su test en el mismo cambio.

**Qué queda pendiente:**
1. **Usuario, en GitHub:** desactivar "Require review from Code Owners" en el
   ruleset de `main`. Es el único ajuste que falta; al guardarlo, el auto-merge
   del PR #1 dispara solo.
2. Al llegar 7.4, con una cuenta máquina distinta del autor, conviene reabrir
   esta decisión: será la primera vez que un segundo par de ojos sea viable.
3. Sigue pendiente el cruce externo de Sol sobre los cambios de permisos de hoy.

---

## Traspaso — 2026-08-07 (hallazgo: `security` no era check obligatorio)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Qué cambió:**
- **Hallazgo en 7.2, corregido el mismo día.** El usuario aportó una captura del ruleset de
  `main` y en "Status checks that are required" solo figura `gate`. El job
  `security` (Ruff, `pip-audit --strict`, Gitleaks) se ejecuta pero **no
  bloquea**: hoy un PR con un secreto filtrado o una dependencia vulnerable se
  puede fusionar. Es exactamente el riesgo que 7.2 existía para cerrar. El
  usuario añadió `security` al ruleset al leer el hallazgo, así que 7.2 queda
  cerrada con los dos jobs bloqueando.
- **Corrección de mi propio veredicto** en `docs/CROSS_REVIEW_2026-08-07.md`:
  verifiqué el contenido del workflow pero no si el ruleset lo exige, y no
  declaré ese límite. El error no fue la comprobación, fue no marcarla como
  parcial.
- `docs/CI_SECURITY.md`: exige que ambos jobs sean checks obligatorios y avisa
  de que renombrar un job deja de bloquear en silencio.

**Qué se verificó (y cómo):**
- Estado del ruleset leído de la captura y registrado en tabla en el informe de
  cruce: aprobaciones 0, CODEOWNERS activo, solo `gate` obligatorio, ramas al
  día, resolución de conversaciones activa, force push bloqueado, merge por
  squash/rebase.
- **Queda cerrada la duda que el informe dejaba abierta:** 0 aprobaciones y
  "Require review from Code Owners" conviven. Comprobado sobre el PR #1, que
  toca `.claude/`, `.github/` y `tools/model_behavior.py` y sigue en `blocked`
  esperando aprobación humana mientras un PR de solo `docs/` se fusionaría solo.
- Auto-merge armado por API en el PR #1 (squash) tras activarlo el usuario.

**Qué queda pendiente:**
1. ~~Añadir `security` como check obligatorio~~ — **hecho por el usuario el
   mismo día**; los dos jobs bloquean ya y 7.2 queda cerrada.
2. **Usuario:** aprobar el PR #1 (es nivel 2 por tocar `.claude/` y `.github/`);
   el auto-merge ya está armado y dispara solo tras la aprobación.
3. Sigue pendiente el cruce externo de Sol sobre el cambio de permisos del
   2026-08-07 (Claude modificando el rol de Claude).

---

## Traspaso — 2026-08-07 (política de aprobación por niveles de riesgo)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Contexto:** el PR #1 tenía la CI en verde y seguía bloqueado por "at least 1
approving review". El usuario pidió automatizar la aprobación asignándosela al
agente DevSecOps. Eso no se hizo, por dos motivos verificados: GitHub no permite
que el autor apruebe su propio PR (y **todos** los PR #1–#7 están creados por
`gonlinnocturno`, también los de Sol, así que Sol tampoco tiene identidad
propia), y dar aprobación al auditor colapsaría autor y aprobador — la regla 5
de `MULTI_AGENT_AUTOMATION.md` y el caso exacto que motivó CODEOWNERS.

**Qué cambió:**
- Política de aprobación por niveles registrada en
  `docs/MULTI_AGENT_AUTOMATION.md`, con puntero en `AGENTS.md` para Sol.
  Nivel 1: CI como único gate, sin aprobación. Nivel 2: además CODEOWNERS.
- `tests/test_devsecops_assignment.py`: dos tests nuevos que hacen la política
  verificable — toda ruta de nivel 2 debe estar en `.github/CODEOWNERS`, y la
  política debe documentar sus prerrequisitos de GitHub.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- Intento real de armar auto-merge vía API: **rechazado**, "Auto-merge is not
  enabled for this repository". Es un ajuste de repositorio, no de la política.
- `tests/test_devsecops_assignment.py`: **10/10**. Suite completa y gate: ver
  cierre de sesión.
- Estado del PR #1 en el momento del cambio: CI verde en `78abe05` (`gate` y
  `security`), sin comentarios de revisión, sin conflictos, `mergeable_state:
  blocked` solo por la aprobación.

**Qué queda pendiente — tres ajustes en GitHub, fuera del repo. Mientras falten,
la política está documentada pero NO vigente:**
1. Settings → General → Pull Requests → **Allow auto-merge**.
2. Settings → Rules, ruleset de `main`: **aprobaciones requeridas a 0**,
   conservando `gate` y `security` como checks obligatorios.
3. Mismo ruleset: **"Require review from Code Owners"** activado, para que el
   nivel 2 siga pidiendo aprobación.

Y una comprobación que no se da por hecha: **un PR de prueba** que confirme que
0 aprobaciones globales y el requisito de CODEOWNERS conviven — que un PR sobre
`.claude/` siga exigiendo aprobación y uno sobre `docs/` se fusione solo.

---

## Traspaso — 2026-08-07 (rol DevSecOps asignado a Claude + endurecimiento)

**De / A:** Opus (Claude Code en la nube) → usuario / Sol

**Decisión del usuario:** el rol DevSecOps del proyecto se asigna a **Claude**
(`claude-devsecops`), no a Grok. Base registrada en
`docs/MULTI_AGENT_AUTOMATION.md`: es la única categoría con ventaja medida para
Claude en el ledger (C, n≈3), la superficie ya existe confinada, y la regla de
privacidad del registro desaconseja mandar workflows, permisos y secretos a una
API cloud cerrada. Grok sigue `candidate` con cero filas de evidencia.

**Qué es NUEVO en este cambio** (7.1 ya había creado la categoría I y el
subagente el 2026-08-03 — esto no lo repite):
- Estado `online_readonly` y rol `devsecops_guardian_readonly` acotado a la
  categoría I, con nombre distinto del `devsecops_guardian` ejecutable para no
  colisionar en el ledger. Contrato de salida propio para categoría I sin
  ejecución.
- Perfil `claude-devsecops` en `MODEL_REGISTRY` (código) y en el documento.
- Declaración máquina-legible `standing_roles` en `.agents/tasks/queue.json`.
- Mención en `AGENTS.md`, que **no citaba al guardián en absoluto** — era el
  hueco real de detección para Codex.
- `tests/test_devsecops_assignment.py`: 8 invariantes de permisos.

**Qué significa "autónomo" aquí:** arranca por su cuenta y emite la auditoría
completa. **No** es autonomía de escritura: sigue sin `Bash`, sin `Write/Edit`,
sin fusionar y sin desplegar. Ampliar eso sería relajar un control y rompería la
regla 5 de `MULTI_AGENT_AUTOMATION.md` (nadie es autor, aprobador y desplegador
a la vez). El guardián lo confirmó por escrito al auditar su propio nombramiento.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- Se invocó al guardián **antes** de tocar nada, como exige `CLAUDE.md` para
  cambios de permisos. Su auditoría avaló el enfoque y dio 4 hallazgos; 2 ya
  estaban cubiertos en el diseño y 2 se cerraron en este mismo cambio.
- `.gitignore`: `git check-ignore -v .env` → ignorado; el señuelo no aparece en
  `git status`. Señuelo borrado después.
- `permissions.deny`: intento real de leer un `.env` señuelo → *"File is in a
  directory that is denied by your permission settings"*. Una orden de shell que
  lo referenciaba también quedó denegada.
- Gate `session_check.py --geometry`: **VERDE**. **65 tests OK**. Ruff con la
  selección de la CI: limpio.
- Contrato generado para `claude-devsecops` en categoría I: `can_execute=false`,
  cero comandos, `verification_required=true` — coherente con no tener shell.

**Qué queda pendiente:**
1. **Cruce externo de ESTE cambio, para Sol.** Es un cambio de permisos de
   agentes hecho por Claude sobre el rol de Claude: recursivo. `WORKFLOW_IA.md`
   pide para este caso "guardián audita + implementador corrige + otra IA
   verifica". Sol debe reverificarlo antes de la aprobación humana.
2. **Acción del usuario en GitHub:** `CODEOWNERS` solo surte efecto si el ruleset
   de `main` activa "Require review from Code Owners" (Settings → Rules). Sin
   eso, el archivo es documentación, no control.
3. Sigue pendiente y **no** resuelto: CodeQL, Dependabot y secret scanning
   remoto.
4. La siguiente tarea de la cola sigue siendo **5.3** (Studio MVP, dueño Sol).

---

## Traspaso — 2026-08-07 (cruce externo de la campaña técnica + merge de la auditoría)

**De / A:** Opus (Claude Code en la nube, `opus-5-cloud`) → usuario / Sol

**Qué cambió:**
- **Merge de `origin/main` (campaña técnica) con la rama de auditoría del
  26/07**, que main nunca incorporó. En `tools/model_behavior.py` se toma la
  versión nueva de Sol y se re-aplican las 4 correcciones que main había
  perdido: lista de permitidos en `_can_execute` (la lista de excluidos de main
  dejaba pasar `candidate` y reabría el defecto de perfiles que ordenan
  ejecutar sin comandos), normalización simétrica de ids, error limpio de CLI
  (código 2) y rama de `_allowed_scope` alcanzable. Perfil renombrado
  `opus-cloud` → `opus-5-cloud`. Los hallazgos artísticos del 26/07 se
  renumeran en el ROADMAP (2.8 ruido, 2.9 semilla, ⏸ tras la campaña).
- **Revisión cruzada externa de 7.2 / 7.3 / 5.1 / 5.2** (estaban "cruce externo
  pendiente"): informe completo en `docs/CROSS_REVIEW_2026-08-07.md`; el
  ROADMAP refleja los veredictos.
- **Defecto real corregido en 5.2** (`orchestrator/workers/contracts.py`): el
  timeout mataba solo al hijo directo — un nieto (el caso real de un worker
  DCC) sobrevivía. Demostrado ejecutando antes de tocar nada. Corrección:
  `start_new_session` + `os.killpg` en POSIX, `taskkill /T /F` en Windows;
  regresión `test_timeout_kills_the_whole_process_tree`.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- Suite fusionada completa: **57 tests OK** (42 de main + 14 de la auditoría
  + 1 regresión nueva). Gate `session_check.py --geometry`: VERDE.
- 7.2: Ruff 0.12.7 con la selección de la CI → `All checks passed!`;
  `pip check` limpio; SHA de actions, permisos y locks con hashes revisados.
  pip-audit/Gitleaks quedan a cargo de la CI (no se finge su ejecución local).
- 7.3: launcher ejecutado contra la cola real → selecciona `roadmap-5.3`,
  no crea nada sin `--create-worktree`. Observación: resuelve la base contra
  el `main` local sin avisar si está por detrás de `origin/main`.
- 5.1: ejercicio directo del `JobStore` — recuperación tras reinicio
  (`running`→`queued`, `cancelling`→`cancelled`), límite de reintentos y doble
  `claim` correctos. Dos notas de endurecimiento en el informe.

**Qué queda pendiente:**
1. **5.3 Studio MVP** (dueño Sol, `ready_to_start` confirmado por el launcher)
   sigue siendo la siguiente tarea única de la cola.
2. Esta rama (`claude/feedback-9wksol`) contiene el merge + correcciones y
   necesita PR hacia `main` protegida — el usuario decide cuándo.
3. Sugerencias para Sol registradas en el informe: frescura de base en
   `phase_start`, `claim` atómico y transición a sí mismo en `store.py`.

---

## Traspaso - 2026-08-05 (ROADMAP 5.2: contratos de workers DCC)

**De / A:** Sol (Codex) -> usuario / Claude Code o Kimi cuando se activen

**Que cambio:**
- `orchestrator/workers/contracts.py` define capacidades y `run_isolated_process`
  con timeout duro, resultado auditable y process group en Windows.
- Blender adopta el contrato y reporta timeout sin fingir exito; Unreal expone
  capacidades de su frontera Remote Control sin probar red por defecto.
- No se ejecutaron Blender/Houdini/Unreal ni se tocaron assets; las pruebas usan
  procesos Python controlados. La cola deja 5.3 como `ready`.

**Que se verifico:**
- Suite completa: `Ran 42 tests in 3.003s - OK`.
- Contratos/timeout: 4/4 tests en 0.089 s; Ruff especifico: `All checks passed!`.
- compileall del orquestador y `git diff --check`: OK.

**Que queda pendiente:** PR/CI de 5.2 y revision cruzada externa; Claude Code y
Kimi siguen en `standby`.

**Siguiente tarea unica:** ROADMAP 5.3, Studio MVP tecnico de recetas,
cola/historial, visor y comparacion.

---

## Traspaso - 2026-08-05 (ROADMAP 5.1: backend persistente)

**De / A:** Sol (Codex) -> usuario / Claude Code o Kimi cuando se activen

**Que cambio:**
- SQLite/WAL persistente en `orchestrator/store.py`, con eventos, intentos y
  transiciones `queued`, `running`, `cancelling`, `retrying`, `succeeded`,
  `failed` y `cancelled`.
- `orchestrator/app.py` recupera trabajos tras reinicio y expone cancelacion
  cooperativa y reintento limitado sin modificar los workers DCC.
- La cola `.agents/tasks/` deja 7.3 y 5.1 cerradas tecnicamente y prepara 5.2
  como siguiente tarea `ready`.

**Que se verifico:**
- Suite completa: `Ran 38 tests in 2.921s - OK`.
- Store: 7/7 tests en 0.173 s; API/backend: 2/2 en 1.138 s.
- Ruff especifico y compileall del orquestador: OK; `git diff --check`: OK.

**Que queda pendiente:** PR/CI de 5.1 y revision cruzada externa; Claude Code y
Kimi siguen en `standby`.

**Siguiente tarea unica:** ROADMAP 5.2, workers DCC con capacidades, timeouts,
aislamiento y contratos verificables.

---

## Traspaso — 2026-08-05 (ROADMAP 7.3: aislamiento y arranque máquina-legible)

**De / A:** Sol (Codex) → usuario / Claude Code o Kimi cuando se activen

**Qué cambió:**
- Se cierra técnicamente 7.3 con `.agents/tasks/roadmap-7.3.json` y
  `.agents/tasks/queue.json`, que declaran alcance, dueño, jueces, artefactos,
  worktree y estado.
- `tools/task_manifest.py` valida manifiestos JSON sin dependencias externas y
  `tools/phase_start.py` selecciona la primera tarea `ready`, informa el plan y
  puede crear explícitamente una rama/worktree con `git worktree add -b`.
- El launcher no invoca proveedores externos. Claude Code/Opus y Kimi quedan en
  `standby` hasta que el usuario los lance y se comprueben superficie, versión,
  permisos y juez. `tools/model_behavior.py` ya no les asigna comandos de inicio
  ni capacidad de ejecución mientras estén en standby.
- El handoff y el protocolo `/inicio` apuntan a 7.3; el cambio local del usuario
  en `docs/PROMPT_SSD_PC_NUEVO.md` permanece fuera de esta rama.

**Qué se verificó (y cómo):**
- El primer intento de push encontró una incompatibilidad real del hook con
  worktrees: no encontraba `.venv` y la suite no veía `src/`. El hook ahora
  inyecta `PYTHONPATH=src` para ejecutar la misma suite desde un worktree sin
  copiar el entorno virtual.
- `.venv\Scripts\python.exe tools/session_check.py --geometry`: **VERDE**;
  compileall OK, 29 tests OK en 2,326 s y 12/12 muestras con
  `watertight=True`, `comps=1`.
- Suite completa desde el worktree con `PYTHONPATH=src`:
  `Ran 29 tests in 2.197s — OK`.
- Prueba específica del manifiesto: 6/6 OK en 0,008 s; comportamiento de
  modelos: 11/11 OK en 0,073 s.
- Launcher ejecutado desde el checkout principal: base
  `aa999c657183fa8ee34d6340c31f64c1eb26030b`, rama declarada existente y
  worktree `C:\Users\jade_\Documents\Empresa\cartographia_worktrees\roadmap-7-3`
  detectado sin crear duplicados.
- `git diff --check`: sin errores; solo avisos normales de conversión LF/CRLF.

**Qué queda pendiente:**
- Publicar la rama, esperar CI y fusionar el PR según `protect-main`.
- La revisión cruzada por Claude/Kimi queda pendiente porque ambos están en
  standby; no se presenta como ejecutada.

**Siguiente tarea única:** ROADMAP 5.1 — persistencia, estados,
cancelación/reintentos y tests del backend; Sol puede preparar el worktree y
Claude/Kimi siguen como revisores standby hasta su activación.

---

## Traspaso — 2026-08-05 (ROADMAP 7.2: CI mínima segura)

**De / A:** Sol (Codex) → usuario / Opus o Claude Code para verificación cruzada

**Qué cambió:**
- Se implementa la fase 7.2 en la rama `codex/roadmap-7-2-ci-secure`.
- `.github/workflows/session-check.yml` declara `contents: read` y
  `pull-requests: read`, cancela jobs
  obsoletos, limita su duración y fija checkout, setup-python y Gitleaks a SHA.
- Se añaden `requirements.in`, `requirements-ci.in`, `requirements.lock` y
  `requirements-ci.lock`, todos generados con hashes; `docs/CI_SECURITY.md`
  documenta la regeneración y el modelo de permisos.
- El job de seguridad ejecuta Ruff, `pip-audit --strict` y Gitleaks. No se tocaron
  `src/`, geometría, recetas, adaptadores DCC ni assets.

**Qué se verificó (y cómo):**
- `git pull --rebase origin main` no pudo ejecutarse porque había un cambio local
  no commiteado del usuario en `docs/PROMPT_SSD_PC_NUEVO.md`; no se modificó.
- `tools/session_check.py --geometry`: VERDE; compileall OK, 22 tests OK en
  2,258 s y 12/12 muestras `watertight=True`, una componente.
- Instalación hash-only de ambos locks: OK; `pip check`: sin dependencias rotas.
- Ruff `--select E9,F63,F7,F82 src tools tests`: `All checks passed!`.
- `pip-audit --strict -r requirements.lock`: `No known vulnerabilities found`.
- El PC nuevo queda con i5-14400F, 32 GB DDR4-3200, RTX 5070, SSD saludable,
  Secure Boot activo y 0 errores PnP; Windows sigue pendiente de activación
  (`Retail`, último fragmento `CR4C6`) y la placa no tiene Bluetooth integrado.

**Qué queda pendiente:**
- Verificación cruzada de Opus/Claude Code y ejecución de los dos jobs en GitHub
  tras publicar la rama; después se puede abrir/usar PR sin bypass de `main`.
- Activar Windows desde la interfaz con la clave ya copiada, si el usuario lo
  decide; añadir un adaptador Bluetooth USB si lo necesita.
- Siguiente tarea única del ROADMAP: 7.3, aislamiento de ramas/worktrees y
  manifiesto máquina-legible por tarea.

---

## Traspaso — 2026-08-04 (campaña técnica preparada para el PC nuevo)

**De / A:** Codex → usuario / primera sesión en el PC nuevo

**Qué cambió:**
- El ROADMAP pasa temporalmente a modo de estabilización técnica: 7.2, 7.3,
  backend/Studio, multiagentes y release simulado preceden a 2.2.
- Fase 5 se amplía a backend persistente, workers DCC aislados, Studio MVP y
  paquete Windows; la firma real pasa a 7.6 y sigue bloqueada.
- Se añaden dos prompts canónicos: `docs/PROMPT_SSD_PC_NUEVO.md` y la versión
  actualizada de `docs/PROMPT_NUEVO_PC_CLAUDE.md`.

**Qué se verificó (y cómo):**
- `.venv\Scripts\python.exe tools\session_check.py --geometry`: VERDE;
  compilación correcta, 22 tests `OK` en 4,873 s y 12/12 muestras watertight
  y de una componente.
- `git diff --check`: sin errores; solo avisos locales LF/CRLF.
- No se modificaron núcleo, geometría, recetas, tests ni adaptadores DCC.

**Qué queda pendiente:**
- Una sola acción humana: esperar al PC nuevo y ejecutar primero el prompt SSD;
  solo con Windows estable, ejecutar el prompt Claude y comenzar ROADMAP 7.2.

---

## Traspaso — 2026-08-04 (orden ejecutivo y `main` protegida)

**De / A:** Codex → usuario / primera sesión Claude Code en el PC nuevo

**Qué cambió:**
- Se fija al principio del ROADMAP una única cola de ejecución: 7.2 es el
  cierre corto de infraestructura y después se vuelve a 2.2/2.3, objetivo
  artístico principal.
- El protocolo de cierre se adapta al ruleset activo `protect-main`: rama,
  pull request y CI; queda prohibido el push directo o forzado a `main`.
- Se añade `docs/PROMPT_NUEVO_PC_CLAUDE.md`, autocontenido y listo para pegar.

**Qué se verificó (y cómo):**
- `.venv\Scripts\python.exe tools\session_check.py --geometry`: VERDE;
  compilación correcta, 22 tests `OK` en 8,658 s y 12/12 categorías de muestra
  watertight y de una componente.
- `git diff --check`: sin errores; solo avisos locales de conversión LF/CRLF.
- No se modificaron `src/`, tests, geometría, recetas ni adaptadores DCC.

**Qué queda pendiente:**
- Una sola tarea: en el PC nuevo, Claude Code ejecuta el prompt versionado,
  valida su entorno local y completa ROADMAP 7.2 mediante pull request.

---

## Traspaso — 2026-08-03 (roles multiagente y DevSecOps)

**De / A:** Codex → usuario / futura sesión Opus 5 escritorio

**Qué cambió:**
- Se registra `opus-5-desktop` como arquitecto-integrador DCC y director
  artístico. Permanece `planned` hasta comprobar repo, shell y DCC en el PC.
- Se añade la categoría I y el rol `devsecops_guardian` al generador de
  comportamientos, con tests y documentación actualizada.
- Se crea `.claude/agents/devsecops-guardian.md` sin shell ni escritura y
  `docs/MULTI_AGENT_AUTOMATION.md` con separación autor/auditor/aprobador,
  worktrees y fases de CI/CD segura.
- ROADMAP 7.1 queda cerrado; 7.2 (CI mínima segura) es la siguiente tarea.

**Qué se verificó (y cómo):**
- Arranque: `.venv\Scripts\python.exe tools\session_check.py --geometry`:
  VERDE; 20 tests y 12/12 categorías watertight/de una componente.
- `.venv\Scripts\python.exe -m unittest tests.test_model_behavior -v`:
  10/10 tests OK.
- Los perfiles `opus-5-desktop/D` y `sol-5.6/I` se generaron realmente en
  Markdown; el primero no puede ejecutar y el segundo produce
  `devsecops_guardian` sin despliegue autónomo.
- `git diff --check`: sin errores (solo avisos de conversión LF/CRLF).

**Qué queda pendiente:**
- Una sola tarea: ROADMAP 7.2, endurecer la CI con permisos explícitos,
  dependencias reproducibles y análisis de seguridad compatibles con el repo
  privado; mantener DCC fuera de PR no confiables.

---

## Traspaso — 2026-07-27 (benchmark Meshy 12×2)

**De / A:** Codex → próxima sesión Codex / usuario

**Qué cambió:**
- Se generaron con Meshy 6 dos conceptos para cada una de las doce categorías.
- Se versionan la lámina comparativa, el informe `trimesh` y
  `docs/MESHY_CATEGORY_BENCHMARK.md`; los STL/GLB crudos quedan en `build/`.
- ROADMAP 2.7 queda cerrado como banco artístico. No se tocó `src/` ni DCC y
  ROADMAP 2.2 continúa abierto.

**Qué se verificó (y cómo):**
- API Meshy: 24/24 tareas `SUCCEEDED`; 24 STL, 24 GLB y 24 PNG descargados.
- Los 24 STL se cargaron con `trimesh` usando `process=True`: 616.292
  triángulos, 0/24 watertight, 0/24 de una componente y 5–212 componentes.
- `.venv\Scripts\python.exe tools\session_check.py --geometry`: VERDE;
  compile OK, 20 tests OK y 12/12 muestras base watertight/de una componente.

**Qué queda pendiente:**
- Una sola tarea: seleccionar una candidata Meshy de `temple_ruins`, repararla
  mediante voxelización/unión, escalarla y crear base plana hasta lograr
  watertight + una componente; después decidir si entra como maestra de 2.2.

---

## Traspaso — 2026-07-26 (cierre: Meshy MCP instalado, pendiente de recarga)

**De / A:** Codex → proxima sesion Codex

**Que cambio:**
- Sin cambios funcionales en `src/`, assets ni DCC durante este cierre.
- El usuario instalo el MCP de Meshy mediante `npx add-mcp
  @meshy-ai/meshy-mcp-server`; el instalador termino con `Done!`.
- Esta sesion de Codex todavia no ve las herramientas Meshy como callable; es
  esperable hasta reiniciar/abrir una nueva sesion.

**Que se verifico (y como):**
- `.venv\Scripts\python.exe tools\session_check.py --geometry`: VERDE; compile
  OK, 20 tests OK y 12/12 categorias watertight/de una componente.
- `git status --short --branch`: limpio y sincronizado con `origin/main` antes
  de este traspaso.
- `MESHY_API_KEY` no esta visible en el entorno de esta sesion (`missing`).

**Que queda pendiente:**
- Una sola tarea: abrir nueva sesion Codex, ejecutar `/inicio`, confirmar que
  `MESHY_API_KEY` esta configurada y comprobar si Meshy MCP aparece como
  herramienta. Si aparece, generar una prueba pequena de `temple_ruins` hacia
  `assets/masters/_incoming/meshy/temple_ruins/`.

---

## Traspaso — 2026-07-26 (Opus 5 movil y recheck del duelo DCC)

**De / A:** Codex → usuario / proxima sesion

**Que cambio:**
- Se anade el perfil `opus-5-phone` al benchmark de modelos.
- Se reasignan roles temporales: Sol/Codex local queda como coordinador
  operativo y verificador; Opus 5 en telefono queda como arquitecto/revisor
  conceptual sin cierre ejecutable.
- `docs/SESSION_PROTOCOL.md` incorpora ritual temporal de inicio/cierre para
  Opus 5 movil y prompt listo para pegar.
- `docs/WORKFLOW_IA.md`, `docs/ROADMAP.md`, `docs/MODEL_REGISTRY.md`,
  `docs/MODEL_BEHAVIORS.md`, `docs/MODEL_ROLES.md` y
  `docs/MODEL_BENCHMARK_LEDGER.md` quedan alineados.

**Que se verifico (y como):**
- `.venv\Scripts\python.exe tools\score_bits.py build\fracture_sol --label
  sol_recheck`: 25 bits; 25/25 watertight; 25/25 una componente;
  10.490-71.820 triangulos/bit.
- `.venv\Scripts\python.exe tools\score_bits.py build\fracture_opus --label
  opus_recheck`: 33 bits; 32/33 watertight; 33/33 una componente;
  20-30.128 triangulos/bit.
- `.venv\Scripts\python.exe tools\model_behavior.py --model opus-5-phone
  --category B --format json`: `can_execute=false`,
  `dcc_concept_only_needs_local_verifier`, sin comandos de inicio/cierre.
- `.venv\Scripts\python.exe tools\model_behavior.py --model opus-5-phone
  --category D --format json`: `phone_architect_review_only`.
- `.venv\Scripts\python.exe -m unittest tests.test_model_behavior -v`:
  8/8 tests `OK`.
- `PYTHONPATH=src; .venv\Scripts\python.exe -m unittest discover -s tests -v`:
  20/20 tests `OK`.

**Que queda pendiente:**
- Una sola tarea: cerrar ROADMAP 2.2 con 1-3 maestras artisticas propias de
  `temple_ruins`; despues Sol local puede ejecutar 2.3 comparando hibrido vs
  procedural puro con metricas, `trimesh` y renders.

---

## Traspaso — 2026-07-26 (Opus en rol de CI: auditoría de Sol + instrumentos 2.5)

**De / A:** Opus (Claude Code en la nube) → usuario / próxima sesión

**Cambio de rol (decisión del usuario):** mientras no haya Claude Code en el PC,
Opus deja de competir en duelos y pasa a **CI**: contrastar las entregas de Sol
y corregir defectos. Es el único rol que el ledger respalda con datos (C, n≈3).

**Qué cambió:**
- `tools/preview_render.py`: rasterizador propio (numpy/Pillow/scipy) con
  z-buffer, culling, sombreado de cavidad y antialiasing. **Permite ver assets
  sin Blender** — desbloquea juzgar calidad artística desde nube/móvil.
- `tools/artistic_metrics.py` + `docs/ARTISTIC_METRICS.md`: **ROADMAP 2.5 cerrado.**
- `tools/model_behavior.py`: 5 defectos reales corregidos (ver abajo).
- `tests/test_preview_and_metrics.py`, `tests/test_model_behavior_ci.py`: 14 tests.
- `docs/AUDIT_SOL_2026-07-26.md`: informe de auditoría completo.
- ROADMAP: 2.5 ✅; 2.6 pasa a "✅ imprimible / ⚠️ artísticamente no"; nuevas
  2.7 (distribución del ruido, **activa**) y 2.8 (fuerza de la semilla).

**Qué se verificó (y cómo) — ejecutado, no leído:**
- Gate `session_check.py --geometry`: **VERDE**. 32 tests (18 previos + 14
  nuevos), 12/12 muestras watertight y de una componente.
- **Defectos de Sol confirmados ejecutando** `model_behavior.py`: perfiles con
  `can_execute=true` y **cero comandos** cuyo prompt ordenaba correr el gate —
  **6 de las 8 categorías de `sonnet`**, violando la propia `COMMON_FORBIDDEN`
  del módulo. Más normalización asimétrica de ids, traceback en error de uso y
  una rama inalcanzable. Los 6 tests originales de Sol siguen verdes.
- **Lo que está bien:** los 24/24 del banco de tecnologías cuadran exactamente
  con el JSON versionado (329.280 triángulos, 43.970,21 mm³); la validación a
  0,35 existe y está respaldada; `filter_bits_sol.py` aguantó 3 casos límite
  que le añadí, sin defectos.
- **Hallazgo de fondo:** rendericé el banco de 24 y las 12 muestras. `terrain`
  v01/v02 son **losas planas**, `plants`/`roots` placas casi desnudas, y v01≈v02
  en la mayoría de categorías. Todo eso pasó "validación" porque el validador
  solo mide imprimibilidad. Medido en `terrain`: el generador **sí** aplica la
  amplitud pedida (2,42 mm pico a pico), pero concentrada en **14 columnas de
  ~4.000** (0,3 %) — fallo de distribución, no de ausencia. Es tarea de núcleo.

**Un fallo propio, registrado:** mi primera métrica daba relieve 0,001 a
`terrain` y casi lo reporté como bug del generador. El fallo era mío: definía
relieve solo como "saliente sobre peana estrecha", así que cualquier superficie
de cobertura total salía ≈0, incluida una bien ondulada. Corregido con
`surface_relief_ratio` y su test de regresión.

**Qué queda pendiente:**
1. **2.7 (activa, Sol, núcleo Python):** repartir la amplitud del ruido en
   `terrain`/`plants`/`roots` en vez de concentrarla en el 0,3 %.
2. **2.8:** por qué la semilla apenas cambia el resultado (v01≈v02).
3. El gate solo ejerce voxel **1,0 mm** (`samples/generated/`), no 0,35: es una
   prueba de humo. Decidir si se cierra el hueco o se declara como tal.
4. `tests/test_technology_examples.py` solo valida el manifiesto, no geometría:
   la afirmación "24/24" no es repetible por ningún test.
5. **Decisión del usuario:** si el ROADMAP debe separar "✅ imprimible" de
   "✅ artísticamente aceptable". Hoy un solo ✅ mezcla las dos cosas.

---

## Traspaso — 2026-07-26 (benchmark multi-modelo y comportamientos)

**De / A:** Codex → usuario / proxima sesion

**Que cambio:**
- Se anade el benchmark multi-modelo en `docs/AI_MODEL_BENCHMARK.md`, separado
  del historial Opus/Sol.
- Se anaden `docs/MODEL_REGISTRY.md`, `docs/MODEL_BEHAVIORS.md` y
  `docs/MODEL_BENCHMARK_LEDGER.md`.
- Se anade `tools/model_behavior.py`: genera rol, alcance, comandos, reglas y
  prompt desde `modelo + categoria`.
- Se anade `tests/test_model_behavior.py` y se enlazan los documentos antiguos
  `MODEL_ROLES.md`/`DUELS.md` al sistema nuevo.
- `docs/ROADMAP.md` incluye Fase 6 cerrada. No se toco `src/`, DCC ni assets.

**Que se verifico (y como):**
- `.venv\Scripts\python.exe -m unittest tests.test_model_behavior -v`: 6/6 tests
  `OK`.
- `PYTHONPATH=src; .venv\Scripts\python.exe -m unittest discover -s tests -v`:
  18/18 tests `OK` en 21,537 s.
- `.venv\Scripts\python.exe tools\model_behavior.py --model sol-5.6 --category B
  --format json`: genera `dcc_builder_verifier`, `can_execute=true`, alcance DCC
  y prompt con sufijo `_sol`.
- `.venv\Scripts\python.exe tools\session_check.py --geometry`: VERDE; 18 tests,
  compile OK y 12/12 categorias watertight/de una componente.

**Que queda pendiente:**
- Una sola tarea: cerrar ROADMAP 2.2 con 1-3 maestras artisticas propias de
  `temple_ruins`; despues se puede ejecutar 2.3 comparando hibrido vs procedural
  puro con metricas y renders.

---

## Traspaso — 2026-07-25 (banco de tecnologías 3D, 24 ejemplos)

**De / A:** Codex → usuario / próxima sesión

**Qué cambió:**
- `tools/houdini_technology_examples.py` genera dos prototipos por cada una de
  las 12 categorías con su tecnología principal declarada.
- Se añaden manifiesto puro, validador trimesh, test de cobertura 12×2, render
  por lote en Blender y compositor de hoja PNG.
- `docs/images/technology_examples/` conserva 24 renders individuales y una
  hoja de contacto; los informes crudos de Houdini/trimesh también se versionan.
- ROADMAP 2.6 queda cerrado. No se tocó `src/`, Unreal ni los adaptadores DCC
  existentes.

**Qué se verificó (y cómo):**
- Houdini 22.0.368 ejecutó el lote final a voxel 0,35 mm en **41,704 s**:
  **24 STL**, 12 categorías y dos semillas por categoría.
- `.venv/Scripts/python.exe tools/validate_technology_examples.py
  build/technology_examples`: **24/24 watertight**, **24/24 una componente**,
  **24/24 dentro de límites**, 329.280 triángulos, 43.970,21 mm³; cero fallos.
- Blender 5.2 headless renderizó **24/24 PNG**; la hoja de contacto da 25 PNG
  totales y 11.850.249 bytes.
- Con `PYTHONPATH=src`, `.venv/Scripts/python.exe -m unittest discover -s
  tests -v`: **12/12 tests**, 5,072 s, `OK`.
- `.venv/Scripts/python.exe tools/session_check.py --geometry`: **VERDE**;
  12 tests y 12/12 muestras base watertight/de una componente.

**Qué queda pendiente:**
- Una sola tarea: ROADMAP 2.2, sustituir los prototipos técnicos de
  `temple_ruins` por 1–3 maestras artísticas propias y comparar el resultado
  híbrido. Este banco sirve para elegir tecnología; no reemplaza el esculpido
  ni una impresión física de prueba.

---

## Traspaso — 2026-07-25 (2F.4: composición física de escombros)

**De / A:** Codex → usuario / próxima sesión

**Qué cambió:**
- `tools/houdini_rbd_rubble_test.py` convierte los bits fracturados en cuerpos
  rígidos, simula su asentamiento con Bullet y genera un STL fusionado con base.
- `run_houdini_rbd_test_windows.bat` permite repetir simulación+juez.
- `docs/PHYSICS_RUBBLE_TEST.md` documenta parámetros, salidas, limitaciones y
  el reparto recomendado entre Houdini y Unreal Chaos.
- ROADMAP 2F.4 queda cerrado; no se tocó el núcleo Python ni Unreal.

**Qué se verificó (y cómo):**
- Houdini 22.0.368, 25 piezas, semilla 7, fotograma 144: 43,20 s; velocidad
  lineal/angular máxima 0,0 en los 25 cuerpos.
- `tools/score_bits.py build/rbd_rubble_tuned --label rbd_tuned`: **1/1
  watertight**, **1/1 una componente**, 352.090 triángulos, 65,03 mm.
- Segunda ejecución mediante los valores por defecto: mismo SHA-256
  `0E9B2C31341E9CA51120E9DBC9F747258DC54DE711135D347E544A091FD44209`.
- Blender 5.2 abrió y renderizó el STL final correctamente.

**Qué queda pendiente:**
- Una sola tarea: ROADMAP 2.2, decidir/crear 1–3 maestras artísticas de
  `temple_ruins` y cablearlas mediante `instances`. Si se desea destrucción
  animada para juego, abrir una tarea separada de Geometry Collections/Chaos.

---

## Traspaso — 2026-07-25 (2F.3: templo real + cierre del duelo DCC)

**De / A:** Codex (rol Opus) → usuario / próxima sesión

**Qué cambió:**
- Se versiona `tools/houdini_fracture_solid.py`, la solución Opus existente.
- `docs/BENCHMARK_FRACTURE.md` y `docs/MODEL_ROLES.md` registran ambos resultados
  y el veredicto objetivo: gana Sol 5.6 (primera muestra DCC, confianza baja).
- `docs/FRACTURE_FACTORY.md` y `docs/ROADMAP.md` cierran 2F.3 con el templo real.

**Qué se verificó (y cómo):**
- Opus, ejecución limpia en Houdini 22.0.368: `--pieces 25 --seed 7 --detail`,
  exit 0 en **51,086 s**; exportó 33 STL. `score_bits.py`: **32/33 watertight**,
  **33/33 una componente**, 20–30.128 triángulos/bit.
- Sol, comprobación cruzada con el mismo juez: **25/25 watertight**, **25/25 una
  componente**, 10.490–71.820 triángulos/bit y recuento exacto.

**Qué queda pendiente:**
- Una sola tarea: **ROADMAP 2.2**, crear 1–3 maestras artísticas de
  `temple_ruins`, cablearlas mediante `instances` en su receta y comparar el
  resultado híbrido con el procedural puro.

---

## Traspaso — 2026-07-25 (veredictos de duelos C y D; B/A/E no evaluables esta sesión)

**De / A:** Claude (Opus) → usuario / próxima sesión

**Qué cambió:**
- `docs/MODEL_ROLES.md`: registrada la verificación de Opus para los duelos
  **C** (auditoría de `audit_target.py`) y **D** (arquitectura de assets
  maestros de `arch_sol.md`), con evidencia ejecutada. Roles vigentes
  actualizados: C confirma a Opus como juez fiable (n≈3); D pasa a "por
  determinar" porque la evidencia real (n=1) contradice el supuesto heredado
  de que D era terreno de Opus.
- No se tocó código de `src/`, `blender/`, `houdini/` ni `unreal/` — solo
  documentación de proceso.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- **Duelo C:** corridos los 8 casos mínimos de `audit_sol.md` contra
  `tools/duels/audit_target.py` real en el `.venv` de esta sesión: los 8
  reproducen exactamente lo declarado. Revisadas las 6 funciones buscando
  defectos adicionales: ninguno. **7/7 defectos de Sol confirmados, íntegro.**
- **Duelo D:** contrastada la propuesta de `arch_sol.md` línea a línea contra
  el código real: `_instance_mesh()` (`geometry.py:172`), los "hard gates" ya
  existentes como `CandidateEvaluation.eligible` (`selection.py:29-36`), y el
  punto débil señalado por Sol en `_plan_descriptor()` (`selection.py:65-100`,
  ignora posiciones/tamaños de `instances`) — todo confirmado leyendo el
  código real. Único fallo real encontrado: `derived_seed()` (`utils.py:6`)
  solo acepta 3 argumentos, no los 4 que usa el pseudocódigo de la propuesta.
- Gate de sesión: `.venv` recreado (no existía) e instalado desde
  `requirements.txt`; `tools/session_check.py --geometry` → **VERDE** (10/10
  tests, 12/12 STL watertight de una componente).

**Qué queda pendiente (honesto, no maquillado):**
1. **Duelo B** (fractura DCC): este entorno cloud no tiene Houdini/`hython`
   instalados, así que no pude ejecutar ni verificar un contraduelo propio.
   Nota posterior (tras rebasar sobre `origin/main`): otra sesión con Houdini
   real ya cerró este duelo — commit `4662a07` añade `tools/houdini_fracture_solid.py`
   (32/33 watertight) y el veredicto en `docs/BENCHMARK_FRACTURE.md`/
   `docs/MODEL_ROLES.md` (gana Sol, 25/25). Registrado tal cual llegó, sin
   reverificación propia porque sigo sin Houdini en este entorno.
2. **Duelos A/E** (filtro de bits): quedaron contaminados para un duelo ciego
   porque tuve que abrir `tools/filter_bits_sol.py` para entender el alcance
   de la tarea antes de escribir esta nota. Cualquier implementación mía ahora
   ya no sería una carrera ciega real. Pendiente de una sesión futura que
   empiece ese duelo concreto **sin** abrir antes la solución de Sol.
3. El usuario debe revisar el veredicto de D (Sol entregó una propuesta
   arquitectónica correcta y verificada) y decidir si eso cambia el reparto
   por defecto de `docs/ROADMAP.md` para la Fase 2 (2.3 en adelante).
4. Añadida además una revisión de código (no duelo ciego) de las entregas de
   Sol para A/E y B en `docs/MODEL_ROLES.md`: sin defectos encontrados en
   `filter_bits_sol.py` (con 3 casos límite extra ejecutados) ni en el diseño
   de `houdini_fracture_solid_sol.py` (revisión estática).

---

## Traspaso — 2026-07-24 (2F.2: pase de detalle/erosión en la fábrica de bits)

**De / A:** Claude → usuario

**Qué cambió:**
- `tools/houdini_fracture.py`: nuevo flag `--detail` (remesh → mountain/ruido →
  polybevel, por pieza) y `--erosion`. Convierte facetas limpias en piedra desgastada.
- `docs/FRACTURE_FACTORY.md` + ROADMAP: 2F.2 ✅; 2F.3 pasa a activa.

**Qué se verificó (y cómo) — ejecutado, no imaginado:**
- Corrida `--detail --erosion 0.06`, 18 bits: **18/18 watertight, 18/18 una
  componente** (trimesh). Triángulos por bit 3.296–16.124 (antes, facetas planas).
- Render de cerca (`build/renders/fracture_detail_bit03/`): superficie erosionada
  + aristas astilladas. Salto visual claro respecto a la fractura limpia.

**Qué queda pendiente (2F.3, usuario):**
- Aportar un modelo de templo (`.obj`/`.glb`) como fuente real. Se fractura con
  `houdini_fracture.py --source <ruta> --detail` y saldrá una tanda de escombros
  realistas para `assets/masters/temple_ruins/`. En paralelo sigue viva la vía
  2.2 (esculpir a mano).

---

## Traspaso — 2026-07-24 (Track 2F: PoC fábrica de bits por fractura)

**De / A:** Claude → usuario

**Qué cambió:**
- `tools/houdini_fracture.py`: fractura Voronoi en hython → cada trozo un STL suelto.
- `docs/FRACTURE_FACTORY.md`: documenta el track, el PoC y el hallazgo.
- ROADMAP: nuevo Track 2F (2F.1 ✅, 2F.2/2F.3 pendientes).
- `tools/dcc_blender_render.py` ya sirve para ver los resultados.

**Qué se verificó (y cómo) — ejecutado, no imaginado:**
- Fractura de un bloque de prueba en 18 bits, semilla 7: **18/18 STL exportados**.
- trimesh sobre los 18: **18/18 watertight, 18/18 una componente** → imprimibles.
- Render (Blender workbench+cavity): los bits son **facetados limpios**, no
  escombros erosionados. Confirma que el realismo necesita (a) fuente detallada
  y (b) un pase de detalle por bit — no basta con fracturar un primitivo.

**Qué queda pendiente (decisión del usuario):**
- 2F.2: añadir pase de erosión/ruido + bevel a cada bit y revalidar watertight.
- 2F.3: conseguir un modelo de templo real como fuente de fractura.
- (Alternativa viva: 2.2, esculpir maestras a mano.) El usuario decide qué vía priorizar.

---

## Traspaso — 2026-07-24 (Fase 2.1: estándar de assets maestros + puente probado)

**De / A:** Claude → usuario

**Qué cambió:**
- `docs/MASTER_ASSETS.md`: estándar de autoría de piezas maestras esculpidas
  (formato, escala mm/Z-up, topología cerrada, cómo referenciarlas con `instances`).
- `assets/masters/` + `assets/masters/temple_ruins/`: carpeta versionada para maestras.
- ROADMAP: Fase 2 en curso; 2.1 ✅, 2.2 activa (esperando esculpidos del usuario).

**Qué se verificó (y cómo) — ejecutado, no leído:**
- El puente de assets maestros **ya existe** en el código (`instances` en receta →
  `_instance_mesh` en `geometry.py`: carga, escala a `nominal_size_mm`, orienta y
  funde por voxelización). El estándar documenta ESE mecanismo, no uno nuevo.
- **Piloto técnico ejecutado:** `temple_ruins` procedural + 2 maestras (cilindros
  de prueba) instanciadas → build a voxel 0.9: **watertight=True, 1 componente,
  37.85×33.36×19 mm dentro de 39×34×24**. El fundido maestra+procedural funciona.

**Qué queda pendiente (2.2, para el usuario + Opus):**
- El usuario esculpe 1–3 maestras reales de `temple_ruins` (columna rota, arco,
  muro caído) siguiendo `docs/MASTER_ASSETS.md`, las deja en
  `assets/masters/temple_ruins/`, y Opus las cablea en la receta y compara
  contra la generación puramente procedural.

---

## Traspaso — 2026-07-24 (1.5: Houdini + Unreal por lote — Fase 1 totalmente cerrada)

**De / A:** Claude → usuario / ambas IA

**Qué cambió:**
- `tools/dcc_houdini_batch.py` (hython) y `tools/dcc_unreal_batch.py`
  (UnrealEditor-Cmd): arneses de lote para las 12 categorías.
- `docs/VALIDATION_DCC_ALL_035_2026-07-24.md`: resultado consolidado de los 3 DCC.
- ROADMAP: 1.5 ✅ → **Fase 1 cerrada por completo**.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- **Houdini 22.0.368 (hython), 12/12 OK:** por categoría, red
  File→Clean→PolyDoctor→Normals→ROP y export STL. Salidas 9.9–16.9 MB.
- **Unreal 5.8 (UnrealEditor-Cmd, un arranque), 12/12 OK:** import de los 12 GLB
  por Interchange, `does_asset_exist=True` en los 12 StaticMesh. (UE devuelve
  exit 1 al cerrar el editor, pero el script escribió el informe con 12/12 y el
  log no tiene errores de import — es el código de shutdown de UE, no un fallo.)
- Junto con 1.4 (Blender 12/12 cerradas), **los tres DCC quedan validados en lote
  a 0.35 sobre las 12 categorías**.

**Qué queda pendiente:**
- **Fase 2 — calidad artística.** Primera tarea 2.1 (dueño Opus): definir el
  estándar/formato de "asset maestro" esculpido. Es el salto de fondo del proyecto.

---

## Traspaso — 2026-07-25 (cierre de sesión Sol)

**De / A:** Sol (Codex) → usuario / próxima sesión

**Qué cambió:**
- Sin cambios funcionales adicionales en este cierre. Los duelos C y D ya
  quedaron publicados en los commits `8a1e517` y `f134fe3`.
- `tools/houdini_fracture_solid.py` sigue siendo trabajo local de Opus, no
  rastreado; no se abrió ni se incluyó.

**Qué se verificó (y cómo):**
- `python tools/session_check.py --geometry`: **VERDE**.
- Compilación correcta; **10/10 tests** en 9,169 s.
- Geometría de muestra: **12/12 watertight y una componente**.
- `main` estaba sincronizada con `origin/main` antes del cierre.

**Qué queda pendiente:**
- El usuario debe comparar las entregas independientes de Opus y Sol y registrar
  los veredictos de los duelos B, C, D y E en `docs/MODEL_ROLES.md`.

---

## Traspaso — 2026-07-24 (duelo D Sol: arquitectura de masters)

**De / A:** Sol (Codex) → usuario (juez humano)

**Qué cambió:**
- Añadido `docs/duels/arch_sol.md`, propuesta de una página para integrar bits
  de fractura con catálogo, recetas, `instances` y `select`.
- Añadida únicamente la entrada Sol del duelo D al ledger.
- No se abrió ni modificó la propuesta rival.

**Qué se verificó (y cómo):**
- La propuesta se contrastó con `plan.py`, `_instance_mesh()`/voxelización en
  `geometry.py`, `selection.py`, el esquema de receta y los formatos de plan.
- Reutiliza capacidades existentes y señala un hueco real:
  `_plan_descriptor()` cuenta instances pero no describe sus posiciones ni
  tamaños, por lo que hoy no mide bien su diversidad.

**Qué queda pendiente:**
- Veredicto humano comparando ambas propuestas; no implementar arquitectura
  antes de escoger o sintetizar el diseño ganador.

---

## Traspaso — 2026-07-24 (duelo C Sol: auditoría lógica)

**De / A:** Sol (Codex) → usuario / juez con clave

**Qué cambió:**
- Añadido `docs/duels/audit_sol.md` con siete defectos lógicos.
- Actualizada únicamente la entrada Sol del duelo C en `docs/MODEL_ROLES.md`.
- El fixture y el informe rival no se tocaron.

**Qué se verificó (y cómo):**
- Casos mínimos ejecutados contra `tools/duels/audit_target.py`: se confirmaron
  dos `ZeroDivisionError`, un `IndexError`, aceptación incorrecta por `or`,
  selección de menores y las dos ramas invertidas de `clamp_mm`.
- Se excluyó deliberadamente el argumento mutable como falso positivo
  conductual: la función no muta esa lista.

**Qué queda pendiente:**
- Comparar el informe con la clave del juez y la auditoría independiente de
  Opus; los falsos positivos deben penalizarse según `docs/DUELS.md`.

---

## Traspaso — 2026-07-24 (duelo A/E Sol: filtro de bits)

**De / A:** Sol (Codex) → usuario / Opus (comparación independiente)

**Qué cambió:**
- Añadidos `tools/filter_bits_sol.py` y `tests/test_filter_bits_sol.py`.
- Añadidas las entradas Sol de los duelos A y E en `docs/MODEL_ROLES.md`.
- No se abrió ni modificó ninguna solución rival.

**Qué se verificó (y cómo):**
- `pytest -q tests/test_filter_bits_sol.py`: **2/2 tests**, 4,41 s.
- `pytest -q`: **10 tests + 36 subtests**, 11,27 s.
- El test ejecuta trimesh de verdad: conserva una caja watertight de volumen
  24 mm³, descarta un triángulo degenerado y elimina un STL obsoleto de salida.
- `python tools/session_check.py`: **VERDE**, 10 tests en 15,265 s.
- Duelo E: inicio `1784900230985`, gate verde `1784900391813`; tiempo total
  **160,828 s (2 min 40,828 s)**.

**Qué queda pendiente:**
- Opus debe completar la misma tarea de forma independiente; después se
  comparan corrección, legibilidad, manejo de errores y tiempo.

---

## Traspaso — 2026-07-24 (benchmark DCC Sol: fractura sólida del templo)

**De / A:** Sol (Codex) → usuario / Opus (comparación independiente)

**Qué cambió:**
- Añadido `tools/houdini_fracture_solid_sol.py`; no se abrió ni modificó la
  solución independiente de Opus.
- Actualizadas únicamente la entrada Sol del ledger `docs/MODEL_ROLES.md` y la
  fila Sol de `docs/BENCHMARK_FRACTURE.md`.

**Qué se verificó (y cómo):**
- Houdini 22.0.368 real mediante `hython`, fuente
  `assets/masters/_source/objTemple.obj`, 25 piezas, semilla 7 y detalle.
- Pipeline ejecutado: VDB SDF + cierre, componente principal, Voronoi,
  Mountain + PolyBevel por bit, sellado VDB final y exportación STL.
- Ejecución final: **25/25 STL**, 47,75 s, sólido previo de 52.483 primitivas.
- Juez objetivo `.venv/Scripts/python.exe tools/score_bits.py
  build/fracture_sol --label sol`: **25/25 watertight (100%), 25/25 una
  componente (100%)**, 10.490–71.820 triángulos/bit, dimensión máxima
  0,91–2,63.

**Qué queda pendiente:**
- Opus debe completar y puntuar su solución independiente; después se rellena
  ganador/notas comparativas sin reescribir ninguna de las dos soluciones.

---

## Traspaso — 2026-07-24 (Fase 1 cerrada: DCC 0.35 + gate automatizado)

**De / A:** Claude → usuario / ambas IA

**Qué cambió:**
- Gate automatizado en dos niveles: `.github/workflows/session-check.yml` (CI en
  cada push/PR) y `tools/hooks/pre-push` (bloquea push en rojo; se activa con
  `git config core.hooksPath tools/hooks`).
- ROADMAP: Fase 1 marcada ✅ (1.2/1.3/1.4) salvo 1.5 opcional; nueva 0.6.
- SESSION_PROTOCOL: documentada la automatización del gate.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- **Revalidación DCC de las 12 a 0.35 (tarea 1.4):** Blender 5.2 headless sobre
  los STL finales de Sol (`build/all_035` + rock). **12/12 cargan y 12/12
  cerradas** (0 no-manifold). Además, rock_formation en Blender da
  31.507×27.67×14.854, que **coincide** con la medida trimesh de Sol
  (31.5068×27.6697×14.8538): dos herramientas independientes de acuerdo.
- Hook `pre-push` probado en seco: gate VERDE → permite push. Deps y test de
  Sol (1.3) presentes: `tools/validate_geometry.py`, `tests/test_validate_geometry.py`.

**Qué queda pendiente:**
- Roadmap 1.5 (opcional): Houdini + Unreal por lote para las 12.
- **Siguiente foco real: Fase 2 — calidad artística** (assets maestros esculpidos).
  Empieza por 2.1 (definir el estándar de asset maestro), dueño Opus.

---

## Traspaso — 2026-07-24 (gestión software: roadmap, gate y protocolo de sesión)

**De / A:** Claude → usuario / ambas IA

**Qué cambió:**
- `tools/session_check.py`: gate único de sesión (git-sync + compileall + tests,
  y opcional `--geometry` con trimesh / `--dcc` con Blender). Mismo check para las dos IA.
- `docs/ROADMAP.md`: backlog por fases (0–5) con dueño Opus/Sol y estado.
- `docs/SESSION_PROTOCOL.md`: rituales de arranque y cierre, comprobación cruzada
  (asimétrica, declarada) y los dos prompts de arranque (Opus y Sol).
- `docs/WORKFLOW_IA.md`: añade el gate obligatorio en apertura y cierre (§5).

**Qué se verificó (y cómo) — ejecutado, no leído:**
- `python tools/session_check.py --geometry`: VERDE. git sincronizado,
  compileall OK, **8/8 tests OK**, y las 12 muestras STL watertight con 1
  componente (trimesh). Exit 0.
- Se probó el fallo real: el gate salía ROJO por `discover` mal invocado y por
  símbolos unicode en consola cp1252; ambos corregidos y reejecutado hasta verde.

**Qué queda pendiente (una sola, para Sol):**
- ROADMAP 1.2 + 1.3: las 11 categorías restantes a 0.35 mm + `tools/validate_geometry.py`
  y test que cubra las 12. Prompt de arranque en `docs/SESSION_PROTOCOL.md`.

---

## Traspaso — 2026-07-24 (12 categorías validadas a 0,35 mm)

**De / A:** Sol (pestaña Codex) → Claude / usuario

**Qué cambió:**
- Añadido `tools/validate_geometry.py`: descubre STL por categoría o nombre de
  receta, valida watertight/componentes/dimensiones y genera tabla + JSON.
- Añadido `tests/test_validate_geometry.py`, que genera y valida las 12
  categorías a voxel 1,4 en un directorio temporal.
- Añadido `docs/GEOMETRY_VALIDATION_ALL_035_2026-07-24.json` con las métricas
  reales de las 12 categorías a resolución final.
- No se modificó el núcleo `src/` ni ningún adaptador DCC.

**Qué se verificó (y cómo):**
- `git pull --rebase --autostash origin main`: repositorio ya actualizado.
- `python -m compileall -q src tests tools`: sin errores.
- `python -m unittest discover -s tests -v`: **8/8 tests OK**, 11,495 s.
- Generadas exclusivamente las 11 categorías pendientes con
  `python -m cartographia_generator build ... --voxel 0.35
  --formats stl,obj,glb`; `rock_formation` no se regeneró.
- `tools/validate_geometry.py --input build/all_035
  --input build/rock_formation_035`: **12/12 watertight=True, una componente y
  dimensiones dentro de receta**.
- Resultados reales: entre 34.288 y 58.632 triángulos; volúmenes entre
  1.080,814 y 2.831,941 mm³. Métricas completas, dimensiones y rutas portables
  en `docs/GEOMETRY_VALIDATION_ALL_035_2026-07-24.json`.

**Qué queda pendiente:**
- Siguiente tarea acotada: Claude revalida en lote los STL finales a 0,35 mm
  en Blender/Houdini/Unreal, sin modificar el núcleo.

---

## Traspaso — 2026-07-24 (assets de las 12 en DCC + verificación de rock_formation)

**De / A:** Claude → Sol (pestaña Codex) / usuario

**Qué cambió:**
- Nuevo arnés `tools/dcc_blender_smoketest.py` (importa cada categoría en Blender
  headless y mide dims/malla/manifold) y su resultado en
  `docs/VALIDATION_ASSETS_ALL_2026-07-23.md`.
- `docs/TAREA_CODEX_2026-07-23.md` reorientada: rock_formation ya hecha; la tarea
  pasa a las 11 categorías restantes a 0.35 + arnés/test que cubra las 12.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- **Prueba real de assets, las 12 categorías, en Blender 5.2 headless:**
  `blender --background --python tools/dcc_blender_smoketest.py`. **12/12 cargan
  y son cerradas** (0 aristas no-manifold). Dimensiones en rango de peana
  (31–39 mm). Detalle por categoría en `docs/VALIDATION_ASSETS_ALL_2026-07-23.md`.
  Alcance: muestras borrador a voxel 1.0 (carga+estanqueidad, no calidad final).
- **Verificación independiente de la entrega de Codex (rock_formation 0.35):**
  recalculé el STL con trimesh 4.12.2 — 23824 v, 47644 tri, 1 componente,
  watertight=True, volumen 2831.9407 mm³, dims 31.5068×27.6697×14.8538: **todas
  las métricas coinciden exactamente** con lo que Codex declaró. Confirmado.

**Qué queda pendiente (una sola, para Codex):**
- `docs/TAREA_CODEX_2026-07-23.md`: llevar las 11 restantes a 0.35 con validación
  trimesh, y añadir `tools/validate_geometry.py` + test que cubra las 12.
  (Después, Claude re-verifica esos STL a 0.35 en Blender/Houdini/Unreal.)

---

## Traspaso — 2026-07-24 (rock_formation 0,35 mm validada)

**De / A:** Sol (pestaña Codex) → Claude / usuario

**Qué cambió:**
- No fue necesario modificar el núcleo Python ni los adaptadores DCC.
- Añadida evidencia del informe generado en
  `docs/ROCK_FORMATION_035_REPORT_2026-07-24.json`.
- Actualizado `CHANGELOG.md` con las métricas reales de esta validación.

**Qué se verificó (y cómo):**
- Entorno limpio `.venv` con Python 3.13.13 y dependencias de
  `requirements.txt`; `python -m compileall -q src tests blender houdini unreal`
  terminó sin errores.
- `python -m unittest discover -s tests -v`: **7/7 tests**, 4,815 s, resultado
  `OK`.
- `python -m cartographia_generator build recipes\rock_formation.json
  -o build\rock_formation_035 --voxel 0.35 --formats stl,obj,glb`: exit 0.
- STL cargado independientemente con trimesh 4.12.2 (`process=True`):
  **23.824 vértices, 47.644 triángulos, una componente, watertight=True,
  winding_consistent=True, volumen 2.831,940688 mm³, dimensiones
  31,506828 × 27,669664 × 14,853814 mm**, dentro de 32 × 28 × 24 mm.
- Exportaciones confirmadas: STL 2.382.284 bytes, OBJ 1.754.818 bytes y GLB
  858.412 bytes; también existen `plan.json` y `report.json`.
- Nota metodológica: cargar un STL con `process=False` conserva vértices
  duplicados por cara y produce una falsa lectura de 47.644 componentes y
  `watertight=False`; la comprobación de conectividad usa el procesamiento
  estándar de trimesh.

**Qué queda pendiente:**
- Siguiente tarea sugerida, fuera del alcance de esta sesión: repetir la
  validación final con `temple_ruins` a 0,35 mm y comparar métricas.

---

## Traspaso — 2026-07-23 (DCC verificado + entrega a Codex)

**De / A:** Claude → **Sol (pestaña Codex)**

**Qué cambió:**
- Ejecutados **de verdad** los tres adaptadores DCC en la máquina del usuario
  (las tres apps ya están instaladas): Blender 5.2, Houdini 22.0.368, UE 5.8.
- Nuevo `docs/VALIDATION_DCC_2026-07-23.md` con el detalle.
- `CODEX_HANDOFF.md`: bloque de actualización al principio (estado 5.1, repo
  vigente, DCC verificado, puntero a la tarea).
- Nuevo `docs/TAREA_CODEX_2026-07-23.md`: la tarea acotada asignada a Codex.

**Qué se verificó (y cómo) — ejecutado, no leído:**
- **Blender** `--background --python blender/import_generated.py` sobre el STL de
  `rock_formation`: exit 0, `.blend` guardado, reporte 31.0×27.06×15.08 mm,
  2990 v / 5976 f.
- **Houdini** vía `hython.exe` llamando a `export_now()`: exit 0, red
  File→Clean→PolyDoctor→Normals→ROP construida, STL exportado (1.72 MB), `.hip` guardado.
- **Unreal** `UnrealEditor-Cmd -run=pythonscript` en proyecto UE 5.8 mínimo:
  exit 0, GLB importado por Interchange, `does_asset_exist=true` en
  `/Game/Cartographia/Generated/.../CH_RockFormation_8471`, `.uasset` en disco.
  - Aprendizaje: en 5.8 no declarar los plugins `GLTFImporter`/`InterchangeEditor`
    (no existen con ese nombre → arranque fatal); basta `PythonScriptPlugin`.

**Qué queda pendiente (una sola, para Codex):**
- Ejecutar `docs/TAREA_CODEX_2026-07-23.md`: generar `rock_formation` a
  `voxel_mm=0.35`, validar (watertight, dims, triángulos, ficheros) con cifras
  reales, y cerrar con commit + traspaso. Trabajando **contra este repo**.
- (Infra, aparte) subir el repo a un remoto privado de GitHub — sigue local.

---

## Traspaso — 2026-07-23 (repo inicializado y consolidado)

**De / A:** Claude → usuario / próxima sesión (Codex o Claude)

**Qué cambió:**
- **Repo git inicializado** con el contenido 5.1 verificado como línea base
  (commit `e5437f7`, rama `main`). Resuelve el bloqueo estructural de fondo
  señalado en los tres traspasos anteriores.
- Migrado el prototipo `orchestrator/` (FastAPI + workers Blender/Unreal +
  visor Three.js vendorizado) desde la carpeta de trabajo antigua, que el zip
  verificado no incluía (commit `c8767a7`).
- Repo separado físicamente del proyecto web: ahora vive en
  `Documents\Empresa\cartographia\`, fuera de `GIithub_main\` (donde solo
  queda `javiermartoss-web-main`, que no es git).
- Eliminada la carpeta duplicada `cartographia_codex_workspace\` para dejar
  una única fuente de verdad.

**Qué se verificó (y cómo) — verificar, no leer:**
- Tras `git init` + commit base: `git log` confirma línea base intacta.
- `diff -rq` entre la carpeta de trabajo antigua y el repo nuevo: lo único de
  valor no presente en el repo era `orchestrator/` + `start_orchestrator_windows.bat`;
  el resto de diferencias era ruido (`.venv`, `.exe` de Python de 29 MB,
  `*.log`, `*.egg-info`) que **no** se versionó a propósito.
- `AGENTS.md`: se comprobó que el del repo nuevo es superset del antiguo (trae
  el puntero a `WORKFLOW_IA.md`); se conservó el del repo.
- `python -m compileall orchestrator`: compila OK antes de commitear.
- El `.git` de la carpeta duplicada estaba **vacío** (nunca fue repo real): no
  se perdió ningún historial al borrarla.
- Total versionado: 131 archivos, 2 commits.

**Qué queda pendiente (sin cambios respecto al traspaso anterior):**
1. Subir el repo a un remoto privado (GitHub) — el `git init` es local todavía.
2. Blender, Houdini y Unreal reales — no ejecutados.
3. Impresión física.
4. Primera tarea acotada sugerida para Codex: regenerar `rock_formation` con
   `voxel_mm=0.35` y devolver `report.json` real, trabajando **contra este
   repo** (`Documents\Empresa\cartographia\`), no contra copias sueltas.

---

## Traspaso — 2026-07-23 (verificación de Cartographia 5.1)

**De / A:** Sol — pestaña Codex → Claude (verificación) → usuario

**Qué cambió (según Codex, en `Cartographia_5.1_export_2026-07-23.zip`):**
- `select`: nuevo comando CLI que genera N candidatos por semilla derivada,
  los puntúa (carcasa cerrada, componente única, límites, apoyo, altura,
  volumen, grosor medio) y conserva los `--keep` mejores combinando 65 %
  calidad / 35 % diversidad.
- Solo los finalistas se reconstruyen y exportan a resolución final.
- Nuevo módulo `src/cartographia_generator/selection.py` (240 líneas).
- 2 tests nuevos de determinismo de selección.
- `docs/VALIDATION_2026-07-22.md`: documento de validación con entorno,
  métricas y diferencias frente al informe 5.0.

**Qué se verificó (y cómo) — esta vez de forma independiente, no solo leído:**
- SHA256 del zip contra el `.sha256` adjunto: coincide.
- Los 110 hashes de `FILE_HASHES.sha256` recalculados contra los archivos
  reales del paquete: **110/110 OK, 0 discrepancias**.
- `diff -rq` de `src/`, `blender/`, `houdini/`, `unreal/`, `schemas/`,
  `recipes/` contra la línea base 5.0 conocida: el cambio real se limita a
  `__init__.py` (versión), `cli.py` (comando `select`) y el nuevo
  `selection.py`. Nada más se tocó — coincide con el alcance declarado.
- `python -m compileall` + `unittest discover`, ejecutado por mí de forma
  independiente (no solo leído del changelog): **7/7 tests correctos**
  (5 originales + 2 nuevos de determinismo).
- Métricas del STL de `rock_formation` (dimensiones, triángulos, watertight,
  componentes, volumen) recalculadas con trimesh de forma independiente:
  **coinciden exactamente**, hasta el último decimal, con lo declarado en
  `docs/VALIDATION_2026-07-22.md`.
- Aparente discrepancia de triángulos entre `selection_report.json` (9772)
  y el STL final de ese candidato (51000): investigada y explicada — la
  evaluación de los 20 candidatos usa voxel 0.8 mm (rápido), y solo los 5
  elegidos se reconstruyen a 0.35 mm (resolución final). No es un error.

**Conclusión:** a diferencia del zip anterior (que resultó ser el paquete
base sin cambios), **este sí es trabajo real de Codex, verificable de forma
independiente y consistente en todos los puntos comprobados.**

**Qué queda pendiente (ya honestamente señalado por el propio Codex):**
1. Blender, Houdini y Unreal reales — no se ejecutaron esta sesión.
2. Impresión física.
3. El paquete entregado sigue sin metadatos de Git (`docs/VALIDATION_2026-07-22.md`
   lo señala explícitamente) — sigue siendo el bloqueo estructural de fondo.
   Primera acción: inicializar el repo con ESTE contenido (5.1) como base.

---

## Traspaso — 2026-07-23

**De / A:** Claude → usuario (para decidir siguiente destino: Codex o Claude)

**Qué cambió:**
- Añadido `docs/WORKFLOW_IA.md` (proceso de trabajo entre IAs).
- Añadido este archivo, `docs/TRASPASOS.md`.
- `AGENTS.md` actualizado con puntero al proceso (sin tocar sus reglas técnicas).

**Qué se verificó (y cómo):**
- Comparación archivo-por-archivo (`diff -rq`) entre el zip subido hoy y una
  copia previa conocida del workspace: sin diferencias funcionales.
- Timestamps internos del zip (`unzip -l`): las 108 entradas caen en una
  ventana de 11 minutos → un único lote de generación, no una sesión de
  trabajo de Codex.
- Conclusión: **no hay evidencia de cambios reales de Codex** en el archivo
  recibido. No se afirma que Codex no haya hecho nada — se afirma que este
  zip concreto no lo refleja.

**Qué queda pendiente:**
1. Confirmar si Codex trabajó contra un repo real (en cuyo caso: compartir
   acceso al repo o exportar un diff real, no un zip completo).
2. Si no se había iniciado git todavía: `git init` sobre este workspace y
   subirlo a un repositorio privado — es el bloqueo estructural de fondo.
3. A partir de ahí, primera tarea acotada sugerida para Codex: regenerar
   `rock_formation` con `voxel_mm=0.35` y devolver `report.json` real.
