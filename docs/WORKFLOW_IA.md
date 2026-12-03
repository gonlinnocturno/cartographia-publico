# Flujo de trabajo con IA — Proyecto Cartographia

Este documento define **cómo trabaja el equipo de agentes Claude** con el
usuario: roles, contrato de entrega y protocolo de traspaso. Complementa a
`AGENTS.md` (reglas técnicas del código); este documento es sobre **proceso**.

> **Desde 2026-10-17 el flujo activo es exclusivamente Claude**
> ([ADR-0014](adr/0014-equipo-exclusivamente-claude.md)). Los proveedores
> anteriores (Codex/Sol, Grok, Kimi y otros) salen del flujo activo; sus
> aportaciones, resultados y benchmarks se conservan como historia. El estado
> anterior a la migración es el commit `d11e3b7`.

> Diagnóstico que motiva el principio de la sección 0: el 23/07/2026 se subió un
> workspace etiquetado como "trabajo hecho en Codex" que resultó ser, tras
> comparación de archivos y timestamps internos del zip, idéntico al paquete base
> original. No había evidencia de cambios reales. Causa raíz: **no existía una
> fuente única de verdad** — el estado del proyecto vivía en zips sueltos que
> viajaban entre chats, sin control de versiones.

---

## 0 · Principio rector: una única fuente de verdad

Ningún agente "posee" el proyecto. El proyecto vive en **un repositorio git**, no
en el historial de ningún chat ni en la memoria de ningún proveedor.

- Remoto: `gonlinnocturno/cartographia` (privado). Rama de integración: `main`,
  protegida; solo se entra por PR con `gate` y `security` en verde
  ([ADR-0006](adr/0006-ci-como-unico-gate.md)).
- Copia local: `C:\Users\jade_\Documents\Empresa\cartographia\`
  ([ADR-0001](adr/0001-repositorio-como-fuente-de-verdad.md)).
- Cada sesión de trabajo **termina en un commit** en una rama `claude/<id>-<desc>`,
  empujada al remoto. Si no hay commit, no pasó.

---

## 1 · Roles

El usuario define objetivos y resuelve decisiones de producto. Todo lo demás lo
coordina **una sola sesión Claude**, que es su único interlocutor habitual.

| Rol | Perfil | Acceso | Responsabilidad |
|---|---|---|---|
| **Decisor** | Usuario | — | Qué construir y en qué orden; decisiones de producto, gasto nuevo, publicación y acciones destructivas. |
| **Coordinador técnico** | Sesión principal de Claude Code (`claude-coordinator`) | repo, shell, git, Python, trimesh, GitHub | Convierte objetivos en tareas acotadas, asigna archivos y criterios, delega, revisa, integra, ejecuta los jueces y mantiene `ROADMAP`, `CHANGELOG` y `TRASPASOS`. |
| **Implementador de núcleo** | Subagente `core-implementer` | escritura acotada a su worktree | Python, recetas, geometría, determinismo y tests. |
| **Especialista DCC** | Subagente `dcc-specialist` | escritura acotada; DCC solo con verificación local | Adaptadores y ejecución real en Blender/Houdini/Unreal, con evidencias. |
| **Implementador Studio** | Subagente `studio-implementer` | escritura acotada a su worktree | Backend, interfaz y pruebas de los flujos de Studio. |
| **Revisor de calidad** | Subagente `quality-reviewer` | **solo lectura** | Examina un cambio y comprueba los resultados por separado, con comprobaciones propias. |
| **Guardián DevSecOps** | Subagente `devsecops-guardian` (`claude-devsecops`) | **solo lectura** | Audita CI/CD, dependencias, secretos, permisos de agentes y release. No ejecuta, no escribe, no fusiona, no despliega. |

No hace falta activar todos los roles en cada tarea. Se empieza con **un máximo
de dos implementadores simultáneos**; los revisores se añaden cuando aportan valor.

### Escritores: delegación suspendida hasta probar el guard

Los perfiles escritores existen, pero su hook de contención **no se ha visto
disparar** en un subagente real (ADR-0014, 2026-10-17). Hasta ROADMAP 7.10 el
coordinador escribe él mismo y delega solo lectura.

### Honestidad sobre la revisión cruzada

Con un único proveedor, la revisión cruzada la hace **otra instancia Claude con
comprobaciones propias** (relee el diff y razona por su cuenta, sin fiarse del informe
del autor; no ejecuta nada: los jueces los ejecuta el coordinador o la CI).
Eso es menos independiente que un segundo proveedor: dos instancias de la misma
familia pueden compartir un punto ciego. Por eso la revisión **complementa y no
sustituye** a los jueces deterministas (gate, tests, trimesh, Ruff, Gitleaks,
`pip-audit`), y nunca se describe como revisión de otro proveedor.

### Separación de funciones

Un agente no es a la vez autor, aprobador y desplegador
([ADR-0003](adr/0003-coordinador-con-especialistas.md)). En la práctica:

- los escritores producen commits en su rama y worktree; **no** empujan a `main`,
  no abren el PR de integración, no fusionan y no despliegan;
- el coordinador integra, abre **un** PR de integración y arma el auto-merge;
- la fusión la decide la CI (`gate` + `security`), no ninguna instancia.

---

## 2 · Cuándo usar cada rol (tabla de decisión)

| Tarea | Rol | Por qué |
|---|---|---|
| Nueva estrategia de categoría, fix con traza, tests del núcleo | `core-implementer` | Acotado, dentro del repo, verificable |
| Adaptador DCC o ejecución en Blender/Houdini/Unreal | `dcc-specialist` | Necesita la herramienta real; si no está, la validación queda **pendiente** |
| Backend o interfaz de Studio | `studio-implementer` | Alcance propio (`orchestrator/`) |
| Revisar un cambio ya hecho | `quality-reviewer` | Otra instancia, solo lectura, comprobaciones propias |
| Cambio de CI/CD, dependencias, permisos de agentes o release | `devsecops-guardian` audita **primero**; luego implementa el coordinador | Separa autor y auditor; la salida del guardián es una auditoría, no una autorización |
| Verificar que un STL es imprimible | Coordinador con `trimesh` | Ejecutar y comprobar, no describir. Ver `docs/PRINTABILITY.md`: no sustituye a imprimir |
| "Implementa todo el sistema de nuevo" | **Nadie, directamente** | Señal de alarma: desglosar en tareas acotadas primero |

---

## 3 · Contrato de entrega (Definition of Done)

Ninguna tarea se considera terminada solo porque un agente diga "implementado".
Se considera terminada cuando cumple **todo** lo aplicable:

- [ ] El código compila/parsea sin errores (`python -m compileall`, o
      equivalente en Blender/Godot: `--check` o ejecución headless real).
- [ ] Los tests existentes pasan; si es funcionalidad nueva, hay test nuevo.
- [ ] Si produce geometría: se comprobó `is_watertight` (trimesh) y las
      dimensiones contra la receta — no basta con "debería ser estanco".
- [ ] Si toca una app DCC (Blender/Houdini/Unreal): se ejecutó de verdad en
      esa herramienta, no solo se escribió el código para ella.
- [ ] Si añade un control de seguridad: su test va en el mismo cambio.
- [ ] Cambios relevantes anotados en `CHANGELOG.md`.
- [ ] Commit hecho, con mensaje que describe qué y por qué.
- [ ] Si hay limitaciones o pasos sin verificar, **se dicen explícitamente**
      (regla de `AGENTS.md`: no afirmar que algo se probó si no se ejecutó).

Una validación de malla no es una prueba de impresión física.

---

## 4 · Contrato de delegación

Toda tarea delegada declara, en su **manifiesto** (`.agents/tasks/<id>.json`, el
mismo esquema que valida `tools/task_manifest.py`; no hay una segunda cola):

- identificador y objetivo concreto, y agente responsable (`owner`);
- rama, worktree y commit de partida;
- archivos que puede modificar (`scope`) y exclusiones;
- dependencias y límites;
- criterios de aceptación y comandos de verificación (`judge`);
- entregables y formato del informe;
- límite de tiempo o presupuesto cuando el mecanismo lo permita.

Cada agente devuelve **commits identificables, verificaciones ejecutadas,
resultados y limitaciones**. "Terminado" sin evidencia no cuenta. Si no se
pueden lanzar subagentes reales, el coordinador trabaja de forma secuencial y lo
dice; no se simulan delegaciones.

---

## 5 · Protocolo de traspaso entre sesiones

Cada sesión cierra con un bloque corto en `docs/TRASPASOS.md` (más reciente
arriba) con estos cuatro puntos:

```markdown
## Traspaso — [fecha]
**De / A:** [p.ej. coordinador Claude → siguiente sesión]
**Qué cambió:** [commits o archivos concretos, no "mejoras generales"]
**Qué se verificó (y cómo):** [comando ejecutado + resultado, no "funciona"]
**Qué queda pendiente:** [la siguiente tarea concreta, una sola]
```

La actualización final de `ROADMAP`, `CHANGELOG` y `TRASPASOS` está
**centralizada en el coordinador**, para que dos escritores no se pisen.

---

## 6 · Cadencia

1. **Una tarea principal y un PR de integración activos a la vez**, con
   subtareas paralelas acotadas. No se abre una cadena de PR dependientes sin
   necesidad.
2. Cada escritor concurrente tiene su propio worktree y su propio directorio de
   salida; los trabajos DCC que compiten por la misma aplicación se serializan.
3. Antes de abrir un PR y cuando aparezcan cambios nuevos: `tools/agents_check.py`
   **y** la lista de PR abiertos en GitHub (la herramienta no consulta PR).
4. Apertura y cierre de sesión → gate verde (`python tools/session_check.py`).
   Protocolo completo en `docs/SESSION_PROTOCOL.md`; backlog en `docs/ROADMAP.md`.
5. Sin force-push, sin saltarse protecciones y sin borrar ramas o worktrees por
   iniciativa propia: `tools/agent_compensate.py` detecta, una persona decide.

---

## 7 · Estado real

El estado vive en `docs/ROADMAP.md` y en el bloque más reciente de
`docs/TRASPASOS.md`; no se duplica aquí para que no quede obsoleto. Lo que el
proyecto **no** ha verificado nunca, y conviene no olvidar: **impresión física**
(cero piezas impresas) y, hasta que una sesión lo compruebe, la ejecución DCC en
la máquina actual.
