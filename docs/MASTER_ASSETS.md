# Estándar de assets maestros — Fase 2.1

Cómo autorear una pieza esculpida (ZBrush/Blender) para que **encaje en el
generador existente** sin tocar el núcleo. Enfoque acordado: **híbrido** — tú
esculpes las piezas maestras clave y el sistema compone y las funde con la
generación procedural alrededor. Piloto: `temple_ruins`.

Este estándar no inventa un mecanismo nuevo: describe cómo alimentar el que ya
existe (`instances` en la receta → `_instance_mesh` en `geometry.py`, que carga,
escala, orienta y **voxeliza+funde** la malla con el resto).

## 1. Formato y carga

- **Formatos aceptados:** `.glb` (recomendado), `.obj`, `.stl`. Se cargan con
  trimesh; si el archivo es una escena con varias mallas, se concatenan.
- **Una pieza = un archivo.** Nada de escenas con luces/cámaras.
- **Recomendado GLB** por compacidad y por conservar submallas si las hubiera.

## 2. Escala y orientación (crítico)

- **Modela en milímetros, escala de peana** (la caja objetivo típica es
  ~31–39 mm de ancho). No pasa nada si esculpes grande: el campo
  `nominal_size_mm` **reescala la pieza a esa caja** por su bounding box.
- **Eje vertical = Z (Z-up).** La base inferior se aplana después en el pipeline;
  orienta la pieza como debe "apoyar".
- **Origen en el centro de la base** de la pieza. `center_mm` la coloca luego en
  la composición; si el origen está descentrado, la colocación será impredecible.

## 3. Topología (para que la fusión sea limpia)

- **Cerrada y manifold.** El fundido es por voxelización: `mesh.voxelized(pitch)
  .fill()` necesita un sólido cerrado para rellenar el interior. Si la malla es
  abierta, el generador cae a un modo de superficie (peor relleno) → evítalo.
- **Una sola componente conexa** por pieza maestra.
- **Presupuesto de polígonos:** decima a algo razonable (orientativo
  10k–150k tri). El detalle fino real lo fija el `voxel_mm` al reconstruir; una
  maestra de millones de triángulos solo ralentiza sin ganar nada tras voxelizar.
- **Sin materiales/UVs necesarios** — el sistema produce geometría, no texturas.

## 4. Ubicación y nombres en el repo

```
assets/masters/<categoria>/<Nombre>_v<N>.glb
p. ej. assets/masters/temple_ruins/Column_Broken_v1.glb
```

- Versiona las maestras (son la fuente de calidad). Si crecen mucho, migramos a
  **Git LFS** (nota ya prevista en `.gitignore`), no las ignoramos.
- `source_file` en la receta puede ser **relativo a la receta** o al repo.

## 5. Cómo se referencia desde una receta

Bloque `instances` (cada entrada es una colocación de una maestra):

```json
"instances": [
  {
    "source_file": "../assets/masters/temple_ruins/Column_Broken_v1.glb",
    "nominal_size_mm": [6, 6, 18],
    "center_mm": [-8, 4, 9],
    "rotation_deg": [0, 0, 25],
    "scale_xyz": [1, 1, 1]
  }
]
```

- `nominal_size_mm`: caja objetivo (ancho, fondo, alto) a la que se reescala.
- `center_mm`: dónde se coloca su origen en la peana.
- `rotation_deg`: giro Euler XYZ.
- `scale_xyz`: ajuste fino multiplicativo tras el reescalado nominal.
- Puedes mezclar varias maestras + las reglas procedurales (`rules`) en la misma
  receta: todo se funde en una sola carcasa cerrada.

## 6. Checklist de aceptación de una maestra

- [ ] GLB/OBJ/STL, una sola malla, sin escena.
- [ ] Cerrada, manifold, una componente (pásala por `tools/validate_geometry.py`).
- [ ] Z-up, origen en el centro de la base.
- [ ] Poly razonable (decimada).
- [ ] Colocada vía `instances` y regenerada: la pieza final sigue watertight y
      dentro de límites (gate `--geometry` verde).

## 7. Flujo de autoría (ZBrush/Blender → repo)

1. Esculpe la pieza. Oriéntala Z-up, base al origen.
2. Decima (ZBrush: Decimation Master; Blender: modificador Decimate) a poly razonable.
3. Asegura que es un sólido cerrado (Blender: 3D-Print Toolbox → *Make Manifold*).
4. Exporta GLB a `assets/masters/<categoria>/`.
5. Añádela a la receta de la categoría en `instances` y regenera.
6. Corre el gate `--geometry`; si verde, commit + push.

## Siguiente (2.2)

Con este estándar, la primera pieza real: aportas 1–3 maestras de `temple_ruins`
(p. ej. columna rota, arco, muro caído), las cableo en su receta y comparamos el
resultado contra la generación puramente procedural.
