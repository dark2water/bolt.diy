"""The bouncing creature as a real 3D model. Blender runs this, not Python:

blender -b -P models/mascot.py                 models/mascot.glb and out/mascot.png
blender -b -P models/mascot.py -- --stretch .6 the same creature, squashed

Same design as film.html: round orange body, two dark eyes, light from the upper left.
"""
import argparse, math, pathlib, sys
import bpy
from mathutils import Vector

ROOT = pathlib.Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument('--stretch', type=float, default=1.0, help='height, .6 to 1.16; the volume is kept')
ap.add_argument('--yaw', type=float, default=25, help='degrees he looks to his side')
ap.add_argument('--size', type=int, default=800)
ap.add_argument('--samples', type=int, default=96)
args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def material(name, hexa, rough):
    def linear(c):
        return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    s = m.node_tree.nodes['Principled BSDF']
    s.inputs['Base Color'].default_value = [linear(int(hexa[i:i + 2], 16) / 255) for i in (0, 2, 4)] + [1]
    s.inputs['Roughness'].default_value = rough
    return m


def ball(name, mat, at=(0, 0, 0), scale=(1, 1, 1), parent=None, detail=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=detail, ring_count=detail // 2)
    o = bpy.context.object
    o.name, o.location, o.scale, o.parent = name, at, scale, parent
    o.data.materials.append(mat)
    bpy.ops.object.shade_smooth()
    return o


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
body = ball('mascot', material('body', 'D97757', .6), detail=128)
dark, cream = material('eye', '2A1E1A', .25), material('glint', 'F6E9CF', .4)
for side in (-1, 1):                            # he faces -Y, towards the camera
    q, up = side * math.radians(17), math.radians(6)
    d = Vector((math.sin(q) * math.cos(up), -math.cos(q) * math.cos(up), math.sin(up)))
    eye = ball(f'eye_{"LR"[side > 0]}', dark, d * .97, (.12, .05, .165), body)
    eye.rotation_euler = (-up, 0, q)
    ball(f'glint_{"LR"[side > 0]}', cream, (-.3, -.9, .38), (.27, .3, .2), eye)
wide = 1 / math.sqrt(args.stretch)
body.scale = (wide, wide, args.stretch)
body.location.z = args.stretch                  # he stands on z = 0
# turn him with an empty, so the squash stays straight up and down
turn = bpy.data.objects.new('mascot_root', None)
scene.collection.objects.link(turn)
body.parent = turn
turn.rotation_euler.z = math.radians(args.yaw)

bpy.ops.export_scene.gltf(filepath=str(ROOT / 'models/mascot.glb'), export_apply=True)


def look_at(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat('-Z', 'Y').to_euler()


cam = bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))
cam.location, cam.data.lens = (0, -9, 1.3), 85
look_at(cam, (0, 0, 1))
key = bpy.data.objects.new('key', bpy.data.lights.new('key', 'AREA'))
key.location, key.data.energy, key.data.size = (-4, -5, 6), 700, 3
look_at(key, (0, 0, 1))
for o in (cam, key):
    scene.collection.objects.link(o)
scene.camera = cam
scene.world = bpy.data.worlds.new('world')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 5
scene.world.node_tree.nodes['Background'].inputs['Color'].default_value = (.07, .09, .09, 1)

r = scene.render
r.engine, r.film_transparent = 'CYCLES', True
scene.cycles.samples, scene.cycles.seed, scene.cycles.use_denoising = args.samples, 1, False
scene.view_settings.view_transform = 'Standard'
r.resolution_x = r.resolution_y = args.size
r.image_settings.color_mode = 'RGBA'
(ROOT / 'out').mkdir(exist_ok=True)
r.filepath = str(ROOT / 'out/mascot.png')
bpy.ops.render.render(write_still=True)
print('wrote models/mascot.glb and out/mascot.png')
