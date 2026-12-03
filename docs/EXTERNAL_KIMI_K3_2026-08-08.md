# Lectura externa — Kimi K3 (Moonshot AI), 2026-08-08

Análisis del repositorio [`MoonshotAI/Kimi-K3`](https://github.com/MoonshotAI/Kimi-K3)
y de su informe técnico. **No es material del proyecto**: se guarda aquí porque de
él sale un cambio real en `tools/benchmark_score.py` y porque el registro de
modelos tiene una fila `kimi` en `standby` que hasta hoy no decía nada concreto.

Leído sobre el commit `3cb39df` ("update report pdf", 2026-08-06). Todo lo que
sigue es **lo que Moonshot publica**, no lo que este repositorio ha verificado.
Cartographia no ha ejecutado K3.

---

## 1. Qué es el repositorio

```
LICENSE                3 KB
README.md             45 KB
assets/kimi-logo.png
k3_tech_report.pdf   1,8 MB · 47 páginas
```

Documentación, no software: **ni pesos, ni código de inferencia, ni configuración,
ni scripts de entrenamiento**. Los pesos viven en Hugging Face y el despliegue se
delega en vLLM, SGLang y TokenSpeed. No hay nada que reutilizar como código.

## 2. Arquitectura, en lo que tiene de nuevo

MoE de **2,8 T parámetros totales / 104 B activados**, 93 capas, multimodal nativo,
ventana de 1 M tokens. Frente a K2: 61 → 93 capas, 1,04 T → 2,78 T, 32,6 B →
104,2 B activados, contexto 128 K → 1 M. Reclaman **2,5× de eficiencia de
escalado**.

| Componente | Qué es |
|---|---|
| **KDA** (Kimi Delta Attention) | Atención lineal con puerta de olvido por canal. Híbrido 3:1 → 69 capas KDA + 24 Gated MLA, con una MLA final que garantiza atención global en la última capa |
| **AttnRes** | Cada capa atiende a las salidas de todas las anteriores en vez de acumularlas en un residual único. Partido en 8 bloques de 12 capas para que el coste sea O(Nd) y no O(Ld) |
| **Stable LatentMoE** | 896 expertos, 16 activos, 2 compartidos, dimensión latente 3584. RMSNorm antes de la up-projection, activación **SiTU-GLU** acotada y Quantile Balancing para el balanceo de carga |
| Resto | `Per-Head Muon` (ortogonalización por cabeza), MoonViT-V2 de 401 M entrenado desde cero junto al lenguaje, NoPE en todas las capas MLA, MXFP4/MXFP8 con entrenamiento consciente de la cuantización desde SFT |

Lo que más se aprende leyéndolo es de **ingeniería numérica, no de teoría**: acotan
el log-decay por abajo (`g_min = −5`) en vez de usar softplus sin límite, y eso
mantiene el reescalado recíproco dentro del rango de BF16, lo que a su vez permite
que todos los bloques diagonales pasen por Tensor Cores densos. La mejora viene de
haber resuelto un problema de precisión. SiTU-GLU es el mismo patrón: existe
porque las dos ramas de SwiGLU son no acotadas y desbordan en baja precisión, y
entrenan en FP4.

## 3. Resultados, y con qué salvedades

Lo primero es que **el propio abstract lo dice**: *"its overall performance still
trails the most powerful proprietary models, namely Claude Fable 5 and GPT-5.6
Sol"*.

| | Dato publicado |
|---|---|
| **Va primero** | BrowseComp 91,2 · MCPMark 94,5 (vs 87,4) · SWE-Marathon 42,0 · Harvey Lab 94,6 · OmniDocBench 91,1 · WebDev Arena Elo 1678 (#1/99) · Video-MME 90,0 |
| **Va detrás** | HLE-Full 43,5 (Fable 5: 53,3) · CritPt 23,4 (GPT-5.6 Sol: 32,3) · DeepSWE 67,5 (73,0) · FrontierSWE 81,2 (86,6) · OSWorld 2.0 58,3 (66,1) |
| **Terceros** | AA Intelligence Index v4.1 = 57,1 (#4/580) · Vals Index 74,7 (#2/39) · Text Arena Elo 1486 (#8/200) · Agent Arena 9,1 (#4/37) |
| **Coste** | BrowseComp 91,2 % a **2,03 USD/tarea**: la mitad que GPT-5.6 Sol y un orden de magnitud por debajo de los Claude a esfuerzo máximo |

**Salvedades metodológicas**, que es lo que hay que leer con lápiz:

- **Los arneses no son comparables entre columnas.** K3 se evalúa con *Kimi Code*;
  los Claude con *Claude Code*; los GPT con *Codex*. → §5.
- **SWE-Marathon está recalibrado** sobre una rama propia ajustada a H20, con las
  tareas anteriores a la v1.1 oficial. Ese 42,0 no es comparable con el
  leaderboard público.
- **Varios benchmarks son de casa** (Kimi Code Bench 2.0, PerceptionBench, Kimi
  Webdev Bench, Swarm Bench), y en la evaluación interna las victorias en Webdev
  las dictan jueces expertos propios.
- **Bastantes cifras están citadas, no reejecutadas** (Artificial Analysis y Vals
  AI a 23-jul-2026).

Y lo que compensa lo anterior, que merece decirse: **declaran los fallos del rival
en su contra**. Fable 5 tuvo *fallbacks* en el 35 % de las tareas de SWE-Marathon
y el 40 % de las de Agents' Last Exam anotadas como degradadas, y escriben que eso
*"may have negatively impacted its measured performance"*. También publican tasas
de rechazo por modelo en las tareas de seguridad. Un informe que sabotea su propia
comparación favorable es un informe que se puede leer.

## 4. Dos cosas que conviene saber antes de plantearse usarlo

**La licencia no es abierta en el sentido OSI.** Es un MIT modificado con dos
umbrales:

| § | Condición | Umbral |
|---|---|---|
| 2 | Si operas *Model as a Service*, acuerdo aparte con Moonshot antes de cualquier uso comercial | > 20 M USD de ingresos agregados en 12 meses consecutivos |
| 3 | Mostrar "Kimi K3" de forma prominente en la interfaz | > 100 M usuarios activos mensuales, o > 20 M USD/mes |
| 4 | Las dos anteriores **no** aplican al uso interno ni al acceso vía productos oficiales de Moonshot | — |

Por debajo de esos umbrales es efectivamente permisiva: usar, modificar,
distribuir, vender y afinar, pesos incluidos. Para Cartographia sería uso interno,
así que §2 y §3 no aplicarían — pero eso es lectura mía de la licencia, **no
asesoramiento legal**, y hay que verificarlo antes de vender nada que la toque.

**Publican una evaluación ofensiva de ciberseguridad.** Descubrimiento de
vulnerabilidades y desarrollo de exploits de punta a punta, incluida escalada a
root en kernels Linux con CVE históricos: resuelve **14 de 36 tareas (38,9 %)**
frente a 8/36 de GLM-5.2, sobre una suite que estiman en ~540 horas de experto
humano. Excluyen a los modelos de Anthropic y OpenAI porque **rechazan estas
tareas**. Hay evaluación conjunta independiente del UK AI Security Institute y del
CAISI del NIST que confirma la lectura: por encima de GLM-5.2, por debajo de la
frontera, y **0 de 41 tareas** con ejecución de código arbitrario. El propio
informe la califica de cota inferior.

Consecuencia para el registro: si K3 llegara a entrar aquí, entraría con la regla
de privacidad de `docs/MODEL_REGISTRY.md` aplicada sin excepciones. Un modelo con
capacidad ofensiva declarada y superficie de API externa no recibe workflows,
permisos ni manejo de secretos.

## 5. Lo único que cambió en este repositorio

El informe da un dato que aquí faltaba: **el mismo modelo, en el mismo benchmark,
saca 72,9 con un arnés y 73,7 con otro** (Kimi Code Bench 2.0, Kimi Code frente a
Claude Code). Es decir, el andamiaje mueve puntos.

Eso describe un defecto propio, no ajeno. Los duelos de categoría B de este repo
comparaban **Sol en Codex CLI contra Opus en Claude Code**, y el resultado se
atribuía al modelo. El margen de aquel duelo fue de 0,030.

Cambio aplicado el 2026-08-08 (detalle en `docs/AI_MODEL_BENCHMARK.md`):

1. `harness` pasa a **campo obligatorio** de cada intento, y un valor vacío se
   rechaza.
2. `summarize()` **falla** si un grupo mezcla dos arneses. Un modelo con dos
   andamiajes son dos filas.
3. `CROSS_HARNESS_MARGIN = 0.05` se exige de más cuando líder y rival no comparten
   arnés. No prohíbe la comparación —aquí es lo normal— la encarece. **Es política,
   no medición.**
4. Nueva sección `harness_effects` en el informe, que mide el andamiaje aislado.
   Hoy sale vacía: ese duelo no se ha hecho.
5. El histórico se migró leyendo la columna "Superficie" del ledger, no
   inventando valores.

Al implementarlo salió un defecto latente: como el arnés parte los grupos, un
mismo modelo puede ocupar dos puestos del ranking, y el rival era "el segundo
puesto". Un modelo podía ganarse una categoría **compitiendo contra sí mismo**.
Ahora el rival es el mejor resultado de otro modelo, con regresión en
`tests/test_benchmark_score.py`.

## 6. Qué no se ha hecho, y por qué

- **No se ha ejecutado K3.** No hay forma de hacerlo en este repositorio: los
  subagentes de Claude Code corren sobre modelos Claude, y usar K3 exigiría una
  clave de `platform.kimi.ai` —tráfico saliente hacia un tercero, decisión del
  usuario— o alojar 2,8 T de pesos.
- **No se ha movido `kimi` de `standby`.** La regla del propio registro lo impide:
  su superficie existe, sus herramientas no se han comprobado desde el repo. Si
  algún día entra, entra como **modelo externo medido por terceros**, no como
  agente que ejecuta aquí.
- **No se ha tocado nada de riesgos, geometría ni bits.**

## 7. Si se quisiera continuar

1. **Medir el efecto del arnés en este repo** para sustituir los 0,05 por un
   número propio: un modelo, dos andamiajes, las mismas dos tareas, tres intentos.
   Es el duelo que rellena `harness_effects` y no necesita ningún modelo nuevo.
2. **Registrar K3 como referencia externa** en el ledger, marcado como cifra de
   tercero y no como intento propio, si interesa tener una vara de medir del
   estado del arte.

## Fuentes

- Repositorio: `MoonshotAI/Kimi-K3`, commit `3cb39df` (2026-08-06).
- `k3_tech_report.pdf`, 47 páginas: arquitectura §2, pre-entrenamiento §3,
  post-entrenamiento §4, infraestructura §5, evaluaciones §6, casos §7.
- `LICENSE` (Kimi K3 License, © 2026 Moonshot AI).
