"""
Generic Blender 5.2 CAD exporter & studio renderer for LEGO-to-3D-CAD Studio.
Reads build_spec.json, builds all 3D parts, exports:
  - cad/assembly_complete.glb
  - cad/assembly_complete.stl
  - cad/parts/<part_key>.glb & .stl
  - renders/steps/step_NN_full.png, step_NN_mask.png, step_anchors.json
  - renders/parts/<part_key>.png  (frames ALL meshes of multi-part groups)
  - renders/hero_cover.png & hero_final.png
"""

import argparse
import json
import math
import os
import sys
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

CORE_DIR = os.path.dirname(os.path.abspath(__file__))
if CORE_DIR not in sys.path:
    sys.path.insert(0, CORE_DIR)

import brick_engine as be


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    return p.parse_args(argv)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.93, 0.96, 1.0, 1.0)
        bg.inputs["Strength"].default_value = 1.15

    def add_area(name, loc, rot_deg, energy, size, color=(1, 1, 1)):
        ld = bpy.data.lights.new(name=name, type='AREA')
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = Vector(loc)
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        scene.collection.objects.link(lo)

    add_area("Key", (0.65, -0.55, 0.85), (42, 12, 48), 46.0, 0.75, (1.0, 0.98, 0.95))
    add_area("Fill", (-0.70, -0.45, 0.50), (62, -10, -52), 24.0, 0.90, (0.90, 0.95, 1.0))
    add_area("Rim", (-0.20, 0.75, 0.70), (-45, 0, 180), 30.0, 0.80, (1.0, 1.0, 1.0))

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 50.0
    cd.clip_start = 0.005
    cd.clip_end = 10.0
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return scene, cam


def aim(cam, target, az_deg=-38.0, el_deg=26.0, dist=0.5):
    az, el = math.radians(az_deg), math.radians(el_deg)
    t = Vector(target)
    cam.location = t + Vector((dist * math.cos(el) * math.cos(az),
                               dist * math.cos(el) * math.sin(az),
                               dist * math.sin(el)))
    cam.rotation_euler = (t - cam.location).to_track_quat('-Z', 'Y').to_euler()


def compute_bounds(objs):
    pts = []
    for o in objs:
        for c in o.bound_box:
            pts.append(o.matrix_world @ Vector(c))
    if not pts:
        return Vector((0, 0, 0)), Vector((0.05, 0.05, 0.05))
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (mn + mx) * 0.5, (mx - mn)


def export_selected(objs, out_base):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.hide_viewport = False
        o.hide_render = False
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=out_base + ".glb", export_format='GLB',
                              use_selection=True, export_image_format='AUTO')
    try:
        bpy.ops.wm.stl_export(filepath=out_base + ".stl", export_selected_objects=True)
    except Exception as e:
        print(f"STL export skipped for {out_base}: {e}")


def main():
    args = parse_args()
    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)

    out_dir = args.out
    cad_dir = os.path.join(out_dir, "cad")
    cad_parts_dir = os.path.join(cad_dir, "parts")
    steps_dir = os.path.join(out_dir, "renders", "steps")
    parts_dir = os.path.join(out_dir, "renders", "parts")
    for d in (cad_parts_dir, steps_dir, parts_dir):
        os.makedirs(d, exist_ok=True)

    scene, cam = setup_scene()
    step_objs = {}
    all_objs = []
    part_groups = {}  # part_key -> list of objects from first instance

    for step_data in spec.get("steps", []):
        s = int(step_data["step"])
        step_objs[s] = []
        for idx, p in enumerate(step_data.get("parts", [])):
            objs = be.build_part(p, f"s{s:02d}_p{idx:02d}_{p['part_key']}")
            step_objs[s].extend(objs)
            all_objs.extend(objs)
            pk = p["part_key"]
            if pk not in part_groups:
                part_groups[pk] = objs

    center, dims = compute_bounds(all_objs)
    max_dim = max(dims.x, dims.y, dims.z, 0.06)
    base_dist = max_dim * 2.85

    # Export complete 3D CAD assembly
    export_selected(all_objs, os.path.join(cad_dir, "assembly_complete"))

    # Export individual 3D CAD parts
    for pk, grp in part_groups.items():
        export_selected(grp, os.path.join(cad_parts_dir, pk))

    # White emissive mask material
    wmat = bpy.data.materials.new("MASK_WHITE")
    wmat.use_nodes = True
    nt = wmat.node_tree
    nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    em.inputs["Strength"].default_value = 1.0
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(em.outputs["Emission"], out_n.inputs["Surface"])

    # Render all steps + masks
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 800
    anchors = {}
    total_steps = len(step_objs)
    for s in sorted(step_objs.keys()):
        aim(cam, center, -38.0, 26.0, base_dist)
        for k, objs in step_objs.items():
            vis = (k <= s)
            for o in objs:
                o.hide_render = not vis
        scene.render.filepath = os.path.join(steps_dir, f"step_{s:02d}_full.png")
        bpy.ops.render.render(write_still=True)

        # Anchors
        pts = []
        for o in step_objs[s][:3]:
            co = world_to_camera_view(scene, cam, o.matrix_world.translation + Vector((0, 0, 0.008)))
            pts.append([round(float(co.x * 1120), 1), round(float((1.0 - co.y) * 800), 1)])
        anchors[str(s)] = pts

        # Mask of ONLY new pieces
        for k, objs in step_objs.items():
            vis = (k == s)
            for o in objs:
                o.hide_render = not vis
        saved = []
        for o in step_objs[s]:
            saved.append((o, list(o.data.materials)))
            o.data.materials.clear()
            o.data.materials.append(wmat)
        scene.render.filepath = os.path.join(steps_dir, f"step_{s:02d}_mask.png")
        bpy.ops.render.render(write_still=True)
        for o, mats in saved:
            o.data.materials.clear()
            for m in mats:
                o.data.materials.append(m)

    with open(os.path.join(out_dir, "renders", "step_anchors.json"), "w") as f:
        json.dump(anchors, f, indent=2)

    # Render isolated 3D part thumbnails (framing ALL child meshes together)
    scene.render.resolution_x = 240
    scene.render.resolution_y = 240
    for o in all_objs:
        o.hide_render = True
    for pk, grp in part_groups.items():
        for o in grp:
            o.hide_render = False
        gc, gd = compute_bounds(grp)
        gdist = max(gd.x, gd.y, gd.z, 0.025) * 2.55
        aim(cam, gc, -38.0, 28.0, gdist)
        scene.render.filepath = os.path.join(parts_dir, f"{pk}.png")
        bpy.ops.render.render(write_still=True)
        for o in grp:
            o.hide_render = True

    # Render Hero Cover & Final Views
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1120
    for o in all_objs:
        o.hide_render = False
    aim(cam, center, -34.0, 20.0, base_dist * 0.96)
    scene.render.filepath = os.path.join(out_dir, "renders", "hero_cover.png")
    bpy.ops.render.render(write_still=True)

    aim(cam, center, -145.0, 22.0, base_dist * 0.96)
    scene.render.filepath = os.path.join(out_dir, "renders", "hero_final.png")
    bpy.ops.render.render(write_still=True)

    print(f"RENDER COMPLETE: {total_steps} steps, {len(part_groups)} unique CAD parts.")


if __name__ == "__main__":
    main()
