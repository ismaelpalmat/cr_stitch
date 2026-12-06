"""Add-on de Blender: genera cojines de punto cruz a partir de una imagen de patrón."""
import math

import bpy

GRUPO = "Cojín punto cruz"
OBJETO = "Cojín punto cruz"
ATTR_UV = "uv_puntada"
ATTR_TELA = "color_tela"
ATTR_HILO = "color_hilo"
ATTR_NORMAL = "normal_cara"
HUESO = (0.85, 0.77, 0.60, 1.0)


def _nodo(arbol, tipo, **propiedades):
    nodo = arbol.nodes.new(tipo)
    for nombre, valor in propiedades.items():
        setattr(nodo, nombre, valor)
    return nodo


def _math(arbol, operacion, a, b=None):
    nodo = _nodo(arbol, "ShaderNodeMath", operation=operacion)
    for entrada, valor in zip(nodo.inputs, (a, b)):
        if isinstance(valor, (int, float)):
            entrada.default_value = valor
        elif valor is not None:
            arbol.links.new(valor, entrada)
    return nodo.outputs[0]


def _entrada_grupo(grupo, nombre, tipo, por_defecto=None, minimo=None, subtipo=None):
    socket = grupo.interface.new_socket(name=nombre, in_out='INPUT', socket_type=tipo)
    if subtipo:
        socket.subtype = subtipo
    if minimo is not None:
        socket.min_value = minimo
    if por_defecto is not None:
        socket.default_value = por_defecto


def _guardar(arbol, nombre, tipo, dominio, geometria, valor):
    nodo = _nodo(arbol, "GeometryNodeStoreNamedAttribute", data_type=tipo, domain=dominio)
    nodo.inputs["Name"].default_value = nombre
    arbol.links.new(geometria, nodo.inputs["Geometry"])
    arbol.links.new(valor, nodo.inputs["Value"])
    return nodo.outputs["Geometry"]


def _material(arbol, geometria, material):
    nodo = _nodo(arbol, "GeometryNodeSetMaterial")
    nodo.inputs["Material"].default_value = material
    arbol.links.new(geometria, nodo.inputs["Geometry"])
    return nodo.outputs["Geometry"]


def _crear_grupo():
    grupo = bpy.data.node_groups.new(GRUPO, "GeometryNodeTree")
    grupo.interface.new_socket(name="Geometry", in_out='OUTPUT',
                               socket_type='NodeSocketGeometry')
    _entrada_grupo(grupo, "Ancho", "NodeSocketFloat", 0.45, 0.05, 'DISTANCE')
    _entrada_grupo(grupo, "Alto", "NodeSocketFloat", 0.45, 0.05, 'DISTANCE')
    _entrada_grupo(grupo, "Grosor", "NodeSocketFloat", 0.12, 0.02, 'DISTANCE')
    _entrada_grupo(grupo, "Margen", "NodeSocketFloat", 0.015, 0.0, 'DISTANCE')
    _entrada_grupo(grupo, "Puntadas ancho", "NodeSocketInt", 100, 1)
    _entrada_grupo(grupo, "Puntadas alto", "NodeSocketInt", 100, 1)
    _entrada_grupo(grupo, "Patrón", "NodeSocketImage")
    _entrada_grupo(grupo, "Color Aida", "NodeSocketColor", HUESO)
    _entrada_grupo(grupo, "Color funda", "NodeSocketColor", HUESO)
    _entrada_grupo(grupo, "Ignorar fondo", "NodeSocketBool", False)
    _entrada_grupo(grupo, "Color de fondo", "NodeSocketColor", (1.0, 1.0, 1.0, 1.0))
    _entrada_grupo(grupo, "Semilla", "NodeSocketInt", 0, 0)

    materiales = obtener_materiales()
    entrada = _nodo(grupo, "NodeGroupInput")
    salida = _nodo(grupo, "NodeGroupOutput")
    W = entrada.outputs["Puntadas ancho"]
    H = entrada.outputs["Puntadas alto"]
    ancho = entrada.outputs["Ancho"]
    alto = entrada.outputs["Alto"]

    # Tamaño de celda: el mayor que cabe dejando el margen pedido.
    dos_margen = _math(grupo, 'MULTIPLY', entrada.outputs["Margen"], 2.0)
    s = _math(grupo, 'MAXIMUM', _math(grupo, 'MINIMUM',
                                     _math(grupo, 'DIVIDE', _math(grupo, 'SUBTRACT', ancho, dos_margen), W),
                                     _math(grupo, 'DIVIDE', _math(grupo, 'SUBTRACT', alto, dos_margen), H)),
              0.0005)

    def celdas(medida, puntadas):
        margen_celdas = _math(grupo, 'ROUND', _math(
            grupo, 'DIVIDE', _math(grupo, 'SUBTRACT', _math(grupo, 'DIVIDE', medida, s), puntadas), 2.0))
        return _math(grupo, 'ADD', puntadas, _math(grupo, 'MULTIPLY', margen_celdas, 2.0))

    celdas_x = celdas(ancho, W)
    celdas_y = celdas(alto, H)
    kx = _math(grupo, 'DIVIDE', ancho, celdas_x)
    ky = _math(grupo, 'DIVIDE', alto, celdas_y)

    rejilla = _nodo(grupo, "GeometryNodeMeshGrid")
    grupo.links.new(celdas_x, rejilla.inputs["Size X"])
    grupo.links.new(celdas_y, rejilla.inputs["Size Y"])
    grupo.links.new(_math(grupo, 'ADD', celdas_x, 1.0), rejilla.inputs["Vertices X"])
    grupo.links.new(_math(grupo, 'ADD', celdas_y, 1.0), rejilla.inputs["Vertices Y"])

    separador = _nodo(grupo, "ShaderNodeSeparateXYZ")
    grupo.links.new(_nodo(grupo, "GeometryNodeInputPosition").outputs[0], separador.inputs[0])
    x, y = separador.outputs["X"], separador.outputs["Y"]

    uv = _nodo(grupo, "ShaderNodeCombineXYZ")
    grupo.links.new(_math(grupo, 'ADD', x, _math(grupo, 'MULTIPLY', W, 0.5)), uv.inputs["X"])
    grupo.links.new(_math(grupo, 'ADD', y, _math(grupo, 'MULTIPLY', H, 0.5)), uv.inputs["Y"])
    frente = _guardar(grupo, ATTR_UV, 'FLOAT_VECTOR', 'POINT', rejilla.outputs["Mesh"], uv.outputs[0])

    # Almohada: panza suave, borde plano en z = 0.
    def panza(t):
        return _math(grupo, 'POWER', _math(grupo, 'MAXIMUM', _math(
            grupo, 'SUBTRACT', 1.0, _math(grupo, 'POWER', _math(grupo, 'ABSOLUTE', t), 3.0)), 0.0), 1.0 / 3.0)

    px = _math(grupo, 'MULTIPLY', x, kx)
    py = _math(grupo, 'MULTIPLY', y, ky)
    # U = x/(celdas/2) es x·kx/(Ancho/2) sin el redondeo de kx: en el borde x es exacto y U da ±1.
    pz = _math(grupo, 'MULTIPLY', _math(grupo, 'MULTIPLY', entrada.outputs["Grosor"], 0.5), _math(
        grupo, 'MULTIPLY',
        panza(_math(grupo, 'DIVIDE', x, _math(grupo, 'MULTIPLY', celdas_x, 0.5))),
        panza(_math(grupo, 'DIVIDE', y, _math(grupo, 'MULTIPLY', celdas_y, 0.5)))))
    destino = _nodo(grupo, "ShaderNodeCombineXYZ")
    grupo.links.new(px, destino.inputs["X"])
    grupo.links.new(py, destino.inputs["Y"])
    grupo.links.new(pz, destino.inputs["Z"])
    mover = _nodo(grupo, "GeometryNodeSetPosition")
    grupo.links.new(frente, mover.inputs["Geometry"])
    grupo.links.new(destino.outputs[0], mover.inputs["Position"])

    frente = _guardar(grupo, ATTR_TELA, 'FLOAT_COLOR', 'FACE', mover.outputs[0],
                      entrada.outputs["Color Aida"])
    normal = _nodo(grupo, "GeometryNodeInputNormal")
    frente = _guardar(grupo, ATTR_NORMAL, 'FLOAT_VECTOR', 'FACE', frente, normal.outputs["Normal"])
    frente = _material(grupo, frente, materiales["aida"])

    espejo = _nodo(grupo, "GeometryNodeTransform")
    espejo.inputs["Scale"].default_value = (1.0, 1.0, -1.0)
    grupo.links.new(mover.outputs[0], espejo.inputs["Geometry"])
    invertida = _nodo(grupo, "GeometryNodeFlipFaces")
    grupo.links.new(espejo.outputs[0], invertida.inputs[0])
    dorso = _guardar(grupo, ATTR_TELA, 'FLOAT_COLOR', 'FACE', invertida.outputs[0],
                     entrada.outputs["Color funda"])
    dorso = _material(grupo, dorso, materiales["funda"])

    union = _nodo(grupo, "GeometryNodeJoinGeometry")
    grupo.links.new(frente, union.inputs[0])
    grupo.links.new(dorso, union.inputs[0])
    soldar = _nodo(grupo, "GeometryNodeMergeByDistance")
    soldar.inputs["Distance"].default_value = 0.0001
    grupo.links.new(union.outputs[0], soldar.inputs["Geometry"])

    suave = _nodo(grupo, "GeometryNodeSetShadeSmooth", domain='FACE')
    suave.inputs["Shade Smooth"].default_value = True
    grupo.links.new(soldar.outputs[0], suave.inputs[0])
    angulo = _nodo(grupo, "GeometryNodeInputMeshEdgeAngle")
    menor = _nodo(grupo, "FunctionNodeCompare", data_type='FLOAT', operation='LESS_THAN')
    grupo.links.new(angulo.outputs["Unsigned Angle"], menor.inputs["A"])
    menor.inputs["B"].default_value = 1.0
    aristas = _nodo(grupo, "GeometryNodeSetShadeSmooth", domain='EDGE')
    grupo.links.new(suave.outputs[0], aristas.inputs[0])
    grupo.links.new(menor.outputs["Result"], aristas.inputs["Shade Smooth"])

    # De pie: el frente hacia -Y y la altura hacia +Z.
    final = _nodo(grupo, "GeometryNodeTransform")
    final.inputs["Rotation"].default_value = (math.pi / 2, 0.0, 0.0)
    grupo.links.new(aristas.outputs[0], final.inputs["Geometry"])
    grupo.links.new(final.outputs[0], salida.inputs["Geometry"])
    return grupo


def obtener_grupo():
    grupo = bpy.data.node_groups.get(GRUPO)
    if grupo is None:
        grupo = _crear_grupo()
    return grupo


def _bsdf(material):
    return next(n for n in material.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled")


def _tela_aida(material):
    arbol = material.node_tree
    bsdf = _bsdf(material)
    separador = _nodo(arbol, "ShaderNodeSeparateXYZ")
    grupo_uv = _nodo(arbol, "ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name=ATTR_UV)
    arbol.links.new(grupo_uv.outputs["Vector"], separador.inputs[0])
    u, v = separador.outputs["X"], separador.outputs["Y"]

    def distancia(t):
        return _math(arbol, 'ABSOLUTE', _math(
            arbol, 'SUBTRACT', _math(arbol, 'FRACT', _math(arbol, 'ADD', t, 0.5)), 0.5))

    du, dv = distancia(u), distancia(v)
    d = _math(arbol, 'SQRT', _math(arbol, 'ADD', _math(arbol, 'MULTIPLY', du, du),
                                   _math(arbol, 'MULTIPLY', dv, dv)))
    rango = _nodo(arbol, "ShaderNodeMapRange", interpolation_type='SMOOTHSTEP')
    arbol.links.new(d, rango.inputs["Value"])
    rango.inputs["From Min"].default_value = 0.06
    rango.inputs["From Max"].default_value = 0.16
    agujero = rango.outputs["Result"]

    def trama(t):
        return _math(arbol, 'SUBTRACT', 0.5, _math(
            arbol, 'MULTIPLY', 0.5, _math(arbol, 'COSINE', _math(arbol, 'MULTIPLY', t, 2.0 * math.pi))))

    altura = _math(arbol, 'ADD', _math(arbol, 'MULTIPLY', _math(arbol, 'MAXIMUM', trama(u), trama(v)), 0.6),
                   _math(arbol, 'MULTIPLY', agujero, 0.4))
    relieve = _nodo(arbol, "ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.6
    relieve.inputs["Distance"].default_value = 0.0004
    arbol.links.new(altura, relieve.inputs["Height"])
    arbol.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])

    tela = _nodo(arbol, "ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name=ATTR_TELA)
    tono = _nodo(arbol, "ShaderNodeVectorMath", operation='SCALE')
    arbol.links.new(tela.outputs["Color"], tono.inputs[0])
    arbol.links.new(_math(arbol, 'ADD', 0.45, _math(arbol, 'MULTIPLY', agujero, 0.55)),
                    tono.inputs["Scale"])
    arbol.links.new(tono.outputs["Vector"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.3


def _tela_funda(material):
    arbol = material.node_tree
    bsdf = _bsdf(material)
    tela = _nodo(arbol, "ShaderNodeAttribute", attribute_type='GEOMETRY', attribute_name=ATTR_TELA)
    arbol.links.new(tela.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.3
    ruido = _nodo(arbol, "ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 900.0
    relieve = _nodo(arbol, "ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.15
    arbol.links.new(ruido.outputs["Factor"], relieve.inputs["Height"])
    arbol.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])


# clave, nombre del material, función que completa sus nodos (None: se deja el Principled vacío)
_MATERIALES = (("hilo", "Hilo punto cruz", None),
               ("aida", "Tela Aida", _tela_aida),
               ("funda", "Tela funda", _tela_funda))


def obtener_materiales():
    materiales = {}
    for clave, nombre, completar in _MATERIALES:
        material = bpy.data.materials.get(nombre)
        if material is None:
            material = bpy.data.materials.new(nombre)
            if completar:
                completar(material)
        materiales[clave] = material
    return materiales


class CojinAjustes(bpy.types.PropertyGroup):
    ancho: bpy.props.FloatProperty(name="Ancho", default=45.0, min=5.0)
    alto: bpy.props.FloatProperty(name="Alto", default=45.0, min=5.0)
    grosor: bpy.props.FloatProperty(name="Grosor", default=12.0, min=2.0)
    margen: bpy.props.FloatProperty(name="Margen", default=1.5, min=0.0)
    imagen: bpy.props.PointerProperty(name="Patrón", type=bpy.types.Image)
    color_aida: bpy.props.FloatVectorProperty(
        name="Color Aida", subtype='COLOR', size=4, default=HUESO, min=0.0, max=1.0)
    color_funda: bpy.props.FloatVectorProperty(
        name="Color funda", subtype='COLOR', size=4, default=HUESO, min=0.0, max=1.0)
    color_fondo: bpy.props.FloatVectorProperty(
        name="Color de fondo", subtype='COLOR', size=4, default=(1.0, 1.0, 1.0, 1.0),
        min=0.0, max=1.0)
    ignorar_fondo: bpy.props.BoolProperty(name="Ignorar fondo", default=False)


def crear_cojin(context):
    grupo = obtener_grupo()
    obtener_materiales()
    ajustes = context.scene.cojin_punto_cruz
    objeto = bpy.data.objects.new(OBJETO, bpy.data.meshes.new(OBJETO))
    context.collection.objects.link(objeto)
    objeto.location = context.scene.cursor.location
    modificador = objeto.modifiers.new("Cojín", 'NODES')
    modificador.node_group = grupo
    entradas = {item.name: getattr(modificador.properties.inputs, item.identifier)
                for item in grupo.interface.items_tree if item.in_out == 'INPUT'}
    entradas["Ancho"].value = ajustes.ancho / 100
    entradas["Alto"].value = ajustes.alto / 100
    entradas["Grosor"].value = ajustes.grosor / 100
    entradas["Margen"].value = ajustes.margen / 100
    entradas["Puntadas ancho"].value = ajustes.imagen.size[0]
    entradas["Puntadas alto"].value = ajustes.imagen.size[1]
    entradas["Patrón"].value = ajustes.imagen
    entradas["Color Aida"].value = ajustes.color_aida
    entradas["Color funda"].value = ajustes.color_funda
    entradas["Ignorar fondo"].value = ajustes.ignorar_fondo
    entradas["Color de fondo"].value = ajustes.color_fondo
    context.view_layer.objects.active = objeto
    objeto.select_set(True)
    return objeto


class COJIN_OT_crear(bpy.types.Operator):
    bl_idname = "cojin.crear"
    bl_label = "Crear cojín"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        crear_cojin(context)
        return {'FINISHED'}


class COJIN_PT_panel(bpy.types.Panel):
    bl_label = "Cojín punto cruz"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Cojín"

    def draw(self, context):
        pass


CLASES = (CojinAjustes, COJIN_OT_crear, COJIN_PT_panel)


def register():
    for clase in CLASES:
        bpy.utils.register_class(clase)
    bpy.types.Scene.cojin_punto_cruz = bpy.props.PointerProperty(type=CojinAjustes)


def unregister():
    del bpy.types.Scene.cojin_punto_cruz
    for clase in reversed(CLASES):
        bpy.utils.unregister_class(clase)
