# ADR-0013: Puerto de fractura con un proveedor propio sin DCC

- **Estado:** Aceptada
- **Fecha:** 2026-08-08
- **Decide:** usuario + Claude (Opus 5)
- **Afecta a:** `src/cartographia_generator/fracture/`, `tools/fracture.py`,
  `tools/fracture_adapters.py`, `tools/houdini_fracture*.py`, R-01

## Contexto

Había tres scripts de fractura —`houdini_fracture.py`,
`houdini_fracture_solid.py`, `houdini_fracture_solid_sol.py`— y **ninguno
compartía contrato** con los otros: distintos parámetros, distinto informe,
distinta forma de decir si una pieza salió bien. Además, los tres exigen
Houdini instalado, así que la fractura no se podía ejecutar ni en la CI ni en
una sesión en la nube.

Encima se apila R-01: Houdini Apprentice es licencia no comercial y el usuario
decidió vender bits. Plantearse cambiar de herramienta era, tal y como estaba el
código, reescribir también todo lo que consume la salida.

El usuario lo pidió con estas palabras: *"dejalo modular en caso de que se tenga
que cambiar, que no afecte"*.

Hechos medidos antes de decidir:

- `manifold3d` no está instalado, así que una solución basada en booleanas
  exactas no era viable sin añadir dependencia.
- `scipy.spatial` y `skimage.measure.marching_cubes` sí están, y el núcleo ya
  los usa en `voxelize.py`.

## Opciones consideradas

1. **Dejarlo como está y documentarlo.** A favor: coste cero. En contra: no
   resuelve nada; el día que haya que cambiar de herramienta, el trabajo es el
   mismo que hoy más un año de deuda.
2. **Reescribir la fractura en Blender y borrar los scripts de Houdini.** A
   favor: quita R-01 de en medio. En contra: sustituye una dependencia de
   escritorio por otra, sigue sin poder correr en CI, y descarta trabajo que
   funciona antes de tener con qué compararlo.
3. **Definir un puerto y dejar Houdini como un adaptador más.** A favor: el
   cambio de herramienta pasa a ser una clase nueva; el informe no cambia. En
   contra: hay que escribir el contrato y mantenerlo.
4. **Puerto + proveedor propio sin dependencias externas** (la elegida). Todo lo
   de la 3, y además el pipeline deja de necesitar una aplicación de escritorio
   para producir bits. En contra: el proveedor propio no da cortes limpios ni
   control artístico fino, y su fidelidad depende de la resolución del vóxel.

## Decisión

Se define el puerto `cartographia_generator.fracture` —petición, pieza,
resultado, informe y registro de proveedores— y se implementa `voxel`, un
proveedor que solo usa numpy, scipy, scikit-image y trimesh. Los adaptadores DCC
viven **fuera** del núcleo, en `tools/fracture_adapters.py`, y se registran
solos.

## Consecuencias

**Lo que se gana.** Cambiar de herramienta es escribir una clase y cambiar el
orden de preferencia. El informe `cartographia.fracture-report/1` es el mismo
venga de donde venga, así que los validadores y el futuro catálogo no se
enteran. La fractura se puede ejecutar y probar en CI, sin licencias. Medido
sobre `samples/generated/temple_ruins` con 25 piezas y vóxel 0,35: **25/25
estancas, 25/25 de una sola componente, 3,8 s**, y mismo `seed` → STL idénticos
byte a byte.

**Lo que se pierde y hay que decir.** El proveedor `voxel` no imita a Houdini:
no hace cortes planos limpios y su fidelidad depende del vóxel. La relación
entre el volumen de las piezas y el del original es 1,297 / 1,180 / 1,067 a
vóxel 0,7 / 0,35 / 0,2: siempre por encima, nunca por debajo. Por encima es
pérdida de resolución; por debajo habría sido adelgazar paredes, que es lo que
rompe una pieza al imprimir. Para catálogo hará falta o vóxel fino o un
adaptador DCC.

**Lo que no resuelve.** R-01 y R-13 siguen abiertos: son de licencia, no de
arquitectura. Lo que cambia es que ahora existe una salida que no depende de
Houdini, así que la decisión del usuario deja de estar bloqueada por el código.

**Coste recurrente.** Añadir un método al protocolo obliga a tocar todos los
adaptadores. Es deliberado: encarece ampliar el contrato y abarata cambiar de
implementación, que es justo el reparto que se buscaba.

## Evidencia

- `tests/test_fracture_port.py`: 24 tests — contrato, registro, determinismo,
  conservación de volumen y calibración de `SURFACE_BIAS`.
- `tests/test_core_layering.py`: el puerto es una hoja que solo depende de
  `utils`, y ahora ningún módulo del núcleo puede quedarse sin capa declarada.
- `.venv/bin/python tools/fracture.py --source samples/generated/temple_ruins/CH_TempleRuins_8471.obj -o build/frac --pieces 25 --seed 7 --voxel 0.35`
- `.venv/bin/python tools/score_bits.py build/frac` → 25/25 imprimibles (100%).
- `.venv/bin/python tools/session_check.py --geometry` → VERDE, 153 tests.
