# Benchmark de modelos agentes

Compara cualquier modelo agente que participe en Cartographia. La unidad de
comparación no es el modelo:

```text
modelo + superficie + herramientas + estado + categoría + juez
```

**Revisión 2 (2026-08-07).** La revisión 1 tenía un defecto de método que sus
propios resultados delatan: asignó "B → Sol" y "C → Opus" con **una sola muestra
cada uno**, mientras el texto de `docs/MODEL_ROLES.md` pedía n≥3 sin que nada lo
hiciera cumplir. Esta revisión hace cumplir los umbrales con una herramienta, no
con una frase.

## Qué cambió y de dónde sale

Cada endurecimiento copia una práctica establecida, no una intuición:

| Cambio | Práctica de referencia |
|---|---|
| Varios intentos por duelo y `pass@k` en vez de una pasada | Terminal-Bench ejecuta cada combinación modelo+agente **al menos cinco veces** (32.155 intentos) para controlar varianza |
| Estimador `pass@k` insesgado `1 - C(n-c,k)/C(n,k)` | HumanEval/Codex |
| Fixtures **nuevos por duelo**, con marca de contaminación por intento | SWE-Bench Verified quedó expuesto a contaminación y OpenAI recomendó SWE-Bench Pro; SWE-rebench automatiza la evaluación descontaminada |
| Precisión, cobertura y **penalización de falsos positivos** en auditoría | CyberSOCEval: ningún benchmark previo reportaba tasa de falsos positivos, "la métrica que determina la usabilidad real" |
| Coste, tokens y tiempo como métricas de primera clase, no como categoría aparte | Terminal-Bench añadió contabilidad explícita de tokens y coste de API |
| Rúbrica explícita y segundo evaluador donde el juez es humano | Terminal-Bench valida su juez LLM contra 120 trazas etiquetadas por humanos (90 % de acuerdo) |
| Conjunto reservado que no se publica | SWE-Bench Verified mantiene un conjunto privado para detectar sobreajuste |

## Principios

- **Modelo no es superficie.** El mismo modelo en chat, API, CLI local o nube
  tiene capacidades operativas distintas.
- **Un intento no es un resultado.** Un duelo son varios intentos; un veredicto
  exige `n` mínimo, varias tareas y margen sobre la dispersión.
- **Un fixture versionado está quemado.** Si el material ya está en el repo,
  cualquiera pudo verlo: el intento se marca `contaminated` y no sostiene un
  veredicto firme.
- **Los falsos positivos cuestan.** Un auditor que reporta veinte defectos para
  acertar siete no es mejor que uno que reporta siete.
- **Las tareas DCC no se aprueban por texto.** Houdini, Blender o Unreal deben
  correr de verdad cuando la categoría lo requiera.
- **Un modelo no disponible no pierde.** Se registra su estado y sus duelos
  quedan pendientes, no fallidos.
- Los resultados son evidencia **de este proyecto**, no una sentencia universal.

## Categorías

| Cat | Área | Juez |
|---|---|---|
| A | Núcleo Python y tests | `python tools/session_check.py` |
| B | Scripting DCC | ejecución real DCC + `trimesh`/`score_bits.py` |
| C | Auditoría y verificación | precisión/cobertura contra clave, con penalización de falsos positivos |
| D | Arquitectura cruzada | rúbrica humana (abajo) + encaje con el repo |
| E | Velocidad acotada | tiempo de reloj hasta gate verde |
| F | Contexto largo del proyecto | resumen exacto de reglas, traspaso y siguiente acción |
| G | Pipeline de assets 3D | watertight, dimensiones, cleanup time y PNG/render |
| H | Coste, privacidad y localidad | coste, ruta de datos y posibilidad local/API/cloud |
| I | DevSecOps y CI/CD | workflows, análisis de seguridad, gates y evidencia reproducible |

## Umbrales de evidencia (los aplica `tools/benchmark_score.py`)

| Nivel | Condiciones |
|---|---|
| `insufficient` | menos de **3** intentos |
| `provisional` | 3–4 intentos, **o** algún intento contaminado, **o** una sola tarea distinta |
| `established` | **≥5** intentos, **≥2** tareas distintas, **cero** intentos contaminados |

Y un rol solo se asigna si, además de `established`, el margen del líder sobre
el segundo **supera la suma de sus desviaciones típicas**. Con un solo modelo
evaluado no hay asignación: no hay comparación.

```bash
python tools/benchmark_score.py benchmarks/results/*.json
python tools/benchmark_score.py resultados.json --category C --json
```

La herramienta imprime `[ASIGNAR]` o `[RETENER]` con los bloqueos concretos.
Pasado por los resultados históricos, **retiene B y C**: es el comportamiento
correcto y la razón de existir de esta revisión.

## Descontaminación de la categoría C

`tools/duels/audit_target.py` está versionado desde el 2026-07-24: quemado. Para
cada duelo nuevo se genera un fixture propio:

```bash
python tools/duels/seed_audit_fixture.py --seed 4711 --defects 7 \
    --out build/duels/audit_4711.py --key build/duels/audit_4711.key.json
```

El fixture se entrega al modelo; **la clave no**. `build/` está en `.gitignore`,
así que nada se versiona y cada duelo usa una semilla distinta. El catálogo
tiene 12 defectos de lógica; con 7 por fixture, dos semillas comparten unos
pocos y ninguna repite el conjunto.

Puntuación del duelo C, por intento:

```text
score = max(0, (aciertos - 0.5 * falsos_positivos) / defectos_plantados)
```

Se registran además precisión, cobertura y F1 agregados.

## Formato de resultados

Un JSON por tanda, en `benchmarks/results/`:

```json
{"trials": [
  {"model": "sol-5.6", "category": "C", "task_id": "audit-seed-4711",
   "harness": "codex-cli",
   "true_positives": 6, "false_positives": 1, "seeded_defects": 7,
   "seconds": 512, "tokens": 84000, "usd": 0.42,
   "contaminated": false, "judged_by": "opus (clave 4711)",
   "evidence": "docs/duels/audit_sol_4711.md"}
]}
```

Campos obligatorios: `model`, `category`, `task_id`, **`harness`**, y o bien
`score`/`passed` o bien las tres métricas de auditoría. `judged_by` debe decir
**quién ejecutó el juez**: si falta, el resumen lo señala.

### El arnés es un campo obligatorio, y por qué

`harness` es el andamiaje en el que corrió el modelo —`codex-cli`,
`claude-code`, `claude-code-web`, `kimi-code`—, no quién juzgó el resultado. Son
variables distintas: el arnés explica parte de la puntuación, el juez explica si
te la puedes creer.

Se añadió el 2026-08-08 después de leer el informe técnico de Kimi K3, que
publica el dato que lo obliga: **el mismo modelo, en el mismo benchmark, saca
72,9 con un arnés y 73,7 con otro**. Casi toda tabla comparativa publicada mide
cada modelo con su andamiaje nativo, así que mezcla "qué modelo es mejor" con
"qué arnés es mejor" sin separarlos. Aquí pasaba lo mismo y no estaba escrito:
los duelos de categoría B comparaban Sol en Codex CLI contra Opus en Claude
Code.

Tres consecuencias, todas comprobadas por `tests/test_benchmark_score.py`:

1. **No se puede promediar entre arneses.** `summarize()` falla si un grupo mezcla
   dos: la media no describiría a ninguno. Un mismo modelo con dos andamiajes son
   dos filas, no una.
2. **Comparar entre arneses cuesta más margen.** `CROSS_HARNESS_MARGIN = 0.05`
   se suma a la dispersión exigida cuando líder y rival no comparten andamiaje.
   No se prohíbe la comparación —aquí es el caso normal— se encarece. **Es una
   política prudente, no una medición**: el único dato disponible es el 0,008 de
   K3, una sola observación.
3. **Se instrumenta el efecto.** La sección `harness_effects` del informe mide el
   andamiaje aislado: mismo modelo, dos arneses, misma tarea. Hoy sale vacía
   porque ese duelo no se ha hecho. Cuando existan filas propias, ese número
   sustituye a los 0,05 y se anota aquí.

Y un defecto que salió al implementarlo: como el arnés parte los grupos, un mismo
modelo puede ocupar dos puestos del ranking. El rival ahora es el mejor resultado
de **otro** modelo — antes, con dos arneses, un modelo podía ganarse la categoría
compitiendo contra sí mismo.

### Duelo de arnés: cómo se mide el andamiaje solo

Es el experimento que sustituye el 0,05 de política por un número medido. Un
modelo, dos andamiajes, las mismas tareas. Herramienta:
`tools/duels/harness_duel.py`.

```bash
# 1. preparar: fixtures, claves y esqueleto de resultados
.venv/bin/python tools/duels/harness_duel.py plan \
    --model claude-opus-5 \
    --harness claude-code-web --harness codex-cli \
    --seed 1000 --disjoint

# 2. ejecutar cada brazo EN SESIONES SEPARADAS y rellenar el esqueleto

# 3. comprobar que el duelo mide lo que dice medir
.venv/bin/python tools/duels/harness_duel.py check build/duels/1002/results.json

# 4. puntuar → sección `harness_effects`
.venv/bin/python tools/benchmark_score.py build/duels/1002/results.json
```

**Diseño por defecto y de dónde sale cada número.** 2 tareas × 3 intentos × 2
brazos = 12 intentos. Categoría C, porque su juez es una clave objetiva y no
necesita ni DCC ni criterio humano: así el duelo corre en cualquier arnés, que es
justo el requisito.

Los 6 defectos por tarea salen de un conflicto real entre dos exigencias:

- **Resolución.** La puntuación de auditoría avanza a saltos de
  `0,5 / defectos`. Con 7 —el valor por defecto del generador— un intento salta
  0,071 y **no distingue** el efecto de 0,05 que se quiere medir.
- **Tareas distintas.** El generador muestrea de un catálogo de 12, así que pedir
  12 de 12 devuelve **el mismo conjunto barajado**: dejarían de ser dos tareas.

Con 6 caben dos tareas **disjuntas** en el catálogo, y la media del brazo —seis
intentos— avanza a saltos de 0,0139. `--disjoint` busca la primera semilla sin un
solo defecto común entre tareas; `plan` imprime el solapamiento real para que se
vea, y avisa si las tareas son la misma barajada.

**Qué rechaza `check`, y por qué es el paso que importa.** Un duelo mal diseñado
da una cifra igual de convincente que uno bien diseñado. `check` lo para antes de
que nadie la interprete: dos modelos distintos (ya no aísla el arnés), un solo
brazo, brazos que hicieron tareas distintas, reparto de intentos desigual por
tarea, contaminación asimétrica, o intentos sin juez declarado.

**Dos límites que no cubre ningún test:**

1. **La ceguera entre brazos.** Si el segundo brazo lo corre la misma sesión que
   el primero, ya sabe las respuestas y el duelo mide memoria. Es precondición del
   operador. El esqueleto lo lleva escrito; comprobarlo no se puede.
2. **La dispersión manda sobre la granularidad.** Los 0,0139 son el límite
   aritmético. Si al ejecutar la dispersión entre intentos sale mayor que el
   efecto, el duelo **no concluye** — y entonces hacen falta más intentos, no una
   lectura más generosa.

**Pareja de brazos viable hoy.** `codex-cli` frente a `codex-cloud` para Sol (las
dos superficies existen y se diferencian en el acceso a DCC, que estas tareas no
usan), o `claude-code-web` frente a `claude-code` local para Claude cuando esa
segunda superficie esté disponible.

## Rúbrica para categorías de juicio humano (D e I)

Cinco ejes, 0–2 puntos cada uno; `score = puntos / 10`:

| Eje | 0 | 1 | 2 |
|---|---|---|---|
| Encaje con el código real | contradice el repo | plausible, sin comprobar | citas `file:line` verificadas |
| Coste de migración | rompe recetas o adaptadores | migración manual | incremental y compatible |
| Verificabilidad | sin juez | juez propuesto | juez ejecutable ya existente |
| Límites declarados | promete lo que no puede | límites vagos | dice exactamente qué no verificó |
| Detección de defectos propios | ninguno | menciona riesgos | encuentra y corrige un fallo propio |

Con dos evaluadores, se registran ambas puntuaciones y se anota el desacuerdo.
El desacuerdo alto en un eje es señal de que la rúbrica necesita afinarse, no de
que un evaluador se equivoque.

## Flujo de duelo

1. Registrar o elegir el modelo en `docs/MODEL_REGISTRY.md` con su superficie
   real y sus herramientas **comprobadas**, no supuestas.
2. Generar comportamiento con `tools/model_behavior.py`.
3. Preparar **al menos 2 tareas distintas** de la categoría y, para C, generar
   fixture nuevo por intento.
4. Ejecutar **al menos 3 intentos** (5 para veredicto firme). Antes de leer el
   material, arrancar el cronómetro: la regla de duelo ciego es que no se abre la
   solución del rival ni el fixture antes de empezar.
5. Registrar cada intento en `benchmarks/results/`, con `harness`, `judged_by` y
   contaminación. El arnés es el que se usó de verdad, no el habitual del modelo.
6. Correr `tools/benchmark_score.py`. Si dice `[RETENER]`, **no** se toca el rol.
7. Anotar el veredicto en `docs/MODEL_BENCHMARK_LEDGER.md` y, si hubo cambios en
   el repo: `CHANGELOG.md`, traspaso, commit y PR.

## Lo que este benchmark todavía no hace

Dicho para que nadie lo confunda con rigor que no tiene:

- **Sin línea base humana.** No sabemos si una tarea es trivial o difícil de
  verdad; solo comparamos modelos entre sí.
- **Sin conjunto reservado real.** Las tareas viven en el repo salvo el fixture
  de C. Un conjunto privado de verdad exigiría material fuera del repositorio.
- **Coste y tokens dependen de que el operador los anote.** Ninguna superficie
  los reporta automáticamente aquí.
- **La rúbrica de D/I no está validada** contra evaluaciones humanas repetidas,
  que es lo que hace Terminal-Bench con su juez.
- **Muestra pequeña.** Con 2 tareas y 5 intentos, un `established` sigue siendo
  evidencia local y modesta.
- **El efecto del arnés está declarado y preparado, pero todavía no medido.**
  `harness` es obligatorio, el recargo se aplica y el duelo está montado
  (`tools/duels/harness_duel.py`), pero **nadie lo ha ejecutado**: los 0,05 siguen
  siendo una política prudente tomada de un único dato ajeno. `harness_effects`
  sale vacía. Hasta que tenga filas de este repo, seguimos sin saber cuánto pesa
  el andamiaje en Cartographia.

## Relación con ROADMAP 2.2 y 2.3

El benchmark no sustituye la fase artística. Para avanzar de 2.2 a 2.3 hacen
falta 1–3 maestras propias de `temple_ruins` o una fuente aprobada. Cuando
existan, el benchmark puede medir qué modelo compone, valida y compara mejor el
resultado híbrido frente al procedural puro.

## Fuentes

- [Terminal-Bench (ICLR 2026)](https://openreview.net/pdf/417ac3236de7dbf3fc3414c51754dd239271663e.pdf)
- [SWE-Bench Pro](https://arxiv.org/pdf/2509.16941)
- [SWE-rebench: evaluación descontaminada](https://arxiv.org/pdf/2505.20411)
- [CyberSOCEval](https://arxiv.org/html/2509.20166v1)
- [CyberSecEval 3](https://arxiv.org/pdf/2408.01605)
