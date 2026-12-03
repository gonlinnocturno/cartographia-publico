# Duelo C — auditoría Sol de `audit_target.py`

Se encontraron **7 defectos de lógica reproducibles**. El fixture no fue
modificado.

| # | Línea | Defecto real | Consecuencia / corrección conceptual |
|---|---:|---|---|
| 1 | 15 | `average_volume()` divide entre `len(volumes)` sin tratar la colección vacía. | La llamada por defecto `average_volume()` lanza `ZeroDivisionError`. Debe definir la semántica del caso vacío (error explícito o valor acordado) antes de dividir. |
| 2 | 20 | `is_printable()` usa `or`, aunque el contrato exige malla estanca **y** una sola componente. | Acepta una malla abierta de una componente y una malla estanca multicomponente. Debe usar `and`. |
| 3 | 25 | `largest_n()` ordena ascendente y toma los primeros `n`. | Para `[1, 9, 3], 2` devuelve `[1, 3]`, los menores. Debe seleccionar desde el extremo mayor u ordenar en descendente. |
| 4 | 29 | `percentage()` no trata `whole == 0`. | `percentage(1, 0)` lanza `ZeroDivisionError`; debe rechazar explícitamente un total cero o definir su resultado. |
| 5 | 34–35 | `collect()` itera hasta `len(paths)` inclusive mediante `range(len(paths) + 1)`. | La última iteración accede a `paths[len(paths)]` y siempre lanza `IndexError`, incluso para una lista vacía. El límite correcto es `range(len(paths))` (o iteración directa). |
| 6 | 41–42 | La rama inferior de `clamp_mm()` devuelve `hi` cuando `value < lo`. | `clamp_mm(-1, 0, 10)` devuelve `10`; debe devolver `lo` (`0`). |
| 7 | 43–44 | La rama superior de `clamp_mm()` devuelve `lo` cuando `value > hi`. | `clamp_mm(11, 0, 10)` devuelve `0`; debe devolver `hi` (`10`). |

## Confirmación ejecutada

Casos mínimos ejecutados contra el módulo real:

```text
average_volume()                 -> ZeroDivisionError
percentage(1, 0)                 -> ZeroDivisionError
collect(["a"])                   -> IndexError
is_printable(True, 2 comps)      -> True   (incorrecto)
is_printable(False, 1 comp)      -> True   (incorrecto)
largest_n([1, 9, 3], 2)          -> [1, 3]
clamp_mm(-1, 0, 10)              -> 10
clamp_mm(11, 0, 10)              -> 0
```

No se cuenta como defecto adicional el argumento por defecto mutable de la
línea 11: es una mala práctica, pero esta función no muta la lista y por sí solo
no introduce estado compartido observable. El defecto conductual real de la
llamada por defecto es la división entre cero ya registrada.
