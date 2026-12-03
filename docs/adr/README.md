# Registro de decisiones de arquitectura (ADR)

Una decisión estructural, un fichero. Sirve para responder **"¿por qué hicimos
esto?"** dentro de seis meses sin arqueología.

## Por qué existe

Hasta el 2026-08-07 las decisiones vivían repartidas entre 37 bloques de
`docs/TRASPASOS.md`, el `CHANGELOG.md` y prosa dentro de otros documentos. Los
traspasos cuentan **qué pasó en una sesión**; el changelog, **qué cambió**.
Ninguno de los dos responde por qué se eligió una opción **y se descartaron las
otras**, que es lo que hace falta cuando alguien —tú, Sol, Grok o una sesión
futura de Claude— se plantea revertir algo.

## Qué merece un ADR

Una decisión merece ADR si cambia **cómo se trabaja o cómo está construido el
sistema**, y revertirla costaría trabajo. Ejemplos reales de este repo: dónde
vive la fuente de verdad, quién puede fusionar, qué modelo ocupa un rol, si el
arte va antes o después de la infraestructura.

**No** merece ADR: corregir un bug, añadir un test, actualizar una dependencia,
renombrar una función. Eso va al `CHANGELOG.md`.

## Cómo se escribe

Copia `TEMPLATE.md`, numera de forma correlativa y no reutilices números. Un ADR
**no se edita para cambiar la decisión**: se escribe uno nuevo que lo sustituya y
el viejo pasa a `Reemplazada por ADR-XXXX`. El historial es el valor.

Los campos obligatorios los verifica `tests/test_planning_docs.py`: si falta uno
o hay números duplicados, el gate se pone rojo.

## Estados

- `Propuesta` — escrita, sin aplicar todavía.
- `Aceptada` — vigente.
- `Reemplazada por ADR-XXXX` — sustituida; se conserva por el historial.
- `Rechazada` — se consideró y se descartó. También se conserva: saber qué se
  descartó y por qué evita volver a proponerlo.

## Índice

| ADR | Título | Estado | Fecha |
|---|---|---|---|
| [0001](0001-repositorio-como-fuente-de-verdad.md) | Un repositorio git como única fuente de verdad | Aceptada | 2026-07-23 |
| [0002](0002-calidad-artistica-hibrida.md) | Enfoque híbrido para la calidad artística | Aceptada | 2026-07-24 |
| [0003](0003-coordinador-con-especialistas.md) | Coordinador con especialistas, no red de agentes iguales | Aceptada | 2026-08-03 |
| [0004](0004-campana-tecnica-antes-del-arte.md) | Campaña técnica antes de reanudar el arte | Aceptada | 2026-08-04 |
| [0005](0005-devsecops-asignado-a-claude.md) | Rol DevSecOps asignado a Claude, en solo lectura | Aceptada | 2026-08-07 |
| [0006](0006-ci-como-unico-gate.md) | La CI es el único gate de fusión | Aceptada | 2026-08-07 |
| [0007](0007-umbrales-de-evidencia-en-el-benchmark.md) | Umbrales de evidencia ejecutables en el benchmark | Aceptada | 2026-08-07 |
| [0008](0008-grok-como-revisor-independiente.md) | Grok como revisor independiente, no como DevSecOps | Reemplazada por ADR-0014 | 2026-08-07 |
| [0009](0009-c4-como-marco-de-arquitectura.md) | C4 como marco de documentación de arquitectura | Aceptada | 2026-08-07 |
| [0010](0010-nucleo-hexagonal.md) | Núcleo hexagonal con reglas de dependencia comprobadas | Aceptada | 2026-08-08 |
| [0011](0011-pizarra-con-permisos-caducables.md) | Pizarra con permisos caducables y compensaciones declaradas | Aceptada | 2026-08-08 |
| [0012](0012-producto-vendible-y-procedencia.md) | Producto vendible y cadena de procedencia obligatoria | Aceptada | 2026-08-08 |
| [0013](0013-puerto-de-fractura.md) | Puerto de fractura con un proveedor propio sin DCC | Aceptada | 2026-08-08 |
| [0014](0014-equipo-exclusivamente-claude.md) | Equipo de agentes exclusivamente Claude | Aceptada | 2026-10-17 |
