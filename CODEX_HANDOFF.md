> **SUSTITUIDO (2026-10-17).** Era el traspaso de contexto a Codex. Se conserva sin editar como historia; **no
> ejecutes sus instrucciones**. El flujo vigente es exclusivamente Claude:
> [ADR-0014](docs/adr/0014-equipo-exclusivamente-claude.md) y `docs/SESSION_PROTOCOL.md`.

# Traspaso de contexto a Codex — Proyecto Cartographia

> ## ⚡ ACTUALIZACIÓN 2026-08-05 — 7.2 fusionada; arranque 7.3 aislado
>
> - `main` está protegida: toda tarea usa rama + pull request + CI; no push
>   directo, force-push ni auto-merge.
> - El usuario aplaza la intervención artística. La cola vigente está al
>   principio de `docs/ROADMAP.md`: seguridad 7.2, aislamiento 7.3, backend y
>   Studio técnico, multiagentes, empaquetado y auditoría; después vuelve 2.2.
> - En el PC nuevo se ejecutan, por orden:
>   `docs/PROMPT_SSD_PC_NUEVO.md` y, solo con veredicto estable,
>   `docs/PROMPT_NUEVO_PC_CLAUDE.md`.
> - PR #4 cierra **ROADMAP 7.2** en `main` (`aa999c6`). La tarea activa es
>   **ROADMAP 7.3**: manifiesto JSON, launcher seguro y worktree aislado.
> - Claude Code y Kimi están definidos como `standby`: no se invocan hasta que
>   el usuario los lance y pasen el gate local. El antiguo
>   `docs/TAREA_CODEX_2026-07-23.md` queda como registro histórico completado,
>   no como encargo vigente.

> ## ⚡ ACTUALIZACIÓN 2026-07-23 — LEE ESTO PRIMERO
>
> El cuerpo de este documento describe el estado **5.0**. Lo vigente hoy:
>
> - **Ya existe repositorio git.** Fuente única de verdad:
>   `C:\Users\jade_\Documents\Empresa\cartographia\`. Trabaja **contra este
>   repo**, no contra zips sueltos. Rama `main`.
> - **Versión vigente: 5.1** (añade el comando `select`: genera N candidatos por
>   semilla derivada, los puntúa y conserva los `--keep` mejores por 65 % calidad
>   / 35 % diversidad). Verificada de forma independiente — ver
>   `docs/VALIDATION_5.1_2026-07-22.md` y el traspaso del 23/07 en
>   `docs/TRASPASOS.md`.
> - **Los tres adaptadores DCC están VERIFICADOS ejecutándose de verdad**
>   (Blender 5.2 headless, Houdini 22.0.368 vía hython, Unreal 5.8 vía
>   Interchange headless) — ver `docs/VALIDATION_DCC_2026-07-23.md`. Ya no son
>   "pendiente de verificar en entorno real".
> - Añadido el subsistema `orchestrator/` (FastAPI local que encadena
>   receta → núcleo → Blender → Unreal, con degradación elegante).
> - **Tu tarea concreta asignada** está en `docs/TAREA_CODEX_2026-07-23.md`.
>   Empieza por ahí. El resto de este archivo es contexto de fondo.

## Petición original
El usuario quiere generar automáticamente objetos y terreno para peanas de miniaturas, a escala exacta, con una semilla y un factor de aleatoriedad. Las piezas deben quedar listas para impresión 3D, con un acabado aproximable al de líneas comerciales de bits como Epic Basing.

Referencia conceptual empleada:
- ArtStation: `https://godstepson.artstation.com/projects/Qr8gXx`
- Se tomó como referencia el principio híbrido de composición: piezas fuente + distribución + semillas + escala/rotación aleatorias + fusión. No se debe copiar contenido propietario del artículo.

## Decisiones tomadas
1. El prototipo comenzó como add-on de Blender y Geometry Nodes.
2. Se comprobó que una cadena simple `Noise -> Set Position` no produce por sí sola una composición artística ni una pieza comercial.
3. Se investigaron Houdini, Blender, Unreal y herramientas de escultura.
4. Se decidió separar el núcleo procedural de las aplicaciones DCC.
5. La versión actual genera directamente malla imprimible con Python normal y deja Blender, Houdini y Unreal como adaptadores opcionales.

## Estado actual: Universal Generator 5.0
Categorías implementadas:
- `rock_formation`
- `temple_ruins`
- `terrain`
- `roots`
- `fungi`
- `plants`
- `cactus`
- `coral`
- `bones`
- `crystals`
- `industrial`
- `alien_organic`

Pipeline actual:

```text
recipe.json
  -> estrategia de categoría
  -> plan universal
  -> voxelización y unión
  -> detalle geométrico
  -> base inferior plana
  -> STL / OBJ / GLB / plan.json / report.json
```

Dependencias:
- NumPy
- SciPy
- scikit-image
- trimesh

## Verificación realizada
Según `TEST_REPORT_5.0.json`:
- compilación Python superada;
- 5/5 pruebas unitarias superadas;
- las 12 categorías construyen malla;
- las muestras técnicas son watertight;
- las muestras tienen una sola componente;
- las muestras respetan los límites dimensionales;
- la importación de un asset maestro externo fue probada.

Pendiente de verificar en entorno real:
- Blender 5.2;
- Houdini Apprentice;
- Unreal Editor;
- instalación y ejecución en el PC Windows del usuario;
- impresión real en resina.

Las muestras incluidas usan `voxel_mm = 1.0`; son borradores técnicos, no calidad final.

## Problema principal pendiente
El sistema técnico existe, pero el acabado artístico seguirá siendo genérico mientras dependa sobre todo de primitivas y ruido. Para acercarse a una colección comercial necesita:
- biblioteca de assets maestros esculpidos;
- recetas de estilo más específicas;
- generación de múltiples candidatos;
- puntuación y descarte de variantes débiles;
- pruebas de impresión y ajustes por resina/impresora.

## Próxima secuencia recomendada
1. Ejecutar instalación y pruebas en Windows.
2. Generar `rock_formation` con voxel 0.35 mm.
3. Abrir el STL en Blender y en el laminador; comprobar dimensiones, malla y legibilidad del detalle.
4. Corregir cualquier fallo de dependencias, memoria, exportación o escala.
5. Añadir entre 6 y 12 rocas maestras de alta calidad y comparar resultados.
6. Implementar generación de 20 candidatos y selección de 5 mediante métricas de diversidad, grosor, altura y superficie de apoyo.
7. Repetir el proceso con `temple_ruins`.

## Archivos importantes
- `README.md`: instalación y arquitectura.
- `AGENTS.md`: reglas de trabajo para Codex.
- `src/cartographia_generator/strategies.py`: reglas por categoría.
- `src/cartographia_generator/geometry.py`: construcción y voxelización.
- `src/cartographia_generator/plan.py`: plan universal.
- `src/cartographia_generator/recipe.py`: recetas.
- `tests/test_generator.py`: pruebas.
- `recipes/`: recetas de las doce categorías.
- `docs/CATEGORIES.md`: comportamiento por categoría.
- `docs/QUALITY.md`: perfiles de calidad.
- `TEST_REPORT_5.0.json`: estado de validación.

## Versiones anteriores
Hubo versiones Blender 2.x/3.x y un puente Python 4.0. No deben convertirse en la base principal salvo que haga falta recuperar una idea concreta. La base vigente es este repositorio 5.0.
