# ADR-0012: Producto vendible y cadena de procedencia obligatoria

- **Estado:** Aceptada
- **Fecha:** 2026-08-08
- **Decide:** Usuario
- **Afecta a:** `docs/PRODUCT_CHARTER.md` §4 y §5; `docs/RISKS.md`; ROADMAP 5.4 y 7.6

## Contexto

`docs/PRODUCT_CHARTER.md` dejaba dos preguntas abiertas que bloqueaban el resto
del roadmap: para quién es Cartographia y cuál es el modelo de negocio. Sin
respuesta, las fases 5.4 y 7.6 —paquete Windows, firma y distribución— no tenían
fundamento declarado, y el registro de riesgos no podía priorizar.

## Opciones consideradas

Las tres lecturas del charter eran excluyentes en el detalle: uso propio,
producto distribuible, o generación de catálogos para vender. Cada una cambia
qué exige el producto.

## Decisión

**Las tres, por fases**: uso propio ahora, venta de catálogo de bits online
después, y venta del programa en el futuro.

Y una regla derivada que no existía: **todo asset destinado a venta necesita
cadena de procedencia** —herramienta, licencia y fuente. Un asset sin
procedencia no se vende, por bueno que sea.

## Consecuencias

- ROADMAP 5.4 y 7.6 quedan justificados.
- **Tres riesgos latentes pasan a activos**, y se apilan sobre las mismas 25
  piezas del templo, que son el activo más avanzado del proyecto:
  - **R-01**: se generaron con Houdini **Apprentice**, licencia no comercial.
  - **R-13**: el modelo fuente tiene licencia sin verificar; los bits son obra
    derivada. Es independiente de R-01 — resolver uno no resuelve el otro.
  - **R-14**: el repositorio no declara licencia propia ni atribuye dependencias.
- Ninguno de los tres lo detecta una prueba técnica. Son de licencia.
- La calidad artística deja de ser el único criterio de "vendible": ahora
  también cuenta la procedencia.

## Nota sobre la impresión

En la misma conversación el usuario aclaró que **no tiene impresora** y que por
eso construye la infraestructura ahora. R-02 (cero piezas impresas) deja de ser
un descuido y pasa a ser una restricción declarada: "imprime una pieza" no es
una mitigación válida porque no está en su mano.

La mitigación viable es acercar el criterio de pantalla a los modos de fallo
reales de una impresora de resina. R-02 queda **abierto** a propósito: cerrarlo
exige hardware.

## Evidencia

Decisión del usuario, 2026-08-08. `assets/masters/_source/README.md` documenta
las licencias variables de las fuentes; ausencia de `LICENSE` verificada en el
repositorio.
