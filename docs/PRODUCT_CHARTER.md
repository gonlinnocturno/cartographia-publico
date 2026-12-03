# Carta de producto — Cartographia

Qué es esto, para quién, y cuándo estará terminado. Si una tarea no se puede
justificar contra este documento, sobra.

> **Cómo leerlo.** Las secciones marcadas **[DECIDIDO]** están respaldadas por
> el repositorio: hay código, evidencia o una decisión registrada en
> `docs/adr/`. Las marcadas **[PENDIENTE]** son preguntas abiertas que solo
> puede responder el usuario. Están escritas como preguntas concretas, con
> opciones, para que se puedan decidir en una tarde. No las he rellenado por mi
> cuenta: inventar un objetivo de negocio y luego construir contra él sería el
> peor error posible en este documento.

---

## 1. El problema **[DECIDIDO]**

Los bits y terrenos para juegos de mesa y dioramas impresos en 3D se compran de
uno en uno o se modelan a mano. Generarlos proceduralmente es fácil; generarlos
**imprimibles y que no parezcan generados** es lo difícil. El proyecto existe
para resolver esa segunda parte.

Restricción que define todo lo demás: **la escala pública es en milímetros y el
detalle tiene que ser geometría real.** Nada de bump, normales ni materiales: si
no está en el STL, no existe. Un objeto físico no tiene shaders.

## 2. Qué es Cartographia **[DECIDIDO]**

Un **generador procedural de bits y terreno para impresión 3D** con:

- dimensiones exactas en milímetros y límites por receta,
- semillas reproducibles: misma receta y semilla, mismo resultado,
- aleatoriedad acotada por reglas artísticas, no ruido libre,
- salida en STL/OBJ/GLB, con informe de malla verificable,
- núcleo Python independiente de Blender, Houdini y Unreal; los adaptadores DCC
  son opcionales.

Doce categorías: `rock_formation`, `temple_ruins`, `terrain`, `roots`, `fungi`,
`plants`, `cactus`, `coral`, `bones`, `crystals`, `industrial`, `alien_organic`.

## 3. Qué **no** es **[DECIDIDO]**

Escribirlo evita que el roadmap crezca para siempre:

- **No** es un editor de modelado. No compite con Blender.
- **No** es un generador de imágenes ni de concept art. Meshy se evaluó como
  fuente de concepto: 24/24 generados, **0/24 imprimibles sin reparación**.
- **No** es un motor de juego ni un visor 3D general.
- **No** produce assets para pantalla (game-ready, con texturas). El objetivo es
  material que sale de una impresora.
- **No** es un producto multiusuario ni un servicio en la nube. Hoy es una
  herramienta local de un solo operador.

## 4. Para quién **[DECIDIDO 2026-08-08]**

**Los tres, por fases.** Decisión del usuario:

| Fase | Usuario | Qué exige |
|---|---|---|
| **1. Uso propio** | El usuario produce piezas | Lo que ya hay: lote, calidad, reproducibilidad |
| **2. Venta de catálogo** | Compradores de bits online | Licencia clara de lo que se vende, exportación por lotes, control de duplicados, **procedencia limpia de cada asset** |
| **3. Producto distribuible** | Terceros usan el programa | Instalador, errores comprensibles, documentación de usuario, licencia del software, atribución de dependencias |

Esto **justifica** ROADMAP 5.4 y 7.6 (paquete Windows, firma y distribución),
que hasta ahora estaban sin fundamento declarado.

Y añade un requisito que no existía: **cada asset vendido necesita procedencia
verificable**. No basta con que sea imprimible; hay que poder decir con qué
herramientas y a partir de qué fuentes se hizo. Ver §5 y `docs/RISKS.md`.

## 5. Modelo de negocio **[DECIDIDO 2026-08-08]**

**Venta de bits online**, y en el futuro **venta del programa**.

Esto convierte tres riesgos latentes en problemas activos. No son técnicos: son
de licencia, y ninguna prueba de este repositorio los detecta.

| | Problema | Estado |
|---|---|---|
| **R-01** | **Houdini Apprentice es licencia no comercial** y con ella se generaron los 25 bits del templo | 🔴 activo |
| **R-13** | El **modelo fuente** del templo tiene licencia sin verificar; los bits son obra derivada | 🔴 activo |
| **R-14** | El repositorio **no tiene fichero de licencia** ni la declara en `pyproject.toml` | 🟠 activo |

Los tres se apilan sobre las **mismas 25 piezas**, que son justo el activo más
avanzado del proyecto. Detalle y opciones en `docs/RISKS.md`.

**Consecuencia de método, no negociable:** a partir de ahora, todo asset
destinado a venta necesita **cadena de procedencia**: con qué herramienta se
generó, bajo qué licencia, y de qué fuente parte. Un asset sin procedencia no se
vende, por bueno que sea.

## 6. Definición de "terminado" **[PROPUESTA — pendiente de aceptar]**

Hoy existe un Definition of Done **por tarea** (`docs/WORKFLOW_IA.md` §3), pero
ninguno **de producto**. Propuesta para el primer hito real, para aceptar o
corregir:

> **MVP-1: una categoría, de punta a punta.**
> `temple_ruins` produce 5 variantes que:
> 1. son estancas, de una componente y respetan sus dimensiones **[ya se cumple]**;
> 2. superan 60/100 en `tools/artistic_metrics.py` **[hoy: 73,7 — se cumple]**;
> 3. se distinguen entre sí: divergencia de variante > 0,3 **[sin medir]**;
> 4. **superan el análisis de imprimibilidad** — grosor mínimo, voladizos,
>    volumen atrapado, islas y cuellos finos **[sustituto declarado de la
>    impresión, ver abajo]**;
> 5. un tercero mira las 5 piezas impresas y no dice "esto parece generado por
>    ordenador" **[criterio humano, sin instrumentar]**.

**Sobre el punto 4, con honestidad.** El usuario **no tiene impresora** y no la
tendrá a corto plazo: es una restricción del proyecto, no un descuido. La
impresión real sigue siendo la única prueba definitiva, y no se va a poder hacer.

Lo que sí se puede hacer es **acercar el criterio de pantalla a la física**:
analizar grosor mínimo local, ángulos de voladizo, volumen atrapado —la resina
queda encerrada en cavidades y arruina la pieza por succión—, islas que empiezan
flotando y cuellos de sección mínima. Son los modos de fallo reales de una
impresora de resina, y se pueden medir sobre la malla.

Eso no sustituye a imprimir. Reduce la probabilidad de estar optimizando contra
un criterio que no predice el resultado físico, que es el riesgo R-02.

## 7. Atributos de calidad, priorizados **[DECIDIDO]**

Siguiendo el modelo de ISO/IEC 25010, y ordenados: cuando dos entren en
conflicto, gana el de arriba.

| # | Atributo | Qué significa aquí | Cómo se mide hoy |
|---|---|---|---|
| 1 | **Corrección geométrica** | estanco, una componente, dentro de límites | `tools/validate_geometry.py`, gate |
| 2 | **Reproducibilidad** | misma receta y semilla → mismo resultado | tests de determinismo |
| 3 | **Seguridad de la cadena** | sin secretos, dependencias con hash, CI que bloquea | job `security`, `tests/test_ci_workflow_integrity.py` |
| 4 | **Calidad artística** | que no parezca generado | `tools/artistic_metrics.py` — instrumento nuevo, sin calibrar con arte real |
| 5 | **Mantenibilidad** | que otra sesión entienda y continúe | traspasos, ADR, tests |
| 6 | **Rendimiento** | tiempo de generación | medido, sin objetivo fijado |
| 7 | **Usabilidad** | que un tercero lo use sin ayuda | **no se mide**: depende de §4 |

La 4 es el objetivo declarado del proyecto y es la peor instrumentada. No es una
contradicción: es el problema difícil, y por eso está la fase 2.

## 8. Estado real, sin adornos **[DECIDIDO]**

| Área | Estado |
|---|---|
| Núcleo Python, 12 categorías | funciona; 99 tests; determinista |
| Validación de imprimibilidad | sólida y automatizada |
| Adaptadores DCC | verificados en lote (Blender, Houdini, Unreal) |
| Seguridad y CI | endurecida el 2026-08-07; dos jobs bloqueantes |
| Proceso multiagente | documentado y con controles ejecutables |
| **Calidad artística** | **el hueco real**: métricas nuevas, sin maestras esculpidas |
| **Impresión física** | **nunca hecha**: cero piezas impresas |
| Studio (interfaz) | backend persistente; sin interfaz |

**Lo más importante de esta tabla:** no se ha impreso una sola pieza. Todo el
juicio de calidad es sobre pantalla, y el producto es un objeto físico.

## 9. Principio rector

> Preferimos una categoría impresa y buena a doce categorías validadas en
> pantalla.

Toda priorización futura se resuelve contra esta frase.
