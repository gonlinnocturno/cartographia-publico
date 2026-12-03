# assets/masters/

Piezas maestras esculpidas por categoría. Son la **fuente de calidad artística**
de la Fase 2 (enfoque híbrido: maestras propias + generación procedural).

- Una subcarpeta por categoría: `temple_ruins/`, `rock_formation/`, …
- El estándar de autoría (formato, escala, orientación, topología, cómo
  referenciarlas desde una receta) está en **`docs/MASTER_ASSETS.md`**.
- Antes de commitear una maestra, pásala por `tools/validate_geometry.py` y
  regenera su categoría con el gate `--geometry` en verde.

Si las maestras crecen mucho en tamaño, se migran a **Git LFS** en vez de
ignorarlas (siguen siendo fuente de verdad).
