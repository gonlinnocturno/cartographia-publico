# ADR-0002: Enfoque híbrido para la calidad artística

- **Estado:** Aceptada
- **Fecha:** 2026-07-24
- **Decide:** Usuario
- **Afecta a:** ROADMAP fase 2; `docs/MASTER_ASSETS.md`; `src/cartographia_generator/geometry.py`

## Contexto

`CODEX_HANDOFF.md` declara el problema raíz: el acabado será genérico mientras
dependa de primitivas más ruido. La auditoría del 2026-07-26 lo confirmó con
datos: de las 12 muestras, `terrain` puntúa 25/100 en las métricas artísticas y
se lee como una losa plana; `rock_formation` se lee como dos esferas con ruido.
Las 24 piezas del banco tecnológico pasaron "validación" porque el validador
solo medía imprimibilidad.

## Opciones consideradas

1. **Procedural puro, mejorando el ruido.** Sin trabajo manual, escala a
   infinitas variantes. En contra: la evidencia dice que produce formas
   genéricas; el problema no es la cantidad de ruido sino la ausencia de
   intención de forma.
2. **Assets esculpidos a mano.** Máxima calidad. En contra: no escala, y cada
   categoría necesitaría decenas de piezas.
3. **Híbrido:** maestras propias esculpidas, colocadas y fundidas por reglas de
   composición procedurales.

## Decisión

Híbrido. Piloto en `temple_ruins`. El puente ya existe en el código: `instances`
en la receta → `_instance_mesh()` en `geometry.py`, que carga, escala a
`nominal_size_mm`, orienta y funde por voxelización.

## Consecuencias

- Requiere trabajo manual del usuario (esculpido), que es el cuello de botella
  y la razón de que 2.2 lleve meses abierta.
- Permite calidad que el procedural puro no alcanza, sin renunciar a la
  variación por semilla.
- Obliga a mantener un estándar de autoría (`docs/MASTER_ASSETS.md`) y a que el
  núcleo siga funcionando sin maestras, para no romper recetas existentes.

## Evidencia

`docs/MASTER_ASSETS.md`; `docs/AUDIT_SOL_2026-07-26.md` §4; piloto técnico con
dos maestras de prueba: watertight, 1 componente, dentro de límites.
