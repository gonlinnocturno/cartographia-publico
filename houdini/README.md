# Houdini Apprentice

Abre `houdini/import_generated.py` en **Python Source Editor** y ejecuta:

```python
from import_generated import export_now
export_now(
    r"C:\ruta\pieza.obj",
    r"C:\ruta\pieza_houdini.stl",
    r"C:\ruta\pieza.hipnc",
)
```

El script crea `File → Clean → PolyDoctor → Normal → OUT_PRINT → ROP Geometry`.
El `plan.json` también puede usarse para reconstruir curvas y primitivas de manera
nativa en una futura HDA.
