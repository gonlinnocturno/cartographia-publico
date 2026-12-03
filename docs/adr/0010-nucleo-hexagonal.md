# ADR-0010: Núcleo hexagonal con reglas de dependencia comprobadas

- **Estado:** Aceptada
- **Fecha:** 2026-08-08
- **Decide:** Usuario
- **Afecta a:** `src/cartographia_generator/`; `docs/ARCHITECTURE.md`

## Contexto

El producto seguía una arquitectura hexagonal de facto —núcleo puro más
adaptadores DCC opcionales— sin que estuviera nombrada ni protegida. Y
`geometry.py` acumulaba 383 líneas con cuatro responsabilidades distintas:
construir mallas, voxelizar y fundir, medir e informar, y exportar. Era el
fichero más caro de modificar sin romper algo, y así estaba registrado como
deuda arquitectónica.

## Opciones consideradas

1. **Dejarlo y solo documentar el estilo.** Barato. En contra: la deuda sigue, y
   una regla de dependencia que nadie comprueba se incumple en cuanto alguien
   tiene prisa.
2. **Dividir el módulo y comprobar las reglas con tests.**
3. **Reescribir el núcleo con puertos explícitos** (protocolos formales para
   cada adaptador). En contra: mucho trabajo para un problema que hoy no
   existe — solo hay tres adaptadores y ninguno ha forzado un cambio del núcleo.

## Decisión

Opción 2. `geometry.py` se divide en `shapes` (plan → mallas), `voxelize`
(mallas → una carcasa) y `export` (medir y escribir), conservando `geometry.py`
como **fachada** para no cambiar la API pública que usan `cli`, `selection`, el
orquestador y los tests.

Las dos reglas de dependencia se comprueban analizando el AST en
`tests/test_core_layering.py`: el núcleo nunca importa un DCC, y las
dependencias apuntan hacia dentro.

## Consecuencias

- Añadir una primitiva ya no obliga a abrir el motor de fusión.
- La regla "el núcleo corre sin DCC" pasa de comentario a fallo de CI.
- Un módulo del núcleo que supere 300 líneas rompe el gate, con una excepción
  razonada para `strategies.py`: son doce implementaciones **paralelas** de la
  misma interfaz, no responsabilidades acumuladas.
- Cuatro ficheros donde había uno: hay que saber en cuál mirar. Lo mitiga la
  fachada y el nivel 3 de `docs/ARCHITECTURE.md`.
- **Riesgo asumido y verificado:** un refactor del motor podía romper la
  reproducibilidad sin que ningún test lo notara. Se capturaron los SHA-256 de
  tres categorías antes de tocar nada y se compararon después: idénticos. El
  primer intento **sí falló** —`build_mesh` llamaba a `mesh_report`, que había
  cambiado de módulo— y lo detectó esa comprobación, no la suite.

## Evidencia

`tests/test_core_layering.py`; hashes idénticos en `rock_formation`,
`temple_ruins` y `terrain` a voxel 0.9 antes y después; 112 tests en verde.
