# ADR-0006: La CI es el único gate de fusión

- **Estado:** Aceptada
- **Fecha:** 2026-08-07
- **Decide:** Usuario
- **Afecta a:** ruleset de `main`; `.github/CODEOWNERS`; `AGENTS.md`

## Contexto

El PR #1 tenía `gate` y `security` en verde, sin reviews pendientes, sin hilos
sin resolver y con la base al día, y aun así no se podía fusionar: *"At least 1
approving review is required by reviewers with write access."*

Al investigarlo se comprobó que **GitHub deshabilita "Approve" en tus propios
PR**, incluso siendo dueño del repositorio. Como todos los PR del repo —también
los de Sol— se crean con la cuenta `gonlinnocturno`, no existía nadie capaz de
aprobar. El requisito no aportaba revisión: solo obligaba a un bypass de
administrador en cada cambio.

## Opciones consideradas

1. **Dos niveles: CI para todo, más revisión humana en rutas sensibles vía
   CODEOWNERS.** Era la propuesta de Claude. En contra: en un repo de un solo
   mantenedor, la "revisión humana" solo se materializa como bypass de
   administrador, no como aprobación.
2. **CI como único gate.** A favor: automatiza de verdad; el auto-merge funciona
   sin intervención. En contra: nadie ve necesariamente el diff antes de que
   entre.
3. **Cuenta máquina como segundo aprobador.** Resolvería el problema de fondo.
   En contra: añade credenciales que custodiar para resolver algo que el nivel 1
   ya cubre; se pospone a la fase 7.4.

## Decisión

Opción 2. Un PR entra cuando pasan `gate` y `security`; sin requisito de
revisión. **Claude recomendó conservar la revisión en rutas sensibles; el
usuario decidió lo contrario conociendo el análisis.** Queda registrado así a
propósito.

## Consecuencias

- **Lo que se pierde:** nadie ve necesariamente el diff antes de que entre. Un
  cambio en `.claude/agents/`, `.github/`, los locks o `AGENTS.md` puede
  fusionarse sin lectura humana. Eso no se recupera con automatización.
- **Lo que lo compensa:** cada degradación concreta que preocupaba se convirtió
  en fallo de CI — `tests/test_devsecops_assignment.py` y
  `tests/test_ci_workflow_integrity.py`. Y si alguien borra un job obligatorio,
  su check nunca reporta y el PR queda bloqueado: se protege solo.
- **Regla derivada, ahora en `AGENTS.md`:** al añadir un control de seguridad,
  añadir su test en el mismo cambio. Sin revisión obligatoria, un control sin
  test no lo protege nadie.
- CODEOWNERS deja de bloquear y queda como declaración de propiedad.

## Evidencia

PR #1 y su bloqueo; PR #8; `docs/MULTI_AGENT_AUTOMATION.md`, política de fusión.
