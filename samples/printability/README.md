# Mapas de grosor de las doce muestras

Generado con `tools/thickness_map.py` el 2026-08-09. Se versiona por la misma
razón que `samples/generated/`: es **evidencia**, y sin ella el número del
informe no se puede contrastar mirando.

![Hoja de contactos](contact_sheet_grosor.png)

## Cómo leerlo

| Color | Significa |
|---|---|
| 🔴 Rojo | grosor local por debajo de 0,8 mm. Cuanto más oscuro, más fino |
| ⬜ Gris | justo en el umbral |
| 🔵 Azul | con margen. Cuanto más azul, más grueso |

El corte rojo/gris usa la misma función exacta que el informe
(`thin_mask()`), así que el mapa no puede contradecir a la cifra.

**El umbral de 0,8 mm es política declarada, no una medición.** No hay impresora
con la que calibrarlo. Rojo significa *"por debajo de un umbral que elegimos"*,
**no** *"se va a romper"*. Ver [`docs/PRINTABILITY.md`](../../docs/PRINTABILITY.md).

## Lo que se ve, y las cifras no decían

El rojo no está repartido: se concentra en **el borde de la base** de casi todas
las piezas y en los **nervios de superficie** de `industrial` y `temple_ruins`.
El cuerpo de las piezas es azul.

Eso cambia la lectura. Que `industrial` tenga el 18 % de la superficie sobre
material fino no significa que la pieza sea frágil: significa que **el disco de
base se afila hasta desaparecer en su perímetro**, que es una consecuencia
geométrica de cómo se genera la base, no un defecto de la composición. Es
justamente el tipo de cosa que un porcentaje esconde y un mapa enseña.

## Los ficheros

- `contact_sheet_grosor.png` — las doce de un vistazo, se ve en el navegador.
- `CH_<Nombre>_8471_grosor.glb` — malla con color por vértice. Doble clic en
  Windows abre el visor 3D integrado.

Los `.ply` no se versionan: son el mismo dato y se regeneran con

```bash
.venv/bin/python tools/thickness_map.py samples/generated/*/*.obj \
    -o samples/printability --sheet samples/printability/contact_sheet_grosor.png
```
