# Cojín de punto cruz

Add-on para Blender 5.3 que genera cojines bordados en punto cruz, a medida, con el bordado ya puesto y listos para renderizar. Pensado para escenas de producto tipo IKEA.

> **Estado:** en diseño. El add-on todavía no existe. Hay un diseño aprobado y un plan de implementación de cuatro tareas.

## Qué va a hacer

- Un panel en la barra lateral de Blender, "Cojín punto cruz", con un botón que crea el cojín.
- Tamaño a medida: ancho, alto y grosor en centímetros.
- El bordado sale de una imagen de patrón donde cada píxel es una puntada.
- El resultado se ve como punto cruz real: hilos con volumen, la pata de arriba de cada cruz siempre en el mismo sentido, tela Aida con sus agujeritos alineados con las puntadas, y variación entre puntadas.
- El cojín creado sigue funcionando en cualquier archivo .blend aunque el add-on no esté instalado, porque todo queda en un modificador de Geometry Nodes.

## Requisitos

Blender 5.3. Probado en 5.3.0 sobre Windows.

## Cómo se usa

Pendiente: se escribirá cuando exista el add-on.

## Estructura

| Ruta | Qué es |
|---|---|
| `docs/2026-12-05-cojin-punto-cruz-design.md` | Diseño aprobado |
| `docs/superpowers/plans/2026-12-05-cojin-punto-cruz.md` | Plan de implementación |
| `patrones/FATIMA_.png` | Foto del cojín real que sirve de referencia. No es un patrón |
| `cojin_punto_cruz.py` | El add-on. Lo creará el plan |
| `pruebas/` | Comprobación automática y render de prueba. Los creará el plan |
| `DESCRIPCION.md` | Resumen del proyecto para retomar el trabajo sin contexto |

## Licencia

Todavía no hay licencia elegida.
