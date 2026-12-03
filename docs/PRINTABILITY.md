# Análisis de imprimibilidad sin impresora

ROADMAP 4.3. Herramienta: `tools/printability.py`.

```bash
.venv/bin/python tools/printability.py samples/generated/*/*.stl --voxel 0.2
.venv/bin/python tools/printability.py pieza.stl --json
```

## Por qué existe

El usuario **no tiene impresora** y no la tendrá a corto plazo. Es una restricción
declarada del proyecto ([R-02](RISKS.md)), no un descuido, y por eso "imprime una
pieza" dejó de ser una mitigación válida. Pero el riesgo que R-02 describe sigue
ahí: llevar meses optimizando contra un criterio de pantalla que no predice el
resultado físico.

Esto **no cierra R-02** — solo imprimir lo cerraría. Lo que hace es acercar el
criterio de pantalla a los modos de fallo reales de una impresora de resina, que
sí se pueden medir sobre la malla.

## Qué mide, y qué significa cada cosa

| Métrica | Modo de fallo | Cómo se mide |
|---|---|---|
| **Grosor fino** | La pared se rompe al despegar de la FEP o al manipular la pieza | `thin_mask()`: ¿cabe una esfera del tamaño del umbral que cubra este vóxel? Una sola transformada de distancia, sin discretizar el radio |
| **Voladizo** | Superficie que empieza en el aire y necesita soporte | Cara con normal hacia abajo e inclinación respecto a la plataforma por debajo del umbral |
| **Volumen atrapado** | Cavidad cerrada: la resina no sale y succiona al subir la plataforma. **El fallo más caro, porque no se ve en pantalla** | Se voxeliza solo la superficie, se inunda desde el borde y se clasifica cada región encerrada con una prueba de contención |
| **Islas** | Material que aparece flotando sin nada debajo; sin soporte se queda pegado a la película | Componentes de cada capa que no tocan la capa anterior |
| **Cuello** | Sección por la que la pieza se parte | Sección mínima **entre las capas que cargan peso**, más la relación `volumen encima / área` como sustituto de la tensión |

### Dos decisiones de medida que no son obvias

**El grosor no es la distancia al borde.** En una pared gruesa, los vóxeles de la
piel están a poca distancia del exterior, y una métrica ingenua los marcaría como
finos. Lo que rompe una pieza no es la piel de una pared gruesa: es que **la pared
entera** sea fina. De ahí la esfera inscrita — el diámetro de la mayor esfera que
cabe en el sólido y contiene ese punto.

**La sección mínima de una pieza casi siempre es su punta**, y una punta no
sostiene nada. El primer resultado real de esta herramienta informó un "cuello de
0,25 mm²" que era la cima del templo. Por eso el cuello se restringe a capas con
al menos un 5 % del volumen por encima (`LOAD_BEARING_FRACTION`), y se añade la
carga en milímetros de columna equivalente.

## Los umbrales son política declarada, no medición

Sin impresora **no hay forma de calibrarlos** contra resultados reales. Son valores
de partida razonables para resina, con nombre propio para que se puedan discutir:

| Constante | Valor | Qué es |
|---|---|---|
| `DEFAULT_MIN_THICKNESS_MM` | 0,8 | grosor por debajo del cual una pared es frágil |
| `DEFAULT_OVERHANG_DEG` | 45 | inclinación mínima antes de necesitar soporte |
| `DEFAULT_MIN_NECK_MM2` | 1,0 | sección mínima que se considera cuello |
| `MIN_TRAPPED_MM3` | 1,0 | por debajo, una cavidad es ruido de discretización |
| `LOAD_BEARING_FRACTION` | 0,05 | volumen que debe haber encima para que una sección cuente |

El informe JSON lleva `"declared_not_measured": true` en sus umbrales, y hay un
test que lo comprueba. Es el mismo criterio que con `CROSS_HARNESS_MARGIN` en el
benchmark: si un número no está medido, se dice.

## La resolución importa, y la herramienta avisa

El grosor se mide con una incertidumbre de **un vóxel**. Con vóxel 0,3 mm frente a
un umbral de 0,8 mm, el error sería del 37 %: el resultado no distinguiría lo que
pretende distinguir. La regla es `VOXEL_TO_THRESHOLD_RATIO = 4`, el vóxel por
defecto es 0,2 mm, y si no se cumple **aparece como hallazgo** — un aviso sobre la
medida, no sobre la pieza.

## Resultados sobre las doce muestras

Vóxel 0,2 mm, umbral 0,8 mm. Doce piezas en 68 s.

> **Corrección del 2026-08-09.** La primera versión de esta tabla publicó
> `bones` con un **67,7 %** de material fino y `cactus` con un 39,8 %. **Eran
> falsos.** El mapa de grosor asigna a cada vóxel el mayor radio *de una lista*
> cuya esfera lo cubre, y basta con que un radio de la lista caiga justo por
> debajo del umbral para que una población enorme de vóxeles cruce la frontera.
> Los valores reales son **1,2 %** y **0,8 %**. El detalle está más abajo, en
> "Por qué la decisión no usa el mapa".

| Categoría | Fino % | Voladizo % | Cavidades | Islas | Cuello mm² | Carga mm | Veredicto |
|---|---|---|---|---|---|---|---|
| `industrial` | 2,3 | 33,8 | 0 | **1** | 85,7 | 4,7 | ⚠️ revisar |
| `temple_ruins` | 1,9 | 29,9 | 0 | **3** | 60,7 | 17,0 | ⚠️ revisar |
| `plants` | 1,3 | 36,5 | 0 | 0 | 96,0 | 4,6 | ⚠️ revisar |
| `bones` | 1,2 | 43,9 | 0 | 0 | 37,7 | 2,0 | ⚠️ revisar |
| `fungi` | 1,1 | 31,4 | 0 | 0 | 33,2 | 20,3 | ✅ |
| `coral` | 0,9 | 32,6 | 0 | 0 | 40,8 | 12,2 | ✅ |
| `cactus` | 0,8 | 32,1 | 0 | 0 | 35,6 | 14,0 | ✅ |
| `roots` | 0,8 | 43,4 | 0 | 0 | 149,4 | 1,5 | ⚠️ revisar |
| `alien_organic` | 0,6 | 38,1 | 2 | 0 | 119,7 | 2,3 | ⚠️ revisar |
| `terrain` | 0,5 | 41,9 | 0 | 0 | 822,3 | 2,0 | ⚠️ revisar |
| `crystals` | 0,5 | 26,4 | 0 | 0 | 69,0 | 9,0 | ✅ |
| `rock_formation` | 0,4 | 28,1 | 0 | 0 | 135,3 | 9,6 | ✅ |

**Ninguna categoría pasa del 2,3 % de material fino.** El hallazgo dramático no
existía: era mío. Lo que queda es más aburrido y más útil — las doce piezas están
holgadamente por encima del umbral en grosor, y lo que sí hay que mirar son las
**islas** de `temple_ruins` (3) e `industrial` (1), y los voladizos, que rondan
el 26–44 % en todas.

Sigue en pie cómo leer la columna: el número es una medida; que sea un *problema*
depende de un umbral **sin calibrar**. Lo que esta herramienta aporta no es el
veredicto: es que la pregunta pase a ser medible y comparable entre versiones.

## Por qué la decisión no usa el mapa

El mapa de grosor recorre una lista de radios y asigna a cada vóxel el mayor cuya
esfera lo cubre. Eso redondea siempre **a la baja**, y —lo grave— el resultado
salta según dónde caigan los radios respecto al umbral. Medido sobre `bones`,
fracción por debajo de 0,8 mm según cuántos radios se muestreen:

| Radios | 14 | 18 | 27 | 32 | 64 | exacto |
|---|---|---|---|---|---|---|
| Fracción fina | 0,012 | **0,677** | 0,012 | 0,011 | 0,011 | **0,012** |

No es que 18 sea "poco": es que con 18 uno de los radios cae justo por debajo del
radio del umbral y arrastra media pieza. Un número que se mueve así no es una
medida.

Por eso la clasificación fino/grueso la hace `thin_mask()`, que responde
directamente *"¿cabe una esfera del tamaño del umbral que cubra este vóxel?"* con
una sola transformada de distancia, **sin discretizar el radio**. Es exacta salvo
por el propio vóxel y 60 veces más rápida que refinar la lista hasta que converja.

El mapa sigue existiendo, pero solo para **teñir**: da el degradado del mapa de
color y los campos `min_mm` y `median_mm`, que el informe marca con
`min_median_are_quantised`. Ninguna decisión los usa.

Las tres islas de `temple_ruins` y la de `industrial` son escombros que empiezan
flotando. Son reales, y con soportes se imprimen; sin soportes, no.

Las dos cavidades de `alien_organic` suman 0,032 mm³ — cuatro vóxeles. No se
señalan: por debajo de `MIN_TRAPPED_MM3` es ruido de discretización, no succión.

## Ver dónde está el material fino

`tools/thickness_map.py` exporta la pieza con **color por vértice**: rojo por
debajo del umbral, gris justo en él, azul con margen. El corte rojo/gris usa la
misma `thin_mask()` que el informe, así que el mapa no puede contradecir al
número.

```bash
.venv/bin/python tools/thickness_map.py samples/generated/*/*.obj -o build/heatmaps
```

Los mapas de las doce muestras están **versionados** en [`samples/printability/`](../samples/printability/), con una hoja de contactos PNG que se ve en el navegador sin descargar nada. Escribe `.glb` —doble clic en Windows— y `.ply`. En Blender, para ver el color:
importar y poner **Viewport Shading → Material Preview**; en modo *Solid* hay que
cambiar **Color → Attribute**.

La fracción que informa es **de superficie**, no de volumen, y es mayor por
definición: el material fino tiene mucha piel para poca masa. En `industrial`, el
**18 % de la superficie** toca material fino aunque solo el 2,3 % de la masa lo
sea. Las dos cifras son ciertas y responden a preguntas distintas.

| Categoría | Superficie fina % | Volumen fino % |
|---|---|---|
| `industrial` | 18,3 | 2,3 |
| `temple_ruins` | 18,0 | 1,9 |
| `plants` | 8,7 | 1,3 |
| `fungi` | 8,0 | 1,1 |
| `coral` | 6,2 | 0,9 |
| `crystals` | 6,1 | 0,5 |
| `terrain` | 5,6 | 0,5 |
| `bones` | 5,5 | 1,2 |
| `cactus` | 5,1 | 0,8 |
| `alien_organic` | 4,6 | 0,6 |
| `rock_formation` | 4,5 | 0,4 |
| `roots` | 4,4 | 0,8 |

Se probó suavizar la superficie con un entorno para acercar las dos columnas, y
era peor: bajaba `industrial` al 1,1 % y **borraba del mapa justo lo que se
quiere ver**.

**Límite conocido:** en una esquina convexa la esfera inscrita es diminuta por
definición, así que un cubo macizo sale rojo entero — tiene ocho vértices y los
ocho son esquinas. No se corrige, porque corregirlo cegaba el mapa y porque este
proyecto no genera cajas: sus mallas salen de marching cubes con miles de
vértices.

## Integrado en `select` como criterio de descarte (4.5)

Desde el 2026-08-09 la medida vive en el **núcleo**
(`src/cartographia_generator/printability/`) y no en `tools/`. El motivo es de
arquitectura, no de gusto: `selection.py` es núcleo y no puede importar de
`tools/` — lo comprueba `tests/test_core_layering.py`. `tools/printability.py` y
`tools/thickness_map.py` quedan como interfaces de línea de comandos.

`select` descarta ahora candidatos por imprimibilidad:

```python
CandidateEvaluation.eligible   # watertight · bounds · 1 componente · triángulos · printable
```

Usa `screen()`, no `analyse()`: solo lo que sirve para descartar —material fino,
resina atrapada, islas— **sin el mapa de grosor**, que es la parte cara. Medido
sobre el templo: **0,34 s** frente a 16 s. Con eso, 20 candidatos cuestan unos
7 s extra en vez de cinco minutos, y un criterio que nadie usaría por lento no
descarta nada.

Lo que esto arregla: hasta ahora el único juicio de grosor en `select` era
`thickness_score`, un **proxy** —volumen partido por área— que no distingue una
pieza maciza de una con una cavidad cerrada dentro. Un candidato con resina
atrapada podía ganar la selección con buena nota.

**Si el cribado falla, el candidato NO se descarta**: se marca
`printability_screened: false` y sigue. Descartar por un error de la herramienta
sería peor que no cribar, porque el candidato desaparecería sin que nadie supiera
por qué.

Umbral de descarte: `SCREEN_MAX_THIN_FRACTION = 0.05`, vóxel `0.45`. Política
declarada, igual que todo lo demás de este documento.

## Lo que no hace

- **No decide la orientación de impresión**, y varias métricas dependen de ella.
  Los voladizos y las islas se calculan con la pieza tal como está en el STL, con
  +Z como dirección de crecimiento.
- **No detecta copas abiertas hacia abajo**, que también atrapan resina durante el
  despegue. Solo detecta cavidades completamente cerradas, que es lo inequívoco.
- **No genera soportes** ni estima si los soportes resolverían un hallazgo.
- **No sustituye a imprimir.** Reduce la probabilidad de estar midiendo lo que no
  importa. R-02 sigue abierto a propósito.

## Cómo se validó

No contra impresiones —no hay— sino contra **geometría de respuesta conocida**,
que es lo único disponible y sí es comprobable. Cada caso está en
`tests/test_printability.py`:

| Caso | Respuesta conocida | Medido |
|---|---|---|
| Losa de 2 mm | grosor 2,0 | 2,20 |
| Cubo de 10 mm | grosor 10,0 | 10,20 |
| Esfera maciza r=8 | grosor 16,0 | 16,09 |
| Esfera hueca r interior 5 | 1 cavidad, 524 mm³ | 1 cavidad, 441 mm³ (se queda corto a propósito) |
| Pared de 0,4 mm | fina | 0,50, marcada fina |
| Dos cajas separadas en Z | 1 isla | 1 isla |
| Cono apoyado en su base | ningún cuello | sin hallazgo de cuello |

Los fallos que esta validación destapó están en `CHANGELOG.md`. El más grave era
de rasterizado: el origen de la rejilla se tomaba de `mesh.bounds` en vez de de la
retícula de los propios vóxeles, y con la caja de 10 mm a vóxel 0,4 se perdían
**1.801 de 15.625 vóxeles** — huecos en medio del sólido, con el grosor local
midiendo 7,2 mm en vez de 10.

El mismo patrón estaba en `src/cartographia_generator/fracture/grid.py` y se
corrigió allí también, pero conviene medir antes de alarmarse: **solo muerde con
mallas alineadas al eje y dimensiones múltiplo del vóxel**. Sobre las muestras
orgánicas la pérdida medida fue de 0 vóxeles, y en el puerto de fractura el cierre
morfológico posterior tapaba los huecos de todos modos. Dicho de otro modo: era un
defecto que solo se notaba en los casos de prueba — que es peor, no mejor, porque
falsea justo la geometría con la que se calibra.

Y en efecto falseaba: la calibración de `SURFACE_BIAS` se había hecho **con una
caja**. Con la rejilla arreglada, la caja dice que la corrección empeora el
resultado (1,021 → 0,969) mientras la esfera y el templo dicen que lo mejora
(1,098 → 1,064 y 1,273 → 1,180). Se mantiene la corrección, porque lo que el
proyecto genera son mallas de marching cubes, y el caso de la caja queda escrito
como peor caso conocido en `tests/test_fracture_port.py`.
