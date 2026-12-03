# ADR-0008: Grok como revisor independiente, no como DevSecOps

- **Estado:** Reemplazada por ADR-0014
- **Fecha:** 2026-08-07
- **Decide:** Usuario
- **Afecta a:** `docs/MODEL_REGISTRY.md`; `tools/model_behavior.py`

## Contexto

El usuario tiene Grok integrado headless en Codex, originalmente para DevSecOps.
Ese rol pasó a Claude ([ADR-0005](0005-devsecops-asignado-a-claude.md)), así que
Grok queda sin puesto asignado mientras el proyecto tiene un hueco declarado que
nadie cubre: `docs/MULTI_AGENT_AUTOMATION.md` mantiene *independent reviewer →
proveedor distinto* como nodo separado del guardián, y con Sol y Claude cubriendo
autoría y auditoría, falta el tercer proveedor.

El caso concreto que lo hace urgente: el 2026-08-07, Claude modificó el rol de
Claude. Ese cambio necesita un cruce externo que ni Sol ni Claude pueden dar sin
conflicto de interés o de familia de modelo.

## Opciones consideradas

1. **Dejarlo sin rol** hasta tener más datos. En contra: desperdicia una
   superficie ya integrada y deja el hueco de independencia abierto.
2. **Revisor independiente**, con el primer encargo de cruzar los cambios de
   permisos de Claude.
3. **Segundo implementador** junto a Sol. En contra: duplica el rol que ya
   funciona y multiplica conflictos de escritura.

## Decisión

Revisor independiente. Registrado como `grok-headless` en estado **`standby`**,
no `online`: su superficie existe pero **sus herramientas no se han comprobado
desde el repo**. Antes de puntuar en un duelo o cerrar tareas hay que verificar
con evidencia ejecutada qué le expone Codex.

Es además el rival natural del primer duelo de categoría I, que decidirá con
datos si el rol DevSecOps sigue en Claude.

## Consecuencias

- El proyecto gana independencia de proveedor donde más falta hacía.
- Aplica la regla de privacidad: si la integración manda contexto a la API de
  xAI, no debe recibir masters propietarios ni secretos.
- Hasta pasar a `online`, no puede cerrar nada; sus salidas requieren
  verificación local.

## Evidencia

PR #9; `docs/MODEL_REGISTRY.md`, sección "Grok headless en Codex".
