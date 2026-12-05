# Cojín de punto cruz — Plan de implementación

> **Para quien lo ejecute (agente):** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development (recomendado) o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas `- [ ]`.

**Objetivo:** Un add-on de Blender 5.3 con un panel que crea cojines de punto cruz a medida, con el bordado ya puesto, a partir de una imagen de patrón.

**Arquitectura:** Un solo archivo `cojin_punto_cruz.py`. El cojín es un objeto de malla con un modificador de Geometry Nodes que construye el frente de Aida, el dorso de funda y las puntadas instanciadas, todo en vivo desde las entradas del modificador. El add-on solo crea el grupo de nodos y los materiales, crea el objeto y rellena esas entradas.

**Tecnología:** Blender 5.3.0 (`bpy`), Geometry Nodes y shader nodes. Sin dependencias externas.

**Diseño:** `docs/2026-12-05-cojin-punto-cruz-design.md`

## Restricciones globales

- Blender: `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe` (5.3.0). Las pruebas se ejecutan con `& '<blender>' -b --factory-startup --python-exit-code 1 --python <script>`. `--factory-startup` hace falta porque la instalación del usuario tiene una extensión (ucupaint) que interfiere en segundo plano.
- Todo el add-on vive en `cojin_punto_cruz.py`. Los textos de la interfaz van en español.
- Las puntadas son instancias; nunca se realiza la geometría.
- Unidades: metros dentro del modificador; centímetros en el panel.
- Los colores se guardan en lineal. Hueso = (0.85, 0.77, 0.60, 1.0).
- Repositorio git: `cojin_punto_cruz`, rama `main`, remoto `origin` = https://github.com/ismaelpalmat/cr_stitch.git. Cada tarea termina con un commit.

### API de Blender 5.3 comprobada

- Las entradas del modificador se fijan con `getattr(mod.properties.inputs, identificador).value = valor`. `mod["Socket_1"]` ya no existe.
- Los identificadores de las entradas salen de `grupo.interface.items_tree` (`item.identifier`, `item.in_out == 'INPUT'`).
- Nodos de geometría y sockets: `GeometryNodeMeshGrid` (Size X, Size Y, Vertices X, Vertices Y), `GeometryNodeSetPosition` (Geometry, Selection, Position, Offset), `GeometryNodeStoreNamedAttribute` (propiedades `data_type`, `domain`; entradas Geometry, Selection, Name, Value), `GeometryNodeInputNamedAttribute`, `GeometryNodeInputPosition`, `GeometryNodeInputNormal`, `GeometryNodeMeshToPoints` (`mode='FACES'`), `GeometryNodeInstanceOnPoints` (Points, Selection, Instance, Rotation, Scale), `GeometryNodeCurvePrimitiveLine` (Start, End), `GeometryNodeResampleCurve` (entrada de menú Mode: `'Count'`; Count), `GeometryNodeSplineParameter` (salida Factor), `GeometryNodeCurvePrimitiveCircle` (Resolution, Radius), `GeometryNodeCurveToMesh` (Curve, Profile Curve, Fill Caps), `GeometryNodeTransform` (Translation, Rotation, Scale), `GeometryNodeJoinGeometry`, `GeometryNodeFlipFaces`, `GeometryNodeMergeByDistance` (Distance), `GeometryNodeSetShadeSmooth` (`domain` FACE o EDGE; Shade Smooth), `GeometryNodeInputMeshEdgeAngle` (Unsigned Angle), `GeometryNodeSetMaterial`, `GeometryNodeImageTexture` (Image, Vector; `interpolation='Closest'`, `extension='CLIP'`; salidas Color, Alpha), `FunctionNodeCompare` (`data_type`, `operation`), `FunctionNodeBooleanMath`, `FunctionNodeRandomValue` (FLOAT: Min, Max, ID, Seed; ya no tiene tipo color), `FunctionNodeAlignRotationToVector` (`axis='Z'`; Vector), `FunctionNodeRotateRotation` (`rotation_space='LOCAL'`; Rotate By), `FunctionNodeAxisAngleToRotation` (Axis, Angle), `ShaderNodeMath` (`operation`), `ShaderNodeVectorMath`, `ShaderNodeCombineXYZ`, `ShaderNodeSeparateXYZ`.
- Los nodos con entradas de menú (`Mode`) no tienen propiedad `mode`.
- Nodos de material: `ShaderNodeBsdfPrincipled` (Base Color, Roughness, Normal, Sheen Weight), `ShaderNodeAttribute` (`attribute_type` GEOMETRY o INSTANCER; salidas Color, Vector), `ShaderNodeObjectInfo` (Random), `ShaderNodeBump` (Strength, Distance, Height), `ShaderNodeMapRange` (`interpolation_type='SMOOTHSTEP'`), `ShaderNodeTexNoise`, `ShaderNodeOutputMaterial`.
- Los valores de atributos se leen con `d.value` (FLOAT), `d.vector` (FLOAT_VECTOR) o `d.color` (FLOAT_COLOR).
- El nodo Image Texture sin imagen devuelve color (0,0,0,0) y alfa 0.
- Los colores por instancia (atributo de tipo INSTANCER) se ven igual en Cycles y en EEVEE.

## Foco de revisión

1. Margen mayor que el cojín: el cojín no debe romperse. → Tarea 1, paso 1.
2. Precisión en el borde: el borde queda en y = 0, sin NaN. → Tarea 1, paso 1.
3. Patrón sin transparencia con fondo de color: "Ignorar fondo" debe quitar esas puntadas. → Tarea 2, paso 1.
4. Orientación: el patrón derecho, la fila de arriba arriba y el frente hacia −Y. → Tarea 2, paso 1.
5. La imagen del patrón se empaqueta en el .blend: el cojín no depende del archivo en disco. → Tarea 3, paso 1.

---

### Tarea 1: Cojín sin bordar (geometría, telas y operador mínimo)

**Archivos:**
- Crear: `cojin_punto_cruz.py`
- Crear: `pruebas/comprobar.py`

**Interfaces que produce:**

```python
GRUPO = "Cojín punto cruz"      # nombre del grupo de nodos
OBJETO = "Cojín punto cruz"     # nombre del objeto creado
ATTR_UV = "uv_puntada"
ATTR_TELA = "color_tela"
ATTR_HILO = "color_hilo"
ATTR_NORMAL = "normal_cara"

def obtener_grupo() -> bpy.types.NodeTree          # lo crea si no existe
def obtener_materiales() -> dict                   # claves "hilo", "aida", "funda"
def crear_cojin(context) -> bpy.types.Object       # ValueError si no hay imagen válida
class CojinAjustes(bpy.types.PropertyGroup         # ancho, alto, grosor, margen (cm); imagen;
                                                   # color_aida, color_funda, color_fondo; ignorar_fondo
class COJIN_OT_crear(bpy.types.Operator            # bl_idname = "cojin.crear"
class COJIN_PT_panel(bpy.types.Panel               # bl_category = "Cojín"
def register() -> None
def unregister() -> None
```

Entradas del grupo de nodos (nombre exacto, tipo, valor por defecto, mínimo):

| Nombre | Tipo | Por defecto | Mínimo |
|---|---|---|---|
| Ancho | Float, subtipo DISTANCE | 0.45 | 0.05 |
| Alto | Float, DISTANCE | 0.45 | 0.05 |
| Grosor | Float, DISTANCE | 0.12 | 0.02 |
| Margen | Float, DISTANCE | 0.015 | 0.0 |
| Puntadas ancho | Int | 100 | 1 |
| Puntadas alto | Int | 100 | 1 |
| Patrón | Image | — | — |
| Color Aida | Color | hueso | — |
| Color funda | Color | hueso | — |
| Ignorar fondo | Bool | False | — |
| Color de fondo | Color | (1, 1, 1, 1) | — |
| Semilla | Int | 0 | 0 |

Materiales: `obtener_materiales()` devuelve los materiales llamados "Hilo punto cruz", "Tela Aida" y "Tela funda" (los crea si no existen).

**Pasos:**

- [ ] **Paso 1: Escribir la comprobación que falla (parte 1) en `pruebas/comprobar.py`**

  - `patron_prueba(w, h)` devuelve la lista de píxeles opacos `(i, j, r, g, b)`, con `j` contado desde abajo: un círculo relleno arriba a la izquierda en teal (0.10, 0.42, 0.45), un rectángulo relleno abajo a la derecha en mostaza (0.80, 0.55, 0.10), una franja diagonal de abajo a la izquierda a arriba a la derecha en azul oscuro (0.05, 0.20, 0.30), y el resto transparente.
  - El script añade la carpeta del proyecto a `sys.path`, importa `cojin_punto_cruz`, llama a `register()`, genera el patrón de 200 × 150 y lo guarda en `pruebas/patron_prueba.png` con `bpy.data.images.new(..., alpha=True)`, `pixels` (w·h·4 valores, fila a fila desde abajo) y `save()`; después lo carga con `bpy.data.images.load`.
  - Rellena `scene.cojin_punto_cruz` (ancho 45, alto 45, grosor 12, margen 1.5, imagen) y llama a `bpy.ops.cojin.crear()`. El cojín creado es `context.view_layer.objects.active`.
  - Las comprobaciones van bajo `if __name__ == "__main__":`, para que otros scripts puedan importar `patron_prueba` sin ejecutarlas.
  - Aserciones (con `assert`; si algo falla, el script termina con error y Blender devuelve código distinto de cero):
    - el objeto activo se llama `OBJETO` y tiene un modificador `NODES`;
    - la caja envolvente de `ob.evaluated_get(depsgraph).data` mide x = 0.45 ± 0.001, y = 0.12 ± 0.001, z = 0.45 ± 0.001;
    - los vértices con |x| > 0.2249 o |z| > 0.2249 tienen |y| < 1e-5, y ningún vértice tiene NaN;
    - la malla tiene los atributos `ATTR_UV` y `ATTR_TELA`, y dos materiales: "Tela Aida" y "Tela funda";
    - con Ancho = 0.10 m y Margen = 0.50 m en el modificador, la malla evalúa sin NaN.
  - Al final imprime `OK`.

- [ ] **Paso 2: Ejecutar la comprobación y ver que falla**

  Ejecutar: `& 'C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe' -b --factory-startup --python-exit-code 1 --python pruebas\comprobar.py`
  Se espera: error `ModuleNotFoundError: No module named 'cojin_punto_cruz'`.

- [ ] **Paso 3: Implementar `cojin_punto_cruz.py` sin puntadas**

  `obtener_grupo()` crea el grupo con las entradas de la tabla y este árbol, en unidades de celda:

  ```
  W  = Puntadas ancho;  H = Puntadas alto
  s  = max(min((Ancho − 2·Margen)/W, (Alto − 2·Margen)/H), 0.0005)
  mx = round((Ancho/s − W)/2);  my = round((Alto/s − H)/2)
  kx = Ancho/(W + 2·mx);  ky = Alto/(H + 2·my)
  ```

  - Grid: Size X = W + 2·mx, Size Y = H + 2·my, Vertices X = W + 2·mx + 1, Vertices Y = H + 2·my + 1. Posición (x, y) en celdas, z = 0.
  - Store Named Attribute `ATTR_UV` (POINT, FLOAT_VECTOR) = (x + W/2, y + H/2, 0).
  - Set Position: X = x·kx, Y = y·ky, Z = (Grosor/2)·P(U)·P(V), con U = x·kx/(Ancho/2), V = y·ky/(Alto/2) y P(t) = max(1 − |t|³, 0)^(1/3).
  - Store Named Attribute `ATTR_TELA` (FACE, FLOAT_COLOR) = Color Aida.
  - Store Named Attribute `ATTR_NORMAL` (FACE, FLOAT_VECTOR) = Normal.
  - Frente: Set Material con el material "aida".
  - Dorso: copia del frente después del Set Position → Transform Geometry Scale (1, 1, −1) → Flip Faces → Store Named Attribute `ATTR_TELA` (FACE) = Color funda → Set Material con "funda".
  - Join (frente, dorso) → Merge by Distance (0.0001) → Set Shade Smooth (FACE, Shade Smooth True) → Set Shade Smooth (EDGE, Shade Smooth = Edge Angle < 1.0) → Transform Geometry Rotation X = 90° → Group Output. Con esa rotación el frente queda hacia −Y y la altura hacia +Z.

  Materiales:
  - "Tela Aida": Attribute (GEOMETRY) `ATTR_UV` → Separate XYZ → u, v. du = |fract(u + 0.5) − 0.5|, dv = |fract(v + 0.5) − 0.5|, d = sqrt(du² + dv²). hole = Map Range (d de 0.06 a 0.16 → de 0 a 1, SMOOTHSTEP). weave = max(0.5 − 0.5·cos(2πu), 0.5 − 0.5·cos(2πv)). height = 0.6·weave + 0.4·hole → Bump (Strength 0.6, Distance 0.0004) → Normal. Base Color = Attribute (GEOMETRY) `ATTR_TELA` × (0.45 + 0.55·hole). Roughness 0.85, Sheen Weight 0.3.
  - "Tela funda": Base Color = Attribute (GEOMETRY) `ATTR_TELA`, Roughness 0.85, Sheen Weight 0.3, Bump con Noise (Scale 900, Strength 0.15).
  - "Hilo punto cruz": se crea con un Principled BSDF vacío; se completa en la Tarea 2.

  `crear_cojin(context)`: obtiene grupo y materiales, crea la malla y el objeto `OBJETO` en `context.scene.cursor.location`, añade el modificador `NODES` con el grupo y rellena las entradas desde `context.scene.cojin_punto_cruz` (cm → m). Deja el objeto activo y seleccionado. El operador llama a `crear_cojin`. `register()` registra las clases y `bpy.types.Scene.cojin_punto_cruz`. El panel solo muestra su título en esta tarea.

- [ ] **Paso 4: Ejecutar la comprobación y ver que pasa**

  Mismo comando del paso 2. Se espera: `OK` y código de salida 0.

- [ ] **Paso 5: Commit**

  `git add -A; git commit -m "feat: cojín sin bordar (geometría, telas y operador)"`

---

### Tarea 2: Puntadas

**Archivos:**
- Modificar: `cojin_punto_cruz.py`
- Modificar: `pruebas/comprobar.py`

**Interfaces:**
- Usa: `obtener_grupo()`, `obtener_materiales()`, `ATTR_NORMAL`, `ATTR_HILO`, las entradas del grupo.
- Produce: la rama de puntadas del árbol y el material "Hilo punto cruz" completo.

**Pasos:**

- [ ] **Paso 1: Añadir las comprobaciones que fallan (parte 2) a `pruebas/comprobar.py`**

  - Contar las instancias: recorrer `depsgraph.object_instances`, contar las que tienen `is_instance` y `parent.original` es el cojín. Debe ser igual al número de píxeles opacos del patrón.
  - Posiciones: para cada píxel opaco (i, j), la posición esperada es x = (i + 0.5 − W/2)·kx, z = (j + 0.5 − H/2)·ky, y = −(Grosor/2)·P(U)·P(V), con U = x/(Ancho/2), V = z/(Alto/2), y kx, ky, mx, my, s calculados en Python con las mismas fórmulas de la Tarea 1. Con un `mathutils.kdtree.KDTree` de posiciones esperadas, cada instancia debe tener la esperada más cercana a menos de 0.5 mm.
  - Ignorar fondo: un patrón de 20 × 20 con fondo blanco opaco (1, 1, 1, 1) y un cuadro central de 6 × 6 en teal, guardado en `pruebas/patron_fondo.png` y cargado. Sin activar "Ignorar fondo" debe haber 400 instancias; activándolo con "Color de fondo" blanco debe haber 36. El cojín de esta prueba es el objeto activo.
  - El material "Hilo punto cruz" está en la malla de las instancias.

- [ ] **Paso 2: Ejecutar la comprobación y ver que falla**

  Mismo comando. Se espera: aserción fallida en el recuento de instancias (0 instancias).

- [ ] **Paso 3: Implementar las puntadas en `cojin_punto_cruz.py`**

  Geometría de la cruz, en unidades de celda (celda de −0.5 a 0.5, z = normal):
  - Pata inferior "/": Curve Line de (−0.5, −0.5, 0) a (0.5, 0.5, 0) → Resample Curve (Mode 'Count', Count 7) → Store Named Attribute "z_arco" (POINT, FLOAT) = 0.10 − 0.16·(2t − 1)², con t = Spline Parameter Factor → Curve to Mesh (Profile Curve: Curve Circle Resolution 8, Radius 0.2; Fill Caps True) → Transform Geometry Scale (1, 1, 0.6) → Set Position con Offset Z = "z_arco".
  - Pata superior "\": igual, de (−0.5, 0.5, 0) a (0.5, −0.5, 0), con "z_arco" = 0.30 − 0.34·(2t − 1)².
  - Join de las dos patas → Set Shade Smooth (FACE) → Set Material con "hilo".

  Instanciado, sobre el frente antes de unirlo con el dorso:
  - Mesh to Points (FACES) del frente. Los puntos heredan `ATTR_NORMAL`. Con la posición del punto en metros: u = x/kx + W/2, v = y/ky + H/2.
  - Image Texture (Image = entrada "Patrón", Vector = (u/W, v/H, 0), interpolation 'Closest', extension 'CLIP').
  - Store Named Attribute `ATTR_HILO` (POINT, FLOAT_COLOR) = Color de la imagen, en los puntos y antes de instanciar, para que pase a las instancias.
  - Selección: (0 ≤ u ≤ Puntadas ancho) AND (0 ≤ v ≤ Puntadas alto) AND (Alpha > 0.5) AND NOT (Ignorar fondo AND distancia(Color, Color de fondo) < 0.05).
  - Rotation = Align Rotation to Vector (axis Z, Vector = `ATTR_NORMAL`) → Rotate Rotation (LOCAL) con Axis Angle to Rotation (Axis Z, Angle = Random Value FLOAT entre −0.09 y 0.09, Seed = Semilla).
  - Scale = (kx, ky, (kx + ky)/2) × Random Value FLOAT entre 0.95 y 1.05 (Seed = Semilla + 1).
  - Instance on Points (Points, Selection, Instance = cruz, Rotation, Scale). Las instancias se unen con la malla del cojín antes del Transform Geometry final.

  Material "Hilo punto cruz": Attribute (INSTANCER) `ATTR_HILO` → Vector Math SCALE con Scale = 0.9 + 0.2·Object Info.Random → Base Color. Roughness 0.65, Sheen Weight 0.4.

- [ ] **Paso 4: Ejecutar la comprobación y ver que pasa**

  Mismo comando. Se espera: `OK`.

- [ ] **Paso 5: Commit**

  `git add -A; git commit -m "feat: puntadas de punto cruz"`

---

### Tarea 3: Panel, validación y empaquetado de la imagen

**Archivos:**
- Modificar: `cojin_punto_cruz.py`
- Modificar: `pruebas/comprobar.py`

**Interfaces:**
- Produce: `tamano_puntada_mm(ancho_cm, alto_cm, margen_cm, w, h) -> float`, el dibujo del panel y la validación del operador.

**Pasos:**

- [ ] **Paso 1: Añadir las comprobaciones que fallan (parte 3) a `pruebas/comprobar.py`**

  - Sin imagen: con `scene.cojin_punto_cruz.imagen = None`, `bpy.ops.cojin.crear()` devuelve `{'CANCELLED'}` y no aparece ningún objeto nuevo.
  - Con imagen: las entradas del modificador coinciden con los ajustes del panel (Ancho 0.45, Alto 0.45, Grosor 0.12, Margen 0.015, Puntadas ancho 200, Puntadas alto 150, Patrón = la imagen, Color Aida = color_aida, Color funda = color_funda).
  - La imagen del patrón está empaquetada: `imagen.packed_file is not None`.
  - `tamano_puntada_mm(45, 45, 1.5, 200, 150)` vale 2.1 ± 0.01.

- [ ] **Paso 2: Ejecutar la comprobación y ver que falla**

  Mismo comando. Se espera: aserción fallida en la parte 3.

- [ ] **Paso 3: Implementar el panel y la validación en `cojin_punto_cruz.py`**

  - El panel dibuja los campos de `scene.cojin_punto_cruz`, una línea "Puntada: X,X mm (patrón de W × H)" y el botón "Crear cojín" (`operator("cojin.crear", icon='ADD')`). Si no hay imagen, la línea no se muestra.
  - `tamano_puntada_mm` = 1000 · max(min((ancho − 2·margen)/w, (alto − 2·margen)/h), 0.05).
  - `crear_cojin` lanza `ValueError` si no hay imagen o si la imagen no tiene tamaño; el operador lo captura, hace `self.report({'ERROR'}, ...)` y devuelve `{'CANCELLED'}`.
  - `crear_cojin` empaqueta la imagen (`imagen.pack()`) si no lo está, y fija las entradas del modificador con `getattr(mod.properties.inputs, item.identifier).value`.

- [ ] **Paso 4: Ejecutar la comprobación y ver que pasa**

  Mismo comando. Se espera: `OK`.

- [ ] **Paso 5: Commit**

  `git add -A; git commit -m "feat: panel, validación y empaquetado del patrón"`

---

### Tarea 4: Verificación visual, prueba de carga y LEEME

**Archivos:**
- Crear: `pruebas/render_prueba.py`
- Modificar: `README.md`
- Modificar: `cojin_punto_cruz.py` solo si el render muestra problemas

**Interfaces:**
- Usa: `patron_prueba` de `pruebas/comprobar.py` y el add-on completo.

**Pasos:**

- [ ] **Paso 1: Escribir `pruebas/render_prueba.py`**

  Crea el cojín con el patrón de 200 × 150 sobre 45 × 45 cm (puntada de 2,1 mm), pone una cámara a unos 25 cm del frente, una luz de área y un sol, y renderiza con Cycles a 64 muestras en 1200 × 900. Guarda `pruebas/render_prueba.png`.

- [ ] **Paso 2: Renderizar y comparar con la foto real**

  Ejecutar el script y mirar `pruebas/render_prueba.png` junto a `patrones/FATIMA_.png`. Comprobar: cruces con volumen, pata de arriba siempre en el mismo sentido, agujeritos de la Aida alineados con las cruces, forma de almohada, y colores del patrón en su sitio. Si algo no cuadra, ajustar en `cojin_punto_cruz.py` las constantes implicadas (radios y arcos de las patas, tamaño de los agujeritos, fuerza del relieve, exponente de la panza) y volver a renderizar.

- [ ] **Paso 3: Prueba de carga**

  Con un patrón de 250 × 250 todo opaco sobre 45 × 45 cm: crear el cojín y evaluarlo debe tardar menos de 10 s, y el .blend guardado en la carpeta temporal debe ocupar menos de 2 MB. Borrar el .blend temporal.

- [ ] **Paso 4: Ampliar `README.md` con la instalación y el uso**

  Reemplazar la sección "Cómo se usa" por: cómo instalar (Preferencias → Add-ons → Instalar desde disco → `cojin_punto_cruz.py`, o abrirlo en el editor de texto y ejecutarlo), cómo usar el panel, cómo preparar el patrón (PNG, un píxel por puntada, fondo transparente o color a ignorar) y dos advertencias: si cambias la imagen desde el modificador, actualiza "Puntadas ancho" y "Puntadas alto"; si cambias el PNG en disco, recarga la imagen o crea el cojín de nuevo.

- [ ] **Paso 5: Ejecutar la comprobación completa por última vez**

  Mismo comando de siempre. Se espera: `OK`.

- [ ] **Paso 6: Commit**

  `git add -A; git commit -m "docs: instalación y uso en el README"`

- [ ] **Paso 7: Entregar al usuario**

  Darle la ruta del add-on y pedirle que lo instale en su Blender y cree un cojín desde el panel, porque la interfaz no se puede probar en segundo plano.
