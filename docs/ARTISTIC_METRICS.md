# Métricas de calidad artística (ROADMAP 2.5)

`watertight` + `una componente` + `dentro de límites` responden **"¿se puede
imprimir?"**. No responden **"¿merece la pena imprimirlo?"**. Una losa plana y
vacía pasa los tres. Eso es exactamente lo que pasó con el banco de 24 ejemplos
(ver `docs/AUDIT_SOL_2026-07-26.md` §4).

Herramienta: `tools/artistic_metrics.py`. Puro Python (numpy/scipy/trimesh), sin
DCC, así que corre en el gate y en sesiones de nube.

```bash
python tools/artistic_metrics.py samples/generated
python tools/artistic_metrics.py build/technology_examples --json
python tools/artistic_metrics.py build/lote --min-score 35   # código 1 si alguna baja
```

## Qué mide cada métrica

Todas se calculan sobre una rejilla de ocupación (≤64 niveles) y sobre siluetas
rasterizadas en 4 azimuts con `tools/preview_render.py`.

| Métrica | Qué captura | Fallo que detecta |
|---|---|---|
| `relief_volume_ratio` | volumen por encima de la peana / volumen total | pieza que es casi toda peana |
| `relief_height_ratio` | altura ocupada por relieve / altura total | relieve aplastado |
| `feature_coverage` | huella del relieve / huella de la peana | placa desnuda con una brizna (`plants`, `roots`) |
| `surface_relief_ratio` | desviación típica del mapa de alturas / niveles | superficie de cobertura total sin ondular (`terrain`) |
| `silhouette_complexity` | perímetro² / (4π·área), media de 4 vistas. 1,0 = círculo | bulto liso (`rock_formation` = 1,29 vs `coral` = 4,16) |
| `silhouette_view_variance` | cuánto cambia la silueta al girar | pieza que se ve igual desde todos los ángulos |
| `convexity` | volumen / volumen del casco convexo | esfera con ruido |
| `area_development` | área / área del casco convexo | superficie sin desarrollar |
| `axis_aligned_area_fraction` | área con normal a <6° de un eje | escalonado de voxelización |
| `sharp_edge_fraction` | fracción de aristas > 32° | falta de cantos, todo redondeado |
| `dihedral_entropy` | entropía del histograma de ángulos diedros | detalle de una sola escala (ruido uniforme) |

### El compuesto `artistic_score` (0–100)

Pesos **provisionales**, en `SCORE_WEIGHTS`:

| Componente | Peso | Normalización |
|---|---|---|
| relieve | 0,26 | `max(relief_volume/0.45, surface_relief/0.22)`, acotado a 1 |
| `feature_coverage` | 0,22 | `/0.55` |
| complejidad de silueta | 0,20 | `(silhouette-1.0)/1.6` |
| riqueza de detalle | 0,16 | mitad `sharp_edge/0.35`, mitad `entropy/0.75` |
| no-convexidad | 0,16 | `(1-convexity)/0.55` |

El relieve se puede ganar de **dos formas mutuamente excluyentes según la
categoría**: salientes sobre una peana (roca, templo) u ondulación de una
superficie de cobertura total (terreno). El compuesto toma la mejor de las dos,
para no penalizar en falso a un terreno bien hecho.

## Calibración contra las 12 muestras del repo

```
pieza             score  relieve   ondul  cobert  silueta
terrain            25.1    0.001   0.075   0.003     1.46
bones              47.5    0.126   0.118   0.156     1.54
roots              53.4    0.219   0.167   0.332     1.24
industrial         58.3    0.195   0.169   0.159     1.56
alien_organic      66.0    0.343   0.207   0.450     1.23
cactus             70.1    0.490   0.193   0.159     2.28
temple_ruins       73.7    0.386   0.284   0.240     2.01
rock_formation     73.8    0.710   0.340   0.558     1.29
plants             77.6    0.426   0.250   0.328     2.06
crystals           79.2    0.711   0.271   0.461     1.76
coral              84.1    0.457   0.253   0.327     4.16
fungi              92.7    0.550   0.345   0.528     2.93
```

Los extremos coinciden con el juicio visual: `terrain` y `bones` abajo (son
placas), `coral` y `fungi` arriba (son las formas más legibles del lote).

## Limitaciones — leer antes de usar el número como verdad

1. **El compuesto confunde "llena su huella" con "es interesante".**
   `rock_formation` saca 73,8 aunque se lea como dos esferas con ruido, porque
   su relieve (0,71) y cobertura (0,56) son altos de verdad. La submétrica que
   **sí** detecta el bulto liso es `silhouette_complexity` (1,29 frente a 4,16
   de `coral`). Para juzgar genericidad, mira esa columna, no el compuesto.
2. **Los umbrales de normalización son juicio, no ley.** Están puestos para que
   las 12 muestras se repartan de forma útil, no derivados de nada externo.
   Cámbialos con datos, no por intuición.
3. **No mide buen gusto.** Señala piezas sospechosas de estar vacías o de ser
   genéricas, que es objetivable. La dirección artística sigue siendo humana.
4. **No sustituye mirar la pieza.** Úsalo junto a
   `tools/preview_render.py --contact-sheet`.
5. **`convexity` y `area_development` dan 0** si el casco convexo es degenerado;
   se informa 0 en vez de romper el lote.

## Uso recomendado en el proceso

- Como **filtro de lote**: `--min-score 35` marca en rojo losas y placas vacías
  antes de que nadie las cuente como avance.
- Como **comparador de variantes**: `variant_divergence()` sobre dos métricas
  responde "¿la semilla cambia algo de verdad?" (0 = clones).
- Como **juez de la Fase 2**: comparar híbrido (maestras) contra procedural puro
  con el mismo número, además del render.
