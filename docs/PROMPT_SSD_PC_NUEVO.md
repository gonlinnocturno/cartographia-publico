# Prompt 1 — migración del SSD y estabilización del PC nuevo

Pegar íntegro en una sesión con acceso local a Windows. No ejecutar todavía el
prompt de Claude/Cartographia: este diagnóstico debe terminar primero.

```text
MIGRACIÓN DEL SSD EXISTENTE AL PC NUEVO — DIAGNÓSTICO Y ESTABILIZACIÓN

Voy a reutilizar, sin formatear, el SSD que contiene mi instalación actual de
Windows. No utilizo BitLocker. Conserva aplicaciones, configuraciones, proyectos
y archivos salvo que un fallo real haga necesaria otra decisión y yo la autorice.

Hardware previsto:
- Intel Core i5-14400F.
- Gigabyte B760M D3HP DDR4.
- 32 GB DDR4-3200 CL16.
- Gigabyte GeForce RTX 5070 Windforce OC SFF 12 GB.
- DeepCool AG400.
- Corsair CX750 750 W.
- MSI MAG Forge 121A Airflow.
- SSD del sistema reutilizado: WD PC SN730 NVMe 1 TB, PCIe Gen3, GPT/UEFI.

Procedencia:
- El SSD viene de un mini-PC Intel N150 con gráficos Intel.
- Windows 11 Pro estaba activado.
- No uso BitLocker.
- Existe un backup de controladores antiguos en:
  C:\Users\jade_\Documents\Empresa\GIithub_main\backup_drivers_pc_anterior_2026-07-30
- Ese backup es solo de emergencia: no instales sus paquetes en masa.

OBJETIVO ÚNICO

Dejar Windows estable sobre el hardware nuevo y producir un informe verificable
que autorice —o bloquee— la instalación de las herramientas de Cartographia.

REGLAS DE SEGURIDAD

- Empieza con diagnóstico; no instales ni desinstales nada antes del inventario.
- No formatees, reparticiones ni reinstales Windows sin autorización expresa.
- No cambies AHCI/RAID, UEFI/CSM, Secure Boot ni orden de discos a ciegas.
- No inicialices ni formatees otro disco sin identificarlo por modelo y serie.
- No flashees BIOS sin mostrar antes revisión exacta, versión instalada,
  versión propuesta, notas oficiales, método de recuperación y riesgo.
- No uses Driver Booster, DriverPack, Snappy Driver Installer, limpiadores del
  registro ni repositorios de controladores no oficiales.
- No uses DDU salvo conflicto NVIDIA reproducible y después de pedir permiso.
- Usa Windows Update y páginas oficiales de Gigabyte, Intel y NVIDIA.
- No muestres claves, tokens, licencias ni valores de variables secretas.
- Registra comandos, versiones, URLs oficiales, reinicios y resultados reales.

ETAPA 1 — INVENTARIO SIN CAMBIOS

1. Confirma que Windows arrancó desde el WD PC SN730 correcto.
2. Comprueba GPT, UEFI, modo del controlador de almacenamiento y particiones.
3. Identifica placa, revisión, BIOS, CPU, RAM, GPU, discos y adaptadores de red.
4. Comprueba activación de Windows y dispositivos con error o desconocidos.
5. Registra eventos recientes WHEA, almacenamiento, Display/NVIDIA y Kernel-Power.
6. Comprueba SMART/NVMe y ejecuta una comprobación no destructiva del sistema de
   archivos. No ejecutes reparación offline sin permiso.
7. Presenta el inventario y detente si el modelo de placa, SSD o modo de arranque
   no coincide con lo esperado.

ETAPA 2 — ACTUALIZACIÓN CONTROLADA

Solo después del inventario:
1. Windows Update: acumulativas y seguridad; reinicia cuando corresponda.
2. Chipset Intel B760 oficial.
3. Intel Management Engine para la revisión exacta de la placa.
4. Ethernet y audio indicados por Gigabyte para esa revisión.
5. Otros drivers únicamente si un hardware ID demuestra que hacen falta.
6. NVIDIA Studio Driver oficial para RTX 5070; prioriza estabilidad DCC.
7. Comprueba `nvidia-smi` y el Panel de control de NVIDIA.

No instales Gigabyte Control Center ni utilidades residentes salvo necesidad
concreta y autorización. No elimines paquetes Intel antiguos solo por existir.

ETAPA 3 — BIOS, MEMORIA Y GPU

Cuando Windows sea estable:
1. Verifica Intel Default Settings y límites de potencia recomendados.
2. Comprueba si la BIOS incorpora el microcódigo estable recomendado para
   Intel 14th Gen; informa, pero no actualices sin permiso.
3. Activa XMP DDR4-3200 solo después de una prueba base estable.
4. Verifica 32 GB, doble canal y velocidad efectiva.
5. Verifica Resizable BAR y PCIe en Auto.
6. Revisa curvas de ventilación sin hacer overclock.

ETAPA 4 — VERIFICACIÓN EJECUTADA

Reporta cifras reales de:
- activación y versión de Windows;
- CPU, placa y BIOS;
- RAM total, canales y velocidad;
- RTX 5070, controlador y `nvidia-smi`;
- dispositivos con error;
- SMART y sistema de archivos del SSD;
- Ethernet, audio, USB, suspensión, apagado y reinicio;
- temperaturas CPU/GPU en reposo y carga controlada;
- prueba de memoria;
- carga corta de CPU y GPU sin cierres, throttling grave ni artefactos;
- eventos críticos repetidos después de la migración.

CIERRE

Entrega un informe con:
- cambios realizados y reinicios;
- drivers instalados, versión y URL oficial;
- resultados numéricos;
- problemas y riesgos pendientes;
- veredicto: ESTABLE, REQUIERE CORRECCIÓN o BLOQUEADO.

Solo si el veredicto es ESTABLE indica que ya puede ejecutarse:
`docs/PROMPT_NUEVO_PC_CLAUDE.md`.

Primera acción: realiza únicamente la ETAPA 1 y presenta el inventario.
```
