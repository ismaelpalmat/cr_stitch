# Copyright (C) 2026 Ismael Palma
# SPDX-License-Identifier: GPL-2.0-or-later
"""Cojín punto cruz: add-on para Blender 5.3.

Genera cojines bordados en punto cruz, a medida, con silueta acolchada natural,
distribución armónica de puntadas, costura de borde y física de tela blanda.
"""
import math

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    PointerProperty,
)
from bpy.types import Image, Operator, Panel, PropertyGroup
from bpy_extras.io_utils import ImportHelper

bl_info = {
    "name": "Cojín punto cruz",
    "author": "Ismael Palma",
    "version": (1, 8, 0),
    "blender": (5, 3, 0),
    "location": "Vista 3D > Barra lateral > Cojín",
    "description": "Genera cojines de punto cruz a medida con física de tela y costura de borde",
    "category": "Add Mesh",
}

GRUPO_BASE = "Cojín base"
GRUPO_BORDADO = "Cojín bordado"
MOD_BASE = "Cojín Base"
MOD_FISICA = "Física Tela"
MOD_BORDADO = "Cojín Bordado"
OBJETO = "Cojín punto cruz"

ATTR_UV = "uv_puntada"
ATTR_FRENTE = "es_frente"
ATTR_TELA = "color_tela"
ATTR_HILO = "color_hilo"
ATTR_NORMAL = "normal_cara"
ATTR_TANGENTE = "tangente_u"
ATTR_CELDA = "tam_celda"

HUESO = (0.85, 0.77, 0.60, 1.0)
ESTERILLA = (0.92, 0.92, 0.87, 1.0)

PUNTADA_MINIMA_MM = 3.0
PUNTADA_FINA_MM = 3.0
PUNTADA_GRUESA_MM = 5.0
RADIO_LANA_FINA = 0.24
RADIO_LANA_GRUESA = 0.27


def _mm(valor):
    return f"{valor:.1f}".replace(".", ",")


def _cm(valor_mm):
    return f"{valor_mm / 10.0:.2f}".replace(".", ",")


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


def _vm(arbol, op, a, b=None, escala=None):
    """Nodo Vector Math; devuelve su primera salida habilitada."""
    n = arbol.nodes.new("ShaderNodeVectorMath")
    n.operation = op
    if a is not None:
        if isinstance(a, tuple):
            n.inputs[0].default_value = a
        else:
            arbol.links.new(a, n.inputs[0])
    if b is not None:
        if isinstance(b, tuple):
            n.inputs[1].default_value = b
        else:
            arbol.links.new(b, n.inputs[1])
    if escala is not None:
        if isinstance(escala, (int, float)):
            n.inputs["Scale"].default_value = escala
        else:
            arbol.links.new(escala, n.inputs["Scale"])
    return next(s for s in n.outputs if s.enabled)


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
    if isinstance(semilla, (int, float)):
        n.inputs["Seed"].default_value = int(semilla)
    else:
        arbol.links.new(semilla, n.inputs["Seed"])
    return _valor(n.outputs, "Value")


def _interruptor(arbol, condicion, falso, verdadero, tipo='FLOAT'):
    n = arbol.nodes.new("GeometryNodeSwitch")
    n.input_type = tipo
    arbol.links.new(condicion, n.inputs["Switch"])
    for socket, valor in ((_valor(n.inputs, "False"), falso), (_valor(n.inputs, "True"), verdadero)):
        if valor is None:
            continue
        if isinstance(valor, (int, float)):
            socket.default_value = valor
        else:
            arbol.links.new(valor, socket)
    return _valor(n.outputs, "Output")


def _atributo(arbol, geo, dominio, tipo, nombre, valor):
    n = arbol.nodes.new("GeometryNodeStoreNamedAttribute")
    n.domain = dominio
    n.data_type = tipo
    n.inputs["Name"].default_value = nombre
    arbol.links.new(geo, n.inputs["Geometry"])
    if isinstance(valor, (int, float, bool)):
        _valor(n.inputs, "Value").default_value = valor
    else:
        arbol.links.new(valor, _valor(n.inputs, "Value"))
    return n.outputs[0]


def _leer_atributo(arbol, tipo, nombre):
    n = arbol.nodes.new("GeometryNodeInputNamedAttribute")
    n.data_type = tipo
    n.inputs["Name"].default_value = nombre
    return n.outputs["Attribute"]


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
    bsdf.inputs["Roughness"].default_value = 0.45
    bsdf.inputs["Sheen Weight"].default_value = 0.15
    arbol.links.new(_atributo_material(arbol, ATTR_TELA, 'GEOMETRY').outputs["Color"], bsdf.inputs["Base Color"])
    ruido = arbol.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 400.0
    relieve = arbol.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.06
    relieve.inputs["Distance"].default_value = 0.0001
    arbol.links.new(ruido.outputs["Factor"], relieve.inputs["Height"])
    arbol.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])


def _nodos_funda(arbol):
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    arbol.links.new(_atributo_material(arbol, ATTR_TELA, 'GEOMETRY').outputs["Color"], bsdf.inputs["Base Color"])
    ruido = arbol.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 900.0
    bump = arbol.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.0002
    arbol.links.new(ruido.outputs["Factor"], bump.inputs["Height"])
    arbol.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def _nodos_hilo(arbol):
    bsdf = _base_material(arbol)
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Sheen Weight"].default_value = 1.0
    color = _atributo_material(arbol, ATTR_HILO, 'INSTANCER').outputs["Color"]
    azar = arbol.nodes.new("ShaderNodeObjectInfo").outputs["Random"]
    variacion = _vm(arbol, 'SCALE', color, escala=_m(arbol, 'ADD', 0.9, _m(arbol, 'MULTIPLY', azar, 0.2)))
    arbol.links.new(variacion, bsdf.inputs["Base Color"])
    arbol.links.new(color, bsdf.inputs["Sheen Tint"])
    ruido = arbol.nodes.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 22.0
    relieve = arbol.nodes.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.65
    relieve.inputs["Distance"].default_value = 0.0003
    arbol.links.new(ruido.outputs["Factor"], relieve.inputs["Height"])
    arbol.links.new(relieve.outputs["Normal"], bsdf.inputs["Normal"])


def _pata(arbol, inicio, fin, pico, hundimiento, radio_socket):
    """Pata de lana de `inicio` a `fin`: sube hasta `pico` en el centro y se hunde en los extremos."""
    linea = arbol.nodes.new("GeometryNodeCurvePrimitiveLine")
    linea.inputs["Start"].default_value = inicio
    linea.inputs["End"].default_value = fin
    remuestreo = arbol.nodes.new("GeometryNodeResampleCurve")
    remuestreo.inputs["Mode"].default_value = 'Count'
    remuestreo.inputs["Count"].default_value = 7
    arbol.links.new(linea.outputs["Curve"], remuestreo.inputs["Curve"])
    t = arbol.nodes.new("GeometryNodeSplineParameter").outputs["Factor"]
    centrado = _m(arbol, 'SUBTRACT', _m(arbol, 'MULTIPLY', t, 2.0), 1.0)
    arco = _m(arbol, 'MULTIPLY_ADD', _m(arbol, 'POWER', _m(arbol, 'ABSOLUTE', centrado), 3.0), -hundimiento, pico)
    curva = _atributo(arbol, remuestreo.outputs["Curve"], 'POINT', 'FLOAT', "z_arco", arco)
    perfil = arbol.nodes.new("GeometryNodeCurvePrimitiveCircle")
    perfil.inputs["Resolution"].default_value = 8
    arbol.links.new(radio_socket, perfil.inputs["Radius"])
    tubo = arbol.nodes.new("GeometryNodeCurveToMesh")
    tubo.inputs["Fill Caps"].default_value = True
    arbol.links.new(curva, tubo.inputs["Curve"])
    arbol.links.new(perfil.outputs["Curve"], tubo.inputs["Profile Curve"])
    aplastar = arbol.nodes.new("GeometryNodeTransform")
    aplastar.inputs["Scale"].default_value = (1.0, 1.0, 0.72)
    arbol.links.new(tubo.outputs["Mesh"], aplastar.inputs["Geometry"])
    offset = arbol.nodes.new("ShaderNodeCombineXYZ")
    arbol.links.new(_leer_atributo(arbol, 'FLOAT', "z_arco"), offset.inputs["Z"])
    desplazar = arbol.nodes.new("GeometryNodeSetPosition")
    arbol.links.new(aplastar.outputs[0], desplazar.inputs["Geometry"])
    arbol.links.new(offset.outputs[0], desplazar.inputs["Offset"])
    return desplazar.outputs[0]


def _cruz(arbol, mat, radio_socket):
    """Cruz de dos patas ajustada exactamente a la celda (-0.5 a +0.5): abajo "/", arriba "\"."""
    union = arbol.nodes.new("GeometryNodeJoinGeometry")
    arbol.links.new(_pata(arbol, (-0.50, -0.50, 0.0), (0.50, 0.50, 0.0), 0.08, 0.16, radio_socket), union.inputs[0])
    arbol.links.new(_pata(arbol, (-0.50, 0.50, 0.0), (0.50, -0.50, 0.0), 0.23, 0.31, radio_socket), union.inputs[0])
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


def _crear_entradas(ng, entradas):
    for nombre, tipo, defecto, minimo, subtipo in entradas:
        s = ng.interface.new_socket(name=nombre, in_out='INPUT', socket_type=tipo)
        if defecto is not None:
            s.default_value = defecto
        if minimo is not None:
            s.min_value = minimo
        if subtipo is not None:
            s.subtype = subtipo


def _superficie_cojin(ng, malla, tx, ty, semi_ancho, semi_alto, flecha_z, grosor_total):
    """Deforma una cara del cojín con domo central, asentamiento por gravedad y esquinas recogidas."""
    mitad_total = _m(ng, 'MULTIPLY', grosor_total, 0.5)
    ratio_x = _m(ng, 'DIVIDE', mitad_total, semi_ancho)
    ratio_y = _m(ng, 'DIVIDE', mitad_total, semi_alto)

    alpha_x = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', ratio_x, 0.85), 0.45)
    alpha_y = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', ratio_y, 0.85), 0.45)

    def redistribuir(t, alpha):
        lineal = _m(ng, 'MULTIPLY', _m(ng, 'SUBTRACT', 1.0, alpha), t)
        seno = _m(ng, 'MULTIPLY', alpha, _m(ng, 'SINE', _m(ng, 'MULTIPLY', t, math.pi * 0.5)))
        return _m(ng, 'ADD', lineal, seno)

    ux = redistribuir(tx, alpha_x)
    uy = redistribuir(ty, alpha_y)

    # 1. Silueta XY orgánica con recogimiento extra en las esquinas inferiores (ty < 0).
    tx2 = _m(ng, 'MULTIPLY', tx, tx)
    ty2 = _m(ng, 'MULTIPLY', ty, ty)
    inferior = _m(ng, 'MAXIMUM', _m(ng, 'MULTIPLY', ty, -1.0), 0.0)

    pull_x = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', ratio_x, 0.16), 0.09)
    pull_y = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', ratio_y, 0.16), 0.09)
    cintura_x = _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', pull_x, _m(ng, 'SUBTRACT', 1.0, ty2)))
    cintura_y = _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', pull_y, _m(ng, 'SUBTRACT', 1.0, tx2)))

    esquina = _m(ng, 'POWER', _m(ng, 'MULTIPLY', _m(ng, 'ABSOLUTE', tx), _m(ng, 'ABSOLUTE', ty)), 2.6)
    redondeo = _m(ng, 'MINIMUM', _m(ng, 'MULTIPLY', _m(ng, 'ADD', ratio_x, ratio_y), 0.18), 0.17)
    recogido_inf = _m(ng, 'MULTIPLY', 0.055, _m(ng, 'MULTIPLY', inferior, tx2))
    factor_esquina = _m(ng, 'SUBTRACT', 1.0, _m(ng, 'ADD', _m(ng, 'MULTIPLY', redondeo, esquina), recogido_inf))

    x_final = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', ux, semi_ancho), _m(ng, 'MULTIPLY', cintura_x, factor_esquina))
    y_final = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', uy, semi_alto), _m(ng, 'MULTIPLY', cintura_y, factor_esquina))

    # 2. Abultado central tipo domo con ligero desplazamiento gravitacional hacia abajo.
    def envolvente_borde(u):
        base = _m(ng, 'MAXIMUM', _m(ng, 'SUBTRACT', 1.0, _m(ng, 'MULTIPLY', u, u)), 0.0)
        return _m(ng, 'POWER', base, 0.85)

    env_borde = _m(ng, 'MULTIPLY', envolvente_borde(ux), envolvente_borde(uy))
    r2 = _m(ng, 'ADD', _m(ng, 'MULTIPLY', ux, ux), _m(ng, 'MULTIPLY', uy, uy))
    domo_centro = _m(
        ng,
        'DIVIDE',
        _m(ng, 'ADD', 1.0, _m(ng, 'DIVIDE', 0.55, _m(ng, 'MULTIPLY_ADD', r2, 1.9, 1.0))),
        1.55,
    )
    gravedad_z = _m(ng, 'MULTIPLY_ADD', uy, -0.10, 1.0)
    panza = _m(ng, 'MULTIPLY', _m(ng, 'MULTIPLY', env_borde, domo_centro), gravedad_z)

    pos = ng.nodes.new("ShaderNodeCombineXYZ")
    ng.links.new(x_final, pos.inputs["X"])
    ng.links.new(y_final, pos.inputs["Y"])
    ng.links.new(_m(ng, 'MULTIPLY', flecha_z, panza), pos.inputs["Z"])

    setp = ng.nodes.new("GeometryNodeSetPosition")
    ng.links.new(malla, setp.inputs["Geometry"])
    ng.links.new(pos.outputs[0], setp.inputs["Position"])
    return setp.outputs[0]


def obtener_grupo_base():
    """Modificador 1: funda cerrada (frente + dorso soldados) lista para simular física Cloth."""
    if GRUPO_BASE in bpy.data.node_groups:
        return bpy.data.node_groups[GRUPO_BASE]
    ng = bpy.data.node_groups.new(GRUPO_BASE, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    _crear_entradas(ng, [
        ("Ancho", "NodeSocketFloat", 0.40, 0.05, 'DISTANCE'),
        ("Alto", "NodeSocketFloat", 0.40, 0.05, 'DISTANCE'),
        ("Grosor", "NodeSocketFloat", 0.18, 0.02, 'DISTANCE'),
        ("Puntadas ancho", "NodeSocketInt", 133, 1, None),
        ("Puntadas alto", "NodeSocketInt", 133, 1, None),
        ("Color esterilla", "NodeSocketColor", ESTERILLA, None, None),
        ("Color funda", "NodeSocketColor", HUESO, None, None),
        ("Frente abultado", "NodeSocketBool", True, None, None),
    ])

    n, l = ng.nodes, ng.links
    e = n.new("NodeGroupInput").outputs
    salida = n.new("NodeGroupOutput")
    mats = obtener_materiales()
    ancho, alto, grosor = e["Ancho"], e["Alto"], e["Grosor"]
    W, H = e["Puntadas ancho"], e["Puntadas alto"]

    grid = n.new("GeometryNodeMeshGrid")
    l.new(W, grid.inputs["Size X"])
    l.new(H, grid.inputs["Size Y"])
    l.new(_m(ng, 'ADD', W, 1.0), grid.inputs["Vertices X"])
    l.new(_m(ng, 'ADD', H, 1.0), grid.inputs["Vertices Y"])

    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(n.new("GeometryNodeInputPosition").outputs[0], sep.inputs[0])
    x, y = sep.outputs["X"], sep.outputs["Y"]
    uv = n.new("ShaderNodeCombineXYZ")
    l.new(_m(ng, 'ADD', x, _m(ng, 'MULTIPLY', W, 0.5)), uv.inputs["X"])
    l.new(_m(ng, 'ADD', y, _m(ng, 'MULTIPLY', H, 0.5)), uv.inputs["Y"])
    malla = _atributo(ng, grid.outputs["Mesh"], 'POINT', 'FLOAT_VECTOR', ATTR_UV, uv.outputs[0])

    semi_ancho = _m(ng, 'MULTIPLY', ancho, 0.5)
    semi_alto = _m(ng, 'MULTIPLY', alto, 0.5)
    tx = _m(ng, 'DIVIDE', x, _m(ng, 'MULTIPLY', W, 0.5))
    ty = _m(ng, 'DIVIDE', y, _m(ng, 'MULTIPLY', H, 0.5))

    # Frente (ATTR_FRENTE = 1.0).
    mitad = _m(ng, 'MULTIPLY', grosor, 0.5)
    grosor_frente = _interruptor(ng, e["Frente abultado"], 0.0, mitad)
    frente_geo = _superficie_cojin(ng, malla, tx, ty, semi_ancho, semi_alto, grosor_frente, grosor)
    frente = _atributo(ng, frente_geo, 'FACE', 'FLOAT', ATTR_FRENTE, 1.0)
    frente = _atributo(ng, frente, 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color esterilla"])
    frente = _set_material(ng, frente, mats["esterilla"])

    # Dorso (ATTR_FRENTE = 0.0).
    grosor_dorso = _m(ng, 'SUBTRACT', grosor, grosor_frente)
    dorso_geo = _superficie_cojin(ng, malla, tx, ty, semi_ancho, semi_alto, _m(ng, 'MULTIPLY', grosor_dorso, -1.0), grosor)
    girar_caras = n.new("GeometryNodeFlipFaces")
    l.new(dorso_geo, girar_caras.inputs["Mesh"])
    dorso = _atributo(ng, girar_caras.outputs[0], 'FACE', 'FLOAT', ATTR_FRENTE, 0.0)
    dorso = _atributo(ng, dorso, 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color funda"])
    dorso = _set_material(ng, dorso, mats["funda"])

    # Unión cerrada de frente y dorso, orientada de pie mirando hacia -Y.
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
    menor = _cmp(ng, 'LESS_THAN', angulo.outputs["Unsigned Angle"], 1.0)
    aristas = n.new("GeometryNodeSetShadeSmooth")
    aristas.domain = 'EDGE'
    l.new(suave.outputs[0], aristas.inputs["Mesh"])
    l.new(menor, aristas.inputs["Shade Smooth"])

    euler = n.new("FunctionNodeEulerToRotation")
    euler.inputs["Euler"].default_value = (math.pi / 2, 0.0, 0.0)
    girar = n.new("GeometryNodeTransform")
    l.new(aristas.outputs[0], girar.inputs["Geometry"])
    l.new(euler.outputs[0], girar.inputs["Rotation"])
    l.new(girar.outputs[0], salida.inputs[0])
    return ng


def _pos_esquina_cara(arbol, orden_esquina):
    """Posición 3D del vértice `orden_esquina` (0..3) de cada cara cuadriculada."""
    esquina = arbol.nodes.new("GeometryNodeCornersOfFace")
    esquina.inputs["Sort Index"].default_value = orden_esquina
    vertice = arbol.nodes.new("GeometryNodeVertexOfCorner")
    arbol.links.new(esquina.outputs["Corner Index"], vertice.inputs["Corner Index"])
    eval_pos = arbol.nodes.new("GeometryNodeFieldAtIndex")
    eval_pos.domain = 'POINT'
    eval_pos.data_type = 'FLOAT_VECTOR'
    arbol.links.new(vertice.outputs["Vertex Index"], eval_pos.inputs["Index"])
    arbol.links.new(arbol.nodes.new("GeometryNodeInputPosition").outputs[0], _valor(eval_pos.inputs, "Value"))
    return _valor(eval_pos.outputs, "Value")


def obtener_grupo_bordado():
    """Modificador 3: lee la malla deformada por Cloth, instancia puntadas y crea la costura."""
    if GRUPO_BORDADO in bpy.data.node_groups:
        return bpy.data.node_groups[GRUPO_BORDADO]
    ng = bpy.data.node_groups.new(GRUPO_BORDADO, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name="Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    _crear_entradas(ng, [
        ("Puntadas ancho", "NodeSocketInt", 133, 1, None),
        ("Puntadas alto", "NodeSocketInt", 133, 1, None),
        ("Patrón", "NodeSocketImage", None, None, None),
        ("Ignorar fondo", "NodeSocketBool", False, None, None),
        ("Color de fondo", "NodeSocketColor", (1.0, 1.0, 1.0, 1.0), None, None),
        ("Grosor costura", "NodeSocketFloat", 0.0025, 0.0, 'DISTANCE'),
        ("Color funda", "NodeSocketColor", HUESO, None, None),
        ("Radio hebra", "NodeSocketFloat", RADIO_LANA_FINA, 0.10, 'FACTOR'),
        ("Semilla", "NodeSocketInt", 0, 0, None),
    ])

    n, l = ng.nodes, ng.links
    e = n.new("NodeGroupInput").outputs
    salida = n.new("NodeGroupOutput")
    mats = obtener_materiales()
    cuerpo = e["Geometry"]
    W, H = e["Puntadas ancho"], e["Puntadas alto"]

    # 1. Separar caras del frente (es_frente > 0.5) y capturar normal, tangente U y tamaño local de celda.
    es_frente = _leer_atributo(ng, 'FLOAT', ATTR_FRENTE)
    sep_frente = n.new("GeometryNodeSeparateGeometry")
    sep_frente.domain = 'FACE'
    l.new(cuerpo, sep_frente.inputs["Geometry"])
    l.new(_cmp(ng, 'GREATER_THAN', es_frente, 0.5), sep_frente.inputs["Selection"])

    p0 = _pos_esquina_cara(ng, 0)
    p1 = _pos_esquina_cara(ng, 1)
    p2 = _pos_esquina_cara(ng, 2)
    p3 = _pos_esquina_cara(ng, 3)
    vec_u = _vm(ng, 'SCALE', _vm(ng, 'ADD', _vm(ng, 'SUBTRACT', p1, p0), _vm(ng, 'SUBTRACT', p2, p3)), escala=0.5)
    vec_v = _vm(ng, 'SCALE', _vm(ng, 'ADD', _vm(ng, 'SUBTRACT', p3, p0), _vm(ng, 'SUBTRACT', p2, p1)), escala=0.5)
    kx_local = _vm(ng, 'LENGTH', vec_u)
    ky_local = _vm(ng, 'LENGTH', vec_v)
    kz_local = _m(ng, 'MULTIPLY', _m(ng, 'ADD', kx_local, ky_local), 0.5)
    tam_celda = n.new("ShaderNodeCombineXYZ")
    l.new(kx_local, tam_celda.inputs["X"])
    l.new(ky_local, tam_celda.inputs["Y"])
    l.new(kz_local, tam_celda.inputs["Z"])

    frente_datos = _atributo(ng, sep_frente.outputs["Selection"], 'FACE', 'FLOAT_VECTOR', ATTR_NORMAL, n.new("GeometryNodeInputNormal").outputs["Normal"])
    frente_datos = _atributo(ng, frente_datos, 'FACE', 'FLOAT_VECTOR', ATTR_TANGENTE, vec_u)
    frente_datos = _atributo(ng, frente_datos, 'FACE', 'FLOAT_VECTOR', ATTR_CELDA, tam_celda.outputs[0])

    # 2. Convertir cada cara del frente a punto y muestrear el patrón en su UV anclado.
    # Blender convierte automáticamente imágenes sRGB a espacio lineal al muestrearlas.
    puntos = n.new("GeometryNodeMeshToPoints")
    puntos.mode = 'FACES'
    l.new(frente_datos, puntos.inputs["Mesh"])

    sep_uv = n.new("ShaderNodeSeparateXYZ")
    l.new(_leer_atributo(ng, 'FLOAT_VECTOR', ATTR_UV), sep_uv.inputs[0])
    u, v = sep_uv.outputs["X"], sep_uv.outputs["Y"]
    coord = n.new("ShaderNodeCombineXYZ")
    l.new(_m(ng, 'DIVIDE', u, W), coord.inputs["X"])
    l.new(_m(ng, 'DIVIDE', v, H), coord.inputs["Y"])

    imagen = n.new("GeometryNodeImageTexture")
    imagen.interpolation = 'Closest'
    imagen.extension = 'CLIP'
    l.new(e["Patrón"], imagen.inputs["Image"])
    l.new(coord.outputs[0], imagen.inputs["Vector"])
    color = imagen.outputs["Color"]
    puntos_color = _atributo(ng, puntos.outputs["Points"], 'POINT', 'FLOAT_COLOR', ATTR_HILO, color)

    dist_fondo = _vm(ng, 'DISTANCE', color, e["Color de fondo"])
    es_fondo = _bool(ng, 'AND', e["Ignorar fondo"], _cmp(ng, 'LESS_THAN', dist_fondo, 0.05))
    seleccion = _bool(ng, 'AND', _cmp(ng, 'GREATER_EQUAL', u, 0.0), _cmp(ng, 'LESS_EQUAL', u, W))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'GREATER_EQUAL', v, 0.0))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'LESS_EQUAL', v, H))
    seleccion = _bool(ng, 'AND', seleccion, _cmp(ng, 'GREATER_THAN', imagen.outputs["Alpha"], 0.5))
    seleccion = _bool(ng, 'AND', seleccion, _bool(ng, 'NOT', es_fondo))

    # 3. Orientar Z a la normal y X a la tangente U de la tela para que no giren al caer el cojín.
    alinear_z = n.new("FunctionNodeAlignRotationToVector")
    alinear_z.axis = 'Z'
    l.new(_leer_atributo(ng, 'FLOAT_VECTOR', ATTR_NORMAL), alinear_z.inputs["Vector"])

    alinear_x = n.new("FunctionNodeAlignRotationToVector")
    alinear_x.axis = 'X'
    if hasattr(alinear_x, "pivot_axis"):
        alinear_x.pivot_axis = 'Z'
    if "Rotation" in alinear_x.inputs:
        l.new(alinear_z.outputs[0], alinear_x.inputs["Rotation"])
    l.new(_leer_atributo(ng, 'FLOAT_VECTOR', ATTR_TANGENTE), alinear_x.inputs["Vector"])

    eje = n.new("FunctionNodeAxisAngleToRotation")
    eje.inputs["Axis"].default_value = (0.0, 0.0, 1.0)
    l.new(_azar(ng, -0.07, 0.07, e["Semilla"]), eje.inputs["Angle"])
    rotar = n.new("FunctionNodeRotateRotation")
    rotar.rotation_space = 'LOCAL'
    l.new(alinear_x.outputs[0], rotar.inputs["Rotation"])
    l.new(eje.outputs[0], rotar.inputs["Rotate By"])

    escala = _vm(ng, 'SCALE', _leer_atributo(ng, 'FLOAT_VECTOR', ATTR_CELDA),
                 escala=_azar(ng, 0.96, 1.04, _m(ng, 'ADD', e["Semilla"], 1.0)))

    puntadas = n.new("GeometryNodeInstanceOnPoints")
    l.new(puntos_color, puntadas.inputs["Points"])
    l.new(seleccion, puntadas.inputs["Selection"])
    l.new(_cruz(ng, mats["hilo"], e["Radio hebra"]), puntadas.inputs["Instance"])
    l.new(rotar.outputs[0], puntadas.inputs["Rotation"])
    l.new(escala, puntadas.inputs["Scale"])

    # 4. Costura / ribete perimetral.
    es_borde = _bool(ng, 'AND',
                     _cmp(ng, 'GREATER_THAN', es_frente, 0.1),
                     _cmp(ng, 'LESS_THAN', es_frente, 0.9))
    sep_borde = n.new("GeometryNodeSeparateGeometry")
    sep_borde.domain = 'EDGE'
    l.new(cuerpo, sep_borde.inputs["Geometry"])
    l.new(es_borde, sep_borde.inputs["Selection"])

    a_curva = n.new("GeometryNodeMeshToCurve")
    l.new(sep_borde.outputs["Selection"], a_curva.inputs["Mesh"])
    perfil_costura = n.new("GeometryNodeCurvePrimitiveCircle")
    perfil_costura.inputs["Resolution"].default_value = 8
    l.new(e["Grosor costura"], perfil_costura.inputs["Radius"])

    tubo_costura = n.new("GeometryNodeCurveToMesh")
    tubo_costura.inputs["Fill Caps"].default_value = False
    l.new(a_curva.outputs["Curve"], tubo_costura.inputs["Curve"])
    l.new(perfil_costura.outputs["Curve"], tubo_costura.inputs["Profile Curve"])

    suave_costura = n.new("GeometryNodeSetShadeSmooth")
    suave_costura.domain = 'FACE'
    suave_costura.inputs["Shade Smooth"].default_value = True
    l.new(tubo_costura.outputs["Mesh"], suave_costura.inputs["Mesh"])
    costura = _atributo(ng, suave_costura.outputs[0], 'FACE', 'FLOAT_COLOR', ATTR_TELA, e["Color funda"])
    costura = _set_material(ng, costura, mats["funda"])
    costura_final = _interruptor(ng, _cmp(ng, 'GREATER_THAN', e["Grosor costura"], 0.00001), None, costura, tipo='GEOMETRY')

    # 5. Unir funda deformada + cordón de costura + instancias de puntadas.
    todo = n.new("GeometryNodeJoinGeometry")
    l.new(cuerpo, todo.inputs[0])
    l.new(costura_final, todo.inputs[0])
    l.new(puntadas.outputs[0], todo.inputs[0])
    l.new(todo.outputs[0], salida.inputs[0])
    return ng


def tamano_puntada_mm(ancho_cm, alto_cm, w, h):
    """Tamaño de la cruz en milímetros: la dimensión más justa del patrón."""
    return 10.0 * min(ancho_cm / w, alto_cm / h)


def _fijar_entradas(mod, grupo, valores):
    for item in grupo.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name in valores:
            getattr(mod.properties.inputs, item.identifier).value = valores[item.name]


def _set_si_existe(obj, attr, val):
    if hasattr(obj, attr):
        setattr(obj, attr, val)


def _configurar_cloth(mod_cloth, activo, mullido_pct=75.0):
    # t = 1.0 (muy blando, con muchos pliegues) -> t = 0.0 (cojín firme).
    t = max(0.0, min(1.0, mullido_pct / 100.0))

    s = mod_cloth.settings
    _set_si_existe(s, "quality", 6)
    _set_si_existe(s, "mass", 0.00035)
    _set_si_existe(s, "tension_stiffness", 35.0 - 15.0 * t)
    _set_si_existe(s, "compression_stiffness", 25.0 - 13.0 * t)
    _set_si_existe(s, "shear_stiffness", 16.0 - 11.0 * t)
    _set_si_existe(s, "bending_stiffness", 1.2 - 1.05 * t)
    _set_si_existe(s, "bending_damping", 0.8)

    _set_si_existe(s, "use_internal_springs", True)
    _set_si_existe(s, "internal_tension_stiffness", 1.2 - 0.5 * t)
    _set_si_existe(s, "internal_compression_stiffness", 0.8 - 0.6 * t)

    _set_si_existe(s, "use_pressure", True)
    _set_si_existe(s, "uniform_pressure_force", 0.55 + 0.35 * t)
    _set_si_existe(s, "use_pressure_volume", True)
    _set_si_existe(s, "pressure_factor", 1.0)

    c = mod_cloth.collision_settings
    _set_si_existe(c, "use_self_collision", False)
    _set_si_existe(c, "distance_min", 0.004)
    _set_si_existe(c, "friction", 12.0)

    mod_cloth.show_viewport = activo
    mod_cloth.show_render = activo


def crear_cojin(context):
    ajustes = context.scene.cojin_punto_cruz
    imagen = ajustes.imagen
    if imagen is None or imagen.size[0] == 0 or imagen.size[1] == 0:
        raise ValueError("Elige primero la imagen del patrón")
    mm = tamano_puntada_mm(ajustes.ancho, ajustes.alto, imagen.size[0], imagen.size[1])
    if mm < PUNTADA_MINIMA_MM:
        raise ValueError(
            f"Con este patrón la cruz saldría de {_cm(mm)} cm ({_mm(mm)} mm) y el mínimo es 0,30 cm (3,0 mm). "
            "Usa un patrón con menos píxeles o un cojín más grande."
        )
    if imagen.packed_file is None:
        imagen.pack()

    grupo_base = obtener_grupo_base()
    grupo_bordado = obtener_grupo_bordado()

    ob = bpy.data.objects.new(OBJETO, bpy.data.meshes.new(OBJETO))
    ob.location = context.scene.cursor.location
    context.scene.collection.objects.link(ob)

    # 1. Geometría base cerrada
    mod_base = ob.modifiers.new(MOD_BASE, 'NODES')
    mod_base.node_group = grupo_base
    _fijar_entradas(mod_base, grupo_base, {
        "Ancho": ajustes.ancho / 100.0,
        "Alto": ajustes.alto / 100.0,
        "Grosor": ajustes.grosor / 100.0,
        "Puntadas ancho": imagen.size[0],
        "Puntadas alto": imagen.size[1],
        "Color esterilla": ajustes.color_esterilla,
        "Color funda": ajustes.color_funda,
        "Frente abultado": ajustes.frente_abultado,
    })

    # 2. Física de tela blanda con pliegues y relleno compresible
    mod_fisica = ob.modifiers.new(MOD_FISICA, 'CLOTH')
    _configurar_cloth(mod_fisica, ajustes.usar_fisica, ajustes.mullido)

    # 3. Bordado instanciado + cordón de costura sobre la malla deformada
    radio_hebra = RADIO_LANA_FINA if ajustes.tipo_lana == 'FINA' else RADIO_LANA_GRUESA
    mod_bordado = ob.modifiers.new(MOD_BORDADO, 'NODES')
    mod_bordado.node_group = grupo_bordado
    _fijar_entradas(mod_bordado, grupo_bordado, {
        "Puntadas ancho": imagen.size[0],
        "Puntadas alto": imagen.size[1],
        "Patrón": imagen,
        "Ignorar fondo": ajustes.ignorar_fondo,
        "Color de fondo": ajustes.color_fondo,
        "Grosor costura": ajustes.grosor_costura / 1000.0,
        "Color funda": ajustes.color_funda,
        "Radio hebra": radio_hebra,
        "Semilla": 0,
    })

    for o in list(context.selected_objects):
        o.select_set(False)
    ob.select_set(True)
    context.view_layer.objects.active = ob
    return ob


def _actualizar_fisica(self, context):
    ob = context.active_object
    if ob is not None and MOD_FISICA in ob.modifiers:
        _configurar_cloth(ob.modifiers[MOD_FISICA], self.usar_fisica, self.mullido)


def _actualizar_tipo_lana(self, context):
    ob = context.active_object
    if ob is not None and MOD_BORDADO in ob.modifiers:
        mod = ob.modifiers[MOD_BORDADO]
        if mod.node_group is not None:
            radio = RADIO_LANA_FINA if self.tipo_lana == 'FINA' else RADIO_LANA_GRUESA
            _fijar_entradas(mod, mod.node_group, {"Radio hebra": radio})


class CojinAjustes(PropertyGroup):
    ancho: FloatProperty(name="Ancho (cm)", default=40.0, min=5.0, max=300.0)
    alto: FloatProperty(name="Alto (cm)", default=40.0, min=5.0, max=300.0)
    grosor: FloatProperty(name="Grosor (cm)", default=18.0, min=2.0, max=60.0)
    grosor_costura: FloatProperty(
        name="Costura borde (mm)",
        default=2.5,
        min=0.0,
        max=15.0,
        description="Radio del cordón de costura en el borde (0 para costura plana)",
    )
    tipo_lana: EnumProperty(
        name="Tipo de lana",
        description="Calibre de la hebra según el tamaño objetivo de la cruz (0,3 cm fina / 0,5 cm gruesa)",
        items=[
            ('FINA', "Lana fina (cruz ~0,3 cm)", "Hebra fina (~1,5 mm) para cruces de 0,3 cm (3 mm)"),
            ('GRUESA', "Lana gruesa (cruz ~0,5 cm)", "Hebra gruesa (~2,7 mm) para cruces de 0,5 cm (5 mm)"),
        ],
        default='FINA',
        update=_actualizar_tipo_lana,
    )
    imagen: PointerProperty(name="Patrón", type=Image)
    color_esterilla: FloatVectorProperty(name="Color esterilla", subtype='COLOR', size=4, min=0.0, max=1.0, default=ESTERILLA)
    color_funda: FloatVectorProperty(name="Color funda", subtype='COLOR', size=4, min=0.0, max=1.0, default=HUESO)
    ignorar_fondo: BoolProperty(name="Ignorar fondo", default=False)
    color_fondo: FloatVectorProperty(name="Color de fondo", subtype='COLOR', size=4, min=0.0, max=1.0, default=(1.0, 1.0, 1.0, 1.0))
    frente_abultado: BoolProperty(name="Frente abultado", default=True)
    usar_fisica: BoolProperty(
        name="Simular física (Cloth)",
        default=True,
        update=_actualizar_fisica,
        description="Simula el cojín con pliegues blandos y relleno al reproducir la línea de tiempo",
    )
    mullido: FloatProperty(
        name="Mullido",
        default=75.0,
        min=0.0,
        max=100.0,
        subtype='PERCENTAGE',
        update=_actualizar_fisica,
        description="Qué tan blando es el relleno (más alto = más dobleces y esquinas recogidas)",
    )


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


class COJIN_OT_congelar_pose(Operator):
    bl_idname = "cojin.congelar_pose"
    bl_label = "Congelar pose (aplicar física)"
    bl_description = "Fija la forma deformada actual y elimina la simulación para acelerar la escena"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        ob = context.active_object
        return ob is not None and MOD_FISICA in ob.modifiers

    def execute(self, context):
        ob = context.active_object
        if MOD_BASE in ob.modifiers:
            bpy.ops.object.modifier_apply(modifier=MOD_BASE)
        if MOD_FISICA in ob.modifiers:
            bpy.ops.object.modifier_apply(modifier=MOD_FISICA)
        self.report({'INFO'}, "Pose congelada: la física se aplicó y el bordado sigue activo")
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
        columna.prop(ajustes, "grosor_costura")

        self.layout.prop(ajustes, "tipo_lana")
        objetivo_mm = PUNTADA_FINA_MM if ajustes.tipo_lana == 'FINA' else PUNTADA_GRUESA_MM
        ideal_w = max(1, round((ajustes.ancho * 10.0) / objetivo_mm))
        ideal_h = max(1, round((ajustes.alto * 10.0) / objetivo_mm))
        self.layout.label(text=f"Patrón ideal ({_cm(objetivo_mm)} cm): {ideal_w} × {ideal_h} px", icon='GRID')

        fila = self.layout.row(align=True)
        fila.operator("cojin.cargar_patron", icon='FILEBROWSER')
        fila.label(text=ajustes.imagen.name if ajustes.imagen else "Sin patrón")

        self.layout.prop(ajustes, "color_esterilla")
        self.layout.prop(ajustes, "color_funda")
        self.layout.prop(ajustes, "frente_abultado")
        self.layout.prop(ajustes, "ignorar_fondo")
        if ajustes.ignorar_fondo:
            self.layout.prop(ajustes, "color_fondo")

        self.layout.prop(ajustes, "usar_fisica")
        if ajustes.usar_fisica:
            self.layout.prop(ajustes, "mullido")
            self.layout.label(text="Apaga el monitor de Cojín Bordado al simular", icon='INFO')
            ob = context.active_object
            if ob is not None and MOD_FISICA in ob.modifiers:
                self.layout.operator("cojin.congelar_pose", icon='FREEZE')

        imagen = ajustes.imagen
        puntada_valida = True
        if imagen is not None and imagen.size[0] > 0 and imagen.size[1] > 0:
            mm = tamano_puntada_mm(ajustes.ancho, ajustes.alto, imagen.size[0], imagen.size[1])
            if mm < PUNTADA_MINIMA_MM:
                puntada_valida = False
                self.layout.label(text=f"Cruz: {_cm(mm)} cm (mínimo 0,30 cm)", icon='ERROR')
            else:
                self.layout.label(text=f"Cruz: {_cm(mm)} cm ({_mm(mm)} mm) · {imagen.size[0]}×{imagen.size[1]}")
                if mm > 5.5:
                    self.layout.label(text="Cruz > 0,5 cm: usa más píxeles para punto fino", icon='INFO')

        fila_crear = self.layout.row()
        fila_crear.enabled = puntada_valida
        fila_crear.operator("cojin.crear", icon='ADD')


CLASES = (
    CojinAjustes,
    COJIN_OT_crear,
    COJIN_OT_congelar_pose,
    COJIN_OT_cargar_patron,
    COJIN_PT_panel,
)


def register():
    for clase in CLASES:
        bpy.utils.register_class(clase)
    bpy.types.Scene.cojin_punto_cruz = PointerProperty(type=CojinAjustes)


def unregister():
    del bpy.types.Scene.cojin_punto_cruz
    for clase in reversed(CLASES):
        bpy.utils.unregister_class(clase)