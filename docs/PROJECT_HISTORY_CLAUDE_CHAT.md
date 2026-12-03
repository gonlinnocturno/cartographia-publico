# Historial técnico del proyecto — exportación de conversación con Claude

Documento de consulta bajo demanda (no se carga en cada sesión de Claude
Code — `CLAUDE.md` apunta aquí cuando hace falta contexto profundo). Cubre
**dos proyectos hermanos** que han evolucionado en paralelo, sobre el mismo
objetivo: generación procedural de terreno/escenografía para Warhammer 40.000,
Age of Sigmar y Warhammer Underworlds, imprimible en 3D.

---

## Mapa de los dos proyectos

| | Proyecto A — "Cartographia Hexis" | Proyecto B — "Cartographia Codex Workspace" (este repo) |
|---|---|---|
| Qué es | Generador de **tableros hexagonales modulares** completos (mesa entera) | Generador de **assets/piezas individuales** (rocas, ruinas, cristales…) con selección de variantes |
| Núcleo | JavaScript (portado idéntico a Python/GDScript) | Python puro |
| Plataformas | HTML 2D, HTML 3D (Three.js), Godot, Blender (imprimible + visual) | Blender, Houdini (Apprentice), Unreal — vía adaptadores + orquestador |
| Estado | 4 entregables completos y verificados, entregados como zips sueltos | Repo sin git todavía; núcleo 5.1 verificado de forma independiente |
| Dónde vive | Solo en esta conversación (zips descargados por el usuario) | Este workspace — candidato a ser el repositorio real |

**No están fusionados.** Es una decisión pendiente del usuario si conviene
unificarlos (por ejemplo: Codex Workspace genera las piezas sueltas, Hexis
las coloca en el tablero) o mantenerlos separados. No lo hagas sin que te lo
pidan explícitamente.

---

## Proyecto A — Cartographia Hexis (tablero hexagonal)

### Núcleo determinista (idéntico bit a bit en las 3 implementaciones)

PRNG `mulberry32` + hash 2D/3D propios + ruido de valor (`vnoise`) + fBm de 4
octavas. Paridad verificada explícitamente:
`fbm(12.3, 7.7, 8471) = 0.4764` — idéntico en JavaScript, GDScript y Python.

Retícula hexagonal *pointy-top*, inclusión robusta contra el rectángulo de la
mesa (vértice dentro / centro dentro / esquina de mesa dentro del hexágono),
recorte Sutherland–Hodgman para las losetas de borde. 8 biomas (imperialis,
mechanicus, ceniza, jungla, hielo, desierto, volcánico, tóxico), presets de
planeta que sesgan la distribución de biomas.

Terreno estilo Grand Tournament: pool de huellas rectangulares con simetría
de 180°, colocación determinista sin solapes con objetivos ni entre sí.

### Sistema de coherencia modular (el diseño más importante de este proyecto)

Problema que resuelve: si imprimes losetas hexagonales por separado para
recombinarlas libremente en cualquier partida (no solo reensamblar un mapa
fijo), los bordes de biomas distintos chocan visualmente al juntarlos.

Solución adoptada (de tres exploradas — bordes neutros / Wang tiles con
encaje real / híbrido): **término medio con 2 categorías de borde**.

- Todo bioma funde su color hacia un tono neutro compartido (`#4d4a3f`) según
  se acerca al borde de la loseta — el degradado llega a neutro exactamente
  en el **punto medio del lado** (donde dos losetas se tocan de verdad), no
  en el vértice — esto fue un bug real, corregido usando la apotema
  (`R·√3/2`) como radio del degradado en vez del circunradio.
- Solo Imperialis y Mechanicus ("biomas construidos") proyectan muro/
  estructura hasta el borde real en 0, 1 o 2 de sus 6 lados (elegido por
  semilla: <22% → 0 lados, <75% → 1, resto → 2), marcado con una muesca
  ámbar ▲ — guía visual opcional de alineación, nunca obligatoria.
- Implementado de forma independiente y verificada en las 3 plataformas:
  - 2D: gradiente radial en canvas + cuñas geométricas.
  - 3D web (Three.js): color de vértice interpolado (Gouraud) en malla
    generada por triangulación en abanico desde el centroide + cuñas
    extruidas con material propio + pip de aviso (cono de 3 lados).
  - Godot: mismo enfoque de color de vértice vía `SurfaceTool`.
  - Verificación: no se puede comparar color de píxel renderizado (la
    iluminación 3D lo distorsiona) — se verifica leyendo el **atributo de
    color de vértice crudo** antes de cualquier luz: centroide = 100% color
    de bioma, anillo exterior = 100% neutro, cuñas y muescas 1:1.

### Diseño físico imprimible (Blender)

- Loseta base: 6 mm de alto. Placa de terreno: 6 mm. Pila de 2 = 12 mm
  (requisito del usuario: ≤ 15 mm).
- Apilable en **cualquier posición** de la retícula de 1″ del tablero:
  hoyuelos Ø5.8×1.6 mm en las bases, pivotes Ø5×1.4 mm en las placas —
  registro sin imanes, porque la retícula de registro coincide con la
  retícula de medidas del propio juego.
- Troceado automático si una placa excede la cama de impresión (mitades con
  pivotes de unión horizontales, macho/hembra Ø4/Ø4.6).
- Hueco de 40 mm en las placas de 40k: en la 11ª edición los objetivos son
  escenografía (Chapter Approved 2026-27, 6 tokens de objetivo) — las placas
  apilables del usuario son literalmente los objetivos del juego.
- Underworlds: hexágonos de 40 mm con grabados por tipo (inicio=anillo,
  waystone=anillo doble, stagger=3 barras, bloqueado=+2mm y X), disposición
  **procedural original** con simetría 180° — nunca copia de tableros GW
  reales (motivo: derechos de autor de diseño).
- Bugs de malla encontrados y arreglados durante el desarrollo: vértices
  duplicados tras el recorte de borde (`dedupe_poly` + `remove_doubles`),
  malla de fuente (texto grabado) sucia para booleanas (weld + triangulate),
  uniones en T no-manifold tras `dissolve_limit` (reparación iterativa por
  colapso de aristas con >2 caras).

### Fábrica procedural de assets (sin GLB externos)

Inspirada en el sistema híbrido de rocas de J. Mercado (referencia:
artstation.com/godstepson, proyecto Qr8gXx). 15 generadores por semilla
(roca, grupo de rocas, cristal, pino, árbol, árbol muerto, cactus, duna,
seta, muro en ruinas, columna, tubería, chimenea, bloque hab, barril) usando
ruido 3D determinista (`hash3`/`vnoise3`/`fbm3`) + bmesh. Grupo de Geometry
Nodes `CH_RocaHibrida` que dispersa "chunks" de roca sobre cualquier malla
base esculpida a mano — mismo patrón que la referencia.

**Acabado de forma y textura** (iteración posterior, sobre un motor externo
"Scenario Composer 3.0" que el usuario subió): facetado angular tipo granito
fracturado (`facet_pass`, con reparación de manifold post-`dissolve_limit`) +
horneado de color de vértice (`bake_vertex_shading`: paletas por familia,
oscurecido de cavidades por curvatura, polvo/depósito cenital) + material
PBR que lee ese color de vértice y añade ruido de rugosidad/bump. El color
de vértice **sobrevive a la exportación GLB** (atributo `COLOR_0`) y se ve
igual en el visor web que en Cycles/EEVEE — verificado leyendo los bytes del
GLB directamente (no solo confiando en el render).

### Entregables (zips sueltos, no en este repo)

- `cartographia-hexis.html` — planificador 2D maestro (despliegues oficiales
  CA 2025-26, manifiesto de losetas, guía de construcción física, export PNG)
- `cartographia-hexis-3d.html` — visor 3D en navegador (Three.js r128, sin
  dependencias de build, cámara orbital propia)
- `cartographia-hexis-godot.zip` — proyecto Godot 4.3+, probado en Godot
  4.4.1 real (headless + xvfb), con 56 assets Kenney CC0 + fallback a
  primitivas
- `cartographia-blender.zip` — script único con todos los modos: imprimible
  (3 sistemas de juego), visual con Geometry Nodes, fábrica procedural,
  catálogo de assets. Historial de bugs de contexto de Blender (`bpy.ops`
  dependientes de interfaz) resuelto reescribiendo con `bmesh`/`depsgraph`
  en vez de operadores — funciona igual desde terminal que desde la pestaña
  Scripting.

### Datos de la 11ª edición verificados por búsqueda web (2026)

Chapter Approved 2026-27: 6 cartas de despliegue, 10 Force Disposition, 30
misiones primarias; objetivos ahora son escenografía con 6 tokens. AoS
General's Handbook 2026-27: 12 battleplans, mesa 60×44″, regla de colocación
de terreno (4 pequeños + 4 medianos, >3″ de bordes, >3″ de objetivos, >6″
entre sí). Underworlds: tablero único de doble cara, 16.5×18″.
**Pendiente real**: las medidas exactas de los 6 despliegues del CA 2026-27
no estaban publicadas en fuentes consultables en el momento de escribir esto.

---

## Proyecto B — Cartographia Codex Workspace (este repositorio)

### Qué es

Generador de piezas individuales (no tableros completos): 12 categorías
(`rock_formation`, `temple_ruins`, `terrain`, `roots`, `fungi`, `plants`,
`cactus`, `coral`, `bones`, `crystals`, `industrial`, `alien_organic`),
independiente de DCC — genera malla voxelizada sólida y exporta a
STL/OBJ/GLB/PLY + `plan.json` + `report.json`. Blender/Houdini/Unreal son
adaptadores opcionales que importan ese resultado, no generadores en sí.

### Por qué Python es la decisión correcta para este núcleo (no en general)

Discutido explícitamente con el usuario. Razones específicas a este caso, no
una afirmación universal:
1. Es el idioma común de las tres APIs de destino (`bpy`, `hou`, `unreal`).
2. El trabajo pesado real (voxelización, marching cubes, booleanas) corre en
   NumPy/SciPy/scikit-image/trimesh — código C/Fortran compilado por debajo;
   Python solo orquesta.
3. Generación **offline** (para imprimir), no en tiempo real — no hay
   presupuesto de frame que respetar, así que la velocidad de desarrollo
   pesa más que la de ejecución.
4. El determinismo (mismo PRNG/ruido a mano, con enteros de 32 bits
   controlados) es una decisión de implementación, no algo que Python regale
   — se tendría que hacer igual en cualquier lenguaje.
5. Sería la elección **equivocada** para generación en tiempo real dentro de
   un motor de juego — ese no es este caso.

### Historial de versiones

- **5.0.0**: sustituye el planificador exclusivo de rocas por 12 estrategias;
  generador de malla independiente de DCC basado en voxelización; textura
  geométrica, sustracciones, base plana, carcasa única; exportadores
  STL/OBJ/GLB/PLY + plan/informe; assets maestros externos opcionales;
  adaptadores Blender/Houdini Apprentice/Unreal; recetas y tests para las 12
  categorías.
- **5.1.0** (verificado de forma independiente el 2026-07-23 — ver
  `docs/TRASPASOS.md` para el detalle completo de la verificación): comando
  `select` — genera N candidatos por semilla derivada, puntúa imprimibilidad
  real (carcasa cerrada, componente única, límites, apoyo, altura, volumen,
  proxy de grosor medio) y diversidad (65% calidad / 35% diversidad),
  reconstruye y exporta solo los finalistas a resolución final. Nuevo módulo
  `selection.py` (240 líneas). 2 tests nuevos de determinismo.

### Metodología de verificación (importante — cómo se decide qué es "real")

Este proyecto tuvo un incidente que definió el proceso: un primer zip
etiquetado "trabajo de Codex" resultó ser, tras comparación, idéntico al
paquete base sin cambios reales (mismo timestamp interno en una ventana de
11 minutos, sin diffs de código). La respuesta no fue confiar más — fue
**verificar de forma independiente en vez de leer lo declarado**:

- Recalcular todos los hashes de un `FILE_HASHES.sha256` contra los archivos
  reales del paquete, no asumir que coinciden porque el documento lo dice.
- `diff -rq` contra la línea base conocida para ver el alcance REAL del
  cambio, no el alcance declarado en el changelog.
- Ejecutar `compileall` + la suite de tests uno mismo, no citar el número
  del informe.
- Recalcular las métricas de malla (dimensiones, triángulos, watertight,
  volumen) con trimesh de forma independiente y compararlas cifra a cifra
  contra lo declarado.
- Cuando aparece una discrepancia aparente (p. ej. recuento de triángulos
  distinto entre el informe de selección y el STL final de un candidato),
  **investigarla y explicarla**, no ignorarla ni asumir que es un error —
  en ese caso se debía a que la evaluación usa un voxel más grueso (0.8 mm)
  que la exportación final de los elegidos (0.35 mm), documentado en el
  propio changelog.

Este es el estándar que debe seguir cualquier IA (Claude Code incluida) al
recibir trabajo de otra sesión o de otra herramienta: **verificar, no leer**.

### Orquestador multi-herramienta (prototipo, construido en paralelo — no vive en este repo todavía)

FastAPI local con cola de trabajos en hilo de fondo, cadena
`receta → núcleo → Blender (subproceso headless) → Unreal (Remote Control
API por HTTP)`. Decisión de arquitectura clave: **las tres herramientas no
se integran igual**:
- Blender: subproceso headless real (`blender --background --python`).
- Houdini: `hython` headless — Apprentice tiene marca de agua y restricción
  de export comercial, pendiente de resolver el flujo exacto.
- Unreal: **no tiene headless para importar assets** — se le habla por HTTP
  a un editor ya abierto vía su Remote Control API. El puente construye un
  script Python que el propio editor ejecuta, y como
  `ExecutePythonCommand` no devuelve valores, el script del editor escribe
  su resultado a un JSON temporal que el puente lee de vuelta (con
  reintentos) para saber la ruta real del asset creado.
- Principio de diseño: **degradación con elegancia** — cada etapa es
  opcional; si la herramienta no está disponible, esa etapa queda
  `skipped`/`error` con instrucciones claras y la cadena entera sigue
  (verificado explícitamente: sin Blender y sin Unreal, el pipeline igual
  entrega la malla y termina en `done`).
- Bugs de robustez encontrados: excepción en hilo de fondo tumbaba el
  servidor entero (arreglado con `except BaseException` en el bucle del
  worker); colisión de la clave `status` al hacer `**res` sobre un dict que
  ya contenía esa clave.
- Escalado mm→cm al importar en Unreal (`set_actor_scale3d(0.1)`), porque el
  núcleo trabaja en milímetros y Unreal en centímetros.

### Proceso de trabajo entre IAs (gobernanza)

Documentado en `docs/WORKFLOW_IA.md` y `docs/TRASPASOS.md`. Resumen:

- **Principio rector**: una única fuente de verdad — el repositorio git
  (todavía pendiente de crear en este workspace). Sin esto, es imposible
  distinguir "cambió algo" de "se re-subió lo mismo" (exactamente lo que
  pasó con el primer zip de Codex).
- **Roles definidos por acceso a herramientas, no por qué modelo es "mejor"**:
  quien tiene manos sobre el repo real (Codex en su pestaña, o Claude Code)
  puede implementar y verificar; quien solo tiene una superficie de chat sin
  repo (ChatGPT en pestaña normal) queda como asesor/segunda opinión, nunca
  como primera pasada de diseño ni implementador de confianza — esto aplica
  igual sea cual sea el modelo por debajo (se corrigió explícitamente tras
  confundir "modelo más listo" con "acceso a herramientas" en una iteración
  anterior de este mismo documento).
- **Definition of Done**: compila, tests pasan, geometría verificada con
  trimesh si aplica, cambios en `CHANGELOG.md`, commit hecho, limitaciones
  dichas explícitamente — nunca "debería funcionar".
- **Protocolo de traspaso**: 4 líneas por sesión (qué cambió / qué se
  verificó y cómo / qué queda pendiente), en `docs/TRASPASOS.md`.

### Conectores y herramientas — estado a fecha de este documento

- GitHub está conectado a nivel de cuenta de Claude (confirmado por captura
  de pantalla del usuario en Configuración → Conectores), pero los
  conectores se cargan al **inicio** de cada conversación — activarlo no lo
  inyecta retroactivamente en un chat ya abierto. Solución: conversación
  nueva + verificar el conector activado explícitamente ahí.
- Claude en Chrome: probado, no conectado en la conversación donde se
  necesitó.
- GPT-5.6 Sol: modelo usado por el usuario en ChatGPT, en dos superficies —
  pestaña de chat normal (sin acceso a archivos/repo) y pestaña Codex (con
  acceso real). La distinción de rol en `WORKFLOW_IA.md` es por superficie,
  no por modelo.

---

## Siguiente paso recomendado (al abrir esto en Claude Code)

1. Confirmar que este workspace (5.1 verificada) es el contenido correcto
   para el primer commit — no la 5.0 antigua.
2. `git init`, commit inicial, repo privado en GitHub (conector ya
   disponible en cuenta — usar en una conversación nueva si hace falta desde
   claude.ai, o directamente desde Claude Code si tiene acceso al sistema
   de archivos local).
3. Decidir si Blender/Houdini/Unreal se prueban de verdad ahora (con las
   apps reales instaladas) antes de seguir añadiendo funcionalidad al
   núcleo — recomendado, dado el patrón ya visto de features que se acumulan
   sin verificación contra las herramientas reales.
4. Decidir si el Proyecto A (Hexis) se integra en este repo o se mantiene
   separado — no asumir ninguna de las dos sin preguntar al usuario.
