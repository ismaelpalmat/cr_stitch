# Cross-Stitch Cushion · Blender Add-on

Generate photoreal **cross-stitch cushions** in Blender 5.3, made to measure, from a
pattern image where **one pixel becomes one stitch**. The canvas, the wool crosses, the
edge seam and the soft cushion body are all built procedurally, and the result stays
editable in any `.blend` file — even without the add-on installed.

> **Status:** v1.8 · open source (GPL-2.0-or-later) · Blender 5.3.
> The panel UI is currently in Spanish; an English UI is on the roadmap.

---

## Features

- **One pixel = one stitch.** Load a pattern image and the cushion is embroidered with the right colour on every cell.
- **Real cross-stitch look:** volumetric wool threads, the upper leg of every cross always in the same direction, plastic canvas (Aida/esterilla) underneath, and per-stitch variation for a handmade feel.
- **Natural quilted silhouette:** domed faces, a gravity sag and neatly cinched corners — like a real filler cushion.
- **Edge seam:** a procedural cord runs around the border, with an adjustable radius in mm (set it to 0 for a flat seam).
- **Soft-body physics:** a Cloth simulation with internal padding and pressure. A **Mullido** (plumpness) slider controls how soft it is; **Freeze pose** bakes the deformed shape and removes the simulation.
- **Wool gauge presets:** *fine* (~1.5 mm thread for ~3 mm crosses) or *coarse* (~2.7 mm thread for ~5 mm crosses).
- **Automatic stitch size:** derived from the cushion size and the pattern, shown live in cm/mm (minimum 3 mm). The panel also suggests the ideal pattern resolution for each gauge.
- **Full-bleed embroidery:** the stitching stretches to fill the whole face, edge to edge.
- **Custom canvas and backing colours**, an *ignore colour* option for opaque backgrounds, transparency support — **white is stitched**, transparent is not.
- **Pattern formats:** PNG, JPG, WebP, BMP, TGA, TIFF. The image is packed into the `.blend`.
- **Portable result:** the cushion is a three‑modifier stack (Geometry Nodes → Cloth → Geometry Nodes), so it keeps working in any file without the add-on.

## Requirements

- **Blender 5.3** (tested on 5.3.0, Windows).

## Installation

- **As an add-on:** *Edit → Preferences → Add-ons → Install from Disk* and pick `cojin_punto_cruz.py`. Enable it in the list if it is not enabled automatically.
- **Without installing:** open `cojin_punto_cruz.py` in Blender's Text Editor and press *Run Script*. The panel stays available until you close Blender.

## Usage

1. In the 3D Viewport, open the sidebar (**N**) and go to the **"Cojín"** tab.
2. Click **Cargar patrón** (*Load pattern*) and choose your pattern image.
3. Set **width, height and thickness** in cm, the **edge-seam radius** and the **wool gauge**.
4. Pick the **canvas** and **backing** colours.
5. Toggle **Frente abultado** (puffy front) and **Simular física (Cloth)** + **Mullido** if you want a soft, padded cushion.
6. Click **Crear cojín** (*Create cushion*). It appears at the 3D cursor, standing and facing the front view.
7. To simulate: play the timeline, then press **Congelar pose** (*Freeze pose*) to bake the result and keep the scene light.

The panel shows the resulting **stitch size** in cm/mm. The minimum is **3 mm (0.3 cm)**; below that the *Create* button is disabled and the panel suggests using fewer pixels or a larger cushion.

## Preparing a pattern

- It's an image (PNG, JPG, WebP…) where **each pixel is one stitch**.
- **Transparent pixels** are not stitched; **white is stitched**.
- If the pattern has a solid colour background, enable **Ignorar fondo** (*Ignore background*) and pick that colour.
- The panel shows the **ideal pattern size** for the selected gauge — use it as a guide.

## How it works (architecture)

The whole add-on lives in a single Python file. Creating a cushion adds three modifiers to one mesh object:

1. **Cojín Base** — *Geometry Nodes*: builds the closed cushion body (front + backing), the quilted silhouette, the edge seam and the materials.
2. **Física Tela** — *Cloth*: soft-body simulation with internal springs and pressure (the padding). Toggle it on/off from the panel.
3. **Cojín Bordado** — *Geometry Nodes*: reads the deformed body, instances one cross per cell and draws the edge cord.

Everything is procedural (no external texture files) and is stored in the `.blend`, so the cushion remains self-contained.

## Project structure

| Path | What it is |
|---|---|
| `cojin_punto_cruz.py` | The add-on (single file). |
| `pruebas/` | Automated check and test renders. |
| `patrones/` | Example/reference pattern images. |
| `docs/` | Design notes and implementation plan. |
| `LICENSE` | GPL-2.0-or-later. |

## Roadmap

- English (and bilingual) panel UI.
- Photo → grid pattern converter.
- More canvas and seam presets.
- Export-friendly variant (baked maps).

## Contributing

Issues and pull requests are welcome. This is a personal portfolio project that is being made more universal step by step.

## License

Released under the **GNU General Public License v2.0 or later (GPL-2.0-or-later)**.
See [`LICENSE`](LICENSE). Because Blender's Python API is GPL, a distributed add-on that uses it must be GPL-compatible.

Repository: <https://github.com/ismaelpalmat/cr_stitch>

---
---

# Cojín de punto cruz · Add-on para Blender

Genera **cojines bordados en punto cruz** fotorrealistas en Blender 5.3, a medida, a partir
de una imagen de patrón donde **cada píxel es una puntada**. La tela, las cruces de lana,
la costura del borde y el cuerpo blando del cojín se construyen de forma procedural, y el
resultado queda editable en cualquier `.blend` — incluso sin el add-on instalado.

> **Estado:** v1.8 · código abierto (GPL-2.0-or-later) · Blender 5.3.
> La interfaz del panel está en español; la versión en inglés está en la hoja de ruta.

---

## Características

- **Un píxel = una puntada.** Carga una imagen de patrón y el cojín se borda con el color correcto en cada celda.
- **Aspecto de punto cruz real:** hebras de lana con volumen, la pata de arriba de cada cruz siempre en el mismo sentido, esterilla (Aida) debajo y variación entre puntadas para un acabado artesanal.
- **Silueta acolchada natural:** caras abombadas, caída por gravedad y esquinas recogidas — como un cojín de relleno de verdad.
- **Costura de borde:** un cordón procedural recorre el perímetro, con radio ajustable en mm (0 para costura plana).
- **Física de tela:** simulación Cloth con relleno interno y presión. El slider **Mullido** controla lo blando que es; **Congelar pose** fija la forma deformada y quita la simulación.
- **Calibre de lana:** *fina* (~1,5 mm de hebra para cruces de ~3 mm) o *gruesa* (~2,7 mm para ~5 mm).
- **Tamaño de puntada automático:** se deduce del tamaño del cojín y del patrón, y se muestra en vivo en cm/mm (mínimo 3 mm). El panel sugiere además la resolución ideal del patrón para cada calibre.
- **Bordado a sangre:** las puntadas se estiran para llenar toda la cara, de borde a borde.
- **Colores de esterilla y funda** personalizables, opción **ignorar color** para fondos opacos y soporte de transparencia — el **blanco se borda**, lo transparente no.
- **Formatos de patrón:** PNG, JPG, WebP, BMP, TGA, TIFF. La imagen se empaqueta dentro del `.blend`.
- **Resultado portable:** el cojín es una pila de tres modificadores (Geometry Nodes → Cloth → Geometry Nodes), así que sigue funcionando en cualquier archivo sin el add-on.

## Requisitos

- **Blender 5.3** (probado en 5.3.0, Windows).

## Instalación

- **Como add-on:** *Editar → Preferencias → Complementos → Instalar desde disco* y elegir `cojin_punto_cruz.py`. Actívalo en la lista si no se activa solo.
- **Sin instalar:** abre `cojin_punto_cruz.py` en el Editor de texto de Blender y pulsa *Ejecutar script*. El panel queda disponible hasta que cierres Blender.

## Uso

1. En la Vista 3D, abre la barra lateral (**N**) y entra en la pestaña **"Cojín"**.
2. Pulsa **Cargar patrón** y elige la imagen del patrón.
3. Ajusta **ancho, alto y grosor** en cm, el **radio de la costura** y el **calibre de lana**.
4. Elige los colores de **esterilla** y **funda**.
5. Activa **Frente abultado** y **Simular física (Cloth)** + **Mullido** si quieres un cojín blando y con relleno.
6. Pulsa **Crear cojín**. Aparece en el cursor 3D, de pie y mirando al frente.
7. Para simular: reproduce la línea de tiempo y luego pulsa **Congelar pose** para hornear el resultado y aligerar la escena.

El panel muestra el **tamaño de puntada** resultante en cm/mm. El mínimo es **3 mm (0,3 cm)**; por debajo, el botón *Crear* se desactiva y el panel sugiere usar menos píxeles o un cojín más grande.

## Preparar el patrón

- Es una imagen (PNG, JPG, WebP…) donde **cada píxel es una puntada**.
- Los **píxeles transparentes** no se bordan; el **blanco sí se borda**.
- Si el patrón tiene un fondo de color sólido, activa **Ignorar fondo** y elige ese color.
- El panel muestra el **tamaño ideal del patrón** para el calibre elegido — úsalo como guía.

## Cómo funciona (arquitectura)

Todo el add-on vive en un solo archivo Python. Al crear un cojín se añaden tres modificadores a un objeto de malla:

1. **Cojín Base** — *Geometry Nodes*: construye el cuerpo cerrado del cojín (frente + dorso), la silueta acolchada, la costura del borde y los materiales.
2. **Física Tela** — *Cloth*: simulación de cuerpo blando con resortes internos y presión (el relleno). Se activa/desactiva desde el panel.
3. **Cojín Bordado** — *Geometry Nodes*: lee la malla deformada, instancia una cruz por celda y dibuja el cordón del borde.

Todo es procedural (sin archivos de textura externos) y queda guardado en el `.blend`, así que el cojín se mantiene autónomo.

## Estructura del proyecto

| Ruta | Qué es |
|---|---|
| `cojin_punto_cruz.py` | El add-on (un solo archivo). |
| `pruebas/` | Comprobación automática y renders de prueba. |
| `patrones/` | Imágenes de patrón de ejemplo/referencia. |
| `docs/` | Notas de diseño y plan de implementación. |
| `LICENSE` | GPL-2.0-or-later. |

## Hoja de ruta

- Interfaz del panel en inglés (y bilingüe).
- Conversor de foto → patrón en cuadrícula.
- Más presets de esterilla y costura.
- Variante lista para exportar (mapas horneados).

## Contribuir

Las incidencias y los pull requests son bienvenidos. Es un proyecto de portafolio personal que se va haciendo más universal paso a paso.

## Licencia

Publicado bajo la **GNU General Public License v2.0 o posterior (GPL-2.0-or-later)**.
Ver [`LICENSE`](LICENSE). Como el API de Python de Blender es GPL, un add-on distribuido que lo usa debe ser compatible con GPL.

Repositorio: <https://github.com/ismaelpalmat/cr_stitch>
