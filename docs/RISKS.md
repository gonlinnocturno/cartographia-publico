# Registro de riesgos — Cartographia

Un riesgo es algo que **todavía no ha pasado** y que, si pasa, cuesta trabajo,
dinero o legalidad. Distinto de un defecto (ya pasó: va a `docs/AUDIT_*.md`) y de
deuda técnica (ya está ahí: va a `docs/ARCHITECTURE.md`).

**Probabilidad × Impacto → Severidad.** Se revisa al cerrar cada fase del
ROADMAP y cuando aparece un riesgo nuevo. Un riesgo sin dueño y sin fecha de
revisión no es un riesgo gestionado: es una preocupación.

| Sev | Significado |
|---|---|
| 🔴 Alta | puede parar el proyecto o tener consecuencias legales |
| 🟠 Media | cuesta semanas de trabajo o dinero recuperarse |
| 🟡 Baja | molesto, recuperable en horas o días |

---

## Riesgos abiertos

### 🔴 R-01 · Houdini Apprentice es licencia no comercial · **ACTIVO**

- **Probabilidad:** certeza — el 2026-08-08 el usuario decidió vender bits online
- **Impacto:** legal · **Dueño:** usuario

`AGENTS.md` declara "Houdini Apprentice como laboratorio opcional y **no
comercial**", y el track 2F la usó para fracturar el templo: **25/25 piezas
generadas con esa licencia**. Con la decisión de vender, deja de ser hipotético.

**Opciones, con sus contrapartidas** (verificar términos vigentes en SideFX
antes de comprar; los importes cambian):

| Opción | A favor | En contra |
|---|---|---|
| **Houdini Indie** | permite uso comercial por debajo de ~100 000 USD de ingresos brutos anuales; sin marca de agua; exporta FBX/Alembic/USD | suscripción anual; límite de facturación y de financiación; máximo 3 licencias |
| **Houdini Core** | uso comercial sin límite, con soporte | ~4 500 USD/año: desproporcionado para el volumen previsto |
| **Mover la fractura a Blender** | gratis, GPL, sin restricción sobre lo que produce; ya integrado y verificado en lote en este repo | hay que reescribir `houdini_fracture*.py`; Blender no tiene el equivalente exacto de Voronoi+VDB de Houdini, así que el resultado cambiará y habrá que revalidar |
| **Regenerar y no vender lo ya hecho** | coste cero | se descartan las 25 piezas más avanzadas del proyecto |

**Recomendación:** empezar por Blender. Es la única opción sin coste recurrente
ni techo de facturación, y el riesgo real —que el resultado cambie— es medible
con `tools/score_bits.py` y las métricas artísticas que ya existen.

**Disparador:** antes de poner a la venta la primera pieza.

---

### 🔴 R-13 · El modelo fuente del templo tiene licencia sin verificar · **ACTIVO**

- **Probabilidad:** certeza · **Impacto:** legal · **Dueño:** usuario

Descubierto el 2026-08-08 al registrar la decisión de venta.
`assets/masters/_source/README.md` dice literalmente: *"licencias variables de
paquetes 'free'/comerciales"*. Los 25 bits salen de fracturar
`objTemple.obj`, así que son **obra derivada** de un modelo cuya licencia nadie
ha comprobado.

Es **independiente de R-01**: aunque se resolviera lo de Houdini, este seguiría
ahí. Y se apila sobre las mismas 25 piezas.

**Opciones:** localizar la licencia del OBJ original y comprobar si permite obra
derivada comercial; sustituirlo por una fuente CC0 o de autoría propia; o
descartar esas piezas para venta y usarlas solo como referencia interna.

**Mitigación estructural:** exigir cadena de procedencia por asset —herramienta,
licencia y fuente— antes de que entre en el catálogo.

**Disparador:** antes de vender cualquier pieza derivada de una fuente externa.

---

### 🟠 R-14 · El repositorio no declara licencia · **ACTIVO**

- **Probabilidad:** certeza · **Impacto:** medio · **Dueño:** usuario

No hay `LICENSE` ni declaración en `pyproject.toml`. Mientras era uso propio no
importaba; con la decisión de **vender el programa en el futuro**, sí:

- Sin licencia declarada, quien reciba el código no tiene derechos de uso claros.
- Hay que decidir si el software será propietario o abierto, y no es reversible
  con facilidad: publicar bajo licencia abierta no se deshace.
- Las dependencias (numpy, scipy, scikit-image, trimesh, fastapi, uvicorn,
  Pillow) son de licencias permisivas, pero un producto distribuible necesita
  **fichero de atribución**.

**Opciones:** propietario con todos los derechos reservados —lo habitual si se
vende—; abierto permisivo (MIT/Apache-2.0) con un servicio de pago encima; o
doble licencia. **Decisión del usuario, no técnica.**

**Disparador:** antes de distribuir el programa a terceros.

---

### 🔴 R-02 · Cero piezas impresas · **restricción, no descuido**

- **Probabilidad:** ya es un hecho · **Impacto:** alto
- **Dueño:** usuario (bloqueado por hardware)

Todo el juicio de calidad es sobre pantalla. Es posible haber optimizado meses
contra un criterio que no predice el resultado físico.

**Aclaración del 2026-08-08:** el usuario **no tiene impresora** y no la tendrá a
corto plazo. Por eso construye la infraestructura ahora. Así que "imprime una
pieza" deja de ser una mitigación válida: no está en su mano.

**Mitigación viable:** acercar el criterio de pantalla a los modos de fallo
reales de una impresora de resina, que sí se pueden medir sobre la malla —
grosor mínimo local, ángulos de voladizo, **volumen atrapado** (la resina queda
encerrada en cavidades y arruina la pieza por succión), islas que empiezan
flotando y cuellos de sección mínima.

No sustituye a imprimir. Reduce la probabilidad de estar midiendo lo que no
importa. El riesgo **queda abierto** a propósito: cerrarlo exige una impresora.

---

### 🟠 R-03 · Mantenedor único (bus factor 1)

- **Probabilidad:** media · **Impacto:** alto · **Dueño:** usuario

Una sola persona decide, aprueba y opera. El conocimiento de negocio —para quién
es esto, qué es "terminado"— no está escrito en ninguna parte salvo lo que
acabamos de empezar a documentar. Si el usuario para tres meses, los agentes
pueden seguir tareas técnicas pero **no pueden decidir**.

**Mitigación:** `docs/PRODUCT_CHARTER.md` y `docs/adr/` existen precisamente para
sacar ese conocimiento de la cabeza del usuario. Completar los `[PENDIENTE]` del
charter reduce este riesgo más que cualquier trabajo técnico.

---

### 🟠 R-04 · Una sola identidad de GitHub

- **Probabilidad:** ya es un hecho · **Impacto:** medio · **Dueño:** usuario

Sol, Claude y el usuario operan con la cuenta `gonlinnocturno`. Consecuencias
comprobadas el 2026-08-07: GitHub no permite aprobar tus propios PR, así que la
revisión obligatoria era insatisfacible y hubo que quitarla ([ADR-0006](adr/0006-ci-como-unico-gate.md)).
Además, el registro de auditoría no distingue quién hizo qué.

**Mitigación:** cuenta máquina o GitHub App al llegar 7.4. Mientras tanto, los
tests de invariantes sustituyen a la revisión humana.

---

### 🟠 R-05 · Infraestructura construida antes de validar el producto

- **Probabilidad:** media · **Impacto:** medio · **Dueño:** usuario

[ADR-0004](adr/0004-campana-tecnica-antes-del-arte.md) aplaza el arte para
construir CI, aislamiento, backend, Studio, multiagente y empaquetado. Si al
volver al arte resulta que el enfoque híbrido no da la calidad esperada, parte de
esa infraestructura habrá sido para un producto que cambia de forma.

**Mitigación:** las doce muestras validadas actúan de fixtures, así que la
infraestructura no depende del resultado artístico. Aun así, R-02 (imprimir una
pieza) es la forma barata de reducir este riesgo.

---

### 🟠 R-06 · Controles que viven fuera del repositorio

- **Probabilidad:** media · **Impacto:** medio · **Dueño:** usuario

Los ajustes de GitHub —checks obligatorios, protección de rama, auto-merge— **no
son verificables con un test**. Ya falló dos veces el mismo día: `security` no
era check obligatorio, y una regla clásica de protección bloqueaba en paralelo al
ruleset sin aparecer en la pantalla de Rules.

**Mitigación:** documentado en `docs/CI_SECURITY.md` y
`docs/MULTI_AGENT_AUTOMATION.md`, con el síntoma que lo delata. Pendiente:
borrar la regla clásica y dejar solo el ruleset.

---

### 🟡 R-07 · Masters propietarios sin copia verificada

- **Probabilidad:** baja · **Impacto:** alto si ocurre · **Dueño:** usuario

`assets/masters/_source/*` está en `.gitignore` por licencias de terceros. Las
maestras que el usuario esculpa serán el activo más caro del proyecto —horas de
trabajo manual— y hoy **no hay política de copia de seguridad escrita**.

**Mitigación:** definir dónde se respaldan antes de esculpir la primera. Si son
propias y licenciables, plantearse versionarlas (Git LFS).

---

### 🟡 R-08 · Coste de servicios externos sin tope

- **Probabilidad:** baja · **Impacto:** bajo · **Dueño:** usuario

`MESHY_API_KEY` está en uso y no hay límite de gasto declarado ni registro de
consumo. El benchmark ahora contempla coste por intento, pero nadie lo anota.

**Mitigación:** fijar tope en el proveedor. Meshy quedó descartado como generador
de maestras imprimibles (0/24), así que el riesgo es hoy pequeño.

---

### 🟡 R-09 · Deriva entre `requirements.txt` y los locks

- **Probabilidad:** media · **Impacto:** bajo · **Dueño:** Sol

La CI instala `requirements.lock` con hashes; el flujo local usa
`requirements.txt`. Dos fuentes mantenidas a mano: pueden divergir y producir un
"funciona en local, falla en CI" difícil de diagnosticar.

**Mitigación:** unificar en los `.in`/`.lock` y eliminar `requirements.txt`, o
generarlo desde el lock.

---

### 🟡 R-10 · Documentación que crece sin orden

- **Probabilidad:** alta · **Impacto:** bajo · **Dueño:** Claude

`docs/` tiene ~42 ficheros y `TRASPASOS.md` supera los 37 bloques, todo
append-only. Encontrar por qué se tomó una decisión exigía leer traspasos en
orden inverso.

**Mitigación:** en marcha. `docs/adr/` separa decisiones, `PRODUCT_CHARTER.md`
fija el porqué y `ARCHITECTURE.md` el cómo. Pendiente: archivar los informes de
validación antiguos en `docs/archive/`.

---

## Riesgos cerrados

| ID | Riesgo | Cómo se cerró |
|---|---|---|
| R-00 | Trabajo declarado sin evidencia (zips que no cambiaban) | [ADR-0001](adr/0001-repositorio-como-fuente-de-verdad.md): repositorio como fuente de verdad |
| R-11 | Secretos comprometibles: `.gitignore` no cubría `.env`, `*.pem`, `*.key` | Reglas añadidas y verificadas con `git check-ignore`; deny-list en `.claude/settings.json` probado con un `.env` señuelo |
| R-12 | Escáneres de seguridad que no bloqueaban | `security` añadido como check obligatorio el 2026-08-07 |
