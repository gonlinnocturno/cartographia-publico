> **SUSTITUIDO (2026-10-17).** Era una tarea asignada a Codex (cerrada en 2026). Se conserva sin editar como historia; **no
> ejecutes sus instrucciones**. El flujo vigente es exclusivamente Claude:
> [ADR-0014](adr/0014-equipo-exclusivamente-claude.md) y `docs/SESSION_PROTOCOL.md`.

# Tarea asignada a Codex — 2026-07-23 (validación de TODAS las categorías a 0.35)

**Superficie:** GPT-5.6 Sol, pestaña **Codex** (con acceso al repo).
**Repo (fuente única de verdad):** `gonlinnocturno/cartographia`, rama `main`.
**Antes de empezar:** lee `CODEX_HANDOFF.md` (bloque de actualización del 23/07),
`AGENTS.md`, `docs/WORKFLOW_IA.md` (§3 Definition of Done) y el último traspaso
en `docs/TRASPASOS.md`.

## Estado: rock_formation ✅ YA HECHA (Codex, 2026-07-24, verificada por Claude)

`rock_formation` a 0.35 mm ya está generada y validada (watertight, 1 componente,
47644 triángulos, dims 31.51×27.67×14.85 dentro de límites) — ver
`docs/ROCK_FORMATION_035_REPORT_2026-07-24.json`. Claude reconfirmó las cifras con
trimesh de forma independiente: coinciden. **No la repitas.**

## Objetivo (una tarea, acotada y verificable)

Elevar las **11 categorías restantes** a resolución final `voxel_mm = 0.35` con
validación real, replicando lo ya hecho en rock_formation, y dejar un **arnés +
test** que cubra las 12 para que no vuelva a bastar el borrador (voxel 1.0).

Categorías restantes (11): `temple_ruins, terrain, roots, fungi, plants, cactus,
coral, bones, crystals, industrial, alien_organic`.

## Pasos

1. Inspecciona el repo sin modificarlo. Crea entorno limpio, instala deps
   (`numpy, scipy, scikit-image, trimesh`) y corre los tests existentes.
   Informa de cualquier diferencia con lo documentado.
2. Genera las 12 a 0.35 mm. Puedes usar el comando `batch`:
   ```bat
   set "PYTHONPATH=%CD%\src"
   python -m cartographia_generator batch recipes -o build\all_035 --voxel 0.35
   ```
   (o `build` categoría a categoría si prefieres control fino).
3. **Escribe un arnés de validación reutilizable** `tools/validate_geometry.py`
   que, para cada STL generado, compruebe con trimesh y agregue a un informe:
   - `is_watertight == True`
   - una sola componente conexa (`split()` devuelve 1)
   - dimensiones dentro de los límites de su receta (`recipes/<cat>.json`)
   - nº de triángulos y volumen (cifras reales)
   Salida: `build/all_035/validation_report.json` + tabla por consola.
4. **Añade un test** en `tests/` que ejecute esa validación sobre al menos una
   resolución razonable para las 12 (puede ser un voxel intermedio si 0.35 es
   muy lento en CI) y falle si alguna no es estanca o se sale de límites.
5. Corrige **solo** los problemas reproducibles que aparezcan (memoria, escala,
   exportación, alguna categoría que no cierre a 0.35). No añadas features.

## Reglas (de AGENTS.md / WORKFLOW_IA.md)

- Núcleo Python independiente de Blender/Houdini/Unreal.
- No sustituyas el detalle imprimible por materiales, normales ni Bump.
- No mezcles cambios de adaptadores DCC con cambios del núcleo en un commit.
- No afirmes que algo se probó si no lo ejecutaste.

## Definition of Done

- [ ] `python -m compileall` limpio y tests (incluido el nuevo) en verde.
- [ ] Las 12 generadas a 0.35; para cada una: `is_watertight=True`, 1 componente,
      dimensiones dentro de receta. Si alguna falla, se documenta y se corrige o
      se deja explícitamente señalada como límite conocido.
- [ ] `tools/validate_geometry.py` + `build/all_035/validation_report.json` con
      cifras reales por categoría (triángulos, volumen, dims).
- [ ] Nota en `CHANGELOG.md`.
- [ ] Commit(s) con mensaje de qué y por qué + `git push` a origin.
- [ ] Nuevo bloque de traspaso en `docs/TRASPASOS.md` (formato §4 de WORKFLOW_IA.md),
      con las cifras reales o un puntero al `validation_report.json`.

## Contexto: lo que ya está hecho por Claude (no lo repitas)

- **Prueba real de assets en DCC ya cubierta para las 12** a nivel de carga y
  estanqueidad en Blender: `docs/VALIDATION_ASSETS_ALL_2026-07-23.md`
  (12/12 cerradas, 0 no-manifold) — pero a voxel 1.0. Tu parte es el **núcleo a
  0.35**, la geometría a resolución final. La cobertura Houdini/Unreal por lote
  y la re-verificación DCC a 0.35 la hará Claude después, con tus STL.

## Siguiente objetivo (después, no ahora)

Calidad artística: biblioteca de assets maestros esculpidos por categoría y
recetas de estilo más específicas. Por tareas acotadas y verificadas.
