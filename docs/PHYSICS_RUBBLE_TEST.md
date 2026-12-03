# Prueba física de escombros — Houdini RBD frente a Unreal Chaos

## Decisión

Para crear **assets estáticos e imprimibles**, Houdini es la herramienta
principal recomendada. Puede fracturar, simular cuerpos rígidos, congelar una
disposición físicamente plausible y volver a convertirla en una sola carcasa
cerrada mediante VDB.

Unreal Chaos sigue siendo valioso como prueba de destrucción **interactiva o en
tiempo real**, pero su resultado natural es una `Geometry Collection` para el
motor. No sustituye el pase de limpieza, fusión y validación necesario para
obtener un STL imprimible.

## Prueba lista para ejecutar

Requisito: haber generado antes los 25 bits válidos en `build/fracture_sol`.

La forma más sencilla en Windows:

```bat
run_houdini_rbd_test_windows.bat
```

El `.bat` localiza Houdini 22.0.368, ejecuta la simulación y puntúa el STL final
con el mismo `tools/score_bits.py` usado en el benchmark. Si Houdini está en otra
ruta:

```bat
set CARTOGRAPHIA_HYTHON=D:\Houdini\bin\hython.exe
run_houdini_rbd_test_windows.bat
```

Comando directo equivalente:

```powershell
& "C:\Program Files\Side Effects Software\Houdini 22.0.368\bin\hython.exe" `
  tools\houdini_rbd_rubble_test.py -- `
  --bits build\fracture_sol `
  --out build\rbd_rubble_test `
  --frame 144 --seed 7
```

Para variar la disposición, cambia `--seed`; para una explosión mayor, aumenta
`--impulse`; para mantener el montón compacto, usa valores próximos al
predeterminado `0.08`.

## Qué hace el script

1. Carga cada STL como una pieza con nombre propio.
2. Convierte Z-up de Cartographia a Y-up para Bullet.
3. Crea 25 cuerpos rígidos de piedra: densidad 2.400 kg/m³, fricción 0,85,
   rebote 0,06 y colisión convex hull.
4. Aplica impulsos lineales y angulares deterministas según la semilla.
5. Simula gravedad y colisiones contra un suelo con `RBD Bullet Solver`.
6. En el fotograma final, vuelve a Z-up y guarda las piezas asentadas.
7. Añade una base, fusiona contactos mediante VDB y conserva una sola
   componente imprimible.

## Salidas

Dentro de `build/rbd_rubble_test/`:

| Archivo | Uso |
|---|---|
| `rbd_rubble_test.hipnc` | escena Houdini editable; permite reproducir y ajustar la simulación |
| `rubble_settled_packed.bgeo.sc` | caché RBD con las 25 piezas y sus transformaciones |
| `rubble_settled_raw.obj` | montón asentado sin fusionar, útil para render o Unreal |
| `rubble_settled_print.stl` | versión con base, VDB y una sola carcasa |
| `rbd_report.json` | parámetros, tiempos, velocidades y métricas de la corrida |

Para inspeccionarlo manualmente, abre `rbd_rubble_test.hipnc`, selecciona
`/obj/CARTOGRAPHIA_RBD_RUBBLE/BULLET_SETTLE` y reproduce los fotogramas 1–144.
El nodo `PRINT_EXPORT_MM` muestra la malla final.

## Resultado medido — 2026-07-25

Entrada: los 25 STL de `build/fracture_sol`, semilla 7.

- Houdini 22.0.368: 43,20 s de simulación/exportación.
- Fotograma 144: los 25 cuerpos tienen velocidad lineal y angular **0,0**.
- Juez trimesh: **1/1 watertight**, **1/1 una componente**.
- Malla final: 352.090 triángulos, dimensión máxima 65,03 mm.
- Dos ejecuciones idénticas produjeron el mismo SHA-256:
  `0E9B2C31341E9CA51120E9DBC9F747258DC54DE711135D347E544A091FD44209`.

## Qué significa “física real” aquí

La simulación sí usa dinámica rígida real: gravedad, masa, inercia, fricción,
rebote y colisiones Bullet. Sin embargo, los fragmentos ya están fracturados
antes de entrar al solver. Esta prueba genera una **composición física de
escombros**, no calcula desde cero cuándo una piedra rompe por tensión.

Para una destrucción material más completa, la siguiente prueba posible sería:

1. `RBD Material Fracture` en modo Concrete.
2. Restricciones glue entre fragmentos.
3. Un collider de impacto o fuerza dirigida.
4. `RBD Bullet Solver` hasta que rompan las restricciones y el montón se asiente.

Ese flujo es más costoso y aporta valor sobre todo para animación. Para producir
un asset estático de escombros, la prueba actual ofrece mejor control, repetición
por semilla y una salida imprimible directa.

## Papel recomendado para Unreal

Chaos Destruction usa `Geometry Collections`, jerarquías de fragmentos,
restricciones y Physics Fields. Es la opción correcta para comprobar cómo se
rompe una ruina durante el juego, dispararle, medir rendimiento o producir una
cinemática:

- [Geometry Collections User Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/geometry-collections-user-guide)
- [Destruction Quick Start](https://dev.epicgames.com/documentation/en-us/unreal-engine/destruction-quick-start)
- [Chaos Fields User Guide](https://dev.epicgames.com/documentation/en-us/unreal-engine/chaos-fields-user-guide-in-unreal-engine)

Para Cartographia, el reparto recomendado es:

```text
Houdini: fracturar → simular → congelar → fusionar → STL
Unreal:  importar piezas/Geometry Collection → probar destrucción en tiempo real
Núcleo:  seleccionar assets validados → componer instances deterministas
```
