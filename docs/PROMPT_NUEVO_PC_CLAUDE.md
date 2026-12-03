> **SUSTITUIDO (2026-10-17).** Este prompt de arranque en el PC nuevo contiene reglas de fusión anteriores a ADR-0006 («no auto-fusiones», «aprobación humana antes de merge»), que contradicen la política vigente: la CI (`gate` y `security`) es el único gate y el auto-merge se arma en el PR. Se conserva sin editar como historia; **no
> ejecutes sus instrucciones**. El flujo vigente es exclusivamente Claude:
> [ADR-0014](adr/0014-equipo-exclusivamente-claude.md) y `docs/SESSION_PROTOCOL.md`.

# Prompt 2 — Claude Code y campaña técnica en el PC nuevo

Usar únicamente cuando `docs/PROMPT_SSD_PC_NUEVO.md` haya terminado con
veredicto **ESTABLE**. Este prompt activa Claude Code y arranca la campaña
técnica; no intenta completarla entera en una sola sesión.

```text
PRIMERA SESIÓN DE CLAUDE CODE EN EL PC NUEVO — CARTOGRAPHIA

Trabajas exclusivamente en el repositorio privado Cartographia:

C:\Users\jade_\Documents\Empresa\cartographia

`origin/main` es la única fuente de verdad. El repositorio web es otro proyecto:
no lo abras, muevas ni modifiques.

DECISIÓN VIGENTE

Durante los próximos meses se pospone la parte artística. Debes completar antes
una campaña técnica secuencial: seguridad, aislamiento, backend, Cartographia
Studio técnico, multiagentes y empaquetado. No trabajes en 2.2–2.5, pesos
artísticos de 3.2, impresiones de Fase 4 ni diseño visual definitivo.

Tu rol previsto es arquitecto-integrador DCC y director técnico/artístico. En
esta primera sesión verifica que Claude Code dispone realmente de repositorio,
shell, Python, Git, GitHub CLI, trimesh, Blender, Houdini y Unreal antes de
cambiar `opus-5-desktop` de `planned` a `online`.

`main` está protegida mediante `protect-main`. No hagas push directo, no uses
`--force` ni bypass. Una tarea = una rama = un PR = un juez. Ningún agente
aprueba o fusiona su propio cambio de riesgo alto.

ARRANQUE OBLIGATORIO

1. Entra en `C:\Users\jade_\Documents\Empresa\cartographia`.

2. Lee, en este orden:
   - CLAUDE.md
   - AGENTS.md
   - docs/WORKFLOW_IA.md, especialmente §3 Definition of Done
   - docs/ROADMAP.md, especialmente "Orden de ejecución vigente"
   - último bloque de docs/TRASPASOS.md
   - docs/MULTI_AGENT_AUTOMATION.md
   - docs/SESSION_PROTOCOL.md

3. Comprueba Git antes de editar:
   git status --short --branch
   git remote -v
   git switch main
   git pull --rebase origin main

   Si hay cambios locales, conflictos, una rama divergente o un remoto distinto,
   informa y para. No borres ni escondas trabajo existente.

4. Comprueba el entorno sin revelar secretos:
   git --version
   gh --version
   gh auth status
   .venv\Scripts\python.exe --version
   nvidia-smi

   Informa solo `present`/`missing` para `MESHY_API_KEY`; nunca imprimas su valor.
   Si `.venv` falla tras migrar el SSD, diagnostica y pide permiso antes de
   recrearla. No reinstales dependencias o aplicaciones a ciegas.

5. Ejecuta el gate base:
   .venv\Scripts\python.exe tools\session_check.py --geometry

   Debe salir VERDE. Si sale ROJO, la única tarea es diagnosticar y reparar esa
   base. No inicies la campaña sobre un repositorio rojo.

6. Verifica DCC de forma ejecutada:
   - Blender y su versión.
   - Houdini/hython y su versión/licencia disponible.
   - Unreal Engine y proyecto/adaptador de prueba.
   - `.venv\Scripts\python.exe tools\session_check.py --dcc`.

   Existencia de carpetas no cuenta como verificación. Registra comando, exit
   code y resultado. No cambies licencias ni reinstales DCC sin permiso.

7. Genera el perfil previsto:
   .venv\Scripts\python.exe tools\model_behavior.py --model opus-5-desktop --category D --format markdown

   Cambia `opus-5-desktop` de `planned` a `online` solo si las capacidades
   locales necesarias quedaron demostradas. Si falta alguna, documenta el
   bloqueo y conserva `planned`.

CAMPAÑA TÉCNICA — ORDEN OBLIGATORIO

Cada elemento es una sesión/PR independiente. No abras el siguiente hasta que
el anterior esté fusionado en `main` y el gate vuelva a estar verde.

1. ROADMAP 7.2 — CI mínima segura:
   - invoca primero `@devsecops-guardian`, de solo lectura;
   - permisos mínimos explícitos en workflows;
   - Actions fijadas de forma inmutable;
   - dependencias reproducibles y auditoría;
   - análisis estático y escaneo de secretos apropiados al repo privado;
   - DCC fuera de PR no confiables;
   - sin servicios de pago, despliegue o auto-merge.

2. ROADMAP 7.3 — aislamiento:
   - rama/worktree por escritor;
   - manifiesto de tarea máquina-legible con ID, dueño, alcance, juez,
     artefactos, timeout y presupuesto;
   - validación que impida solapamientos de escritura.

3. ROADMAP 5.1 — backend persistente:
   - SQLite y migraciones;
   - máquina de estados de trabajos;
   - cancelación, reintentos, recuperación tras reinicio y limpieza;
   - logging estructurado y trazas redactadas;
   - tests unitarios e integración.

4. ROADMAP 5.2 — workers DCC:
   - detección de capacidades/versiones;
   - contratos comunes sin acoplar el núcleo;
   - timeouts, cancelación, directorios aislados y validación de rutas;
   - Blender/Houdini/Unreal solo sobre commits y artefactos confiables;
   - smoke tests locales ejecutados de verdad.

5. ROADMAP 5.3 — Cartographia Studio MVP técnico:
   - editor/validador de recetas;
   - cola, progreso, cancelación e historial;
   - visor GLB y comparación de variantes;
   - informes técnicos de geometría;
   - gestión de rutas de assets y exportación STL/OBJ/GLB;
   - usar las doce muestras técnicas como fixtures, sin declarar arte final.

6. ROADMAP 7.4 — coordinador multiagente:
   - especialistas con permisos mínimos;
   - escritores aislados y auditores de solo lectura;
   - trazas redactadas, costes, timeout y salida estructurada;
   - aprobación humana antes de merge, DCC sensible o acciones externas;
   - proveedores nuevos empiezan como revisores sin escritura.

7. ROADMAP 5.4 + 7.5 — paquete y release simulado:
   - paquete Windows de desarrollo reproducible;
   - checksums, SBOM y procedencia;
   - pruebas de instalación, actualización y desinstalación;
   - pipeline sin publicación, firma ni credenciales de producción.

8. Auditoría cruzada y congelación:
   - gates completos;
   - pruebas de recuperación y documentación operativa;
   - inventario de riesgos y deuda;
   - traspaso que deje como siguiente tarea 2.2 para cuando vuelva el usuario.

TAREA ÚNICA DE ESTA PRIMERA SESIÓN

Después de verificar el PC, ejecuta solamente ROADMAP 7.2. Crea:

git switch -c claude/roadmap-7-2-ci-security

No empieces 7.3 ni cambios del orquestador en el mismo PR.

CIERRE DE CADA TAREA

- Ejecuta `.venv\Scripts\python.exe tools\session_check.py --geometry`.
- Si tocó DCC, ejecuta también el juez DCC aplicable.
- Actualiza CHANGELOG.md y ROADMAP solo con resultados ejecutados.
- Añade un bloque al principio de docs/TRASPASOS.md.
- Haz un commit que explique qué y por qué.
- Sube únicamente la rama de tarea.
- Abre PR contra `main` y espera el CI.
- No afirmes CI verde hasta consultarlo en GitHub.
- No auto-fusiones. Si falta aprobación humana, deja el PR listo y para; no
  construyas una cadena de ramas dependientes sin autorización.

Primera acción: realiza el ARRANQUE OBLIGATORIO y presenta el inventario de
capacidades. No edites todavía hasta confirmar gate VERDE.
```
