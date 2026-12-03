# Duelos por categoría — Opus 4.8 vs Sol 5.6

> Nota 2026-07-26: este archivo queda como historial de duelos Opus/Sol. Para
> duelos nuevos con Sonnet, DeepSeek, Kimi, Qwen, GLM, Grok, Mistral u otros,
> usar `docs/AI_MODEL_BENCHMARK.md` y generar el comportamiento con
> `tools/model_behavior.py`.

Specs concretos para poblar el ledger de `docs/MODEL_ROLES.md`. Cada duelo: misma
tarea, juez objetivo (salvo D, humano). Ambas IA trabajan **independiente**, sin
mirar la del otro, y ejecutan de verdad (las dos en local → mismo acceso).

Regla común: archivos con sufijo `_sol` / `_opus` para no pisarse; cada uno su `--out`.

---

## A · Núcleo Python + tests   (juez: automático)

**Tarea (útil de verdad — filtra las esquirlas degeneradas que vimos en la fractura):**
escribe `tools/filter_bits_<who>.py`: una función `filter_bits(dir_in, dir_out, min_volume_mm3)`
que copie a `dir_out` solo los STL **watertight, de una componente y con volumen ≥
umbral**, descartando el resto; devuelve un resumen (aceptados/descartados). Añade
`tests/test_filter_bits_<who>.py` que lo pruebe con mallas de trimesh (una válida,
una degenerada) y afirme el filtrado correcto.

**Juez:** `python tools/session_check.py` (tests verdes) + revisión de que descarta
lo degenerado y conserva lo bueno. Desempate: legibilidad y manejo de errores.

**Prompt:**
```text
DUELO A (núcleo) — repo Cartographia. Lee docs/DUELS.md sección A y hazla.
Nombra tus archivos con tu sufijo (_sol). Ejecuta pytest. NO mires la solución
del otro. Al acabar, añade tu fila al ledger de docs/MODEL_ROLES.md y commit+push.
```

## B · Scripting DCC   (juez: automático) — EN CURSO

Definido en `docs/BENCHMARK_FRACTURE.md`. Salida → `score_bits.py`.

## C · Verificación / auditoría   (juez: automático)

**Tarea:** audita `tools/duels/audit_target.py` (tiene defectos de lógica plantados).
Lista **todos** los fallos reales que encuentres, con línea y por qué, en
`docs/duels/audit_<who>.md`. No corrijas el fixture; solo repórtalos.

**Juez:** nº de defectos reales encontrados frente a la clave (la tiene Opus).
Falsos positivos restan.

**Prompt:**
```text
DUELO C (auditoría) — repo Cartographia. Audita tools/duels/audit_target.py y
lista cada defecto real (línea + motivo) en docs/duels/audit_sol.md. No toques el
fixture. NO mires el informe del otro. commit+push.
```

## D · Arquitectura cruzada   (juez: HUMANO — sin script)

**Tarea:** propón en `docs/duels/arch_<who>.md` cómo integrar la **librería de bits
de fractura** (`assets/masters/`) con el pipeline de selección/`instances` del núcleo:
cómo se catalogan, cómo una receta elige bits, cómo se compone una peana con ellos,
y qué métrica decide una buena composición. Máx. 1 página.

**Juez:** el usuario compara las dos propuestas (coherencia, viabilidad, encaje con
el código real). No hay puntuación automática — se registra el veredicto humano.

**Prompt:**
```text
DUELO D (arquitectura) — repo Cartographia. Escribe docs/duels/arch_sol.md con tu
propuesta (máx 1 pág) de integrar assets/masters con selección/instances. NO mires
la del otro. commit+push.
```

## E · Velocidad en tarea acotada   (juez: automático)

**Tarea:** la MISMA de A, pero se mide el **tiempo de reloj** desde que empiezas
hasta que el gate sale verde con tu solución. (Se puede correr junto con A: anota
el tiempo.)

**Juez:** menor tiempo hasta `session_check` verde, a igualdad de correcto.

---

## Estado

| Cat | Juez | Estado |
|----|------|--------|
| A | auto | listo para lanzar |
| B | auto | en curso |
| C | auto | listo para lanzar |
| D | humano | listo para lanzar |
| E | auto | va con A |

Resultados → tabla-ledger de `docs/MODEL_ROLES.md`.
