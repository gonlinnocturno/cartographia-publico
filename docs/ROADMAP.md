> Actualización 2026-08-09: 7.4 queda cerrada técnicamente con coordinador,
> monitor de commits y worktrees, reacciones por rol, trazas sin prompt y
> revisores en modo de solo lectura. La revisión externa de Grok no se ejecutó:
> la política local bloqueó enviar un repositorio privado sin autorización
> explícita del payload. No se atribuye esa revisión.

# Roadmap — Cartographia (gestión tipo desarrollo de software)

Backlog por fases. Cada tarea tiene **dueño** (desde 2026-10-17 siempre un perfil
Claude; en las filas históricas, Opus = Claude y Sol = Codex), estado y su criterio
de terminado remite al Definition of Done de `docs/WORKFLOW_IA.md §3`. Una fase no
se cierra hasta que todas sus tareas están verificadas por los jueces
deterministas y revisadas por otra instancia (ver protocolo de sesión).

Leyenda estado: ✅ hecho · 🔄 en curso · ⬜ pendiente · ⏸ aplazado · 🔒 bloqueado

## Orden de ejecución vigente — campaña técnica antes del arte

Los números de fase agrupan áreas; **no indican por sí solos qué se ejecuta
después**. El usuario pospone durante unos meses la intervención artística. La
cola vigente, siempre una tarea y un PR cada vez, es:

1. Migrar el SSD, estabilizar Windows y verificar el PC nuevo con
   `docs/PROMPT_SSD_PC_NUEVO.md`.
2. Activar y verificar Claude Code/Opus local con
   `docs/PROMPT_NUEVO_PC_CLAUDE.md`.
3. **7.2** — CI mínima segura y dependencias reproducibles.
4. **7.3** — ramas/worktrees y manifiesto máquina-legible por tarea.
5. **5.1** — persistencia, estados, cancelación/reintentos y tests del backend.
6. **5.2** — interfaz segura y verificable para workers DCC.
7. **5.3** — MVP técnico de Cartographia Studio con editor, cola y visor.
8. **7.4** — coordinador multiagente con trazas redactadas y reacciones revisadas por el coordinador.
9. **5.4 + 7.5** — paquete Windows de desarrollo y release simulado.
10. Auditoría cruzada, documentación y congelación de la base técnica.
11. Al volver el usuario: **2.2 → 2.3 → 2.4/2.5 → 3.2/3.3 → 4.1/4.2**.
12. **7.6** — firma y distribución definitiva de Cartographia Studio.

Durante la campaña se usan las doce muestras técnicas ya validadas como
fixtures. No se declaran finales el arte, las métricas artísticas, los pesos de
selección ni la experiencia visual sin assets e impresiones reales.

## Reparto por defecto

> **Equipo exclusivamente Claude desde 2026-10-17**
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)). Donde las filas
> históricas de abajo dicen *Sol*, *Opus* o *Kimi*, es el registro de quién lo hizo;
> no se reescriben. Toda tarea nueva se asigna a un perfil Claude.

- **Coordinador técnico (`claude-coordinator`):** la sesión principal. Interlocutor
  único del usuario; define tareas acotadas, delega, revisa, integra, ejecuta los
  jueces, actualiza `ROADMAP`/`CHANGELOG`/`TRASPASOS` y abre el PR único.
- **Escritores (subagentes, máx. 2 a la vez, cada uno en su worktree):**
  `core-implementer` (núcleo y tests), `studio-implementer` (Studio) y
  `dcc-specialist` (`standby` hasta que haya evidencia DCC ejecutada).
- **Revisor de calidad (`quality-reviewer`):** otra instancia Claude, solo lectura,
  con comprobaciones propias. Complementa a los jueces; no es independiente de
  proveedor.
- **Opus 5 en el teléfono:** asesor sin repo; no cierra tareas ni verifica.
- **DevSecOps guardian — Claude (`claude-devsecops`), asignado 2026-08-07:**
  auditor autónomo de solo lectura para CI/CD, dependencias, secretos, permisos
  y trazabilidad. Arranca por su cuenta y es de invocación obligatoria antes de
  tocar CI, workflows, dependencias, permisos o release; nunca escribe, fusiona
  ni despliega, y sus jueces los ejecuta el coordinador o la CI. Decisión y base
  en `docs/MULTI_AGENT_AUTOMATION.md`; invariantes en
  `tests/test_devsecops_assignment.py`.

---

## Fase 0 — Infraestructura y base  ✅ (cerrada 2026-07-24)

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 0.1 | Repo git con línea base 5.1 verificada | Opus | ✅ |
| 0.2 | Separar del proyecto web; una sola fuente de verdad | Opus | ✅ |
| 0.3 | Subir a GitHub privado (`gonlinnocturno/cartographia`) | Opus | ✅ |
| 0.4 | Verificar los 3 adaptadores DCC (Blender/Houdini/Unreal) | Opus | ✅ |
| 0.5 | Flujo IA documentado + gate de sesión | Opus | ✅ |
| 0.6 | Automatizar el gate: CI (GitHub Actions) + hook pre-push | Opus | ✅ |

## Fase 1 — Validación a resolución final (imprimible)  ✅ (cerrada 2026-07-24)

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 1.1 | `rock_formation` a 0.35 mm + validación trimesh | Sol | ✅ |
| 1.2 | Las 11 categorías restantes a 0.35 mm + validación | Sol | ✅ |
| 1.3 | `tools/validate_geometry.py` + test que cubra las 12 | Sol | ✅ |
| 1.4 | Re-verificar los STL a 0.35 en Blender (las 12) | Opus | ✅ (12/12 cerradas) |
| 1.5 | Cobertura DCC completa: Houdini + Unreal por lote | Opus | ✅ (12/12 en los 3) |

## Fase 2 — Calidad artística (el salto que falta)  ⏸

> Problema raíz declarado en `CODEX_HANDOFF.md`: el acabado será genérico
> mientras dependa de primitivas + ruido. Esta fase es el verdadero objetivo.
> Enfoque acordado: **híbrido** (maestras propias esculpidas + procedural).
> Piloto: **temple_ruins**.

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 2.1 | Estándar de "asset maestro" (`docs/MASTER_ASSETS.md`) + puente probado | Opus | ✅ |
| 2.2 | Esculpir 1–3 maestras de temple_ruins y cablearlas en su receta | Usuario+Opus | ⏸ (tras campaña técnica) |
| 2.3 | Comparar híbrido vs procedural puro y ajustar colocación/recetas | Opus+Sol | ⬜ |
| 2.4 | Recetas de estilo más específicas por categoría | Sol | ⬜ |
| 2.5 | Métricas de calidad artística (más allá de watertight) | Opus | 🔄 (instrumento entregado 26/07: `tools/artistic_metrics.py` + `docs/ARTISTIC_METRICS.md`, calibrado contra las 12 muestras; calibración final con arte real, tras la campaña) |
| 2.6 | Banco DCC: 2 prototipos tecnológicos por cada categoría + PNG | Sol | ✅ imprimible (24/24) · ⚠️ artísticamente no (auditoría 26/07: `terrain` losa plana, `plants`/`roots` placas desnudas, v01≈v02 — `docs/AUDIT_SOL_2026-07-26.md` §4) |
| 2.7 | Banco Meshy: 2 conceptos por categoría + PNG + auditoría trimesh | Sol | ✅ (24/24 generados; 0/24 imprimibles sin reparación) |
| 2.8 | Distribución del ruido: `terrain`/`plants`/`roots` concentran la amplitud en el 0,3 % de la superficie | Sol | ⏸ (tras campaña técnica — núcleo Python; `docs/AUDIT_SOL_2026-07-26.md` §4) |
| 2.9 | Fuerza de la semilla: v01 y v02 salen casi indistinguibles | Sol | ⏸ (tras campaña técnica) |

### Track 2F — Fábrica de bits por fractura (categorías "duras")

> Alternativa/complemento al esculpido a mano. Detalle en `docs/FRACTURE_FACTORY.md`.

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 2F.1 | PoC fractura Voronoi → bits STL sueltos (`tools/houdini_fracture.py`) | Opus | ✅ (18/18 watertight) |
| 2F.2 | Pase de detalle por bit (erosión/ruido + bevel) sin romper watertight | Opus | ✅ (18/18 watertight, piedra desgastada) |
| 2F.3 | Fracturar un modelo de templo real (fuente detallada) | Usuario+Opus | ✅ (25/25 watertight y 1 componente; verificado 2026-07-25) |
| 2F.4 | Asentar los bits con física RBD y fusionar un asset imprimible | Opus | ✅ (Bullet: 25 inmóviles; STL watertight y 1 componente) |
| 2F.5 | **Puerto de fractura**: contrato único e informe común; Houdini pasa a adaptador | Opus | ✅ (2026-08-08 — ADR-0013; 25 tests) |
| 2F.6 | Proveedor `voxel` sin DCC (rejilla + Voronoi + marching cubes) | Opus | ✅ (25/25 estancas y 1 componente, 3,8 s, determinista) |
| 2F.7 | `tools/blender_fracture.py`: rellenar el hueco declarado del adaptador Blender | Opus | ⬜ (**activa** — es la opción recomendada de R-01 y ahora cuesta un fichero) |
| 2F.8 | Comparar proveedores sobre el mismo modelo y semilla con `score_bits.py` | Opus | 🔒 (requiere una máquina con Houdini instalado) |

## Fase 3 — Selección y variantes  ⏸

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 3.1 | Comando `select` (20→5 por calidad+diversidad) | Sol | ✅ (v5.1) |
| 3.2 | Afinar pesos/métricas de selección con datos reales | Sol | ⬜ |
| 3.3 | Selección aplicada a las 12 categorías | Sol | ⬜ |

## Fase 4 — Producción física  🔒 (requiere hardware del usuario)

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 4.1 | Impresión de prueba en resina de 1 pieza por categoría | Usuario | 🔒 (sin impresora; restricción declarada, ver ADR-0012) |
| 4.2 | Ajustes por impresora/resina según resultado real | Opus+Usuario | 🔒 |
| 4.3 | **Análisis de imprimibilidad sin impresora**: grosor mínimo, voladizos, volumen atrapado, islas y cuellos | Opus | ✅ (2026-08-08 — `tools/printability.py`, validado contra 7 casos de respuesta conocida; `docs/PRINTABILITY.md`) |
| 4.4 | ~~Decidir si `bones` y `cactus` se rehacen~~ | — | ❌ **anulada 2026-08-09**: el 67,7 % era un artefacto de discretización mío, no un hallazgo. Los valores reales son 1,2 % y 0,8 % y no piden decisión |
| 4.6 | Mapa de color del grosor para localizar el material fino | Opus | ✅ (2026-08-09 — `tools/thickness_map.py`, GLB/PLY con color por vértice) |
| 4.5 | Integrar el análisis de imprimibilidad en `select` como criterio de descarte | Opus | ✅ (2026-08-09 — `screen()` en el núcleo, 0,34 s por candidato; `CandidateEvaluation.eligible`) |

## Fase 8 — Licencias y procedencia  🔴 (bloquea la venta)

> Abierta por ADR-0012. Ninguna de estas tareas la detecta una prueba técnica:
> son de licencia. Todas bloquean la puesta a la venta, no el desarrollo.

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 8.1 | Resolver R-01: Houdini Apprentice es no comercial y generó los 25 bits | Usuario | ⬜ (**decisión pendiente**: Indie, Core o mover la fractura a Blender) |
| 8.2 | Resolver R-13: verificar la licencia del modelo fuente del templo, o sustituirlo | Usuario | ⬜ |
| 8.3 | Resolver R-14: elegir licencia del software y añadir `LICENSE` + atribución de dependencias | Usuario | ⬜ |
| 8.4 | Cadena de procedencia por asset: herramienta, licencia y fuente, verificable | Opus+Sol | ⬜ |

## Fase 5 — Cartographia Studio, MVP técnico  ⬜ (prototipo ya existe)

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 5.1 | Backend persistente: SQLite, estados, cancelación/reintentos y tests | Sol | ✅ (cruce externo Opus 2026-08-07: verificado ejecutando — `docs/CROSS_REVIEW_2026-08-07.md`) |
| 5.2 | Workers DCC: capacidades, timeouts, aislamiento y contratos verificables | Sol | ✅ (cruce externo Opus 2026-08-07: 1 defecto real corregido — el timeout no mataba el árbol de procesos; regresión añadida) |
| 5.3 | Studio MVP: recetas, cola/historial, visor y comparación técnica | Opus+Sol | ✅ (cerrada técnicamente 2026-08-07; cruce externo pendiente) |
| 5.4 | Paquete Windows de desarrollo, checksums, SBOM y prueba de instalación | Sol + DevSecOps guardian | ⬜ |

## Fase 6 — Benchmark multi-modelo  ✅ (cerrada 2026-07-26)

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 6.1 | Rediseñar benchmark para cualquier modelo agente + comportamientos automaticos | Sol | ✅ |
| 6.2 | Reasignar roles temporales para Opus 5 movil + rituales inicio/cierre | Sol | ✅ |

Nota: esta fase no sustituye ROADMAP 2.2/2.3. La comparacion hibrido vs
procedural puro de 2.3 requiere cerrar antes 2.2 con 1-3 maestras artisticas
propias de `temple_ruins` o una fuente aprobada.

## Fase 7 — Multiagente y DevSecOps  🔄

| # | Tarea | Dueño | Estado |
|---|---|---|---|
| 7.1 | Registrar Opus 5 escritorio, categoría I y auditor DevSecOps de solo lectura | Sol | ✅ |
| 7.2 | CI mínima segura: permisos explícitos, lock, análisis y secretos | Sol + DevSecOps guardian | ✅ (cerrada 2026-08-05; el hallazgo de que el ruleset no exigía el check `security` se corrigió el 2026-08-07 — `docs/CROSS_REVIEW_2026-08-07.md` §7.2) |
| 7.3 | Ramas/worktrees aislados y manifiesto máquina-legible por tarea | Sol | ✅ (cruce externo Opus 2026-08-07: ejecutado y conforme; 1 observación sobre frescura de la base local) |
| 7.4 | PoC de coordinador multiagente con trazas redactadas y aprobación humana | Sol | ✅ (cerrada técnicamente 2026-08-09; 261 tests y 12/12 geometrías; revisión externa pendiente de autorización explícita) |
| 7.5 | Pipeline de release simulado, sin publicar ni firmar | Sol + DevSecOps guardian | ⬜ |
| 7.6 | CD firmado de Cartographia Studio | Usuario + Opus + DevSecOps guardian | 🔒 (requiere certificado y aprobación) |
| 7.7 | `harness` obligatorio en el benchmark + recargo entre arneses distintos | Opus | ✅ (2026-08-08 — `docs/EXTERNAL_KIMI_K3_2026-08-08.md`) |
| 7.8 | **Ejecutar el duelo de arnés** y sustituir `CROSS_HARNESS_MARGIN = 0.05` por un número medido | — | ⏸ (aplazada por ADR-0014: un duelo entre arneses de proveedores distintos ya no es posible; la herramienta `tools/duels/harness_duel.py` se conserva. Redefinir si se vuelve a abrir el equipo) |
| 7.9 | Migrar el flujo de agentes a un equipo exclusivamente Claude (ADR-0014): perfiles, guard de escritores, deny-list, tests de invariantes | Coordinador Claude + DevSecOps guardian | 🔄 (2026-10-17: perfiles, permisos, documentación y 326 tests verificados en local; **el hook del guard NO se disparó en 2 delegaciones reales** → escritura suspendida hasta 7.10; fusión sujeta a `gate` y `security`) |
| 7.10 | **Siguiente:** tras fusionar, repetir la prueba de humo del escritor (los worktrees salen de `origin/main`) y ver un bloqueo con prefijo `guard_writer:`; si el hook de frontmatter no funciona en Claude Code 2.1.296, moverlo a otro mecanismo o mantener la escritura suspendida | Coordinador Claude | ⬜ (**activa**; bloquea levantar la suspensión de escritores) |

Cruce externo 7.2 (Opus 2026-08-07): permisos, SHA de actions, locks con
hashes y Ruff re-verificados; Ruff ejecutado localmente con la misma selección
(`All checks passed!`). pip-audit y Gitleaks quedan a cargo de la CI.

**Hallazgo y cierre (2026-08-07):** el cruce inicial verificó el contenido del
workflow pero no si el ruleset lo exigía. Se detectó que el ruleset de `main`
solo tenía `gate` como check obligatorio, de modo que Gitleaks, `pip-audit` y
Ruff se ejecutaban sin bloquear. **El usuario añadió `security` como check
obligatorio el mismo día**, así que ambos jobs bloquean ya. Verificado también
que *0 aprobaciones requeridas* y *Require review from Code Owners* conviven: un
PR que toca rutas de CODEOWNERS sigue exigiendo aprobación humana, uno que no,
se fusiona solo. *(Superado el mismo día por [ADR-0006](adr/0006-ci-como-unico-gate.md):
la fusión depende solo de `gate` y `security`, sin revisión humana obligatoria.)*

Evidencia 7.2: `.github/workflows/session-check.yml` usa `contents: read` y
`pull-requests: read`,
acciones fijadas a SHA, locks con hashes, `pip-audit --strict`, Ruff y Gitleaks.
La validación local pasó `pip check`, análisis estático, auditoría de dependencias,
compileall, 22 tests y 12/12 geometrías.

---

## Cómo se mueve una tarea

1. El **usuario** decide la siguiente tarea (normalmente la de arriba sin cerrar).
2. Se le da a la IA dueña con el prompt de arranque (`docs/SESSION_PROTOCOL.md`).
3. El coordinador la ejecuta o la delega, corre el gate, commitea y deja el
   traspaso; el push y el PR los hace solo el coordinador.
4. Los jueces deterministas (y, si procede, otra instancia que relee el diff)
   verifican. Solo entonces la tarea pasa a ✅ aquí.
5. Este archivo se actualiza en el mismo commit que cierra la tarea.

## Terminologia unica de ejecucion

- **Fase**: bloque estable del producto, por ejemplo `7 - Multiagente y DevSecOps` o `5 - Cartographia Studio`.
- **Tarea**: unidad ejecutable y verificable, por ejemplo `7.4`; es el unico elemento que se asigna a un agente en una sesion.
- **Subtarea**: paso interno de una tarea; no cambia el orden del roadmap ni recibe un numero de fase.
- **Cola activa**: lista ordenada de tareas que se pueden ejecutar ahora. La primera tarea `ready` es el siguiente trabajo, aunque su numero sea mayor o menor que el de la fase anterior.
- **Gate**: comprobacion ejecutable de una tarea. **Cierre**: evidencia, commit, traspaso y PR/push conforme a las reglas del repositorio.

No usamos "etapa" como sinonimo de fase o tarea. En mensajes y documentos se escribe siempre `fase`, `tarea`, `subtarea`, `cola activa` o `gate`.
