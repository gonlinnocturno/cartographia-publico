# Reglas por categoría

## Rock formation

Combina elipsoides anisotrópicos, piedras secundarias, grietas sustractivas y
estratos. Parámetros principales: `main_count`, `debris_count`, `verticality`,
`crack_count`, `strata_mm` y `strata_spacing_mm`.

## Temple ruins

Crea un suelo modular, un elemento heroico (`column` o `wall`) y escombros.
Parámetros: `hero`, `column_segments`, `rubble_count`, `tile_size_mm` y
`slab_thickness_mm`.

## Terrain

Genera una superficie cerrada mediante campo de alturas. Estilos: `rocky`,
`soil`, `forest`, `desert`, `cracked_desert`, `volcanic`, `paving` y
`temple_floor`.

## Roots y coral

Usan grafos ramificados reproducibles. Las curvas se convierten en tubos de radio
variable y después se unen por voxelización.

## Fungi, plants y cactus

Las dimensiones mínimas de tallos, hojas y brazos están pensadas para evitar
geometría extremadamente delgada. Los límites deben ajustarse a la impresora.

## Bones

Los huesos largos son curvas engrosadas con extremos esféricos. El cráneo es una
masa elipsoidal con cavidades sustractivas.

## Crystals

Prismas regulares con punta cónica. `count` controla la densidad del grupo.

## Industrial

Placas y cajas se conectan por curvas poligonales que se convierten en tuberías.
Incluye una válvula toroidal y chatarra.

## Alien organic

Une masas elipsoidales, tentáculos, huevos y poros sustractivos.
