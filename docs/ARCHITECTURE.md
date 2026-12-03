# Arquitectura — Cartographia (modelo C4)

Documenta la arquitectura con el **modelo C4** de Simon Brown: cuatro niveles de
zoom —Contexto, Contenedores, Componentes y Código— como un Google Maps del
sistema. Se eligió porque es notación-independiente y legible por alguien que no
programa, que es exactamente el caso aquí.

Los diagramas son Mermaid: GitHub los renderiza solo, no hay que instalar nada, y
viven versionados junto al código que describen.

**Nivel 4 (Código) no se dibuja.** El propio C4 lo desaconseja salvo para
componentes muy complejos: se desactualiza en cuanto alguien refactoriza. Para
eso está el código y sus tests.

---

## Nivel 1 · Contexto: quién usa el sistema y con qué habla

```mermaid
graph TB
    user["<b>Usuario</b><br/>decide qué construir,<br/>esculpe maestras, imprime"]
    cart["<b>CARTOGRAPHIA</b><br/>genera bits y terreno<br/>imprimibles en 3D"]
    printer["<b>Impresora de resina</b><br/>consume STL"]
    dcc["<b>Blender · Houdini · Unreal</b><br/>laboratorio y visor<br/><i>opcionales</i>"]
    github["<b>GitHub</b><br/>fuente de verdad,<br/>CI y gates"]
    agents["<b>Agentes IA</b><br/>Sol · Claude · Grok<br/>implementan y auditan"]

    user -->|recetas, semillas,<br/>maestras esculpidas| cart
    cart -->|STL / OBJ / GLB<br/>+ informe de malla| user
    user -->|STL| printer
    cart -.->|scripts headless<br/>opcional| dcc
    dcc -.->|assets fracturados,<br/>renders| cart
    agents -->|commits, PR| github
    github -->|gate + security| agents
    cart --- github

    style cart fill:#1f6feb,stroke:#0d419d,color:#fff
    style user fill:#238636,stroke:#196c2e,color:#fff
    style printer fill:#8250df,stroke:#6639ba,color:#fff
```

**Lo que este diagrama deja claro de un vistazo:** el DCC es opcional (línea
discontinua) y la impresora está fuera del sistema. Todo lo que Cartographia
puede garantizar termina en el STL; lo que pasa después es física.

---

## Nivel 2 · Contenedores: las piezas ejecutables

Un "contenedor" en C4 es algo que se ejecuta o almacena por separado, no un
contenedor Docker.

```mermaid
graph TB
    subgraph core["NÚCLEO — Python puro, sin DCC"]
        cli["<b>CLI</b><br/>cartographia_generator<br/><i>build · select</i>"]
        recipe["<b>Recetas</b><br/>JSON + esquema<br/>recipes/ · schemas/"]
        plan["<b>Planificador</b><br/>receta + semilla → plan"]
        geom["<b>Motor de geometría</b><br/>voxelización, fusión, export<br/>numpy · scipy · trimesh"]
        sel["<b>Selección</b><br/>N candidatos → los mejores"]
    end

    subgraph quality["CALIDAD — verificación"]
        val["<b>Validador geométrico</b><br/>watertight, componentes, límites"]
        art["<b>Métricas artísticas</b><br/>relieve, silueta, convexidad"]
        render["<b>Render sin DCC</b><br/>rasterizador propio"]
    end

    subgraph dccl["ADAPTADORES DCC — opcionales, locales"]
        bl["Blender"]
        hou["Houdini"]
        ue["Unreal"]
    end

    subgraph studio["STUDIO — orquestador"]
        api["<b>API FastAPI</b><br/>cola, estados, reintentos"]
        store["<b>SQLite (WAL)</b><br/>trabajos y eventos"]
        workers["<b>Workers DCC</b><br/>contratos y timeouts"]
    end

    subgraph gov["GOBIERNO — proceso y agentes"]
        gate["<b>Gate de sesión</b><br/>compile · tests · geometría"]
        ci["<b>CI GitHub</b><br/>gate + security"]
        bench["<b>Benchmark</b><br/>roles por evidencia"]
        guard["<b>Guardián DevSecOps</b><br/>solo lectura"]
    end

    assets[("<b>Assets maestros</b><br/>esculpidos + fracturados")]

    recipe --> plan --> geom
    cli --> plan
    cli --> sel
    sel --> geom
    assets -.->|instances| geom
    geom -->|STL/OBJ/GLB| val
    val --> art
    art --> render
    api --> store
    api --> workers
    workers -.-> dccl
    api --> cli
    hou -.->|bits fracturados| assets
    gate --> ci
    guard -.->|audita| ci
    bench -.->|asigna roles| gov

    style core fill:#0d1117,stroke:#1f6feb,color:#fff
    style quality fill:#0d1117,stroke:#238636,color:#fff
    style studio fill:#0d1117,stroke:#8250df,color:#fff
    style gov fill:#0d1117,stroke:#9e6a03,color:#fff
    style dccl fill:#0d1117,stroke:#6e7681,color:#fff
```

### Estilo: hexagonal (puertos y adaptadores)

El producto sigue una **arquitectura hexagonal**, aunque se construyó sin
llamarla así. Un núcleo puro —recetas, plan, formas, fusión, exportación— rodeado
de adaptadores intercambiables: Blender, Houdini, Unreal, la CLI, el orquestador.
El núcleo define qué necesita; los adaptadores se adaptan a él, nunca al revés.

Es la razón práctica de que la CI valide geometría en Ubuntu sin licencias de
DCC, y de que una sesión en la nube pueda generar y comprobar mallas.

Complementan dos estilos más, cada uno donde toca:

- **Microkernel** en `strategies.py`: doce estrategias de categoría enchufadas a
  un núcleo que no las conoce de una en una. Añadir una categoría no toca el
  motor.
- **Pipes and filters** en la generación: receta → plan → mallas → rejilla →
  carcasa → informe. Cada etapa consume lo que produce la anterior.

### Regla arquitectónica número uno

**El núcleo no importa Blender, Houdini ni Unreal.** Es la restricción que
mantiene el proyecto vivo: permite que la CI corra en Ubuntu sin licencias, que
una sesión en la nube genere y valide geometría, y que un fallo de un DCC no
rompa la generación. Los adaptadores dependen del núcleo, nunca al revés.

Y una segunda regla: **las dependencias apuntan hacia dentro.** `shapes` no
puede importar de `cli`; `voxelize` no puede importar de `selection`.

Ninguna de las dos es una recomendación: `tests/test_core_layering.py` las
comprueba analizando el AST de cada módulo. Si alguien importa un DCC en el
núcleo o invierte la dirección de una capa, el gate se pone rojo.

---

## Nivel 3 · Componentes del núcleo

```mermaid
graph LR
    subgraph mod["src/cartographia_generator/"]
        r["<b>recipe.py</b><br/>carga y normaliza<br/>valida contra esquema"]
        s["<b>strategies.py</b><br/>12 estrategias<br/>una por categoría"]
        p["<b>plan.py</b><br/>genera el plan<br/>determinista por semilla"]
        sh["<b>shapes.py</b><br/>plan → mallas<br/>primitivas, curvas, terreno"]
        vo["<b>voxelize.py</b><br/>mallas → una carcasa<br/>rejilla, unión, morfología"]
        ex["<b>export.py</b><br/>informe y escritura<br/>STL/OBJ/GLB"]
        g["<b>geometry.py</b><br/><i>fachada</i>"]
        se["<b>selection.py</b><br/>puntúa y elige<br/>65% calidad / 35% diversidad"]
        u["<b>utils.py</b><br/>derived_seed, clamp,<br/>rng por espacio de nombres"]
        c["<b>cli.py</b><br/>build · select"]
    end

    c --> r --> s --> p
    p --> sh --> vo --> ex
    g -.->|reexporta| vo
    g -.->|reexporta| ex
    c --> g
    c --> se --> p
    se --> g
    u -.->|semillas derivadas| p
    u -.-> s
    u -.-> se

    style vo fill:#1f6feb,stroke:#0d419d,color:#fff
    style p fill:#238636,stroke:#196c2e,color:#fff
```

**Dónde vive la reproducibilidad:** en `utils.derived_seed()`. Deriva semillas
por espacio de nombres desde la semilla maestra, así que cada subsistema tiene su
flujo aleatorio sin interferir con los demás. Es lo que hace que "misma receta y
semilla → mismo plan" se sostenga aunque se añadan estrategias.

**Dónde está el riesgo de rendimiento:** en `voxelize.build_mesh()`. La rejilla
crece al cubo cuando baja el `voxel_mm`; hay un tope de 180 millones de celdas
que aborta con `MemoryError` explícito en vez de agotar la máquina.

---

## Nivel 3 bis · El puerto de fractura

Trocear una malla en bits es la única operación del proyecto que se puede hacer
de varias maneras incompatibles —Houdini, Blender, o cálculo propio— y donde la
elección está condicionada por una licencia (R-01). Por eso es la parte que
está montada como **puerto y adaptadores** en el sentido estricto de
[ADR-0010](adr/0010-nucleo-hexagonal.md), y no como una función más.

```mermaid
graph TB
    subgraph core["src/cartographia_generator/fracture/ · el núcleo"]
        ct["<b>contract.py</b><br/>FractureRequest · FracturePiece<br/>FractureResult · informe v1"]
        rg["<b>registry.py</b><br/>register · get · resolve<br/>orden de preferencia"]
        gd["<b>grid.py</b><br/>solidificar · sembrar<br/>campos de distancia"]
        vx["<b>voxel.py</b><br/>proveedor propio<br/>sin aplicaciones externas"]
    end
    subgraph out["tools/ · fuera del núcleo"]
        ad["<b>fracture_adapters.py</b><br/>houdini · blender"]
        cl["<b>fracture.py</b><br/>CLI"]
    end
    hou["Houdini<br/><i>licencia no comercial</i>"]
    ble["Blender<br/><i>hueco declarado</i>"]

    vx --> gd --> ct
    vx --> ct
    rg --> ct
    cl --> rg
    ad --> ct
    ad -.->|se registra en| rg
    ad --> hou
    ad -.-> ble

    style ct fill:#1f6feb,stroke:#0d419d,color:#fff
    style vx fill:#238636,stroke:#196c2e,color:#fff
    style hou fill:#8b2c2c,stroke:#5c1d1d,color:#fff
```

**Qué compra esta forma.** Cambiar de herramienta es escribir una clase en
`tools/fracture_adapters.py` y cambiar el orden de `--prefer`. Nada de lo que
consume el resultado —informe, validadores, catálogo futuro— se entera, porque
todos los proveedores emiten el mismo `cartographia.fracture-report/1`.

**Por qué los adaptadores viven fuera.** Si estuvieran dentro, el núcleo
acabaría importando Houdini y se rompería la regla que permite validar geometría
en la CI de Ubuntu sin licencias. `tests/test_core_layering.py` lo comprueba.

**Qué mide cada adaptador.** El resultado en disco, no lo que el script diga
haber hecho: `measure_pieces()` abre cada STL y comprueba estanqueidad,
componentes y volumen. Un adaptador no puede declarar 25 piezas buenas si hay
25 ficheros vacíos.

---

## Flujo de una generación

```mermaid
sequenceDiagram
    participant U as Usuario
    participant C as CLI
    participant P as Planificador
    participant G as Geometría
    participant V as Validador

    U->>C: build receta.json --voxel 0.35
    C->>P: receta normalizada + semilla
    P->>P: derived_seed por subsistema
    P-->>C: plan (primitivas, curvas,<br/>terreno, instances)
    C->>G: plan + voxel
    G->>G: voxeliza cada elemento
    G->>G: une, resta, cierra morfología
    G->>G: base plana, una carcasa
    G-->>C: malla + informe
    C->>V: ¿watertight? ¿1 componente?<br/>¿dentro de límites?
    V-->>U: STL/OBJ/GLB + informe JSON
```

---

## Decisiones que explican esta forma

| Decisión | Dónde |
|---|---|
| Repositorio como única fuente de verdad | [ADR-0001](adr/0001-repositorio-como-fuente-de-verdad.md) |
| Calidad artística híbrida: maestras + procedural | [ADR-0002](adr/0002-calidad-artistica-hibrida.md) |
| Coordinador con especialistas | [ADR-0003](adr/0003-coordinador-con-especialistas.md) |
| Campaña técnica antes del arte | [ADR-0004](adr/0004-campana-tecnica-antes-del-arte.md) |
| La CI es el único gate | [ADR-0006](adr/0006-ci-como-unico-gate.md) |
| C4 como marco de arquitectura | [ADR-0009](adr/0009-c4-como-marco-de-arquitectura.md) |

---

## Deuda arquitectónica reconocida

Escrita aquí para que no se descubra por sorpresa:

1. ~~`geometry.py` hace demasiado~~ — **resuelto el 2026-08-08.** Se dividió en
   `shapes` (construir), `voxelize` (fundir) y `export` (medir y escribir), con
   `geometry.py` como fachada para no cambiar la API pública. Verificado que la
   reproducibilidad se mantiene: los STL de tres categorías tienen **el mismo
   SHA-256 antes y después** del refactor.
2. **Dos fuentes de dependencias**: `requirements.txt` para el flujo local y
   `requirements.lock` para la CI. Se mantienen a mano.
3. **Studio no tiene interfaz.** El backend persiste trabajos que nadie puede
   lanzar salvo por API.
4. **`_plan_descriptor()` ignora la posición de las `instances`**, así que la
   diversidad de selección no ve las maestras. Detectado en el duelo D y
   pendiente.
5. **Sin telemetría de rendimiento.** Se mide el tiempo cuando alguien se acuerda.

## Fuentes

- [C4 model](https://c4model.com/faq) — Simon Brown
- [C4 model (Wikipedia)](https://en.wikipedia.org/wiki/C4_model) — origen en UML y el modelo 4+1
- [Qué es el modelo C4](https://icepanel.io/blog/2024-07-18-what-is-the-c4-model)
