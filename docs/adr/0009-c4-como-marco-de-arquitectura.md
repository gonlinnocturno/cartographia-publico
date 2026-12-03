# ADR-0009: C4 como marco de documentación de arquitectura

- **Estado:** Aceptada
- **Fecha:** 2026-08-07
- **Decide:** Usuario
- **Afecta a:** `docs/ARCHITECTURE.md`

## Contexto

El repositorio tenía 42 documentos y **ninguno describía la arquitectura**. Se
podía deducir leyendo `src/`, `orchestrator/` y varios documentos de proceso,
pero no había una vista que respondiera "¿qué piezas hay y cómo se hablan?".

El usuario no es desarrollador de software, así que la documentación de
arquitectura tiene que ser legible sin saber leer código.

## Opciones consideradas

1. **UML completo.** Preciso y estándar. En contra: pesado, exige aprender la
   notación y se desactualiza rápido.
2. **C4** (Contexto, Contenedores, Componentes, Código). A favor: cuatro niveles
   de zoom, notación-independiente, legible por no técnicos; nació justamente
   como alternativa más simple a UML, sobre las raíces de UML y el modelo 4+1.
   En contra: el nivel 4 se desactualiza y el propio modelo desaconseja
   dibujarlo salvo casos complejos.
3. **Prosa sin diagramas.** Barato. En contra: es lo que ya había y no funcionó.

## Decisión

C4, niveles 1 a 3, con diagramas **Mermaid** versionados en
`docs/ARCHITECTURE.md`. Mermaid porque GitHub lo renderiza nativamente: no hay
herramienta que instalar ni imágenes que regenerar, y el diagrama vive junto al
código que describe.

Nivel 4 (Código) no se dibuja: para eso están el código y sus tests.

## Consecuencias

- Hay una vista única que sirve tanto al usuario como a un agente nuevo.
- Los diagramas hay que mantenerlos: un diagrama desactualizado engaña más que
  la ausencia de diagrama. Se revisan al cerrar cada fase del ROADMAP.
- Obliga a nombrar la deuda arquitectónica explícitamente, que es parte del valor.

## Evidencia

`docs/ARCHITECTURE.md`; [c4model.com](https://c4model.com/faq).
