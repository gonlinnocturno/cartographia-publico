# ADR-0004: Campaña técnica antes de reanudar el arte

- **Estado:** Aceptada
- **Fecha:** 2026-08-04
- **Decide:** Usuario
- **Afecta a:** `docs/ROADMAP.md`, orden de ejecución vigente; fases 2, 3, 4

## Contexto

La fase 2 (calidad artística) está bloqueada por trabajo manual del usuario
—esculpir maestras— que no puede hacer durante unos meses. Mientras tanto, la
base técnica tiene huecos conocidos: CI sin endurecer, sin aislamiento por
tarea, backend del orquestador sin persistencia.

## Opciones consideradas

1. **Esperar a poder esculpir** y no tocar nada mientras. En contra: meses de
   parón con trabajo técnico disponible y desbloqueado.
2. **Avanzar el arte con sustitutos** (Meshy, kitbash comprado). Se probó: el
   banco Meshy dio 24/24 generados y **0/24 imprimibles sin reparación**.
3. **Campaña técnica secuencial** mientras el arte espera, usando las doce
   muestras validadas como fixtures.

## Decisión

Campaña técnica secuencial: seguridad → aislamiento → backend → Studio técnico →
multiagente → empaquetado. Una tarea y un PR cada vez. El arte se reanuda al
volver el usuario.

## Consecuencias

- El arte, que es el objetivo real del proyecto, se aplaza meses. Es el coste
  aceptado conscientemente.
- No se declaran finales el arte, las métricas artísticas, los pesos de
  selección ni la experiencia visual sin assets e impresiones reales.
- Riesgo de construir infraestructura para un producto cuya forma final aún no
  está validada con piezas impresas. Registrado en `docs/RISKS.md`.

## Evidencia

`docs/ROADMAP.md`, "Orden de ejecución vigente"; `docs/MESHY_CATEGORY_BENCHMARK.md`.
