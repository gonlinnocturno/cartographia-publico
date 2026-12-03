# assets/masters/_source/

Modelos **fuente** de terceros para la fábrica de bits (fractura): templos,
piezas arquitectónicas, etc. De aquí salen los escombros que van a
`assets/masters/<categoría>/`.

- **Los modelos NO se versionan** (ver `.gitignore`): licencias variables de
  paquetes "free"/comerciales. Solo se versiona este README y el `.gitkeep`.
- Formato preferido: **OBJ** (lo carga directo Houdini y trimesh). FBX como plan B.
- Antes de fracturar, pásalo por el validador:
  ```bash
  .venv/Scripts/python.exe tools/check_source_mesh.py assets/masters/_source/<modelo>.obj
  ```
  Te dice si es apto (cerrado, escala, orientación, cuántas piezas trae) y qué
  arreglar si no.
- Luego se fractura:
  ```bash
  "<Houdini>/bin/hython.exe" tools/houdini_fracture.py -- --source assets/masters/_source/<modelo>.obj --out build/fracture_temple --pieces 25 --seed 7 --detail
  ```

> Guarda aparte la licencia/fuente del modelo (autor, URL, términos) por si hace
> falta justificar su uso.
