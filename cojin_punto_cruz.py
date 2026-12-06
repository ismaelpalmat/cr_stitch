"""Cojín punto cruz: add-on para Blender 5.3.

Genera cojines bordados en punto cruz, a medida, a partir de una imagen de patrón
en la que cada píxel es una puntada.
"""
import math

import bpy
from bpy.props import BoolProperty, FloatProperty, FloatVectorProperty, PointerProperty
from bpy.types import Image, Operator, Panel, PropertyGroup
from bpy_extras.io_utils import ImportHelper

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
PUNTADA_MINIMA_MM = 5.0


def _mm(valor):
    return f"{valor:.1f}".replace(".", ",")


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


def _bool(arbol, op, a, b=None):
    n = arbol.nodes.new("FunctionNodeBooleanMath")
    n.operation = op
    arbol.links.new(a, n.inputs[0])
    if b is not None:
        arbol.links.new(b, n.inputs[1])
    return n.outputs[0]


def _cmp(arbol, op, a, b):
    n = arbol.nodes.new("FunctionNodeCompare")
    n.data_type = 'FLOAT'
    n.operation = op
    for socket, x in ((_valor(n.inputs, "A"), a), (_valor(n.inputs, "B"), b)):
        if isinstance(x, (int, float)):
            socket.default_value = x
        else:
            arbol.links.new(x, socket)
    return n.outputs[0]


def _azar(arbol, minimo, maximo, semilla):
    n = arbol.nodes.new("FunctionNodeRandomValue")
    n.data_type = 'FLOAT'
    _valor(n.inputs, "Min").default_value = minimo
    _valor(n.inputs, "Max").default_value = maximo
    arbol.links.new(semilla, n.inputs["Seed"])
    return _valor(n.outputs, "Value")


def _interruptor(arbol, condicion, falso, verdadero):
    n = arbol.nodes.new("GeometryNodeSwitch")
    n.input_type = 'FLOAT'
    arbol.links.new(condicion, n.inputs["Switch"])
    for socket, valor in ((_valor(n.inputs, "False"), falso), (_valor(n.inputs, "True"), verdadero)):
        if isinstance(valor, (int, float)):
            socket.default_value = valor
        else:
            arbol.links.new(valor, socket)
    return _valor(n.outputs, "Output")


def _srgb_a_lineal(arbol, color):
    """El nodo Image Texture devuelve el color tal cual está en la imagen (sRGB); lo pasa a lineal."""
    sep = arbol.nodes.new("FunctionNodeSeparateColor")
    arbol.links.new(color, sep.inputs[0])
    comb = arbol.nodes.new("FunctionNodeCombineColor")
    for canal in ("Red", "Green", "Blue"):
        c = sep.outputs[canal]
        alto = _m(arbol, 'POWER', _m(arbol, 'MULTIPLY_ADD', c, 1 / 1.055, 0.055 / 1.055), 2.4)
        bajo = _m(arbol, 'MULTIPLY', c, 1 / 12.92)
        arbol.links.new(_interruptor(arbol, _cmp(arbol, 'GREATER_THAN', c, 0.04045), bajo, alto), comb.inputs[canal])
    return comb.outputs[0]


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


def _nodos_esterilla(arbol):
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.35
    bsdf.inputs["Sheen Weight"].default_value = 0.1
    sep = arbol.nodes.new("ShaderNodeSeparateXYZ")
    arbol.links.new(_atributo_material(arbol, ATTR_UV, 'GEOMETRY').outputs["Vector"], sep.inputs[0])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    du = _m(arbol, 'ABSOLUTE', _m(arbol, 'SUBTRACT', _m(arbol, 'FRACT', _m(arbol, 'ADD', u, 0.5)), 0.5))
    dv = _m(arbol, 'ABSOLUTE', _m(arbol, 'SUBTRACT', _m(arbol, 'FRACT', _m(arbol, 'ADD', v, 0.5)), 0.5))
    # Agujero cuadrado de la malla plástica (la Aida era redondo y con trama de tela).
    d = _m(arbol, 'MAXIMUM', du, dv)
    hole = arbol.nodes.new("ShaderNodeMapRange")
    hole.interpolation_type = 'SMOOTHSTEP'
    hole.inputs["From Min"].default_value = 0.08
    hole.inputs["From Max"].default_value = 0.20
    arbol.links.new(d, hole.inputs["Value"])
    bump = arbol.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.4
    bump.inputs["Distance"].default_value = 0.0004
    arbol.links.new(hole.outputs["Result"], bump.inputs["Height"])
    arbol.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    escala = arbol.nodes.new("ShaderNodeVectorMath")
    escala.operation = 'SCALE'
    arbol.links.new(_atributo_material(arbol, ATTR_TELA, 'GEOMETRY').outputs["Color"], escala.inputs[0])
    arbol.links.new(_m(arbol, 'ADD', 0.55, _m(arbol, 'MULTIPLY', hole.outputs["Result"], 0.45)), escala.inputs["Scale"])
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
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.75
    bsdf.inputs["Sheen Weight"].default_value = 1.0
    escala = arbol.nodes.new("ShaderNodeVectorMath")
    escala.operation = 'SCALE'
    color = _atributo_material(arbol, ATTR_HILO, 'INSTANCER').outputs["Color"]
    azar = arbol.nodes.new("ShaderNodeObjectInfo").outputs["Random"]
    arbol.links.new(color, escala.inputs[0])
    arbol.links.new(_m(arbol, 'ADD', 0.9, _m(arbol, 'MULTIPLY', azar, 0.2)), escala.inputs["Scale"])
    arbol.links.new(escala.outputs["Vector"], bsdf.inputs["Base Color"])
    arbol.links.new(color, bsdf.inputs["Sheen Tint"])
    # Lanilla: ruido fino en la normal para que la hebra no parezca una manguera lisa.
    ruido = arbol.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 60.0
    relieve = arbol.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 1.8
    relieve.inputs["Distance"].default_value = 0.0006
    arbol.links.new(ruido.outputs["Factor"], relieve.inputs["Height"])
    arbol.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])


def _pata(arbol, inicio, fin, pico, hundimiento):
    """Pata de hilo de `inicio` a `fin`: sube hasta `pico` en el centro y se hunde en los extremos."""
    linea = arbol.nodes.new("GeometryNodeCurvePrimitiveLine")
    linea.inputs["Start"].default_value = inicio
    linea.inputs["End"].default_value = fin
    remuestreo = arbol.nodes.new("GeometryNodeResampleCurve")
    remuestreo.inputs["Mode"].default_value = 'Count'
    remuestreo.inputs["Count"].default_value = 7
    arbol.links.new(linea.outputs["Curve"], remuestreo.inputs["Curve"])
    t = arbol.nodes.new("GeometryNodeSplineParameter").outputs["Factor"]
    centrado = _m(arbol, 'SUBTRACT', _m(arbol, 'MULTIPLY', t, 2.0), 1.0)
    arco = _m(arbol, 'MULTIPLY_ADD', _m(arbol, 'POWER', _m(arbol, 'ABSOLUTE', centrado), 4.0), -hundimiento, pico)
    curva = _atributo(arbol, remuestreo.outputs["Curve"], 'POINT', 'FLOAT', "z_arco", arco)
    perfil = arbol.nodes.new("GeometryNodeCurvePrimitiveCircle")
    perfil.inputs["Resolution"].default_value = 8
    perfil.inputs["Radius"].default_value = 0.28
    tubo = arbol.nodes.new("GeometryNodeCurveToMesh")
    tubo.inputs["Fill Caps"].default_value = True
    arbol.links.new(curva, tubo.inputs["Curve"])
    arbol.links.new(perfil.outputs["Curve"], tubo.inputs["Profile Curve"])
    aplastar = arbol.nodes.new("GeometryNodeTransform")
    aplastar.inputs["Scale"].default_value = (1.0, 1.0, 0.6)
    arbol.links.new(tubo.outputs["Mesh"], aplastar.inputs["Geometry"])
    z = arbol.nodes.new("GeometryNodeInputNamedAttribute")
    z.data_type = 'FLOAT'
    z.inputs["Name"].default_value = "z_arco"
    offset = arbol.nodes.new("ShaderNodeCombineXYZ")
    arbol.links.new(z.outputs["Attribute"], offset.inputs["Z"])
    desplazar = arbol.nodes.new("GeometryNodeSetPosition")
    arbol.links.new(aplastar.outputs[0], desplazar.inputs["Geometry"])
    arbol.links.new(offset.outputs[0], desplazar.inputs["Offset"])
    return desplazar.outputs[0]


def _cruz(arbol, mat):
    """Cruz de dos patas en unidades de celda: la de abajo "/", la de arriba "\"."""
    union = arbol.nodes.new("GeometryNodeJoinGeometry")
    arbol.links.new(_pata(arbol, (-0.5, -0.5, 0.0), (0.5, 0.5, 0.0), 0.10, 0.24), union.inputs[0])
    arbol.links.new(_pata(arbol, (-0.5, 0.5, 0.0), (0.5, -0.5, 0.0), 0.30, 0.44), union.inputs[0])
    suave = arbol.nodes.new("GeometryNodeSetShadeSmooth")
    suave.domain = 'FACE'
    suave.inputs["Shade Smooth"].default_value = True
    arbol.links.new(union.outputs[0], suave.inputs["Mesh"])
    return _set_material(arbol, suave.outputs[0], mat)


def obtener_materiales():
    return {
        "hilo": _crear_material("Hilo punto cruz", _nodos_hilo),
        "esterilla": _crear_material("Esterilla", _nodos_esterilla),
        "funda": _crear_material("Tela funda", _nodos_funda),
    }


def obtener_grupo():
    if GRUPO in bpy.data.node_groups:
        return bpy.data.node_groups[GRUPO]
    ng = bpy.data.node_groups.new(GRUPO, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    entradas = [
        ("Ancho", "NodeSocketFloat", 0.40, 0.05),
        ("Alto", "NodeSocketFloat", 0.40, 0.05),
        ("Grosor", "NodeSocketFloat", 0.12, 0.02),
        ("Margen", "NodeSocketFloat", 0.015, 0.0),
        ("Puntadas ancho", "NodeSocketInt", 100, 1),
        ("Puntadas alto", "NodeSocketInt", 100, 1),
        ("Patrón", "NodeSocketImage", None, None),
        ("Color esterilla", "NodeSocketColor", HUESO, None),
        ("Color funda", "NodeSocketColor", HUESO, None),
        ("Ignorar fondo", "NodeSocketBool", False, None),
        ("Color de fondo", "NodeSocketColor", (1.0, 1.0, 1.0, 1.0), None),
        ("Semilla", "NodeSocketInt", 0, 0),
        ("Frente abultado", "NodeSocketBool", False, None),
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
    # U y V salen del UV del Grid: valen ±1 exactos en el borde, así el borde queda en z = 0.
    sep_uv = n.new("ShaderNodeSeparateXYZ")
    l.new(grid.outputs["UV Map"], sep_uv.inputs[0])
    panza_uv = _m(ng, 'MULTIPLY',
                  panza(_m(ng, 'SUBTRACT', _m(ng, 'MULTIPLY', sep_uv.outputs["X"], 2.0), 1.0)),
                  panza(_m(ng, 'SUBTRACT', _m(ng, 'MULTIPLY', sep_uv.outputs["Y"], 2.0), 1.0)))

    # Frente plano por defecto (esterilla rígida); si "Frente abultado" está activo, abomba hacia delante.
    mitad = _m(ng, 'MULTIPLY', grosor, 0.5)
    grosor_frente = _interruptor(ng, e["Frente abultado"], 0.0, mitad)
    z_frente = _m(ng, 'MULTIPLY', grosor_frente, panza_uv)
    pos_frente = n.new("ShaderNodeCombineXYZ")
    l.new(xm, pos_frente.inputs["X"])
    l.new(ym, pos_frente.inputs["Y"])
    l.new(z_frente, pos_frente.inputs["Z"])
    setp = n.new("GeometryNodeSetPosition")
    l.new(malla, setp.inputs["Geometry"])
    l.new(pos_frente.outputs[0], setp.inputs["Position"])

    frente = _atributo(ng, setp.outputs[0], 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color esterilla"])
    frente = _atributo(ng, frente, 'FACE', 'FLOAT_VECTOR', ATTR_NORMAL, n.new("GeometryNodeInputNormal").outputs["Normal"])
    frente = _set_material(ng, frente, mats["esterilla"])

    puntos = n.new("GeometryNodeMeshToPoints")
    puntos.mode = 'FACES'
    l.new(frente, puntos.inputs["Mesh"])
    sep_p = n.new("ShaderNodeSeparateXYZ")
    l.new(n.new("GeometryNodeInputPosition").outputs[0], sep_p.inputs[0])
    u = _m(ng, 'ADD', _m(ng, 'DIVIDE', sep_p.outputs["X"], kx), _m(ng, 'MULTIPLY', W, 0.5))
    v = _m(ng, 'ADD', _m(ng, 'DIVIDE', sep_p.outputs["Y"], ky), _m(ng, 'MULTIPLY', H, 0.5))
    coord = n.new("ShaderNodeCombineXYZ")
    l.new(_m(ng, 'DIVIDE', u, W), coord.inputs["X"])
    l.new(_m(ng, 'DIVIDE', v, H), coord.inputs["Y"])
    imagen = n.new("GeometryNodeImageTexture")
    imagen.interpolation = 'Closest'
    imagen.extension = 'CLIP'
    l.new(e["Patrón"], imagen.inputs["Image"])
    l.new(coord.outputs[0], imagen.inputs["Vector"])
    color = _srgb_a_lineal(ng, imagen.outputs["Color"])
    puntos = _atributo(ng, puntos.outputs["Points"], 'POINT', 'FLOAT_COLOR', ATTR_HILO, color)

    distancia = n.new("ShaderNodeVectorMath")
    distancia.operation = 'DISTANCE'
    l.new(color, distancia.inputs[0])
    l.new(e["Color de fondo"], distancia.inputs[1])
    es_fondo = _bool(ng, 'AND', e["Ignorar fondo"], _cmp(ng, 'LESS_THAN', distancia.outputs["Value"], 0.05))
    seleccion = _bool(ng, 'AND', _cmp(ng, 'GREATER_EQUAL', u, 0.0), _cmp(ng, 'LESS_EQUAL', u, W))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'GREATER_EQUAL', v, 0.0))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'LESS_EQUAL', v, H))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'GREATER_THAN', imagen.outputs["Alpha"], 0.5))
    seleccion = _bool(ng, 'AND', seleccion, _bool(ng, 'NOT', es_fondo))

    normal = n.new("GeometryNodeInputNamedAttribute")
    normal.data_type = 'FLOAT_VECTOR'
    normal.inputs["Name"].default_value = ATTR_NORMAL
    alinear = n.new("FunctionNodeAlignRotationToVector")
    alinear.axis = 'Z'
    l.new(normal.outputs["Attribute"], alinear.inputs["Vector"])
    eje = n.new("FunctionNodeAxisAngleToRotation")
    eje.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
    l.new(_azar(ng, -0.09, 0.09, e["Semilla"]), eje.inputs["Angle"])
    rotar = n.new("FunctionNodeRotateRotation")
    rotar.rotation_space = 'LOCAL'
    l.new(alinear.outputs[0], rotar.inputs["Rotation"])
    l.new(eje.outputs[0], rotar.inputs["Rotate By"])
    celda = n.new("ShaderNodeCombineXYZ")
    l.new(kx, celda.inputs["X"])
    l.new(ky, celda.inputs["Y"])
    # La puntada queda más alta (relieve) cuando el cojín va abultado.
    alto = _m(ng, 'MULTIPLY', _m(ng, 'ADD', kx, ky), 0.5)
    l.new(_m(ng, 'MULTIPLY', alto, _interruptor(ng, e["Frente abultado"], 1.0, 1.7)), celda.inputs["Z"])
    escala = n.new("ShaderNodeVectorMath")
    escala.operation = 'SCALE'
    l.new(celda.outputs[0], escala.inputs[0])
    l.new(_azar(ng, 0.95, 1.05, _m(ng, 'ADD', e["Semilla"], 1.0)), escala.inputs["Scale"])
    puntadas = n.new("GeometryNodeInstanceOnPoints")
    l.new(puntos, puntadas.inputs["Points"])
    l.new(seleccion, puntadas.inputs["Selection"])
    l.new(_cruz(ng, mats["hilo"]), puntadas.inputs["Instance"])
    l.new(rotar.outputs[0], puntadas.inputs["Rotation"])
    l.new(escala.outputs[0], puntadas.inputs["Scale"])

    # Dorso: la funda abomba hacia atrás con el grosor que no ocupa el frente.
    grosor_dorso = _m(ng, 'SUBTRACT', grosor, grosor_frente)
    z_dorso = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', grosor_dorso, -1.0), panza_uv)
    pos_dorso = n.new("ShaderNodeCombineXYZ")
    l.new(xm, pos_dorso.inputs["X"])
    l.new(ym, pos_dorso.inputs["Y"])
    l.new(z_dorso, pos_dorso.inputs["Z"])
    dorso_geo = n.new("GeometryNodeSetPosition")
    l.new(malla, dorso_geo.inputs["Geometry"])
    l.new(pos_dorso.outputs[0], dorso_geo.inputs["Position"])
    girar_caras = n.new("GeometryNodeFlipFaces")
    l.new(dorso_geo.outputs[0], girar_caras.inputs["Mesh"])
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
    todo = n.new("GeometryNodeJoinGeometry")
    l.new(aristas.outputs[0], todo.inputs[0])
    l.new(puntadas.outputs[0], todo.inputs[0])
    girar = n.new("GeometryNodeTransform")
    l.new(todo.outputs[0], girar.inputs["Geometry"])
    l.new(euler.outputs[0], girar.inputs["Rotation"])
    l.new(girar.outputs[0], salida.inputs[0])
    return ng


def tamano_puntada_mm(ancho_cm, alto_cm, margen_cm, w, h):
    """Tamaño de la puntada en milímetros: la más grande que cabe dejando el margen."""
    return 10 * max(min((ancho_cm - 2 * margen_cm) / w, (alto_cm - 2 * margen_cm) / h), 0.05)


def crear_cojin(context):
    ajustes = context.scene.cojin_punto_cruz
    imagen = ajustes.imagen
    if imagen is None or imagen.size[0] == 0 or imagen.size[1] == 0:
        raise ValueError("Elige primero la imagen del patrón")
    mm = tamano_puntada_mm(ajustes.ancho, ajustes.alto, ajustes.margen, imagen.size[0], imagen.size[1])
    if mm < PUNTADA_MINIMA_MM:
        raise ValueError(f"Con este patrón la puntada saldría de {_mm(mm)} mm y el mínimo es {_mm(PUNTADA_MINIMA_MM)} mm. "
                         "Usa un patrón con menos píxeles o un cojín más grande.")
    if imagen.packed_file is None:
        imagen.pack()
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
        "Color esterilla": ajustes.color_esterilla,
        "Color funda": ajustes.color_funda,
        "Ignorar fondo": ajustes.ignorar_fondo,
        "Color de fondo": ajustes.color_fondo,
        "Semilla": 0,
        "Frente abultado": ajustes.frente_abultado,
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
    ancho: FloatProperty(name="Ancho (cm)", default=40.0, min=5.0, max=300.0)
    alto: FloatProperty(name="Alto (cm)", default=40.0, min=5.0, max=300.0)
    grosor: FloatProperty(name="Grosor (cm)", default=12.0, min=2.0, max=60.0)
    margen: FloatProperty(name="Margen (cm)", default=1.5, min=0.0, max=50.0)
    imagen: PointerProperty(name="Patrón", type=Image)
    color_esterilla: FloatVectorProperty(name="Color esterilla", subtype='COLOR', size=4, min=0.0, max=1.0, default=HUESO)
    color_funda: FloatVectorProperty(name="Color funda", subtype='COLOR', size=4, min=0.0, max=1.0, default=HUESO)
    ignorar_fondo: BoolProperty(name="Ignorar fondo", default=False)
    color_fondo: FloatVectorProperty(name="Color de fondo", subtype='COLOR', size=4, min=0.0, max=1.0, default=(1.0, 1.0, 1.0, 1.0))
    frente_abultado: BoolProperty(name="Frente abultado", default=False)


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


class COJIN_OT_cargar_patron(Operator, ImportHelper):
    bl_idname = "cojin.cargar_patron"
    bl_label = "Cargar patrón"
    bl_description = "Elige la imagen del patrón (PNG, JPG, WebP…); cada píxel será una puntada"
    bl_options = {'REGISTER', 'UNDO'}

    filename_ext = ".png"
    filter_glob: bpy.props.StringProperty(
        default="*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tga;*.tif;*.tiff",
        options={'HIDDEN'},
    )

    def execute(self, context):
        imagen = bpy.data.images.load(self.filepath)
        context.scene.cojin_punto_cruz.imagen = imagen
        self.report({'INFO'}, f"Patrón cargado: {imagen.name} ({imagen.size[0]} × {imagen.size[1]})")
        return {'FINISHED'}


class COJIN_PT_panel(Panel):
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Cojín"
    bl_label = "Cojín punto cruz"

    def draw(self, context):
        ajustes = context.scene.cojin_punto_cruz
        columna = self.layout.column(align=True)
        columna.prop(ajustes, "ancho")
        columna.prop(ajustes, "alto")
        columna.prop(ajustes, "grosor")
        columna.prop(ajustes, "margen")
        fila = self.layout.row(align=True)
        fila.operator("cojin.cargar_patron", icon='FILEBROWSER')
        fila.label(text=ajustes.imagen.name if ajustes.imagen else "Sin patrón")
        self.layout.prop(ajustes, "color_esterilla")
        self.layout.prop(ajustes, "color_funda")
        self.layout.prop(ajustes, "frente_abultado")
        self.layout.prop(ajustes, "ignorar_fondo")
        if ajustes.ignorar_fondo:
            self.layout.prop(ajustes, "color_fondo")
        imagen = ajustes.imagen
        if imagen is not None and imagen.size[0] > 0 and imagen.size[1] > 0:
            mm = tamano_puntada_mm(ajustes.ancho, ajustes.alto, ajustes.margen, imagen.size[0], imagen.size[1])
            if mm < PUNTADA_MINIMA_MM:
                self.layout.label(text=f"Puntada: {_mm(mm)} mm, el mínimo es {_mm(PUNTADA_MINIMA_MM)} mm", icon='ERROR')
            else:
                self.layout.label(text=f"Puntada: {_mm(mm)} mm (patrón de {imagen.size[0]} × {imagen.size[1]})")
        self.layout.operator("cojin.crear", icon='ADD')


CLASES = (CojinAjustes, COJIN_OT_crear, COJIN_OT_cargar_patron, COJIN_PT_panel)


def register():
    for clase in CLASES:
        bpy.utils.register_class(clase)
    bpy.types.Scene.cojin_punto_cruz = PointerProperty(type=CojinAjustes)


def unregister():
    del bpy.types.Scene.cojin_punto_cruz
    for clase in reversed(CLASES):
        bpy.utils.unregister_class(clase)
