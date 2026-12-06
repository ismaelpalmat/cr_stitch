"""Render de prueba del cojín de punto cruz: plano completo y primer plano.

Ejecutar:
  blender -b --factory-startup --python-exit-code 1 --python pruebas/render_prueba.py
"""
import math
import os
import sys

import bpy

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cojin_punto_cruz as cp
from comprobar import patron_prueba, guardar_patron


def patron_relleno(w, h):
    """Cobertura total: fondo blanco (también se borda) y las formas de prueba encima."""
    pixeles = [(i, j, 1.0, 1.0, 1.0) for j in range(h) for i in range(w)]
    for i, j, r, g, b in patron_prueba(w, h):
        pixeles[j * w + i] = (i, j, r, g, b)
    return pixeles


def render():
    cp.register()
    escena = bpy.context.scene
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    ajustes = escena.cojin_punto_cruz
    ruta = os.path.join(RAIZ, "pruebas", "patron_prueba.png")
    ajustes.imagen = guardar_patron(patron_relleno(72, 72), 72, 72, ruta)
    bpy.ops.cojin.crear()

    camara = bpy.data.objects.new("Cámara", bpy.data.cameras.new("Cámara"))
    camara.rotation_euler = (math.pi / 2, 0.0, 0.0)
    escena.collection.objects.link(camara)
    escena.camera = camara

    area = bpy.data.objects.new("Luz de área", bpy.data.lights.new("Luz de área", 'AREA'))
    area.data.energy = 6
    area.data.size = 0.5
    area.location = (-0.35, -0.45, 0.45)
    area.rotation_euler = (math.radians(50), 0.0, math.radians(-35))
    escena.collection.objects.link(area)

    sol = bpy.data.objects.new("Sol", bpy.data.lights.new("Sol", 'SUN'))
    sol.data.energy = 1.0
    sol.rotation_euler = (math.radians(55), 0.0, math.radians(-25))
    escena.collection.objects.link(sol)

    escena.render.engine = 'CYCLES'
    escena.cycles.samples = 64
    escena.view_settings.view_transform = 'Standard'
    escena.render.resolution_x = 1200
    escena.render.resolution_y = 900
    for nombre, distancia in (("render_prueba_completo.png", 1.0), ("render_prueba.png", 0.25)):
        camara.location = (0.0, -distancia, 0.0)
        escena.render.filepath = os.path.join(RAIZ, "pruebas", nombre)
        bpy.ops.render.render(write_still=True)
    print("OK")


if __name__ == "__main__":
    render()
