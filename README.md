# Cojín de punto cruz

Add-on para Blender 5.3 que genera cojines bordados en punto cruz, a medida, con el bordado ya puesto y listos para renderizar. Pensado para escenas de producto tipo IKEA.

> **Estado:** primera versión. El add-on funciona y pasa la comprobación automática; la interfaz del panel está pendiente de probar en Blender.

## Qué va a hacer

- Un panel en la barra lateral de Blender, "Cojín punto cruz", con un botón que crea el cojín.
- Tamaño a medida: ancho, alto y grosor en centímetros.
- El bordado sale de una imagen de patrón donde cada píxel es una puntada.
- El resultado se ve como punto cruz real: hilos con volumen, la pata de arriba de cada cruz siempre en el mismo sentido, esterilla con sus agujeritos alineados con las puntadas, y variación entre puntadas.
- El cojín creado sigue funcionando en cualquier archivo .blend aunque el add-on no esté instalado, porque todo queda en un modificador de Geometry Nodes.

## Requisitos

Blender 5.3. Probado en 5.3.0 sobre Windows.

## Cómo se usa

### Instalar

- **Como add-on:** Editar → Preferencias → Complementos → Instalar desde disco, y elegir `cojin_punto_cruz.py`. Actívalo en la lista si no se activa solo.
- **Sin instalar:** abre `cojin_punto_cruz.py` en el editor de texto de Blender y pulsa Ejecutar script. El panel queda disponible hasta que cierres Blender.

### Crear un cojín

1. En la vista 3D, abre la barra lateral (tecla N) y entra en la pestaña "Cojín".
2. Pulsa "Cargar patrón" y elige la imagen del patrón (PNG, JPG, WebP…); pon el ancho, el alto, el grosor y el margen en centímetros.
3. Elige el color de la esterilla del frente y el de la funda del dorso.
4. Marca "Frente abultado" si quieres un cojín de relleno (las dos caras abomban); déjalo desmarcado para el frente rígido de esterilla.
5. Pulsa "Crear cojín". El cojín aparece en el cursor 3D, de pie y mirando al frente.

El panel muestra el tamaño de puntada que sale de esos datos, en milímetros. La puntada nunca puede ser menor de 5 mm (0,5 cm): si con ese patrón y ese tamaño saliera menor, el panel lo avisa y no crea el cojín. Usa un patrón con menos píxeles o un cojín más grande.

Todos los valores se pueden cambiar después desde el modificador del cojín, sin el add-on.

### Preparar el patrón

- Es una imagen (PNG, JPG, WebP…) en la que cada píxel es una puntada.
- Los píxeles transparentes no llevan puntada; el blanco sí se borda.
- Si el patrón tiene un fondo de color, activa "Ignorar fondo" y elige ese color.

### Advertencias

- Si cambias la imagen desde el modificador, actualiza también "Puntadas ancho" y "Puntadas alto" con los píxeles de la nueva imagen.
- La imagen se guarda dentro del .blend al crear el cojín. Si cambias el archivo en disco, recarga la imagen o crea el cojín de nuevo.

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
