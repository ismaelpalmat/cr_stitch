"""Comprobación automática del add-on de cojines de punto cruz.

Se ejecuta con:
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


def patron_prueba(w, h):
    """Píxeles opacos (i, j, r, g, b) del patrón de prueba; j se cuenta desde abajo."""
    pixeles = []
    radio = 0.2 * min(w, h)
    for j in range(h):
        for i in range(w):
            if (i + 0.5 - 0.25 * w) ** 2 + (j + 0.5 - 0.75 * h) ** 2 <= radio ** 2:
                pixeles.append((i, j, 0.10, 0.42, 0.45))
            elif 0.55 * w <= i < 0.9 * w and 0.1 * h <= j < 0.4 * h:
                pixeles.append((i, j, 0.80, 0.55, 0.10))
            elif abs(i / w - j / h) < 0.05:
                pixeles.append((i, j, 0.05, 0.20, 0.30))
    return pixeles


def _entrada(mod, nombre):
    for item in mod.node_group.interface.items_tree:
        if item.in_out == 'INPUT' and item.name == nombre:
            return getattr(mod.properties.inputs, item.identifier)
    raise KeyError(nombre)


def _extension(malla, eje):
    valores = [v.co[eje] for v in malla.vertices]
    return max(valores) - min(valores)


if __name__ == "__main__":
    cp.register()

    w, h = 200, 150
    imagen = bpy.data.images.new("patron_prueba", w, h, alpha=True)
    datos = [0.0] * (w * h * 4)
    for i, j, r, g, b in patron_prueba(w, h):
        datos[(j * w + i) * 4:(j * w + i) * 4 + 4] = (r, g, b, 1.0)
    imagen.pixels = datos
    ruta = os.path.join(RAIZ, "pruebas", "patron_prueba.png")
    imagen.filepath_raw = ruta
    imagen.file_format = 'PNG'
    imagen.save()
    imagen = bpy.data.images.load(ruta)

    ajustes = bpy.context.scene.cojin_punto_cruz
    ajustes.ancho = 45.0
    ajustes.alto = 45.0
    ajustes.grosor = 12.0
    ajustes.margen = 1.5
    ajustes.imagen = imagen

    bpy.ops.cojin.crear()
    ob = bpy.context.view_layer.objects.active
    assert ob.name == cp.OBJETO, ob.name
    assert any(m.type == 'NODES' for m in ob.modifiers), "falta el modificador NODES"
    mod = ob.modifiers[0]

    bpy.context.view_layer.update()
    malla = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert abs(_extension(malla, 0) - 0.45) <= 0.001, _extension(malla, 0)
    assert abs(_extension(malla, 1) - 0.12) <= 0.001, _extension(malla, 1)
    assert abs(_extension(malla, 2) - 0.45) <= 0.001, _extension(malla, 2)

    borde = [v.co for v in malla.vertices if abs(v.co.x) > 0.2249 or abs(v.co.z) > 0.2249]
    assert borde, "no hay vértices en el borde"
    assert all(abs(c.y) < 1e-5 for c in borde), "el borde no está en y = 0"
    assert not any(math.isnan(c) for v in malla.vertices for c in v.co), "hay NaN"

    atributos = {a.name for a in malla.attributes}
    assert cp.ATTR_UV in atributos, atributos
    assert cp.ATTR_TELA in atributos, atributos
    # Blender añade un hueco vacío sin usar a la malla evaluada; no cuenta como material.
    assert sorted(m.name for m in malla.materials if m) == ["Tela Aida", "Tela funda"], [
        m.name for m in malla.materials if m]

    _entrada(mod, "Ancho").value = 0.10
    _entrada(mod, "Margen").value = 0.50
    bpy.context.view_layer.update()
    malla = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    assert abs(_extension(malla, 0) - 0.10) <= 0.001, "el modificador no se ha reevaluado"
    assert not any(math.isnan(c) for v in malla.vertices for c in v.co), "hay NaN con margen enorme"

    # Margen mayor que el cojín y cojín no cuadrado: el borde sigue en y = 0.
    _entrada(mod, "Ancho").value = 0.05
    _entrada(mod, "Alto").value = 0.45
    _entrada(mod, "Margen").value = 0.50
    bpy.context.view_layer.update()
    malla = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    borde = [v.co for v in malla.vertices if abs(v.co.x) > 0.0249 or abs(v.co.z) > 0.2249]
    assert borde, "no hay vértices en el borde"
    assert all(abs(c.y) < 1e-5 for c in borde), "el borde no está en y = 0 con margen enorme"
    assert not any(math.isnan(c) for v in malla.vertices for c in v.co), "hay NaN con margen enorme"

    print("OK")
