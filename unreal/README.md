# Unreal Engine

La versión 5.0 genera primero la malla en Python normal. Unreal se utiliza como
visor/compositor opcional. Activa **Python Editor Script Plugin**, abre Python y:

```python
exec(open(r"C:\ruta\unreal\import_generated.py", encoding="utf-8").read())
import_mesh(r"C:\ruta\CH_RockFormation_8471.glb")
```

Para edición posterior, importa GLB. Para el recorrido de impresión utiliza STL u
OBJ en Blender/Houdini.
