"""Tiny Blender smoke test: validates actual animation render, not visual quality.
Replace with your own generate.py implementing the same CLI.
"""
import argparse, math, sys
from pathlib import Path
import bpy
from mathutils import Vector

def args():
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--seconds", type=int, default=2)
    p.add_argument("--fps", type=int, default=8)
    p.add_argument("--width", type=int, default=270)
    p.add_argument("--height", type=int, default=480)
    p.add_argument("--samples", type=int, default=4)
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])

a = args()
frames = Path(a.out).resolve() / "frames"
frames.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = a.samples
scene.cycles.use_denoising = True
scene.render.resolution_x = a.width
scene.render.resolution_y = a.height
scene.render.resolution_percentage = 100
scene.render.fps = a.fps
scene.frame_start = 1
scene.frame_end = a.seconds * a.fps
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.filepath = str(frames / "frame_")
scene.world = bpy.data.worlds.new("Studio World")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.18,0.23,0.32,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55

def material(name, color, roughness):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color,1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color,1)
    bsdf.inputs["Roughness"].default_value = roughness
    return m

bpy.ops.mesh.primitive_plane_add(size=200)
floor = bpy.context.object
floor.data.materials.append(material("Warm floor", (0.12,0.24,0.24),0.8))
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.85, location=(0,0,1))
orb = bpy.context.object
orb.data.materials.append(material("Amber", (0.97,0.36,0.05),0.28))
for poly in orb.data.polygons: poly.use_smooth = True
for frame,x,z in [(1,-0.9,0.85), (max(2,scene.frame_end//2),0,1.8), (scene.frame_end,0.9,0.85)]:
    orb.location = (x,0,z)
    orb.keyframe_insert(data_path="location",frame=frame)
bpy.ops.object.camera_add(location=(4.2,-7.5,3.0))
camera = bpy.context.object
camera.rotation_euler = (Vector((0,0,1.1))-camera.location).to_track_quat("-Z","Y").to_euler()
camera.data.lens = 48
scene.camera = camera
for loc,power,size in [((1,-4,5),850,4),((-3,1,3),650,3)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    light = bpy.context.object
    light.data.energy = power
    light.data.shape = "DISK"
    light.data.size = size
    light.rotation_euler = (Vector((0,0,1))-light.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.render.render(animation=True)
