# Cojín de punto cruz — Plan de implementación

> **Para quien lo ejecute (agente):** SUB-SKILL REQUERIDA: usa superpowers:subagent-driven-development (recomendado) o superpowers:executing-plans para implementar este plan tarea por tarea. Los pasos usan casillas `- [ ]`.

**Objetivo:** Un add-on de Blender 5.3 con un panel que crea cojines de punto cruz a medida, con bordado en lana, costura de borde y física de tela con presión interna.

**Arquitectura:** Un solo archivo `cojin_punto_cruz.py`. Cada cojín tiene una pila de 3 modificadores nativos:
1. `Cojín Base` (Geometry Nodes): funda cerrada (frente Aida + dorso) con forma inflada, borde pellizcado y atributos UV/tela.
2. `Física Tela` (Cloth con Pressure y Self-Collision): simula la deformación física del cojín al caer o apoyarse.
3. `Cojín Bordado` (Geometry Nodes): instancia las puntadas de lana sobre las caras del frente deformado (alineadas a normal + tangente UV) y barre el cordón de costura sobre el perímetro deformado.

**Tecnología:** Blender 5.3.0 (`bpy`), Geometry Nodes, Cloth Physics y shader nodes. Sin dependencias externas.

**Diseño:** `docs/2026-12-05-cojin-punto-cruz-design.md`

## Restricciones globales

- Blender: `C:\Program Files (x86)\Steam\steamapps\common\Blender\blender.exe` (5.3.0). Pruebas: `& '<blender>' -b --factory-startup --python-exit-code 1 --python <script>`.
- Todo el add-on vive en `cojin_punto_cruz.py`. Interfaz en español.
- Las puntadas son instancias; nunca se realiza la geometría.
- Escala física: celda de puntada mínima de **5 mm** (`0.005 m`). Calibre de lana de **~2,5 mm** (50% de la celda base de 5 mm).
- Unidades: metros dentro de los modificadores; centímetros/milímetros en el panel según corresponda.
- Colores en lineal. Hueso = `(0.85, 0.77, 0.60, 1.0)`.
- Repositorio git: rama `main`, remoto `origin` = `https://github.com/ismaelpalmat/cr_stitch.git`. Cada tarea termina con un commit.

### API de Blender 5.3 comprobada

- Entradas de modificador Geometry Nodes: `getattr(mod.properties.inputs, identificador).value = valor` (usando `item.identifier` de `grupo.interface.items_tree`).
- Nodos de geometría y sockets: `GeometryNodeMeshGrid`, `GeometryNodeSetPosition`, `GeometryNodeStoreNamedAttribute`, `GeometryNodeInputNamedAttribute`, `GeometryNodeInputPosition`, `GeometryNodeInputNormal`, `GeometryNodeMeshToPoints` (`mode='FACES'`), `GeometryNodeInstanceOnPoints`, `GeometryNodeCurvePrimitiveLine`, `GeometryNodeResampleCurve` (`Mode='Count'`), `GeometryNodeSplineParameter`, `GeometryNodeCurvePrimitiveCircle`, `GeometryNodeCurveToMesh`, `GeometryNodeTransform`, `GeometryNodeJoinGeometry`, `GeometryNodeFlipFaces`, `GeometryNodeMergeByDistance`, `GeometryNodeSetShadeSmooth`, `GeometryNodeInputMeshEdgeAngle`, `GeometryNodeSetMaterial`, `GeometryNodeImageTexture` (`interpolation='Closest'`, `extension='CLIP'`), `GeometryNodeSeparateGeometry` (`domain='EDGE'` o `'FACE'`), `GeometryNodeMeshToCurve`, `GeometryNodeCornersOfFace`, `GeometryNodeVertexOfCorner`, `GeometryNodeEvaluateAtIndex`, `FunctionNodeCompare`, `FunctionNodeBooleanMath`, `FunctionNodeRandomValue` (FLOAT), `FunctionNodeAlignRotationToVector`, `FunctionNodeRotateRotation`, `FunctionNodeAxisAngleToRotation`, `ShaderNodeMath`, `ShaderNodeVectorMath`, `ShaderNodeCombineXYZ`, `ShaderNodeSeparateXYZ`.
- Los nodos con entradas de menú (`Mode`) no tienen propiedad `mode`.
- Nodos de material: `ShaderNodeBsdfPrincipled` (Base Color, Roughness, Normal, Sheen Weight), `ShaderNodeAttribute` (`attribute_type` GEOMETRY o INSTANCER), `ShaderNodeObjectInfo`, `ShaderNodeBump`, `ShaderNodeMapRange`, `ShaderNodeTexNoise`, `ShaderNodeOutputMaterial`.

## Foco de revisión

1. Margen mayor que el cojín: la malla base no debe romperse ni producir NaN. → Tarea 1.
2. Malla base cerrada y simétrica: frente y dorso soldados en el borde para que *Cloth Pressure* funcione sin explotar. → Tarea 1.
3. Costura del borde y alineación por tangente: al simular caída/deformación en *Cloth*, las puntadas acompañan las arrugas sin girar respecto a los agujeros de la Aida, y el cordón de costura sigue el perímetro. → Tarea 2.
4. Validación de 5 mm, panel completo y empaquetado de imagen en el `.blend`. → Tarea 3.

---

### Task 1: Cojín base cerrado, telas y modificador Cloth

**Archivos:**
- Crear: `cojin_punto_cruz.py`
- Crear: `pruebas/comprobar.py`

**Interfaces que produce:**

```python
GRUPO_BASE = "Cojín base"
GRUPO_BORDADO = "Cojín bordado"
OBJETO = "Cojín punto cruz"
PUNTADA_MIN_MM = 5.0
ATTR_UV = "uv_puntada"
ATTR_FRENTE = "es_frente"
ATTR_TELA = "color_tela"
ATTR_HILO = "color_hilo"

def obtener_grupo_base() -> bpy.types.NodeTree
def obtener_grupo_bordado() -> bpy.types.NodeTree
def obtener_materiales() -> dict                   # claves "hilo", "aida", "funda"
def crear_cojin(context) -> bpy.types.Object
class CojinAjustes(bpy.types.PropertyGroup)        # ancho, alto, grosor, margen (cm); grosor_costura (mm);
                                                   # imagen; color_aida, color_funda, color_fondo;
                                                   # ignorar_fondo; usar_fisica
class COJIN_OT_crear(bpy.types.Operator)           # bl_idname = "cojin.crear"
class COJIN_PT_panel(bpy.types.Panel)              # bl_category = "Cojín"
def register() -> None
def unregister() -> None