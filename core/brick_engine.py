"""
Generalized parametric 3D LEGO brick & part engine for Blender 5.2+.
Supports any brick(w,d,h), plate(w,d), tile(w,d), round_brick, slope, slope_inv,
arch, fence, window, door, flag, barrel, cannon, and fallback shapes.
"""

import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

STUD = 0.0080
PLATE = 0.0032
STUD_R = 0.0024
STUD_H = 0.0017
BEVEL_W = 0.00022
TOL = 0.00008

PALETTE = {
    "BROWN":        (0.42, 0.21, 0.09, 1.0),
    "DARK_BROWN":   (0.24, 0.12, 0.05, 1.0),
    "BLACK":        (0.11, 0.12, 0.15, 1.0),
    "WHITE":        (0.95, 0.96, 0.98, 1.0),
    "RED":          (0.82, 0.09, 0.12, 1.0),
    "YELLOW":       (0.97, 0.78, 0.02, 1.0),
    "LIGHT_GRAY":   (0.68, 0.71, 0.75, 1.0),
    "DARK_GRAY":    (0.32, 0.35, 0.39, 1.0),
    "GOLD":         (0.90, 0.67, 0.07, 1.0),
    "BLUE":         (0.09, 0.36, 0.72, 1.0),
    "GREEN":        (0.15, 0.54, 0.27, 1.0),
    "TRANS_ORANGE": (1.00, 0.45, 0.02, 0.85),
    "TRANS_YELLOW": (1.00, 0.88, 0.18, 0.85),
    "CREAM":        (0.96, 0.92, 0.80, 1.0),
}

_MAT_CACHE = {}


def _srgb_to_lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def get_material(name):
    if name in _MAT_CACHE and _MAT_CACHE[name].name in bpy.data.materials:
        return _MAT_CACHE[name]
    rgba = PALETTE.get(name, (0.68, 0.71, 0.75, 1.0))
    mat = bpy.data.materials.new(name=f"LEGO_{name}")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    lin = (_srgb_to_lin(rgba[0]), _srgb_to_lin(rgba[1]), _srgb_to_lin(rgba[2]), rgba[3])
    bsdf.inputs["Base Color"].default_value = lin
    bsdf.inputs["Roughness"].default_value = 0.22
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.55
    if name == "GOLD":
        bsdf.inputs["Metallic"].default_value = 0.65
    elif name in ("TRANS_ORANGE", "TRANS_YELLOW"):
        bsdf.inputs["Roughness"].default_value = 0.08
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = lin
            bsdf.inputs["Emission Strength"].default_value = 2.0
    _MAT_CACHE[name] = mat
    return mat


def _add_box(bm, cx, cy, cz, sx, sy, sz):
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def _add_cyl(bm, cx, cy, cz, r, h, segs=14, axis='Z'):
    rot = Matrix.Identity(4) if axis == 'Z' else (
        Matrix.Rotation(math.pi / 2, 4, 'Y') if axis == 'X' else Matrix.Rotation(math.pi / 2, 4, 'X')
    )
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r, radius2=r, depth=h, matrix=Matrix.Translation((cx, cy, cz)) @ rot)


def _add_studs(bm, w, d, z_top):
    for ix in range(max(1, int(w))):
        for iy in range(max(1, int(d))):
            sx = (ix - (w - 1) / 2.0) * STUD
            sy = (iy - (d - 1) / 2.0) * STUD
            _add_cyl(bm, sx, sy, z_top + STUD_H * 0.5, STUD_R, STUD_H, segs=12)


def _finish(bm, name, color, step, loc, rot_deg, part_key, smooth=False, bevel=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel and len(bm.edges) > 0:
        sharp = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > 0.45]
        if sharp:
            try:
                bmesh.ops.bevel(bm, geom=sharp, offset=BEVEL_W, segments=1, affect='EDGES', clamp_overlap=True)
            except Exception:
                pass
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        for p in mesh.polygons:
            p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(get_material(color))
    obj.location = Vector((loc[0] * STUD, loc[1] * STUD, loc[2] * PLATE))
    obj.rotation_euler = Euler(tuple(math.radians(a) for a in rot_deg), 'XYZ')
    obj["step"] = int(step)
    obj["part_key"] = part_key
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_part(spec, unique_name):
    """Build one Blender object (or list of objects) from a normalized part dict."""
    ptype = spec.get("part_type", "brick")
    w = max(1, int(spec.get("w", 2)))
    d = max(1, int(spec.get("d", 2)))
    hp = max(1, int(spec.get("h_plates", 3)))
    color = spec.get("color", "LIGHT_GRAY")
    step = int(spec.get("step", 1))
    loc = spec.get("loc", [0, 0, 0])
    rot = spec.get("rot_deg", [0, 0, 0])
    pkey = spec.get("part_key", f"{ptype}_{w}x{d}x{hp}_{color}")

    bm = bmesh.new()
    sx, sy, sz = w * STUD - TOL, d * STUD - TOL, hp * PLATE - TOL

    if ptype in ("brick", "plate", "tile"):
        _add_box(bm, 0, 0, sz * 0.5, sx, sy, sz)
        if ptype != "tile":
            _add_studs(bm, w, d, sz)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey)]

    if ptype == "round_brick":
        _add_cyl(bm, 0, 0, sz * 0.5, min(w, d) * STUD * 0.48, sz, segs=18)
        _add_cyl(bm, 0, 0, sz + STUD_H * 0.5, STUD_R, STUD_H, segs=14)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey, smooth=True)]

    if ptype in ("slope", "slope_inv"):
        hx, hy, hz = sx * 0.5, sy * 0.5, sz
        if ptype == "slope":
            pts = [(-hx, -hy, 0), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, 0),
                   (-hx, -hy, PLATE * 0.55), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, PLATE * 0.55)]
        else:
            pts = [(-hx, -hy, hz - PLATE * 0.55), (hx, -hy, 0), (hx, hy, 0), (-hx, hy, hz - PLATE * 0.55),
                   (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        v = [bm.verts.new(p) for p in pts]
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]:
            bm.faces.new([v[i] for i in f])
        return [_finish(bm, unique_name, color, step, loc, rot, pkey)]

    if ptype == "arch":
        pw = STUD * 0.85
        _add_box(bm, -sx * 0.5 + pw * 0.5, 0, sz * 0.5, pw, sy, sz)
        _add_box(bm, sx * 0.5 - pw * 0.5, 0, sz * 0.5, pw, sy, sz)
        _add_box(bm, 0, 0, sz - PLATE * 0.5, sx, sy, PLATE)
        _add_studs(bm, w, d, sz)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey)]

    if ptype == "fence":
        _add_box(bm, 0, 0, PLATE * 0.5, sx, STUD * 0.6, PLATE)
        _add_box(bm, 0, 0, sz - PLATE * 0.45, sx, STUD * 0.6, PLATE * 0.9)
        for i in range(max(3, w + 1)):
            px = -sx * 0.46 + i * (sx * 0.92 / max(2, w))
            _add_box(bm, px, 0, sz * 0.5, STUD * 0.24, STUD * 0.28, sz)
        _add_studs(bm, w, 1, sz)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey)]

    if ptype == "window":
        t = 0.0030
        _add_box(bm, 0, 0, t * 0.5, sx, sy, t)
        _add_box(bm, 0, 0, sz - t * 0.5, sx, sy, t)
        _add_box(bm, -sx * 0.5 + t * 0.5, 0, sz * 0.5, t, sy, sz)
        _add_box(bm, sx * 0.5 - t * 0.5, 0, sz * 0.5, t, sy, sz)
        _add_studs(bm, w, 1, sz)
        o1 = _finish(bm, f"{unique_name}_frame", color, step, loc, rot, pkey)
        bm2 = bmesh.new()
        _add_box(bm2, 0, 0, sz * 0.5, 0.0014, sy * 0.35, sz - t * 1.4)
        _add_box(bm2, 0, 0, sz * 0.5, sx - t * 1.4, sy * 0.35, 0.0014)
        o2 = _finish(bm2, f"{unique_name}_pane", "WHITE", step, loc, rot, pkey, bevel=False)
        return [o1, o2]

    if ptype == "door":
        _add_box(bm, 0, 0, sz * 0.44, sx, sy * 0.6, sz * 0.88)
        _add_cyl(bm, 0, 0, sz * 0.84, sx * 0.48, sy * 0.6, segs=14, axis='Y')
        return [_finish(bm, unique_name, color, step, loc, rot, pkey)]

    if ptype == "flag":
        _add_cyl(bm, -sx * 0.45, 0, sz * 0.5, 0.0018, sz, segs=8)
        _add_box(bm, 0, 0, sz * 0.6, sx * 0.9, 0.0020, sz * 0.72)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey, bevel=False)]

    if ptype == "barrel":
        _add_cyl(bm, 0, 0, sz * 0.5, 0.0085, sz, segs=16)
        _add_cyl(bm, 0, 0, sz * 0.5, 0.0094, sz * 0.55, segs=16)
        _add_cyl(bm, 0, 0, sz + STUD_H * 0.5, STUD_R, STUD_H, segs=12)
        return [_finish(bm, unique_name, color, step, loc, rot, pkey, smooth=True)]

    if ptype == "cannon":
        _add_box(bm, 0, 0, PLATE * 1.6, 3.6 * STUD, 2.0 * STUD, PLATE * 1.6)
        o1 = _finish(bm, f"{unique_name}_car", "RED", step, loc, rot, pkey)
        bm2 = bmesh.new()
        _add_cyl(bm2, 0.2 * STUD, 0, PLATE * 3.8, 0.0045, 4.4 * STUD, segs=16, axis='X')
        o2 = _finish(bm2, f"{unique_name}_bar", "DARK_GRAY", step, loc, rot, pkey, smooth=True)
        return [o1, o2]

    # Default fallback
    _add_box(bm, 0, 0, sz * 0.5, sx, sy, sz)
    _add_studs(bm, w, d, sz)
    return [_finish(bm, unique_name, color, step, loc, rot, pkey)]
