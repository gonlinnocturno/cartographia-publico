# Índice de documentación — Cartographia

`docs/` tiene más de 40 ficheros. Este índice existe para que sepas **cuál abrir**
sin leerlos todos. Orden de lectura para alguien que llega nuevo —persona o
agente— de arriba abajo.

## 1. Empieza aquí

| Documento | Responde a |
|---|---|
| [PRODUCT_CHARTER.md](PRODUCT_CHARTER.md) | **Qué es esto, para quién y cuándo está terminado** |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Qué piezas hay y cómo se hablan (modelo C4) |
| [ROADMAP.md](ROADMAP.md) | Qué se hace ahora y en qué orden |
| [adr/](adr/README.md) | **Por qué** se decidió cada cosa |
| [RISKS.md](RISKS.md) | Qué puede salir mal y quién responde |

## 2. Cómo se trabaja

| Documento | Responde a |
|---|---|
| [WORKFLOW_IA.md](WORKFLOW_IA.md) | Equipo Claude (ADR-0014): roles, contrato de delegación y Definition of Done |
| [SESSION_PROTOCOL.md](SESSION_PROTOCOL.md) | Rituales de inicio y cierre de sesión |
| [TRASPASOS.md](TRASPASOS.md) | Qué pasó en cada sesión, más reciente arriba |
| [MULTI_AGENT_AUTOMATION.md](MULTI_AGENT_AUTOMATION.md) | Topología multiagente, permisos y política de fusión |
| [CI_SECURITY.md](CI_SECURITY.md) | CI segura y dependencias reproducibles |

## 3. Quién hace qué

| Documento | Responde a |
|---|---|
| [MODEL_REGISTRY.md](MODEL_REGISTRY.md) | Qué modelos existen, en qué superficie y con qué acceso |
| [AI_MODEL_BENCHMARK.md](AI_MODEL_BENCHMARK.md) | Cómo se mide qué modelo hace mejor cada cosa |
| [MODEL_BEHAVIORS.md](MODEL_BEHAVIORS.md) | Contratos operativos generados por categoría |
| [MODEL_BENCHMARK_LEDGER.md](MODEL_BENCHMARK_LEDGER.md) | Resultados de duelos |
| [MODEL_ROLES.md](MODEL_ROLES.md) | Historial del duelo original Opus/Sol |
| [PROMPTS_SUSTITUIDOS_2026-10-17.md](PROMPTS_SUSTITUIDOS_2026-10-17.md) | Prompts de Sol/Codex y de Opus que el equipo Claude sustituyó (historia) |

## 4. Dominio: geometría, arte e impresión

| Documento | Responde a |
|---|---|
| [CATEGORIES.md](CATEGORIES.md) | Las doce categorías |
| [QUALITY.md](QUALITY.md) | Criterios de calidad de malla |
| [ARTISTIC_METRICS.md](ARTISTIC_METRICS.md) | Métricas más allá de watertight |
| [MASTER_ASSETS.md](MASTER_ASSETS.md) | Estándar de autoría de maestras esculpidas |
| [FRACTURE_FACTORY.md](FRACTURE_FACTORY.md) | Fábrica de bits por fractura |
| [PRINTABILITY.md](PRINTABILITY.md) | Análisis de imprimibilidad sin impresora (sustituto declarado de imprimir) |
| [`samples/printability/`](../samples/printability/) | Mapas de grosor de las doce muestras, visibles en el navegador |
| [SELECTION.md](SELECTION.md) · [PLAN_FORMAT.md](PLAN_FORMAT.md) | Selección de variantes y formato de plan |

## 5. Auditorías e informes

`AUDIT_*`, `CROSS_REVIEW_*`, `VALIDATION_*`, `TECHNOLOGY_EXAMPLES_*`,
`BENCHMARK_*`, `PHYSICS_RUBBLE_TEST.md`, `MESHY_CATEGORY_BENCHMARK.md`.

`EXTERNAL_*` son lecturas de material **de fuera del proyecto**, guardadas solo
cuando de ellas sale un cambio aquí. Se distinguen a propósito de las auditorías:
nada de lo que contienen lo ha verificado este repositorio.

| Documento | Responde a |
|---|---|
| [EXTERNAL_KIMI_K3_2026-08-08.md](EXTERNAL_KIMI_K3_2026-08-08.md) | Kimi K3: arquitectura, licencia y de dónde salió el campo `harness` del benchmark |

Son **evidencia fechada**: no se editan para actualizarlos, se escribe uno nuevo.
Si contradicen a un documento de las secciones 1–4, manda el más reciente de
estos y hay que corregir el documento vivo.

## Regla de mantenimiento

Cada documento responde **una** pregunta y lo dice en su primera línea. Si al
escribir algo dudas dónde va:

- ¿es una **decisión** con alternativas descartadas? → `adr/`
- ¿es **qué pasó en una sesión**? → `TRASPASOS.md`
- ¿es **qué cambió en el código**? → `CHANGELOG.md`
- ¿es **evidencia de una comprobación**? → informe fechado, sección 5
- ¿es **cómo funciona algo ahora**? → el documento vivo que corresponda
