# CI segura y dependencias reproducibles

La CI instala unicamente los locks generados con `pip-compile` y hashes SHA-256:

```powershell
.venv\Scripts\pip-compile.exe --allow-unsafe --generate-hashes --resolver=backtracking --output-file=requirements.lock requirements.in
.venv\Scripts\pip-compile.exe --allow-unsafe --generate-hashes --resolver=backtracking --output-file=requirements-ci.lock requirements-ci.in
```

`requirements.in` conserva las restricciones directas de ejecucion; `requirements-ci.in`
contiene solo las herramientas del job de seguridad. Los `.lock` son artefactos
versionados y la CI usa `pip install --require-hashes`, por lo que una sustitucion de
paquete o hash rompe el job de forma visible.

El workflow aplica `contents: read` y `pull-requests: read`, fija las acciones externas a SHA completo,
cancela ejecuciones obsoletas y limita el tiempo de los jobs. El job `security`
ejecuta Ruff sobre errores estaticos de alta confianza, `pip-audit --strict` sobre
el lock de runtime y Gitleaks sobre el historial completo. No se inyectan secretos
del usuario ni masters propietarios en workflows de pull request; el unico token es
el `GITHUB_TOKEN` efimero y de lectura que necesita Gitleaks.

La regeneracion del lock debe hacerse deliberadamente, revisar el diff y volver a
ejecutar la CI. La actualizacion de una accion requiere resolver y revisar de nuevo
su SHA, no cambiarla a un tag mutable.

## Los checks tienen que ser obligatorios, no solo existir (2026-08-07)

Definir los jobs en el workflow **no** los convierte en un gate. El ruleset de
`main` debe listarlos en "Require status checks to pass". Comprobado en esa fecha:
solo estaba `gate`, de modo que `security` —Ruff, `pip-audit`, Gitleaks— se
ejecutaba pero no bloqueaba ninguna fusión.

Ambos jobs deben figurar como obligatorios:

- `gate` — compileall, tests y geometría.
- `security` — Ruff, `pip-audit --strict` y Gitleaks.

Al renombrar un job hay que actualizar la lista del ruleset: un check obligatorio
que ya no existe se queda esperando para siempre, y uno renombrado deja de
bloquear en silencio. Este es un ajuste de GitHub, no del repositorio, así que
ninguna prueba local puede detectar su ausencia: revisarlo a mano cuando cambien
los workflows.

## Dos sistemas de protección de rama (2026-08-07)

Comprobar **ambos** cuando un PR no fusione: Settings → **Rules** (rulesets, el
sistema actual) y Settings → **Branches** (protección clásica, heredado). Son
independientes y sus requisitos se **suman**, así que una regla clásica puede
exigir aprobación aunque el ruleset no la pida, y no aparece en la pantalla de
Rules.

Síntoma: `mergeable_state: blocked` con los checks obligatorios en verde, sin
reviews, sin hilos sin resolver y con la base al día. Ninguna de las dos
configuraciones es verificable desde el repositorio: se revisa a mano.

Recomendación: conservar solo el ruleset y borrar la regla clásica de `main`.
