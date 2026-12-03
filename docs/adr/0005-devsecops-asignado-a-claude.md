# ADR-0005: Rol DevSecOps asignado a Claude, en solo lectura

- **Estado:** Aceptada
- **Fecha:** 2026-08-07
- **Decide:** Usuario
- **Afecta a:** `.claude/agents/devsecops-guardian.md`; `docs/MODEL_REGISTRY.md`; `tools/model_behavior.py`

## Contexto

El usuario tiene Grok integrado de forma headless en Codex para DevSecOps y
pregunta si conviene que ese rol lo cubra Claude. El puesto toca lo más
sensible del proyecto: workflows, permisos de agentes, dependencias y manejo de
secretos.

## Opciones consideradas

1. **Grok headless en Codex.** A favor: proveedor distinto del coordinador, lo
   que da independencia real. En contra: cero filas en el ledger de este repo;
   exigiría un wrapper con credenciales propias —más superficie de ataque justo
   en el rol que audita superficie de ataque—; y la regla de privacidad del
   registro desaconseja mandar workflows y secretos a una API cloud cerrada.
2. **Claude como subagente confinado.** A favor: Claude Code soporta subagentes
   con restricción de herramientas nativa, así que el confinamiento lo aplica el
   harness y no el prompt; y verificación/auditoría es la única categoría con
   ventaja registrada para Claude. En contra: comparte familia de modelo con el
   coordinador, lo que debilita la independencia.

## Decisión

Claude, como `claude-devsecops`, en **solo lectura**: `Read, Grep, Glob`, sin
`Bash`, sin escritura, sin fusionar y sin desplegar. "Autónomo" significa que
arranca por su cuenta y emite la auditoría completa, **no** que tenga permisos
de escritura.

Ampliar esos permisos relajaría un control y rompería la regla 5 de
`docs/MULTI_AGENT_AUTOMATION.md`. El propio guardián lo confirmó al auditar su
nombramiento: *"conceder escritura a este agente sería una violación de control,
no una mejora de autonomía."*

## Consecuencias

- El auditor no puede ejecutar los escáneres: los corre el coordinador o la CI.
  Es una limitación buscada, no una carencia.
- Autor y auditor comparten familia de modelo. Mitigación: el guardián corre
  aislado y de solo lectura, y Grok pasa a revisor independiente ([ADR-0008](0008-grok-como-revisor-independiente.md)).
- La política se hace cumplir con `tests/test_devsecops_assignment.py`: si
  alguien concede escritura o `Bash` al auditor, el gate se pone rojo.

## Evidencia

PR #1; `docs/MULTI_AGENT_AUTOMATION.md`, "Titular del rol"; auditoría del propio
nombramiento con cuatro hallazgos, dos de ellos cerrados en el mismo cambio.
