# ADR-0001: Un repositorio git como única fuente de verdad

- **Estado:** Aceptada
- **Fecha:** 2026-07-23
- **Decide:** Usuario, a propuesta de Claude
- **Afecta a:** todo el proyecto; `docs/WORKFLOW_IA.md`

## Contexto

El 23/07/2026 se subió un workspace etiquetado como "trabajo hecho en Codex".
Al comparar archivo por archivo y mirar los timestamps internos del zip (108
entradas en una ventana de 11 minutos) resultó ser idéntico al paquete base: un
único lote de generación, no una sesión de trabajo. No había evidencia de
cambios reales.

Causa raíz: el estado del proyecto vivía en zips que viajaban entre chats. Sin
control de versiones no había forma de distinguir trabajo real de trabajo
declarado.

## Opciones consideradas

1. **Repositorio git privado como única fuente.** Toda IA trabaja contra él;
   cada sesión termina en commit y push. En contra: exige que cada superficie
   tenga acceso real al repo, lo que deja fuera a las de chat puro.
2. **Seguir con zips más disciplina.** Sin coste de montaje. En contra: es
   exactamente lo que acababa de fallar, y la disciplina no es verificable.
3. **Carpeta compartida sincronizada.** Más simple que git. En contra: sin
   historial ni diff, el mismo problema con otra forma.

## Decisión

El proyecto vive en el repositorio privado `gonlinnocturno/cartographia`.
Ninguna IA "posee" el proyecto. Si no hay commit, no pasó; si no hay push, el
remoto se queda atrás.

## Consecuencias

- Toda afirmación de trabajo es verificable con `git log` y `diff`.
- Las superficies sin acceso al repo (chat, móvil) quedan reducidas a asesoría:
  no pueden cerrar tareas. Es una pérdida real de capacidad utilizable.
- Obliga a un ritual de cierre en cada sesión. Cuesta minutos por sesión.

## Evidencia

`docs/WORKFLOW_IA.md` §0; `docs/TRASPASOS.md`, bloque del 2026-07-23.
