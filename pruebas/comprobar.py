"""Comprobación automática del add-on Cojín punto cruz.

Ejecutar:
  blender -b --factory-startup --python-exit-code 1 --python pruebas/comprobar.py
"""
import math
import os
import sys

import bpy

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

import cojin_punto_cruz as cp

TEAL = (0.10, 0.42, 0.45)
MOSTAZA = (0.80, 0.55, 0.10)
AZUL = (0.05, 0.20, 0.30)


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


def guardar_patron(pixeles, w, h, ruta):
    """Guarda el patrón como PNG con transparencia y lo devuelve cargado desde disco."""
    img = bpy.data.images.new("patron_prueba", w, h, alpha=True)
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


def sin_nan(me):
    return all(math.isfinite(c) for v in me.vertices for c in v.co)


def comprobar():
    cp.register()
    ajustes = bpy.context.scene.cojin_punto_cruz
    w, h = 200, 150
    pixeles = patron_prueba(w, h)
    ruta = os.path.join(RAIZ, "pruebas", "patron_prueba.png")
    ajustes.ancho = 45.0
    ajustes.alto = 45.0
    ajustes.grosor = 12.0
    ajustes.margen = 1.5
    ajustes.imagen = guardar_patron(pixeles, w, h, ruta)
    resultado = bpy.ops.cojin.crear()
    assert resultado == {'FINISHED'}, resultado

    ob = bpy.context.view_layer.objects.active
    assert ob is not None and ob.name == cp.OBJETO, ob
    mod = ob.modifiers[0]
    assert mod.type == 'NODES', mod.type

    me = malla_evaluada(ob)
    assert sin_nan(me), "hay vértices con NaN"
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    assert abs((max(xs) - min(xs)) - 0.45) < 0.001, (min(xs), max(xs))
    assert abs((max(ys) - min(ys)) - 0.12) < 0.001, (min(ys), max(ys))
    assert abs((max(zs) - min(zs)) - 0.45) < 0.001, (min(zs), max(zs))
    for v in me.vertices:
        if abs(v.co.x) > 0.2249 or abs(v.co.z) > 0.2249:
            assert abs(v.co.y) < 1e-5, tuple(v.co)
    assert me.attributes.get(cp.ATTR_UV) is not None
    assert me.attributes.get(cp.ATTR_TELA) is not None
    # En Blender 5.3 toda malla evaluada trae una casilla de material vacía que ninguna cara usa.
    usados = {me.materials[p.material_index].name for p in me.polygons}
    assert usados == {"Tela Aida", "Tela funda"}, usados

    entrada(mod, "Ancho").value = 0.10
    entrada(mod, "Margen").value = 0.50
    assert sin_nan(malla_evaluada(ob)), "hay NaN con el margen mayor que el cojín"
    print("OK")


if __name__ == "__main__":
    comprobar()
