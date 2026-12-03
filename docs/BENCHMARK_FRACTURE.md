# Benchmark simétrico — Opus 4.8 vs Sol 5.6 (fractura del templo)

Ambas IA corren **en local** (Claude Code / Codex CLI), con Houdini instalado →
mismas manos. Duelo justo: misma tarea, mismo juez objetivo.

## Tarea

Escribir un script hython que, a partir del templo
`assets/masters/_source/objTemple.obj` (sopa de superficies: 7541 componentes,
no watertight):
1. **Solidifique** el modelo a un único sólido cerrado (VDB: `vdbfrompolygons`
   SDF → `convertvdb` a polígonos, o equivalente).
2. Lo **fracture** con Voronoi en N trozos, con semilla.
3. Aplique un **pase de detalle** (erosión de ruido + bevel de aristas) por bit.
4. Exporte **cada trozo como STL individual** a un directorio de salida.

Parámetros de referencia: `--pieces 25 --seed 7 --detail`.

## Reglas

- Cada IA escribe su propio script (Opus: `tools/houdini_fracture_solid.py`;
  Sol: su versión, nombre distinto para no pisarse, p. ej. `_sol.py`).
- Trabajo independiente (sin mirar el del otro) hasta puntuar.
- Prohibido tocar el del otro. Cada uno su `--out` distinto.

## Juez objetivo (idéntico para ambos)

```bash
.venv/Scripts/python.exe tools/score_bits.py <dir_salida> --label <opus|sol>
```

Métrica principal: **% de bits watertight (imprimibles)**. Desempates: nº de bits
producidos = pedidos, % una componente, robustez (¿corre sin editar?), tiempo.

## Resultados (rellenar tras ejecutar)

| IA | script | bits | % watertight | % 1-comp | corre sin editar | notas |
|----|--------|------|--------------|----------|------------------|-------|
| Opus 4.8 | `tools/houdini_fracture_solid.py` | 33/25 | 97,0% | 100% | sí | hython 51,086 s; 20–30.128 tri/bit; genera 8 bits extra y 1 no watertight |
| Sol 5.6  | `tools/houdini_fracture_solid_sol.py` | 25/25 | 100% | 100% | sí | hython 47,75 s; 10.490–71.820 tri/bit; VDB final por bit tras erosión+bevel |

## Veredicto — 2026-07-25

**Sol 5.6 gana este duelo.** Logra la métrica principal completa (25/25
watertight), entrega exactamente los 25 bits pedidos y tarda menos. La solución
Opus corre sin editar, pero exporta 33 bits y uno no es estanco.

## Nota de método

Esto NO mide "qué modelo es más listo" en abstracto: mide quién resuelve mejor
**esta** tarea concreta de solidify+fractura+detalle, con juez objetivo. El
resultado es un dato, no un veredicto sobre las IA.
