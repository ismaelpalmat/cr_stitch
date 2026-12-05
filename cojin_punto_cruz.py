"""Cojín punto cruz: add-on para Blender 5.3.

Genera cojines bordados en punto cruz, a medida, a partir de una imagen de patrón
en la que cada píxel es una puntada.
"""
import math

import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty, PointerProperty
from bpy.types import Image, Operator, Panel, PropertyGroup

bl_info = {
    "name": "Cojín punto cruz",
    "author": "Ismael Palma",
    "version": (1, 0, 0),
    "blender": (5, 3, 0),
    "location": "Vista 3D > Barra lateral > Cojín",
    "description": "Genera cojines de punto cruz a medida a partir de una imagen de patrón",
    "category": "Add Mesh",
}

GRUPO = "Cojín punto cruz"
OBJETO = "Cojín punto cruz"
ATTR_UV = "uv_puntada"
ATTR_TELA = "color_tela"
ATTR_HILO = "color_hilo"
ATTR_NORMAL = "normal_cara"

HUESO = (0.85, 0.77, 0.60, 1.0)


def _valor(sockets, nombre):
    """Primer socket habilitado con ese nombre (los nodos polimórficos repiten nombres)."""
    return next(s for s in sockets if s.name == nombre and s.enabled)


def _m(arbol, op, a, b=None, c=None):
    """Nodo Math; devuelve su salida. a, b y c son números o sockets."""
    n = arbol.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b, c)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            arbol.links.new(x, n.inputs[i])
    return n.outputs[0]


def _atributo(arbol, geo, dominio, tipo, nombre, valor):
    n = arbol.nodes.new("GeometryNodeStoreNamedAttribute")
    n.domain = dominio
    n.data_type = tipo
    n.inputs["Name"].default_value = nombre
    arbol.links.new(geo, n.inputs["Geometry"])
    arbol.links.new(valor, _valor(n.inputs, "Value"))
    return n.outputs[0]


def _set_material(arbol, geo, mat):
    n = arbol.nodes.new("GeometryNodeSetMaterial")
    n.inputs["Material"].default_value = mat
    arbol.links.new(geo, n.inputs["Geometry"])
    return n.outputs[0]


def _crear_material(nombre, construir):
    mat = bpy.data.materials.get(nombre)
    if mat is None:
        mat = bpy.data.materials.new(nombre)
        if mat.node_tree is None:
            mat.use_nodes = True
        construir(mat.node_tree)
    return mat


def _base_material(arbol):
    """Principled BSDF conectado a la salida; devuelve el BSDF."""
    arbol.nodes.clear()
    salida = arbol.nodes.new("ShaderNodeOutputMaterial")
    bsdf = arbol.nodes.new("ShaderNodeBsdfPrincipled")
    arbol.links.new(bsdf.outputs["BSDF"], salida.inputs["Surface"])
    return bsdf


def _atributo_material(arbol, nombre, tipo):
    n = arbol.nodes.new("ShaderNodeAttribute")
    n.attribute_type = tipo
    n.attribute_name = nombre
    return n


def _nodos_aida(arbol):
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.3
    sep = arbol.nodes.new("ShaderNodeSeparateXYZ")
    arbol.links.new(_atributo_material(arbol, ATTR_UV, 'GEOMETRY').outputs["Vector"], sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    du = _m(arbol, 'ABSOLUTE', _m(arbol, 'SUBTRACT', _m(arbol, 'FRACT', _m(arbol, 'ADD', u, 0.5)), 0.5))
    dv = _m(arbol, 'ABSOLUTE', _m(arbol, 'SUBTRACT', _m(arbol, 'FRACT', _m(arbol, 'ADD', v, 0.5)), 0.5))
    d = _m(arbol, 'SQRT', _m(arbol, 'ADD', _m(arbol, 'MULTIPLY', du, du), _m(arbol, 'MULTIPLY', dv, dv)))
    hole = arbol.nodes.new("ShaderNodeMapRange")
    hole.interpolation_type = 'SMOOTHSTEP'
    hole.inputs["From Min"].default_value = 0.06
    hole.inputs["From Max"].default_value = 0.16
    arbol.links.new(d, hole.inputs["Value"])
    weave = _m(arbol, 'MAXIMUM',
               _m(arbol, 'SUBTRACT', 0.5, _m(arbol, 'MULTIPLY', _m(arbol, 'COSINE', _m(arbol, 'MULTIPLY', u, 2 * math.pi)), 0.5)),
               _m(arbol, 'SUBTRACT', 0.5, _m(arbol, 'MULTIPLY', _m(arbol, 'COSINE', _m(arbol, 'MULTIPLY', v, 2 * math.pi)), 0.5)))
    height = _m(arbol, 'ADD', _m(arbol, 'MULTIPLY', weave, 0.6), _m(arbol, 'MULTIPLY', hole.outputs["Result"], 0.4))
    bump = arbol.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.0004
    arbol.links.new(height, bump.inputs["Height"])
    arbol.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    escala = arbol.nodes.new("ShaderNodeVectorMath")
    escala.operation = 'SCALE'
    arbol.links.new(_atributo_material(arbol, ATTR_TELA, 'GEOMETRY').outputs["Color"], escala.inputs[0])
    arbol.links.new(_m(arbol, 'ADD', 0.45, _m(arbol, 'MULTIPLY', hole.outputs["Result"], 0.55)), escala.inputs["Scale"])
    arbol.links.new(escala.outputs["Vector"], bsdf.inputs["Base Color"])


def _nodos_funda(arbol):
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.3
    arbol.links.new(_atributo_material(arbol, ATTR_TELA, 'GEOMETRY').outputs["Color"], bsdf.inputs["Base Color"])
    ruido = arbol.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 900
    bump = arbol.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    arbol.links.new(ruido.outputs["Factor"], bump.inputs["Height"])
    arbol.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def _nodos_hilo(arbol):
    _base_material(arbol)


def obtener_materiales():
    return {
        "hilo": _crear_material("Hilo punto cruz", _nodos_hilo),
        "aida": _crear_material("Tela Aida", _nodos_aida),
        "funda": _crear_material("Tela funda", _nodos_funda),
    }


def obtener_grupo():
    if GRUPO in bpy.data.node_groups:
        return bpy.data.node_groups[GRUPO]
    ng = bpy.data.node_groups.new(GRUPO, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    entradas = [
        ("Ancho", "NodeSocketFloat", 0.45, 0.05),
        ("Alto", "NodeSocketFloat", 0.45, 0.05),
        ("Grosor", "NodeSocketFloat", 0.12, 0.02),
        ("Margen", "NodeSocketFloat", 0.015, 0.0),
        ("Puntadas ancho", "NodeSocketInt", 100, 1),
        ("Puntadas alto", "NodeSocketInt", 100, 1),
        ("Patrón", "NodeSocketImage", None, None),
        ("Color Aida", "NodeSocketColor", HUESO, None),
        ("Color funda", "NodeSocketColor", HUESO, None),
        ("Ignorar fondo", "NodeSocketBool", False, None),
        ("Color de fondo", "NodeSocketColor", (1.0, 1.0, 1.0, 1.0), None),
        ("Semilla", "NodeSocketInt", 0, 0),
    ]
    for nombre, tipo, defecto, minimo in entradas:
        s = ng.interface.new_socket(name=nombre, in_out='INPUT', socket_type=tipo)
        if defecto is not None:
            s.default_value = defecto
        if minimo is not None:
            s.min_value = minimo
        if tipo == "NodeSocketFloat":
            s.subtype = 'DISTANCE'

    n, l = ng.nodes, ng.links
    e = n.new("NodeGroupInput").outputs
    salida = n.new("NodeGroupOutput")
    mats = obtener_materiales()
    ancho, alto, grosor, margen = e["Ancho"], e["Alto"], e["Grosor"], e["Margen"]
    W, H = e["Puntadas ancho"], e["Puntadas alto"]

    s = _m(ng, 'MAXIMUM', _m(ng, 'MINIMUM',
                              _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', ancho, _m(ng, 'MULTIPLY', margen, 2.0)), W),
                              _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', alto, _m(ng, 'MULTIPLY', margen, 2.0)), H)), 0.0005)
    mx = _m(ng, 'ROUND', _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', _m(ng, 'DIVIDE', ancho, s), W), 2.0))
    my = _m(ng, 'ROUND', _m(ng, 'DIVIDE', _m(ng, 'SUBTRACT', _m(ng, 'DIVIDE', alto, s), H), 2.0))
    celdas_x = _m(ng, 'ADD', W, _m(ng, 'MULTIPLY', mx, 2.0))
    celdas_y = _m(ng, 'ADD', H, _m(ng, 'MULTIPLY', my, 2.0))
    kx = _m(ng, 'DIVIDE', ancho, celdas_x)
    ky = _m(ng, 'DIVIDE', alto, celdas_y)

    grid = n.new("GeometryNodeMeshGrid")
    l.new(celdas_x, grid.inputs["Size X"])
    l.new(celdas_y, grid.inputs["Size Y"])
    l.new(_m(ng, 'ADD', celdas_x, 1.0), grid.inputs["Vertices X"])
    l.new(_m(ng, 'ADD', celdas_y, 1.0), grid.inputs["Vertices Y"])

    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(n.new("GeometryNodeInputPosition").outputs[0], sep.inputs[0])
    x, y = sep.outputs["X"], sep.outputs["Y"]
    uv = n.new("ShaderNodeCombineXYZ")
    l.new(_m(ng, 'ADD', x, _m(ng, 'MULTIPLY', W, 0.5)), uv.inputs["X"])
    l.new(_m(ng, 'ADD', y, _m(ng, 'MULTIPLY', H, 0.5)), uv.inputs["Y"])
    malla = _atributo(ng, grid.outputs["Mesh"], 'POINT', 'FLOAT_VECTOR', ATTR_UV, uv.outputs[0])

    def panza(t):
        return _m(ng, 'POWER', _m(ng, 'MAXIMUM', _m(ng, 'SUBTRACT', 1.0, _m(ng, 'POWER', _m(ng, 'ABSOLUTE', t), 3.0)), 0.0), 1.0 / 3.0)

    xm = _m(ng, 'MULTIPLY', x, kx)
    ym = _m(ng, 'MULTIPLY', y, ky)
    z = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', grosor, 0.5),
           _m(ng, 'MULTIPLY',
              panza(_m(ng, 'DIVIDE', xm, _m(ng, 'MULTIPLY', ancho, 0.5))),
              panza(_m(ng, 'DIVIDE', ym, _m(ng, 'MULTIPLY', alto, 0.5)))))
    pos = n.new("ShaderNodeCombineXYZ")
    l.new(xm, pos.inputs["X"])
    l.new(ym, pos.inputs["Y"])
    l.new(z, pos.inputs["Z"])
    setp = n.new("GeometryNodeSetPosition")
    l.new(malla, setp.inputs["Geometry"])
    l.new(pos.outputs[0], setp.inputs["Position"])

    frente = _atributo(ng, setp.outputs[0], 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color Aida"])
    frente = _atributo(ng, frente, 'FACE', 'FLOAT_VECTOR', ATTR_NORMAL, n.new("GeometryNodeInputNormal").outputs["Normal"])
    frente = _set_material(ng, frente, mats["aida"])

    espejo = n.new("GeometryNodeTransform")
    espejo.inputs["Scale"].default_value = (1.0, 1.0, -1.0)
    l.new(setp.outputs[0], espejo.inputs["Geometry"])
    girar_caras = n.new("GeometryNodeFlipFaces")
    l.new(espejo.outputs[0], girar_caras.inputs["Mesh"])
    dorso = _atributo(ng, girar_caras.outputs[0], 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color funda"])
    dorso = _set_material(ng, dorso, mats["funda"])

    union = n.new("GeometryNodeJoinGeometry")
    l.new(frente, union.inputs[0])
    l.new(dorso, union.inputs[0])
    soldar = n.new("GeometryNodeMergeByDistance")
    soldar.inputs["Distance"].default_value = 0.0001
    l.new(union.outputs[0], soldar.inputs["Geometry"])
    suave = n.new("GeometryNodeSetShadeSmooth")
    suave.domain = 'FACE'
    suave.inputs["Shade Smooth"].default_value = True
    l.new(soldar.outputs[0], suave.inputs["Mesh"])
    angulo = n.new("GeometryNodeInputMeshEdgeAngle")
    menor = n.new("FunctionNodeCompare")
    menor.data_type = 'FLOAT'
    menor.operation = 'LESS_THAN'
    l.new(angulo.outputs["Unsigned Angle"], _valor(menor.inputs, "A"))
    _valor(menor.inputs, "B").default_value = 1.0
    aristas = n.new("GeometryNodeSetShadeSmooth")
    aristas.domain = 'EDGE'
    l.new(suave.outputs[0], aristas.inputs["Mesh"])
    l.new(menor.outputs[0], aristas.inputs["Shade Smooth"])

    euler = n.new("FunctionNodeEulerToRotation")
    euler.inputs["Euler"].default_value = (math.pi / 2, 0.0, 0.0)
    girar = n.new("GeometryNodeTransform")
    l.new(aristas.outputs[0], girar.inputs["Geometry"])
    l.new(euler.outputs[0], girar.inputs["Rotation"])
    l.new(girar.outputs[0], salida.inputs[0])
    return ng


def crear_cojin(context):
    ajustes = context.scene.cojin_punto_cruz
    imagen = ajustes.imagen
    if imagen is None or imagen.size[0] == 0 or imagen.size[1] == 0:
        raise ValueError("Elige primero la imagen del patrón")
    grupo = obtener_grupo()
    ob = bpy.data.objects.new(OBJETO, bpy.data.meshes.new(OBJETO))
    ob.location = context.scene.cursor.location
    context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new(GRUPO, 'NODES')
    mod.node_group = grupo
    valores = {
        "Ancho": ajustes.ancho / 100,
        "Alto": ajustes.alto / 100,
        "Grosor": ajustes.grosor / 100,
        "Margen": ajustes.margen / 100,
        "Puntadas ancho": imagen.size[0],
        "Puntadas alto": imagen.size[1],
        "Patrón": imagen,
        "Color Aida": ajustes.color_aida,
        "Color funda": ajustes.color_funda,
        "Ignorar fondo": ajustes.ignorar_fondo,
        "Color de fondo": ajustes.color_fondo,
        "Semilla": 0,
    }
    for item in grupo.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name in valores:
            getattr(mod.properties.inputs, item.identifier).value = valores[item.name]
    for o in context.view_layer.objects:
        o.select_set(False)
    ob.select_set(True)
    context.view_layer.objects.active = ob
    return ob


class CojinAjustes(PropertyGroup):
    ancho: FloatProperty(name="Ancho (cm)", default=45.0, min=5.0, max=300.0)
    alto: FloatProperty(name="Alto (cm)", default=45.0, min=5.0, max=300.0)
    grosor: FloatProperty(name="Grosor (cm)", default=12.0, min=2.0, max=60.0)
    margen: FloatProperty(name="Margen (cm)", default=1.5, min=0.0, max=50.0)
    imagen: PointerProperty(name="Patrón", type=Image)
    color_aida: FloatVectorProperty(name="Color Aida", subtype='COLOR', size=4, min=0.0, max=1.0, default=HUESO)
    color_funda: FloatVectorProperty(name="Color funda", subtype='COLOR', size=4, min=0.0, max=1.0, default=HUESO)
    ignorar_fondo: BoolProperty(name="Ignorar fondo", default=False)
    color_fondo: FloatVectorProperty(name="Color de fondo", subtype='COLOR', size=4, min=0.0, max=1.0, default=(1.0, 1.0, 1.0, 1.0))


class COJIN_OT_crear(Operator):
    bl_idname = "cojin.crear"
    bl_label = "Crear cojín"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            crear_cojin(context)
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class COJIN_PT_panel(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Cojín"
    bl_label = "Cojín punto cruz"

    def draw(self, context):
        pass


CLASES = (CojinAjustes, COJIN_OT_crear, COJIN_PT_panel)


def register():
    for clase in CLASES:
        bpy.utils.register_class(clase)
    bpy.types.Scene.cojin_punto_cruz = PointerProperty(type=CojinAjustes)


def unregister():
    del bpy.types.Scene.cojin_punto_cruz
    for clase in reversed(CLASES):
        bpy.utils.unregister_class(clase)
