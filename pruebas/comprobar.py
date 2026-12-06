"""Comprobación automática del add-on Cojín punto cruz.

Ejecutar:
  blender -b --factory-startup --python-exit-code 1 --python pruebas/comprobar.py
"""
import math
import os
import sys

import bpy
from mathutils import Vector, kdtree

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import cojin_punto_cruz as cp

TEAL = (0.10, 0.42, 0.45)
MOSTAZA = (0.80, 0.55, 0.10)
AZUL = (0.05, 0.20, 0.30)

ANCHO, ALTO, GROSOR, MARGEN = 0.45, 0.45, 0.12, 0.015


def patron_prueba(w, h):
    """Píxeles opacos (i, j, r, g, b) de un patrón de w × h; j se cuenta desde abajo."""
    pixeles = []
    radio = 0.18 * h
    cx, cy = 0.25 * w, 0.72 * h
    for j in range(h):
        for i in range(w):
            x, y = i + 0.5, j + 0.5
            if (x - cx) ** 2 + (y - cy) ** 2 <= radio ** 2:
                pixeles.append((i, j, *TEAL))
            elif 0.55 * w <= x <= 0.90 * w and 0.10 * h <= y <= 0.40 * h:
                pixeles.append((i, j, *MOSTAZA))
            elif abs(y - x * h / w) < 0.04 * h:
                pixeles.append((i, j, *AZUL))
    return pixeles


def patron_fondo():
    """20 × 20 con fondo blanco opaco y un cuadro central de 6 × 6 en teal."""
    pixeles = [(i, j, 1.0, 1.0, 1.0) for j in range(20) for i in range(20)]
    for j in range(7, 13):
        for i in range(7, 13):
            pixeles[j * 20 + i] = (i, j, *TEAL)
    return pixeles


def guardar_patron(pixeles, w, h, ruta):
    """Guarda el patrón como PNG y lo devuelve cargado desde disco."""
    img = bpy.data.images.new("patron", w, h, alpha=True)
    datos = [0.0] * (w * h * 4)
    for i, j, r, g, b in pixeles:
        k = (j * w + i) * 4
        datos[k:k + 4] = (r, g, b, 1.0)
    img.pixels = datos
    img.filepath_raw = ruta
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)
    return bpy.data.images.load(ruta)


def entrada(mod, nombre):
    """La entrada del modificador con ese nombre."""
    for item in mod.node_group.interface.items_tree:
        if item.item_type == 'SOCKET' and item.in_out == 'INPUT' and item.name == nombre:
            return getattr(mod.properties.inputs, item.identifier)
    raise KeyError(nombre)


def malla_evaluada(ob):
    bpy.context.view_layer.update()
    return ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data


def instancias(ob):
    """Posiciones de las instancias del cojín y materiales de sus mallas."""
    bpy.context.view_layer.update()
    posiciones, materiales = [], set()
    for inst in bpy.context.evaluated_depsgraph_get().object_instances:
        if inst.is_instance and inst.parent.original == ob:
            posiciones.append(inst.matrix_world.translation.copy())
            materiales.update(m.name for m in inst.object.data.materials if m)
    return posiciones, materiales


def sin_nan(me):
    return all(math.isfinite(c) for v in me.vertices for c in v.co)


def lineal(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def colores_hilo(ob):
    """Colores de las puntadas, leídos de una copia del grupo que solo saca las instancias realizadas."""
    mod = ob.modifiers[0]
    original = mod.node_group
    copia = original.copy()
    salida = next(n for n in copia.nodes if n.bl_idname == "NodeGroupOutput")
    puntadas = next(n for n in copia.nodes if n.bl_idname == "GeometryNodeInstanceOnPoints")
    realizar = copia.nodes.new("GeometryNodeRealizeInstances")
    copia.links.new(puntadas.outputs[0], realizar.inputs[0])
    copia.links.remove(salida.inputs[0].links[0])
    copia.links.new(realizar.outputs[0], salida.inputs[0])
    mod.node_group = copia
    me = malla_evaluada(ob)
    colores = {tuple(round(c, 4) for c in d.color[:3]) for d in me.attributes[cp.ATTR_HILO].data}
    mod.node_group = original
    bpy.data.node_groups.remove(copia)
    return sorted(colores)


def posiciones_esperadas(pixeles, w, h):
    """Posición de la cruz de cada píxel opaco, con las mismas fórmulas del add-on."""
    s = max(min((ANCHO - 2 * MARGEN) / w, (ALTO - 2 * MARGEN) / h), 0.0005)
    mx = round((ANCHO / s - w) / 2)
    my = round((ALTO / s - h) / 2)
    kx = ANCHO / (w + 2 * mx)
    ky = ALTO / (h + 2 * my)
    esperadas = []
    for i, j, *_ in pixeles:
        x = (i + 0.5 - w / 2) * kx
        z = (j + 0.5 - h / 2) * ky
        esperadas.append(Vector((x, 0.0, z)))  # el frente es plano (esterilla)
    return esperadas


def crear(ajustes, pixeles, w, h, nombre):
    ruta = os.path.join(RAIZ, "pruebas", nombre)
    ajustes.imagen = guardar_patron(pixeles, w, h, ruta)
    assert bpy.ops.cojin.crear() == {'FINISHED'}
    return bpy.context.view_layer.objects.active


def comprobar():
    cp.register()
    ajustes = bpy.context.scene.cojin_punto_cruz
    ajustes.ancho, ajustes.alto = ANCHO * 100, ALTO * 100
    ajustes.grosor, ajustes.margen = GROSOR * 100, MARGEN * 100

    objetos = len(bpy.data.objects)
    ajustes.imagen = None
    # Un operador que reporta ERROR lanza RuntimeError al llamarlo desde Python.
    try:
        resultado = bpy.ops.cojin.crear()
    except RuntimeError as e:
        resultado = {'CANCELLED'} if "patrón" in str(e) else None
    assert resultado == {'CANCELLED'}, resultado
    assert len(bpy.data.objects) == objetos, "se creó un cojín sin patrón"
    assert abs(cp.tamano_puntada_mm(45, 45, 1.5, 200, 150) - 2.1) < 0.01

    objetos = len(bpy.data.objects)
    ajustes.imagen = guardar_patron(patron_prueba(200, 150), 200, 150, os.path.join(RAIZ, "pruebas", "patron_prueba.png"))
    try:
        resultado = bpy.ops.cojin.crear()
    except RuntimeError as e:
        resultado = {'CANCELLED'} if "mínimo" in str(e) else None
    assert resultado == {'CANCELLED'}, resultado
    assert len(bpy.data.objects) == objetos, "se creó un cojín con la puntada menor que el mínimo"

    w, h = 80, 60
    pixeles = patron_prueba(w, h)
    ob = crear(ajustes, pixeles, w, h, "patron_prueba.png")
    assert ob is not None and ob.name == cp.OBJETO, ob
    mod = ob.modifiers[0]
    assert mod.type == 'NODES', mod.type
    for nombre, valor in {"Ancho": ANCHO, "Alto": ALTO, "Grosor": GROSOR, "Margen": MARGEN,
                          "Puntadas ancho": w, "Puntadas alto": h}.items():
        assert abs(entrada(mod, nombre).value - valor) < 1e-6, nombre
    assert entrada(mod, "Patrón").value == ajustes.imagen
    assert tuple(entrada(mod, "Color esterilla").value) == tuple(ajustes.color_esterilla)
    assert tuple(entrada(mod, "Color funda").value) == tuple(ajustes.color_funda)
    assert ajustes.imagen.packed_file is not None, "la imagen del patrón no está empaquetada"

    me = malla_evaluada(ob)
    assert sin_nan(me), "hay vértices con NaN"
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    assert abs((max(xs) - min(xs)) - ANCHO) < 0.001, (min(xs), max(xs))
    assert abs((max(ys) - min(ys)) - GROSOR) < 0.001, (min(ys), max(ys))
    assert abs((max(zs) - min(zs)) - ALTO) < 0.001, (min(zs), max(zs))
    for v in me.vertices:
        if abs(v.co.x) > 0.2249 or abs(v.co.z) > 0.2249:
            assert abs(v.co.y) < 1e-5, tuple(v.co)
    assert me.attributes.get(cp.ATTR_UV) is not None
    assert me.attributes.get(cp.ATTR_TELA) is not None
    # En Blender 5.3 toda malla evaluada trae una casilla de material vacía que ninguna cara usa.
    usados = {me.materials[p.material_index].name for p in me.polygons}
    assert usados == {"Esterilla", "Tela funda"}, usados

    entrada(mod, "Ancho").value = 0.10
    entrada(mod, "Margen").value = 0.50
    assert sin_nan(malla_evaluada(ob)), "hay NaN con el margen mayor que el cojín"
    # Margen mayor que el cojín y cojín no cuadrado: el borde sigue en y = 0.
    entrada(mod, "Ancho").value = 0.05
    entrada(mod, "Alto").value = 0.45
    malla = malla_evaluada(ob)
    borde = [v.co for v in malla.vertices if abs(v.co.x) > 0.0249 or abs(v.co.z) > 0.2249]
    assert borde, "no hay vértices en el borde"
    assert all(abs(c.y) < 1e-5 for c in borde), "el borde no está en y = 0 con margen enorme"
    assert sin_nan(malla), "hay NaN con margen enorme"
    entrada(mod, "Ancho").value = ANCHO
    entrada(mod, "Alto").value = ALTO
    entrada(mod, "Margen").value = MARGEN

    # Frente abultado: el frente también abomba y el grosor total se mantiene.
    entrada(mod, "Frente abultado").value = True
    malla = malla_evaluada(ob)
    ys = [v.co.y for v in malla.vertices]
    assert min(ys) < -0.05, "el frente no abomba con 'Frente abultado'"
    assert abs((max(ys) - min(ys)) - GROSOR) < 0.001, "el grosor cambia con 'Frente abultado'"
    entrada(mod, "Frente abultado").value = False

    posiciones, materiales = instancias(ob)
    assert len(posiciones) == len(pixeles), (len(posiciones), len(pixeles))
    assert materiales == {"Hilo punto cruz"}, materiales
    esperados = sorted({tuple(round(lineal(c), 4) for c in color) for _, _, *color in pixeles})
    obtenidos = colores_hilo(ob)
    assert len(obtenidos) == len(esperados), (obtenidos, esperados)
    for obtenido, esperado in zip(obtenidos, esperados):
        assert all(abs(a - b) < 0.003 for a, b in zip(obtenido, esperado)), (obtenido, esperado)
    esperadas = posiciones_esperadas(pixeles, w, h)
    arbol = kdtree.KDTree(len(esperadas))
    for indice, p in enumerate(esperadas):
        arbol.insert(p, indice)
    arbol.balance()
    for p in posiciones:
        _, _, distancia = arbol.find(p)
        assert distancia < 0.0005, (tuple(p), distancia)

    fondo = patron_fondo()
    ajustes.ignorar_fondo = False
    ob = crear(ajustes, fondo, 20, 20, "patron_fondo.png")
    assert len(instancias(ob)[0]) == 400
    ajustes.ignorar_fondo = True
    ajustes.color_fondo = (1.0, 1.0, 1.0, 1.0)
    ob = crear(ajustes, fondo, 20, 20, "patron_fondo.png")
    assert len(instancias(ob)[0]) == 36
    print("OK")


if __name__ == "__main__":
    comprobar()
