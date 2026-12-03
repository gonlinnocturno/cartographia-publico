# Equipo exclusivamente Claude (ADR-0014) 2026-10-17

El flujo deja de repartirse entre proveedores. Una sesión Claude coordina y
delega en subagentes Claude de permisos acotados; la fusión la decide solo la CI
(`gate` y `security`, ADR-0006).

- **Perfiles.** `.claude/agents/` pasa de uno a cinco: escritores
  `core-implementer` y `studio-implementer` (worktree propio, máx. 2 a la vez),
  `dcc-specialist` en `standby`, y lectores `quality-reviewer` y
  `devsecops-guardian` (`Read, Grep, Glob`, modo `plan`). Los perfiles de otros
  proveedores (`sol-5.6`, `kimi`, `grok*`, `opus-5-cloud`...) quedan `retired`:
  inertes pero conservados, porque el ledger histórico los cita.
- **Guard de escritores (NO verificado en un subagente real).** `tools/guard_writer.py`
  es un hook `PreToolUse` que falla cerrado en sus pruebas unitarias, pero **no se
  disparó en dos delegaciones reales** (Claude Code 2.1.296; los worktrees de
  subagentes salen de `origin/main`). Por eso la delegación de escritura queda
  suspendida hasta ROADMAP 7.10. El guard: bloquea la superficie de permisos/CI/gate, rutas fuera del
  worktree, secretos, y limita el shell a una lista blanca local (sin push, `gh`,
  red, redirecciones, expansiones, globs ni flags que escriben o leen de ficheros
  indirectos). `--audit-diff <base>` aplica la misma lista a posteriori al commit
  del escritor. Es una barandilla, no un sandbox (ADR-0014, riesgo residual).
- **Permisos.** `.claude/settings.json` deniega force-push y borrados de ramas y
  worktrees, `gh` administrativo/`release`/`api` de escritura, y lecturas de
  `~/.ssh`, `~/.aws` y `~/.config/gh`; el auto-merge sigue permitido.
  `disableBypassPermissionsMode`.
- **Honestidad de la revisión.** Un segundo Claude es "menos independiente que un
  segundo proveedor" y no sustituye a los jueces deterministas; los textos ya no
  lo llaman independiente ni dicen que reejecute nada.
- **Tests (en el mismo cambio que los controles).** `tests/test_claude_only_flow.py`
  y `tests/test_guard_writer.py`; el gate los exige por nombre
  (`session_check.py`). Cubren igualdad exacta de perfiles y del bloque `hooks`,
  emulación de las reglas `deny`, retirada de proveedores y que el contrato de
  los escritores no ordene comandos que su guard bloquea.
- **Revisión previa a fusionar.** Auditoría DevSecOps del diseño y revisión del
  diff por una instancia Claude de solo lectura: 3 hallazgos altos y 8 medios,
  corregidos aquí (fail-open del hook ante excepciones, flags con ficheros
  indirectos, globs y `~`, contrato de escritor incompatible con el guard,
  `opus-5-cloud` sin retirar).
- **Defecto previo corregido:** `tests/test_agents_check.py` ejecutaba `git init`
  heredando `GIT_DIR` del hook `pre-push`, lo que reinicializaba el repositorio real
  y dejaba `core.bare=true`. Ahora los git de ese test corren con el entorno
  `GIT_*` limpio.
- `docs/PROMPTS_SUSTITUIDOS_2026-10-17.md` conserva sin editar los prompts de
  Codex/Sol; [ADR-0014](docs/adr/0014-equipo-exclusivamente-claude.md) reemplaza
  a ADR-0008 y matiza ADR-0005.
- Verificado: 326 tests, Ruff (selección de CI), compileall y 12/12 geometrías
  estancas con `session_check.py --geometry`.

# Comprobar a los demas agentes antes de cada PR 2026-08-09

Regla del usuario. `tools/agents_check.py` la ejecuta en un comando: ramas
activas de otros agentes, ficheros compartidos y si tu rama va por detras de la
base. Sale 0 sin colision de codigo y 1 con ella.

**Existe porque hacerlo a mano sale mal, y salio mal la primera vez.** Comparar
con `git diff main HEAD` —dos puntos— incluye lo que `main` gano *despues* de la
bifurcacion: la primera comprobacion manual reporto **13 colisiones con Sol
cuando las reales eran 3**. La herramienta usa siempre la base de fusion.

- **Separa colision de coordinacion de colision de codigo.** `CHANGELOG.md`,
  `docs/ROADMAP.md` y `docs/TRASPASOS.md` los toca todo agente en cada sesion:
  señalarlos igual que un conflicto en `selection.py` haria que nadie leyera el
  aviso.
- **Descarta ramas dormidas por reloj y no por diff.** La fusion con squash
  cambia el parche, asi que una rama fusionada sigue apareciendo "por delante"
  para siempre. Con la ventana en 48 h la salida traia seis ramas mias de hace
  26-46 horas ya fusionadas, y una **invento una colision de codigo**. Con 12 h
  quedan solo las de la sesion en curso.
- **Limite declarado:** ve ramas empujadas, no PR abiertos. Funciona sin red a
  proposito. Al abrir un PR hay que mirar ademas la lista de PR de GitHub.

Regla escrita en `CLAUDE.md` y `AGENTS.md` para que aplique a los dos agentes.

## Lo que la comprobacion encontro al estrenarla

- Sol tiene **tres ramas activas**, la mas reciente de hace 12 minutos
  (`codex/roadmap-7-4-agent-control-plane`, +6 commits).
- El PR #19 ya estaba fusionado y **main habia avanzado con dos PR de Sol**
  (#18 y #20) sin que yo lo supiera.
- La publicacion de los mapas de grosor **no entro en #19**: la empuje despues de
  que saltara el auto-merge. Rebasada sobre main al dia.
- Colision real con Sol: solo `CHANGELOG.md`. Ninguna de codigo.

- 6 tests nuevos, 267 en total. Gate VERDE.

# Los mapas de grosor, visibles en el repositorio 2026-08-09

El usuario no encontraba las muestras coloreadas: estaban en `build/`, que esta
en `.gitignore`, asi que no viajaban con `git pull` ni se veian en GitHub.

- `samples/printability/` versionado, con los doce GLB y una **hoja de contactos
  PNG** que se ve en el navegador sin descargar nada. Se versiona por la misma
  razon que `samples/generated/`: es evidencia, y sin ella la cifra del informe
  no se puede contrastar mirando. Los `.ply` no se versionan (mismo dato, 1,5 MB
  de mas, regenerables).
- `tools/preview_render.py` acepta `face_rgb`: color por cara en vez de color
  plano. Sin eso el relieve se ve pero **se pierde el color, que es donde esta la
  informacion**. El sombreado sigue encima, asi que la forma se sigue leyendo.
  Cuidado con un detalle: `face_index` indexa las caras *visibles*, asi que el
  color hay que filtrarlo igual antes de indexarlo o el mapa miente en silencio.
- `tools/thickness_map.py --sheet` genera la hoja.

## Lo que ensena el mapa y las cifras no decian

El rojo **no esta repartido**: se concentra en el **borde de la base** de casi
todas las piezas y en los **nervios de superficie** de `industrial` y
`temple_ruins`. El cuerpo es azul.

Eso cambia la lectura del 18 % de superficie fina de `industrial`: no es que la
pieza sea fragil, es que **el disco de base se afila hasta desaparecer en su
perimetro**, que es consecuencia geometrica de como se genera la base. Es justo
el tipo de cosa que un porcentaje esconde y un mapa ensena.

# Imprimibilidad integrada en `select` como descarte (ROADMAP 4.5) 2026-08-09

- La medida **se mueve al nucleo**: `src/cartographia_generator/printability/`
  (`grid.py`, `metrics.py`, `__init__.py`). No es estetica: `selection.py` es
  nucleo y no puede importar de `tools/`, y lo comprueba `test_core_layering`.
  `tools/printability.py` (118 lineas) y `tools/thickness_map.py` quedan como CLI.
- Nueva `screen()`: solo lo que sirve para descartar —material fino, resina
  atrapada, islas— **sin el mapa de grosor**, que es la parte cara. Medido sobre
  el templo: **0,34 s** frente a 16 s. Con eso 20 candidatos cuestan ~7 s extra
  en vez de cinco minutos, y un criterio lento es un criterio que nadie usa.
- `CandidateEvaluation.eligible` añade `printable`. Lo que arregla: el unico
  juicio de grosor que habia en `select` era `thickness_score`, un **proxy**
  (volumen partido por area) que no distingue una pieza maciza de una con una
  cavidad cerrada dentro. Un candidato con resina atrapada podia ganar.
- **Si el cribado falla, el candidato NO se descarta**: se marca
  `printability_screened: false`. Descartar por un error propio haria desaparecer
  candidatos en silencio, que es peor que no cribar.
- Regla de capa nueva: `printability` es hoja (no depende de nada del nucleo) y
  `selection` la lista como dependencia.
- 12 tests nuevos, **238 en total**. Gate VERDE. `select` verificado de punta a
  punta: 4 candidatos, todos con cribado, uno con 0,18 mm3 atrapados.

# CORRECCION: el 67,7 % de `bones` era un artefacto mio, no un hallazgo 2026-08-09

Al construir el mapa de color salio a la luz que **el titular del informe anterior
era falso**. `bones` no tiene el 67,7 % del material por debajo de 0,8 mm: tiene
el **1,2 %**. `cactus` no tiene el 39,8 %: tiene el 0,8 %. Ninguna categoria pasa
del 2,3 %.

**Causa.** El mapa de grosor asigna a cada voxel el mayor radio *de una lista*
cuya esfera lo cubre, asi que redondea siempre a la baja. Y lo grave no es que
redondee: es que **salta** segun donde caiga un radio respecto al umbral. Sobre
`bones`, fraccion fina por numero de radios: 14 -> 0,012 · **18 -> 0,677** ·
27 -> 0,012 · 32 -> 0,011 · 64 -> 0,011. Con 18 radios uno cae justo por debajo
del radio del umbral y arrastra media pieza. Un numero que se mueve asi no es una
medida.

**Arreglo.** Nueva `thin_mask()`: responde "¿cabe una esfera del tamaño del umbral
que cubra este voxel?" con **una sola transformada de distancia y sin discretizar
el radio**. Exacta salvo por el voxel, y 60 veces mas rapida que refinar la lista
hasta converger (0,18 s frente a 9 s). El mapa de grosor sigue existiendo pero
**solo tiñe**: da el degradado y los campos `min_mm`/`median_mm`, marcados con
`min_median_are_quantised`. Ninguna decision los usa.

**Regresion añadida** que comprueba las dos mitades: que el mapa oscila con el
numero de radios (con un fixture de bloque grueso + aleta fina, que es el
arquetipo) y que la decision no. Sin la primera mitad nadie entenderia por que
hay dos caminos.

# Mapa de color del grosor 2026-08-09

`tools/thickness_map.py`. Exporta la pieza con color por vertice —rojo bajo el
umbral, gris en el, azul con margen— en `.glb` y `.ply`. Responde "¿donde esta el
material fino?", que es lo que permite decidir; el informe solo dice cuanto hay.

- El corte rojo/gris usa la **misma `thin_mask()`** que el informe: el mapa no
  puede contradecir al numero.
- La fraccion que informa es **de superficie**, no de volumen, y es mayor por
  definicion: en `industrial`, el 18 % de la piel toca material fino aunque solo
  el 2,3 % de la masa lo sea. Se probo suavizar con un entorno para acercarlas y
  era peor: bajaba `industrial` al 1,1 % y **borraba del mapa lo que se quiere
  ver**.
- Limite conocido y no corregido: en una esquina convexa la esfera inscrita es
  diminuta, asi que un cubo macizo sale rojo entero. Corregirlo cegaba el mapa, y
  este proyecto no genera cajas.

- ROADMAP 4.4 **anulada**: nacio del numero equivocado. Nueva 4.6 cerrada.
- 4 tests nuevos, 226 en total. Gate VERDE.

# Hotfix del gate de Windows 2026-08-09

- Sustituye flechas Unicode de la salida de `harness_duel.py` por ASCII para
  evitar `UnicodeEncodeError` cuando Python usa CP1252 con salida capturada.
- Elimina una carrera del test de timeout DCC registrando el PID devuelto por
  `Popen` antes de esperar la terminación del árbol de procesos.

# Analisis de imprimibilidad sin impresora (ROADMAP 4.3) 2026-08-08

`tools/printability.py`. Mide sobre la malla los cinco modos de fallo reales de una
impresora de resina: paredes finas, voladizos, volumen atrapado, islas y cuellos.
No cierra R-02 —solo imprimir lo cerraria— pero acerca el criterio de pantalla a
la fisica, que es la mitigacion declarada del riesgo.

- **Grosor por esfera inscrita** (Hildebrand y Ruegsegger), no por distancia al
  borde: en una pared gruesa la piel esta cerca del exterior y una metrica ingenua
  la marcaria fina. Lo que rompe una pieza es que la pared ENTERA sea fina.
- **Volumen atrapado** por inundacion desde el borde + prueba de contencion por
  region. No se puede usar `voxelized().fill()`: rellena las cavidades, que son
  justo lo que hay que detectar.
- **Prueba de contencion propia** en numpy (Moller-Trumbore vectorizado) para no
  añadir `rtree` como dependencia; se sondea una vez por region, no por voxel.
- **Umbrales declarados, no medidos**, con `declared_not_measured: true` en el
  informe y un test que lo comprueba. Sin impresora no hay calibracion posible.
- **Aviso de resolucion**: el grosor tiene una incertidumbre de un voxel, asi que
  con voxel 0,3 frente a umbral 0,8 el error seria del 37 %. El voxel por defecto
  baja a 0,2 y si no se cumple la regla aparece como hallazgo sobre la MEDIDA.

## Cuatro defectos propios encontrados validando, no razonando

1. **Rasterizado con origen desalineado.** El origen se tomaba de `mesh.bounds`
   en vez de la reticula de los propios voxeles: una caja de 10 mm a voxel 0,4
   perdia **1.801 de 15.625** voxeles y su grosor local media 7,2 mm en vez de 10.
   El mismo patron estaba en `fracture/grid.py`; corregido alli tambien. Solo
   muerde con mallas alineadas al eje y dimensiones multiplo del voxel — sobre las
   muestras organicas la perdida medida es 0.
2. **`voxelized().fill()` destruia las cavidades.** Una esfera hueca de radio
   interior 5 daba 0 mm3 atrapados.
3. **La seccion minima era siempre la punta.** El primer resultado real informo un
   "cuello de 0,25 mm2" que era la cima del templo. Ahora el cuello se restringe a
   capas que cargan al menos el 5 % del volumen, y se añade la carga en mm de
   columna equivalente.
4. **La primera capa contaba como isla, y al arreglarlo se perdio un positivo
   verdadero.** Puse "la capa anterior esta vacia" como condicion y eso silenciaba
   tambien el caso de material que reaparece tras un hueco, que es una isla de
   verdad. Lo que distingue a la base es ser la primera, no tener vacio debajo.

## Consecuencia que no esperaba: la calibracion de SURFACE_BIAS estaba viciada

Se habia calibrado **con una caja**, y la caja era justo la geometria afectada por
el defecto 1. Con la rejilla arreglada, la caja dice que la correccion empeora
(1,021 -> 0,969) y la esfera y el templo dicen que mejora (1,098 -> 1,064 y
1,273 -> 1,180). Se mantiene 0,5 porque lo que el proyecto genera son mallas de
marching cubes; la caja queda escrita como peor caso conocido en un test nuevo.
La salida real de la fractura no cambia: 25/25 estancas, relacion 1,180.

## Primer hallazgo sobre las 12 muestras

Voxel 0,2, umbral 0,8. **`bones` tiene el 67,7 % del material por debajo del
umbral** (grosor mediano 0,75 mm) y `cactus` el 39,8 %. Las doce pasan el gate de
geometria, asi que es un eje de calidad que ninguna prueba anterior miraba.
`temple_ruins` tiene 3 islas e `industrial` 1.

Como leerlo: el numero es una medida; que sea un problema depende de un umbral
**sin calibrar**. Nueva tarea 4.4, y es del usuario: decidir si esas categorias se
rehacen o si 0,8 mm es conservador para su resina.

- 23 tests nuevos, 222 en total. Gate VERDE.

# Duelo de arnes preparado: el experimento que sustituye la politica por un dato 2026-08-08

`tools/duels/harness_duel.py`. Prepara y **valida** el duelo que debe reemplazar
`CROSS_HARNESS_MARGIN = 0.05` —hoy politica prudente tomada de un dato ajeno— por
un numero medido aqui.

- `plan` genera fixtures descontaminados, sus claves y un **esqueleto de
  resultados con `harness` ya puesto**: asi el campo obligatorio no se puede
  olvidar ni rellenar de memoria al final.
- `check` valida el **diseño**, no el resultado. Rechaza: dos modelos distintos
  (ya no aisla el arnes), un solo brazo, brazos que hicieron tareas distintas,
  reparto desigual de intentos por tarea, contaminacion asimetrica e intentos sin
  juez. Un duelo mal diseñado da una cifra igual de convincente que uno bien
  diseñado; este paso lo para antes de que nadie la interprete.
- `resolution()` publica lo que el duelo puede y no puede distinguir **antes** de
  ejecutarlo, y separa la granularidad (limite aritmetico, conocido) de la
  dispersion (limite real, desconocido hasta ejecutar).

**El diseño sale de un calculo, no de la costumbre, y de un conflicto entre dos
exigencias:**

- La puntuacion de auditoria salta `0,5 / defectos`. Con los 7 por defecto del
  generador, un intento salta 0,071 y **no distingue** el efecto de 0,05 buscado.
- Pero pedir los 12 del catalogo devuelve **el mismo conjunto barajado** en las
  dos tareas: dejarian de ser dos tareas y el duelo mediria una sola. Se detecto
  inspeccionando el material generado, no razonando.

Con 6 caben dos tareas **disjuntas** y la media del brazo salta 0,0139.
`--disjoint` busca la primera semilla sin un solo defecto comun (1002 con
`--seed 1000`), y `plan` imprime el solapamiento real y avisa del caso degenerado.

- Circuito verificado de punta a punta con datos simulados: `check` conforme y
  `harness_effects` midiendo. El veredicto sigue diciendo "un solo modelo
  evaluado", que es correcto: un duelo de arnes mide el andamiaje, no reparte
  categorias.
- 33 tests nuevos (`tests/test_harness_duel.py`), 198 en total. Gate VERDE.
- ROADMAP 7.7 cerrada, 7.8 activa: ejecutar los dos brazos en sesiones separadas.

**Lo que no cubre ningun test, y queda escrito en el esqueleto:** la ceguera entre
brazos. Si el segundo brazo lo corre la misma sesion que el primero, el duelo mide
memoria y no arnes.

# El arnes como variable declarada del benchmark 2026-08-08

Origen: lectura del repo y del informe tecnico de Kimi K3
(`docs/EXTERNAL_KIMI_K3_2026-08-08.md`). Ese informe publica el dato que faltaba
aqui: **el mismo modelo, en el mismo benchmark, saca 72,9 con un arnes y 73,7 con
otro**. Describe un defecto propio, no ajeno: los duelos de categoria B de este
repo comparaban Sol en Codex CLI contra Opus en Claude Code y atribuian la
diferencia al modelo.

- `tools/benchmark_score.py`: `harness` pasa a **campo obligatorio** de cada
  intento, y un valor vacio se rechaza — cumplir el esquema sin decir nada era la
  via de escape obvia.
- `summarize()` **falla** si un grupo mezcla dos arneses: la media no describiria
  a ninguno de los dos. Un modelo con dos andamiajes son dos filas.
- `CROSS_HARNESS_MARGIN = 0.05` se suma a la dispersion exigida cuando lider y
  rival no comparten arnes. No prohibe la comparacion —aqui es el caso normal—
  la encarece. **Es politica declarada, no medicion**: el unico dato disponible
  es el 0,008 de K3, una sola observacion en un solo benchmark.
- Nueva seccion `harness_effects`: mide el andamiaje aislado (mismo modelo, dos
  arneses). Hoy sale vacia porque ese duelo no se ha hecho. Es el instrumento que
  permitira sustituir los 0,05 por un numero propio.
- **Defecto latente encontrado al implementarlo:** como el arnes parte los
  grupos, un mismo modelo puede ocupar dos puestos del ranking, y el rival era
  "el segundo puesto". Un modelo podia ganarse una categoria compitiendo contra
  si mismo. Ahora el rival es el mejor resultado de **otro** modelo, con
  regresion.
- Esquema del informe: `cartographia.benchmark-report/1` → `/2`.
- Historico migrado leyendo la columna "Superficie" del ledger, no inventando
  valores. Efecto inmediato: el margen de 0,030 del duelo B queda **por debajo**
  del recargo entre arneses.
- 12 tests nuevos, 165 en total. Gate VERDE.
- `docs/MODEL_REGISTRY.md`: la fila `kimi` (vacia de contenido) pasa a `kimi-k3`
  con superficie y motivo. Sigue en `standby` por la regla del propio registro:
  no se ha ejecutado nada desde el repo.

# Puerto de fractura: la parte que hay que poder cambiar sin que se propague 2026-08-08

- Nuevo paquete `src/cartographia_generator/fracture/`: contrato
  (`FractureRequest`/`FracturePiece`/`FractureResult`), registro de proveedores
  con orden de preferencia, y el informe `cartographia.fracture-report/1` que
  emiten todos por igual. Es el punto: cambiar de herramienta no cambia lo que
  lee el resto del sistema.
- Nuevo proveedor `voxel`, sin ninguna aplicacion externa: solidifica en rejilla,
  siembra por punto mas lejano, reparte por Voronoi con KD-tree y reconstruye
  cada region con marching cubes. Medido sobre `samples/generated/temple_ruins`,
  25 piezas, voxel 0,35: **25/25 estancas, 25/25 de una componente, 3,8 s**, y
  mismo `seed` da STL identicos byte a byte.
- `tools/fracture_adapters.py`: los adaptadores DCC viven **fuera** del nucleo y
  se registran solos. Houdini pasa a ser un adaptador que envuelve el script que
  ya habia, sin reescribirlo; Blender queda como hueco declarado, para que la
  alternativa de R-01 sea un fichero por escribir y no un rediseño.
- `measure_pieces()` mide el resultado en disco en vez de creerse lo que el
  script diga. Un STL vacio no puede pasar por pieza buena.
- `tools/fracture.py`: CLI unica, `--provider` / `--prefer` / `--list`. Por
  defecto `voxel`, que es el que no arrastra restriccion de licencia.
- `SURFACE_BIAS` se **midio**, no se ajusto a ojo. Voxelizar es conservador y
  engorda el solido; corregir medio voxel baja la relacion de volumen de
  1,493/1,273/1,118 a 1,297/1,180/1,067 (voxel 0,7/0,35/0,2) sin bajar nunca de
  1. Quedarse corto seria peor: adelgazar paredes finas es lo que rompe una
  pieza al imprimir.
- Se probo condicionar el cierre morfologico a que la fuente fuera estanca, con
  el argumento de que solo hace falta para soldar sopa de superficies. Medido,
  era peor: la relacion caia de 1,118 a 0,839 a voxel 0,2, porque las paredes
  finas se perforan y los trozos sueltos se descartan. Se revirtio y quedo
  escrito en el codigo para que nadie lo vuelva a intentar.
- `tests/test_core_layering.py`: las reglas de capa no miraban dentro de los
  paquetes, asi que `fracture/` habria entrado sin que ninguna le aplicara.
  Ahora cubren subpaquetes y **fallan si un modulo nuevo no declara capa**.
- 25 tests nuevos (`tests/test_fracture_port.py`), 153 en total. Gate VERDE.
- ADR-0013 y `docs/ARCHITECTURE.md` nivel 3 bis.

# Decision de producto: vendible, con procedencia obligatoria 2026-08-08

- El usuario decide: uso propio, venta de catalogo de bits online y, en el
  futuro, venta del programa. `docs/PRODUCT_CHARTER.md` §4 y §5 pasan de
  PENDIENTE a DECIDIDO, y ROADMAP 5.4/7.6 quedan justificados. ADR-0012.
- **Tres riesgos latentes pasan a activos** y se apilan sobre las mismas 25
  piezas del templo: R-01 (Houdini Apprentice es no comercial y las genero),
  R-13 (el modelo fuente tiene licencia sin verificar; los bits son obra
  derivada) y R-14 (el repositorio no declara licencia ni atribuye
  dependencias). R-13 y R-14 son nuevos, encontrados al registrar la decision.
- Cada uno se documenta con **opciones y contrapartidas**, no con una
  recomendacion unica: son decisiones del usuario, no tecnicas.
- Nueva **Fase 8 — Licencias y procedencia**, que bloquea la venta pero no el
  desarrollo. Incluye 8.4: cadena de procedencia por asset.
- R-02 se reclasifica: el usuario no tiene impresora, asi que "imprime una
  pieza" deja de ser mitigacion valida. Nueva tarea 4.3, analisis de
  imprimibilidad sobre la malla, como sustituto declarado.
- `tests/test_planning_docs.py`: el test de riesgos exigia la palabra literal
  "Mitigacion", lo que obligaba a fingir una respuesta unica donde solo hay
  opciones. Ahora acepta mitigacion, opciones o recomendacion.

# Contrato de la pizarra y compensaciones 2026-08-08

- `tools/task_claim.py`: permisos caducables sobre las tareas. `queue.json` no
  decia quien tenia tomada una tarea, asi que dos agentes podian empezar la
  misma y uno que abandonara la dejaba en `ready` para siempre. Permiso y no
  candado: caduca a las tres horas, asi que el mismo mecanismo que evita
  colisiones detecta al agente caido (`--reap`).
- `tools/agent_compensate.py`: detecta efectos laterales huerfanos —permisos
  caducados, worktrees sin directorio, ramas fusionadas o estancadas— y declara
  el comando que compensa cada uno. Detecta, no ejecuta.
- `tests/test_task_claim.py`: 16 tests. Incluye regresion de un defecto propio
  encontrado ejecutando: la primera version proponia borrar la rama actual,
  porque una rama recien creada figura como fusionada en git.
- ADR-0011 registra la exploracion de ocho patrones multiagente y por que se
  descarto rediseñar la topologia: los huecos no eran de topologia.

# Nucleo hexagonal y division de geometry.py 2026-08-08

- Divide `geometry.py` (383 lineas, cuatro responsabilidades) en `shapes.py`
  (plan → mallas), `voxelize.py` (mallas → una carcasa) y `export.py` (medir y
  escribir). `geometry.py` queda como fachada: la API publica no cambia y
  `cli`, `selection`, el orquestador y los tests siguen importando igual.
- `tests/test_core_layering.py` comprueba las reglas de dependencia analizando
  el AST: el nucleo nunca importa Blender, Houdini ni Unreal, y las capas
  apuntan hacia dentro. Un modulo del nucleo por encima de 300 lineas rompe el
  gate, con excepcion razonada para `strategies.py`.
- Determinismo verificado antes y despues del refactor: los STL de
  `rock_formation`, `temple_ruins` y `terrain` tienen el mismo SHA-256. El
  primer intento rompio la generacion —`build_mesh` llamaba a `mesh_report`,
  que habia cambiado de modulo— y lo detecto esa comprobacion, no la suite.
- `docs/ARCHITECTURE.md` nombra el estilo: hexagonal, con microkernel en las
  estrategias y pipes-and-filters en la generacion. Deuda 1 marcada resuelta.
- ADR-0010 registra la decision y el riesgo asumido.

# Capa de planificacion: producto, arquitectura C4, decisiones y riesgos 2026-08-07

- `docs/PRODUCT_CHARTER.md`: define el producto, lo que NO es, atributos de
  calidad priorizados segun ISO/IEC 25010 y una propuesta de "terminado"
  (MVP-1). Marca explicitamente lo decidido frente a lo pendiente de decision
  del usuario, en vez de inventar objetivos de negocio.
- `docs/ARCHITECTURE.md`: arquitectura documentada con el modelo C4, niveles 1 a
  3, con diagramas Mermaid que GitHub renderiza solo. Incluye la regla numero
  uno (el nucleo no importa DCC) y la deuda arquitectonica reconocida.
- `docs/adr/`: registro de decisiones con plantilla, indice y las nueve
  decisiones estructurales ya tomadas, rescatadas de traspasos y prosa. Cada una
  con opciones descartadas y consecuencias, incluido lo que se pierde.
- `docs/RISKS.md`: registro de riesgos con probabilidad, impacto, dueno y
  mitigacion. Diez abiertos y tres cerrados. El mas grave: Houdini Apprentice es
  licencia no comercial y el objetivo podria ser vender.
- `docs/README.md`: indice de los 40+ documentos con orden de lectura y regla de
  mantenimiento para saber donde va cada cosa.
- `tests/test_planning_docs.py`: invariantes de la capa de gobierno — secciones
  obligatorias del ADR, numeros unicos, indice completo, riesgos con dueno y
  mitigacion, tres niveles C4 presentes, y que el nucleo nunca importe un DCC.
- `AGENTS.md` y `CLAUDE.md` apuntan al indice nuevo y aclaran que `/inicio` y
  `/cierre` son disparadores de Codex, no comandos de Claude Code.

# Benchmark de agentes, revision 2 2026-08-07

- `docs/AI_MODEL_BENCHMARK.md` reescrito con umbrales de evidencia ejecutables.
  El defecto de la revision 1 lo delataban sus propios resultados: asigno "B →
  Sol" y "C → Opus" con **una sola muestra cada uno**, mientras el texto pedia
  n≥3 sin que nada lo hiciera cumplir.
- `tools/benchmark_score.py`: puntua duelos y **se niega** a fijar un rol por
  debajo del umbral. `insufficient` con <3 intentos; `provisional` con <5, con
  una sola tarea o con algun intento contaminado; `established` solo con ≥5
  intentos limpios sobre ≥2 tareas y margen sobre la dispersion combinada.
  Estimador `pass@k` insesgado, y coste/tokens/tiempo como metricas de primera
  clase.
- `tools/duels/seed_audit_fixture.py`: genera un fixture de auditoria nuevo por
  duelo con clave aparte, desde un catalogo de 12 defectos de logica.
  `audit_target.py` esta versionado desde julio, o sea quemado: todo intento
  sobre el queda marcado `contaminated`.
- Auditoria puntuada con penalizacion de falsos positivos
  (`(aciertos - 0.5*FP)/plantados`), mas precision, cobertura y F1.
- Rubrica de cinco ejes para las categorias de juicio humano (D e I).
- `benchmarks/results/historico_2026-07.json`: los duelos previos recodificados.
  Pasados por el puntuador nuevo, **A, B y C salen `insufficient`**, asi que
  `docs/MODEL_ROLES.md` los marca como retenidos en lugar de fingir un dueño.
- Grok registrado con su superficie real (`grok-headless`, CLI headless en
  Codex) y reasignado de DevSecOps —rol que ahora ocupa Claude— a **revisor
  independiente**: el tercer proveedor que el proyecto pedia y el primer rival
  de categoria I. Queda `standby` hasta comprobar sus herramientas.
- `docs/AI_MODEL_BENCHMARK.md` incluye una seccion de limitaciones reconocidas:
  sin linea base humana, sin conjunto reservado real, coste anotado a mano y
  rubrica sin validar.

# Documenta la trampa de las dos protecciones de rama 2026-08-07

- Registra en `docs/MULTI_AGENT_AUTOMATION.md`, `docs/CI_SECURITY.md` y
  `AGENTS.md` que GitHub aplica rulesets (Settings → Rules) y protección clásica
  (Settings → Branches) de forma independiente y acumulativa. El PR #1 quedó
  bloqueado con la CI verde porque una regla clásica exigía aprobación aunque el
  ruleset ya no la pedía, y esa regla no aparece en la pantalla de Rules.
- Documenta el síntoma que lo delata y la recomendación de conservar un solo
  mecanismo, además de que ninguna de las dos configuraciones es verificable con
  un test desde el repositorio.
- Deja escrito que el auto-merge se arma por PR: "Allow auto-merge" habilita la
  función pero no la aplica sola.

# La CI pasa a ser el único gate de fusión 2026-08-07

- Decisión del usuario: un PR se fusiona solo con `gate` y `security` en verde,
  sin requisito de revisión. Se descarta el esquema de dos niveles porque no era
  aplicable — GitHub no permite aprobar tus propios PR y aquí todos salen de la
  misma cuenta, así que el requisito no añadía revisión: solo forzaba un bypass
  de administrador en cada cambio sensible. Claude había recomendado conservarlo
  para las rutas sensibles; queda registrado que la decisión es del usuario.
- `tests/test_ci_workflow_integrity.py`: aguar la CI ahora rompe la CI. Vigila
  que existan los dos jobs, que los permisos sigan de solo lectura, que toda
  action externa esté fijada a un SHA de 40 caracteres, que se instale con
  `--require-hashes` y que Ruff, pip-audit y Gitleaks sigan cableados.
- `tests/test_devsecops_assignment.py`: añade invariantes del deny-list de
  secretos de `.claude/settings.json` y de las reglas de `.gitignore`, que eran
  controles sin test. CODEOWNERS pasa de gate a declaración de propiedad y el
  test lo refleja en vez de afirmar una protección que ya no existe.
- Regla de mantenimiento registrada en `AGENTS.md`: al añadir un control de
  seguridad, añadir su test en el mismo cambio. Sin revisión obligatoria, un
  control sin test no lo protege nadie.

# Hallazgo: el check `security` no era obligatorio 2026-08-07

- El workflow estaba bien, pero el ruleset de `main` solo exigía el check
  `gate`: Ruff, `pip-audit` y Gitleaks se ejecutaban sin bloquear ninguna
  fusión, que es justo el riesgo que 7.2 debía cerrar. **Corregido el mismo
  día**: el usuario añadió `security` como check obligatorio, así que 7.2 queda
  cerrada de verdad.
- Corrige el veredicto del cruce externo en `docs/CROSS_REVIEW_2026-08-07.md`:
  se verificó el contenido del workflow, no si el ruleset lo exige, y ese límite
  no se declaró. Un control configurado no es un control vigente.
- `docs/CI_SECURITY.md`: añade el requisito de que ambos jobs figuren como
  checks obligatorios, y el aviso de que renombrar un job deja de bloquear en
  silencio. Es un ajuste de GitHub, así que ninguna prueba local lo detecta.
- Registra el estado verificado del ruleset y confirma que 0 aprobaciones
  requeridas y "Require review from Code Owners" conviven: la política por
  niveles queda comprobada sobre el PR #1 real.

# Aprobacion por niveles de riesgo 2026-08-07

- Registra la política de aprobación por niveles en
  `docs/MULTI_AGENT_AUTOMATION.md`, con puntero en `AGENTS.md`: nivel 1
  (`src/`, `tests/`, `recipes/`, `docs/`, `samples/`) se fusiona con la CI como
  único gate; nivel 2 (`.github/`, `.claude/`, `.agents/`,
  `tools/model_behavior.py`, `requirements*`, `AGENTS.md`, `CLAUDE.md`) exige
  además aprobación humana vía CODEOWNERS.
- Motivo del cambio: exigir una aprobación manual para todo era un bloqueo, no
  un control — GitHub no permite que el autor apruebe su propio PR y hoy Sol y
  Claude operan bajo la misma cuenta.
- Deja escrito que los subagentes pueden hacer el trabajo de revisión pero no la
  aprobación (comparten el token del coordinador, no tienen identidad de
  GitHub), y que la cuenta máquina aprobadora se crea al llegar 7.4, no antes.
- `tests/test_devsecops_assignment.py`: nuevo test que exige que toda ruta
  declarada de nivel 2 esté realmente en `.github/CODEOWNERS`, y que la política
  documente sus prerrequisitos de GitHub. Sin esto la protección seria
  imaginaria. 10/10 invariantes.
- Pendiente en GitHub (fuera del repo, no vigente hasta hacerlo): activar
  "Allow auto-merge", bajar aprobaciones requeridas a 0 y activar "Require
  review from Code Owners". El intento de armar auto-merge se rechazó porque
  el repositorio lo tiene desactivado.

# Rol DevSecOps asignado a Claude 2026-08-07

- Asigna el rol DevSecOps del proyecto a Claude (`claude-devsecops`), decisión
  del usuario tras comparar Claude frente a Grok. Registrado en el generador
  `tools/model_behavior.py`, en `docs/MODEL_REGISTRY.md`, en `standing_roles` de
  `.agents/tasks/queue.json` y en `AGENTS.md` (que no mencionaba al guardián).
- Nuevo estado `online_readonly`: autónomo para arrancar y auditar, sin shell ni
  escritura, sin fusionar ni desplegar. Nuevo rol `devsecops_guardian_readonly`,
  acotado a la categoría I, distinto del `devsecops_guardian` ejecutable para no
  colisionar en el ledger. Contrato de salida específico para categoría I sin
  ejecución (hallazgos con evidencia, nunca valores de secretos).
- `tests/test_devsecops_assignment.py`: convierte la política en invariante
  ejecutable — si alguien concede escritura, `Bash` o fusión al auditor, el gate
  se pone rojo.
- Cierra tres huecos de seguridad preexistentes que encontró la auditoría del
  propio nombramiento: `.github/CODEOWNERS` (no existía), `permissions.deny` de
  lectura de secretos en `.claude/settings.json` (el único control era una
  instrucción de comportamiento) y reglas de secretos en `.gitignore` (nada
  impedía comprometer un `.env`, y el proyecto usa `MESHY_API_KEY`).
  Los dos últimos verificados ejecutando.
- No resuelto y declarado como tal: CodeQL, Dependabot, secret scanning remoto y
  la activación en GitHub de "Require review from Code Owners".

# Cruce externo de la campaña técnica 2026-08-07

- Revisión cruzada externa ejecutada de 7.2/7.3/5.1/5.2 (estaban pendientes);
  veredictos en `docs/CROSS_REVIEW_2026-08-07.md` y reflejados en el ROADMAP.
- Corrige un defecto real en `orchestrator/workers/contracts.py`: el timeout no
  mataba el árbol de procesos (los nietos sobrevivían); ahora usa process group
  real en POSIX y `taskkill /T` en Windows, con test de regresión.
- Fusiona la auditoría del 26/07 con la reestructura multiagente de main y
  re-aplica en `tools/model_behavior.py` las correcciones que main no llegó a
  incorporar (lista de permitidos en `_can_execute`, normalización de ids,
  error limpio de CLI, rama alcanzable); perfil `opus-5-cloud` registrado.

## 2026-08-06 — Claude Code Opus adapter

- Se añadió el adaptador headless `claude-code-opus` para Claude Code local con
  salida JSON y monitorización cruzada de worktrees.
- El adaptador exige `--allow-agent` y no concede autoridad de commit, push,
  merge ni deploy.
- El prompt del agente incluye la ruta de `worktree_state.json`, que se actualiza
  durante la ejecución con metadatos de cambios, nunca con contenido de archivos.

## 2026-08-06 — Cross-agent worktree monitor

- El Agent Control Plane monitoriza de forma read-only todos los worktrees Git
  mientras hay agentes headless activos.
- Los informes incluyen snapshots inicial/final, eventos intermedios y rutas
  cambiadas por rama, sin leer el contenido de esos cambios.

## 2026-08-06 — Agent Control Plane (7.4 PoC)

- Se añadió un coordinador multiagente local en modo seguro: planifica por
  defecto y solo invoca proveedores incluidos explícitamente con
  `--allow-agent`.
- El coordinador aplica jueces, límites de alcance, redacción de secretos y
  genera informes JSON/Markdown verificables.
- Se registró la superficie `grok-build-cli` para benchmark y trabajo aislado.
- El PoC no concede autoridad para commit, push, merge, deploy ni ejecución DCC
  sensible sin aprobación humana.

# CI segura y dependencias reproducibles 2026-08-05

- Cierra ROADMAP 7.2 con permisos `contents: read`/`pull-requests: read`,
  concurrencia y timeout en CI.
- Fija checkout, setup-python y Gitleaks a SHA completo; añade Ruff, pip-audit y
  secret scanning sin tocar núcleo, DCC ni assets.
- Añade `requirements.in`/`requirements-ci.in` y sus locks con hashes SHA-256,
  además de `docs/CI_SECURITY.md` con el procedimiento de regeneración.

# Campaña técnica previa al arte 2026-08-04

- Reordena el trabajo pendiente para completar seguridad, aislamiento,
  backend, Studio técnico, multiagentes y empaquetado antes de reanudar 2.2.
- Amplía la Fase 5 a un MVP técnico de Cartographia Studio y separa el release
  simulado de la firma/distribución definitiva.
- Añade prompts canónicos y ordenados para migrar el SSD/Windows y activar
  Claude Code en el PC nuevo sin exponer secretos ni repetir verificaciones.

# Flujo protegido y traspaso al PC nuevo 2026-08-04

- Documenta el orden de ejecución real: CI segura → piloto artístico →
  selección/impresión → Cartographia Studio → automatización y distribución.
- Adapta el ritual de cierre al ruleset `protect-main`: rama, pull request y CI
  obligatoria, sin push directo ni bypass sobre `main`.
- Añade un prompt autocontenido para activar Claude Code/Opus en el PC nuevo y
  ejecutar ROADMAP 7.2 como única tarea inicial.

# Arquitectura multiagente y DevSecOps 2026-08-03

- Registra `opus-5-desktop` como futuro arquitecto-integrador DCC y director
  artístico, bloqueado en `planned` hasta verificar herramientas locales.
- Amplía el benchmark con la categoría I (`DevSecOps and CI/CD`) y el rol
  `devsecops_guardian`, con alcance limitado y sin auto-merge ni despliegue.
- Añade el subagente Claude Code `devsecops-guardian` sin shell ni escritura y
  documenta la evolución por fases hacia CI segura, worktrees y coordinación
  multiagente auditable.

# Benchmark Meshy 2026-07-27 — 24 conceptos por categorías

- Genera con Meshy 6 dos variantes para cada una de las 12 categorías y
  conserva una lámina comparativa.
- Valida los 24 STL con `trimesh`: 616.292 triángulos, 0/24 watertight,
  0/24 de una componente y 5–212 componentes por modelo.
- Documenta Meshy como fuente de concepto artístico, no como generador directo
  de maestras imprimibles; ROADMAP 2.2 continúa abierto.

# Auditoría CI 2026-07-26

- Rol temporal de Opus como CI: contrastar entregas de Sol y corregir defectos.
- `tools/preview_render.py`: rasterizador propio (numpy/Pillow/scipy) con z-buffer,
  culling, sombreado de cavidad y antialiasing. Permite ver assets sin Blender.
- `tools/artistic_metrics.py` (ROADMAP 2.5): métricas de calidad artística más
  allá de watertight, calibradas contra fallos reales. Doc en `docs/ARTISTIC_METRICS.md`.
- `tools/model_behavior.py`: corregidos 5 defectos reales hallados auditando —
  perfiles que declaraban ejecución sin comandos (6 de 8 categorías de `sonnet`),
  normalización asimétrica de identificadores, traceback en error de uso y una
  rama inalcanzable. Añadido el perfil `opus-cloud` (online, sin DCC; renombrado
  a `opus-5-cloud` al fusionar con la reestructura multiagente).
- `tests/test_model_behavior_ci.py` y `tests/test_preview_and_metrics.py`:
  regresiones de cada defecto confirmado, incluido un falso positivo de la
  propia métrica nueva.
- `docs/AUDIT_SOL_2026-07-26.md`: informe completo, con lo que está bien, los
  defectos, los huecos de cobertura del gate y el hallazgo de fondo
  ("validado" mide imprimibilidad, no calidad artística).

# Benchmark multi-modelo 2026-07-26

- Añade perfil temporal `opus-5-phone`: Opus 5 en telefono queda como
  arquitectura/revision conceptual sin capacidad de cerrar repo, tests, `trimesh`
  ni DCC.
- Actualiza roles y rituales temporales de inicio/cierre para Opus 5 movil.
- Recomprueba el duelo DCC templo real con `score_bits.py`: Sol conserva 25/25
  imprimibles; Opus 4.8 conserva 32/33 imprimibles y 33 bits generados.
- Añade benchmark de modelos agentes independiente de Opus/Sol: categorias A-H,
  registro de modelos, comportamientos generados y ledger separado.
- Añade `tools/model_behavior.py`, CLI puro que genera rol, alcance, comandos,
  restricciones y prompt desde `modelo + categoria`.
- Añade tests para cobertura A-H, Claude offline, DCC local con Sol y modelos API
  que requieren verificacion local.

# Banco tecnológico 2026-07-25 — 24 prototipos DCC

- Añade un arnés Houdini reproducible con dos variantes para cada una de las
  12 categorías, usando seis familias reales: VDB/Mountain, HeightField Erode,
  RBD Material Fracture, L-system, Copy to Points y curvas/sweep.
- Añade validación trimesh y test del manifiesto 12×2.
- Ejecución real en Houdini 22.0.368 a voxel 0,35 mm: 24 STL en 41,704 s;
  24/24 watertight, 24/24 una componente, 24/24 dentro de receta, 329.280
  triángulos y 43.970,21 mm³ de volumen total.
- Blender 5.2 renderizó 24 PNG y Pillow compuso una hoja comparativa; los 25
  PNG y ambos informes JSON quedan versionados en `docs/`.

# Fábrica física 2026-07-25 — asentamiento RBD de escombros

- Añade `tools/houdini_rbd_rubble_test.py`: carga bits fracturados, simula su
  caída con Bullet y exporta caché RBD, OBJ crudo, escena HIPNC y STL fusionado.
- Añade `run_houdini_rbd_test_windows.bat` para ejecutar Houdini y el juez
  trimesh con un solo comando.
- Corrida real: 25 cuerpos inmóviles (`v=w=0`) en el fotograma 144, 43,20 s; salida de
  65,03 mm y 352.090 triángulos, watertight y una componente.
- Dos ejecuciones con semilla 7 generaron el mismo SHA-256. La valoración de
  Houdini frente a Unreal Chaos queda en `docs/PHYSICS_RUBBLE_TEST.md`.

# Cierre 2F.3 2026-07-25 — fractura de templo real

- Versiona la solución Opus `tools/houdini_fracture_solid.py` y completa el
  benchmark DCC simétrico sobre `objTemple.obj`.
- Ejecución limpia Opus con Houdini 22.0.368: termina en 51,086 s y exporta
  33 bits para 25 pedidos; el juez mide 32/33 watertight y 33/33 de una
  componente (20–30.128 triángulos/bit).
- Revalidación cruzada Sol: 25/25 watertight, 25/25 de una componente y recuento
  exacto. Se cierra ROADMAP 2F.3 y Sol gana el primer duelo DCC (confianza baja,
  n=1).

# Duelo D 2026-07-24 — arquitectura Sol

- Añade `docs/duels/arch_sol.md`: propuesta de catálogo reproducible,
  consultas `asset_pools` materializadas como `plan.instances`, composición
  determinista de peana y métricas de selección compatibles con el núcleo.

# Duelo C 2026-07-24 — auditoría Sol

- Añade `docs/duels/audit_sol.md`: siete defectos lógicos reproducibles del
  fixture `tools/duels/audit_target.py`, con línea, consecuencia y casos
  mínimos ejecutados. El fixture no se modifica.

# Benchmark núcleo 2026-07-24 — filtro de bits (Sol)

- Añade `tools/filter_bits_sol.py`: copia únicamente STL watertight, de una
  componente y con volumen físico igual o superior al umbral; informa razones
  de descarte y errores de carga sin abortar el lote.
- Añade `tests/test_filter_bits_sol.py`: comprueba una caja válida, una malla
  degenerada, limpieza de STL obsoletos y argumentos inválidos.
- `pytest`: 10 tests + 36 subtests en verde. `tools/session_check.py`: VERDE.
  Tiempo medido desde inicio hasta gate verde: 160,828 s.

# Benchmark DCC 2026-07-24 — fractura sólida del templo (Sol)

- Añade `tools/houdini_fracture_solid_sol.py`: solidifica el OBJ-sopa mediante
  VDB SDF, conserva el sólido principal, fractura con Voronoi determinista,
  aplica erosión Mountain + PolyBevel y sella cada bit de nuevo con VDB.
- Ejecución real con Houdini 22.0.368 (`--pieces 25 --seed 7 --detail`):
  25/25 STL exportados en 47,75 s.
- Juez `tools/score_bits.py build/fracture_sol --label sol`: 25/25 watertight,
  25/25 de una componente, 10.490–71.820 triángulos por bit.

# Validación geométrica completa 2026-07-24

- Añade `tools/validate_geometry.py`, arnés reutilizable que carga STL con
  trimesh, compara dimensiones con la receta y genera un informe agregado.
- Añade un test que genera y valida las 12 categorías a voxel 1,4 para CI.
- Genera las 11 categorías pendientes a resolución final 0,35 mm, reutiliza la
  `rock_formation` ya verificada y confirma 12/12 watertight, de una componente
  y dentro de límites. Evidencia en
  `docs/GEOMETRY_VALIDATION_ALL_035_2026-07-24.json`.

# Validación 2026-07-24

- Regenera `rock_formation` a resolución final de 0,35 mm con Python 3.13.13.
- Verifica independientemente el STL con trimesh 4.12.2: una componente,
  `is_watertight=True`, 47.644 triángulos, volumen 2.831,9407 mm³ y dimensiones
  31,5068 × 27,6697 × 14,8538 mm dentro del límite 32 × 28 × 24 mm.
- Confirma las exportaciones STL, OBJ y GLB, además del plan y el informe JSON.
  La evidencia reproducible queda en `docs/ROCK_FORMATION_035_REPORT_2026-07-24.json`.

# 5.1.0

- Añade el comando `select` para generar semillas derivadas reproducibles y
  seleccionar múltiples candidatos.
- Puntúa carcasa cerrada, componente única, límites, apoyo, altura, volumen y un
  proxy de grosor medio.
- Combina un 65 % de calidad con un 35 % de diversidad para elegir finalistas.
- Reconstruye y exporta únicamente los candidatos elegidos a la resolución final.
- Añade `selection_report.json`, pruebas de determinismo y un comando Windows
  reproducible para seleccionar 5 variantes de 20.

# Validación 2026-07-22

- Verifica instalación, compilación y 5/5 pruebas con Python 3.13.13.
- Verifica `rock_formation` a 0,35 mm: una componente cerrada, dentro de límites
  y con STL, OBJ, GLB, plan e informe exportados.
- Documenta entorno, diferencias y comandos reproducibles en
  `docs/VALIDATION_2026-07-22.md`.

# 5.0.0

- Sustituye el planificador exclusivo de rocas por doce estrategias.
- Añade generador de malla independiente de DCC basado en voxelización.
- Añade textura geométrica, sustracciones, base plana y una sola carcasa.
- Añade STL, OBJ, GLB, PLY, plan e informe JSON.
- Añade assets maestros externos opcionales.
- Añade adaptadores de importación para Blender, Houdini Apprentice y Unreal.
- Añade recetas, muestras y pruebas para todas las categorías.
# Aislamiento de tareas y roles standby 2026-08-05

- Añade manifiestos JSON validados y `tools/phase_start.py` para seleccionar la
  siguiente tarea lista y crear un worktree aislado sin lanzar agentes externos.
- Deja Claude Code/Opus y Kimi en `standby` hasta verificar sus superficies,
  versiones y jueces reales; actualiza el protocolo para arrancar sin esperar
  confirmación conversacional.
# Backend persistente del orquestador 2026-08-05

- Añade SQLite/WAL, historial de eventos, estados explícitos, recuperación tras
  reinicio, cancelación cooperativa y reintentos limitados.
- Integra el store en la API local y prepara automáticamente la cola de ROADMAP
  5.2; Claude Code y Kimi continúan en `standby`.
# Contratos y timeouts de workers DCC 2026-08-05

- Añade contrato machine-readable de capacidades, aislamiento y timeout para
  workers locales.
- Blender usa un subprocess con límite duro y reporta `ok`, `error` o `timeout`;
  Unreal declara su frontera Remote Control sin sondeo implícito.
- Añade pruebas sin DCC real y deja ROADMAP 5.3 preparado en la cola automática.
# 2026-08-06 - Reacciones por rol y terminologia del roadmap

- El monitor clasifica cambios de worktrees y genera reacciones por rol en
  `worktree_state.json`, `report.json` y `summary.md`.
- Las reacciones son auditables y requieren aprobación humana; siguen bloqueados
  merge, push a `main`, deploy y DCC no confiable.
- El roadmap fija `fase`, `tarea`, `subtarea`, `cola activa` y `gate` como
  vocabulario único; `etapa` deja de ser un término operativo.
- La auditoría previa a publicación corrigió tres huecos: Claude arquitecto pasa
  de `acceptEdits` a `plan`, los commits limpios también disparan reacciones y el
  prompt deja de persistirse dentro del comando registrado.

# 2026-08-07 - Cartographia Studio MVP tecnico (5.3)

- Añade catálogo de recetas versionado en `/api/recipes` y carga automática en el editor web.
- Corrige la carga del editor para conservar los parámetros reales de cada receta en vez de sustituirlos por secciones vacías; el historial ya no presenta trabajos sin medir como fallos geométricos.
- Restaura los módulos vendorizados oficiales minificados `three.module.min.js` y `three.core.min.js` de Three.js 0.185.1 y añade una regresión: sin ellos el HTML aparecía, pero ningún módulo de Studio llegaba a ejecutarse.
- Añade historial durable en `/api/jobs`, procedencia y métricas geométricas en cada resultado del núcleo.
- Añade comparación técnica de 2 a 5 trabajos en `/api/compare`, con deltas de triángulos, volumen y dimensiones.
- Amplía la interfaz local con cola/historial, selección de variantes, visor GLB y comparación.
