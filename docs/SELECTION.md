# Selección automática de variantes

El comando `select` genera una secuencia determinista de semillas a partir de la
semilla de la receta. El candidato 1 conserva la semilla original; los siguientes
usan una derivación BLAKE2 estable. La receta original no se modifica.

## Flujo

1. Construye todos los candidatos con `--evaluation-voxel`.
2. Mide dimensiones, componentes, watertight, apoyo, altura, volumen y grosor
   medio aproximado.
3. Considera elegibles primero las mallas cerradas, de una componente, dentro de
   los límites de receta y del presupuesto de triángulos.
4. Elige la mayor calidad y completa el conjunto maximizando una combinación de
   65 % calidad y 35 % distancia al conjunto ya elegido.
5. Reconstruye los finalistas con `--voxel` y los exporta en directorios separados.

Ejemplo:

```bat
.venv\Scripts\python.exe -m cartographia_generator select recipes\rock_formation.json -o build\rock_selection --candidates 20 --keep 5 --evaluation-voxel 0.8 --voxel 0.35 --formats stl,obj,glb
```

`--evaluation-voxel` debe ser igual o mayor que la resolución final para que la
fase comparativa sea rápida. Si se omite, se usa el mayor valor entre el voxel
final y 0,8 mm.

## Puntuación

Los criterios duros aportan 55 puntos:

- watertight: 22;
- una componente: 13;
- dimensiones dentro de límites: 15.
- presupuesto de triángulos: 5.

Los 45 puntos restantes comparan apoyo inferior, grosor medio aproximado, uso de
altura y volumen. El proxy de grosor es `2 × volumen / superficie`; sirve para
ordenar candidatos con geometría parecida, pero no detecta una hoja, rama o punta
local demasiado fina. La selección automática reduce revisión manual, no reemplaza
la inspección en el laminador ni una prueba física.

## Informe

`selection_report.json` incluye:

- semilla, nombre y métricas de cada candidato;
- elegibilidad y puntuación de calidad;
- candidatos seleccionados;
- distancia de diversidad y puntuación combinada;
- rutas a los informes finales y estado de exportación.

El informe usa el esquema `cartographia.selection-report/1`.
