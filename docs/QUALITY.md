# Perfiles de calidad

| Uso | voxel_mm | Comentario |
|---|---:|---|
| Planificación rápida | 1.0–1.5 | Pocos polígonos; detalle muy reducido |
| Prueba general | 0.50–0.75 | Equilibrio entre memoria y forma |
| Resina estándar | 0.30–0.45 | Recomendado para evaluar impresión |
| Alta definición | 0.18–0.28 | Puede consumir mucha memoria |

Reducir `voxel_mm` aproximadamente a la mitad puede multiplicar la memoria de la
rejilla cerca de ocho veces.

`medium_detail_mm` y `micro_detail_mm` desplazan físicamente la superficie. No
conviene que el microdetalle sea mucho menor que el tamaño del voxel.
