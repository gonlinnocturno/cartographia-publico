# Permisos de tarea (leases)

Un fichero por tarea tomada: quién la tiene, desde cuándo y cuándo caduca.
Gestionados con `tools/task_claim.py`; ver `docs/MULTI_AGENT_AUTOMATION.md`.

Los `.json` de esta carpeta están en `.gitignore` **a propósito**: un permiso es
estado efímero de una sesión, no historia del proyecto. Si algún día se quiere
exclusión mutua entre máquinas distintas, se versionan y git arbitra la carrera
(el segundo `push` es rechazado por no ser fast-forward).
