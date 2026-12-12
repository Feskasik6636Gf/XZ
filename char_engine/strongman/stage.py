"""Render setup, cameras and output helpers."""
import math
import bpy
from mathutils import Vector
from .shade import hexc


def setup(res=(1080, 1080), samples=24, transparent=True, engine="CYCLES"):
    sc = bpy.context.scene
    sc.render.engine = engine
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.filter_size = 1.2
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    if engine == "CYCLES":
        c = sc.cycles
        c.samples = samples
        c.use_denoising = False
        c.use_adaptive_sampling = False
        c.max_bounces = 0
        c.diffuse_bounces = 0
        c.glossy_bounces = 0
        c.transmission_bounces = 0
        c.transparent_max_bounces = 64
        c.device = "CPU"
        try:
            sc.render.threads_mode = "AUTO"
        except Exception:
            pass
    w = bpy.data.worlds.new("W")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    sc.world = w
    return sc


def camera(name, loc, target, lens=50, sensor=36):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = sensor
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    look(cam, loc, target)
    bpy.context.scene.camera = cam
    return cam


def look(cam, loc, target, roll=0.0):
    cam.location = loc
    d = Vector(target) - Vector(loc)
    q = d.to_track_quat("-Z", "Y")
    if roll:
        from mathutils import Quaternion
        q = Quaternion(d.normalized(), math.radians(roll)) @ q
    cam.rotation_euler = q.to_euler()


def render(path):
    sc = bpy.context.scene
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
