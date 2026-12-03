# Cartographia · Orquestador de pipeline

Conecta tu generador procedural (núcleo 5.0, Python puro) con **Blender** y
**Unreal Engine** en una sola cadena, controlada desde una web local. Houdini
queda preparado como paso opcional de segunda fase.

```
receta ──► NÚCLEO 5.0 ──► BLENDER (malla final) ──► UNREAL (visualización)
           malla+GLB       .blend + STL             import + spawn en el nivel
```

## Por qué cada herramienta se conecta de forma distinta

No son intercambiables; su forma de integrarse marca la arquitectura:

| Herramienta | Transporte | Cómo |
|---|---|---|
| **Blender** | subproceso headless | `blender --background --python` — proceso limpio de principio a fin |
| **Houdini** | subproceso `hython` | intérprete headless (Apprentice tiene marca de agua/limitaciones) — *fase 2* |
| **Unreal** | HTTP (Remote Control) | NO se lanza; se le habla a un editor abierto por `http://127.0.0.1:30010` |

Por eso el orquestador es una **cola de trabajos con workers heterogéneos**, no
tres procesos iguales. Cada etapa es opcional: si falta la herramienta, ese paso
queda `error`/`skipped` con instrucciones y **la cadena continúa** sin romperse.

## Arquitectura

- `orchestrator/app.py` — servidor FastAPI: cola de trabajo, worker en hilo de
  fondo, progreso en vivo por Server-Sent Events y API de cancelación/reintento.
- `orchestrator/store.py` — estado y eventos persistentes en SQLite (WAL), con
  recuperación de trabajos interrumpidos al reiniciar.
- `orchestrator/workers/blender_worker.py` — lanza Blender headless (localiza el
  binario por `BLENDER_BIN` o rutas típicas) y reutiliza `blender/import_generated.py`.
- `orchestrator/workers/unreal_bridge.py` — cliente HTTP del Remote Control API;
  comprueba si el editor está vivo y le envía la orden de importar + colocar.
- `orchestrator/static/index.html` — editor de receta + progreso por etapas +
  previsualización 3D del GLB con Three.js.

## Puesta en marcha (Windows, todo en tu PC)

1. Edita `start_orchestrator_windows.bat` y ajusta `BLENDER_BIN` a tu Blender.
2. Ejecuta el `.bat`: crea el entorno, instala dependencias y abre
   `http://127.0.0.1:8765`.
3. Elige categoría, semilla y medidas, marca los destinos y pulsa **Generar**.

## Activar Unreal (para la visualización en tiempo real)

El paso de Unreal solo funciona con el editor abierto y su API activada:

1. En Unreal: *Edit → Plugins* → activa **Remote Control API** y
   **Python Editor Script Plugin** → reinicia el editor.
2. Comprueba que el servidor responde: por defecto escucha en el puerto `30010`.
3. Deja el proyecto abierto y lanza un trabajo con el destino *Unreal* marcado:
   el asset aparecerá en `/Game/Cartographia/Generated` y se colocará en el nivel.

Si el editor está cerrado, el trabajo no falla: el paso de Unreal se marca como
*skipped* y el resto de la cadena (núcleo + Blender + STL para imprimir) se
completa igual.

## API (por si quieres automatizar sin la web)

- `GET  /api/health` — detecta Blender y si Unreal está vivo.
- `POST /api/jobs` — `{ "recipe": {...}, "targets": ["blender","unreal"] }` → `{job_id}`.
- `GET  /api/jobs/{id}` — estado, etapas y resultados.
- `POST /api/jobs/{id}/cancel` — solicita cancelación cooperativa en la frontera
  de la etapa actual.
- `POST /api/jobs/{id}/retry` — reencola un trabajo fallido/cancelado mientras
  no haya alcanzado `max_attempts`.
- `GET  /api/jobs/{id}/stream` — progreso en vivo (SSE).
- `GET  /api/jobs/{id}/preview` — el GLB generado (lo consume la web).

## Estados persistentes

`queued → running → succeeded|failed|cancelled`; un trabajo fallido o cancelado
puede pasar por `retrying` y volver a `running`. La cancelación durante un worker
DCC es cooperativa: se marca `cancelling` y se detiene antes de la siguiente
etapa, sin fingir que se mató un proceso externo que el worker no controla.

La ruta por defecto es `build/orchestrated/jobs.sqlite3`; se puede sustituir con
`CARTOGRAPHIA_DB`. Las tablas guardan receta, destinos, intentos, estado,
resultado y eventos, pero no credenciales.

## Estado verificado

- Cadena completa ejecutada en proceso: núcleo → Blender headless real
  (`.blend` + STL en disco) → puente Unreal contra un servidor Remote Control
  simulado (importa + coloca correctamente).
- Degradación con elegancia comprobada: sin Blender y sin Unreal, el pipeline
  igualmente entrega la malla y termina en `done`.

## Fase 2 (preparada, no incluida en el prototipo)

- Worker de Houdini por `hython` reutilizando `houdini/import_generated.py` para
  añadir detalle (erosión, grietas) entre Blender y Unreal.
- Persistencia de la cola (SQLite) para históricos de trabajos.
- Botón "reimportar en Unreal" para iterar sobre el mismo asset sin regenerarlo.
