"""
Generalized LDraw (.ldr / .mpd) parser for LEGO-to-3D-CAD & Extended Visual Manual Studio.
Converts LDraw type-1 part lines and `0 STEP` directives into normalized stud-grid specs:
  1 stud = 20 LDU (X, Z in LDraw -> X, Y in Blender)
  1 plate = 8 LDU (-Y in LDraw -> +Z in Blender)
"""

import math
import os
import re

LDRAW_COLORS = {
    0: "BLACK",
    1: "BLUE",
    2: "GREEN",
    3: "BLUE",
    4: "RED",
    5: "RED",
    6: "BROWN",
    7: "LIGHT_GRAY",
    8: "DARK_GRAY",
    10: "GREEN",
    14: "YELLOW",
    15: "WHITE",
    19: "CREAM",
    25: "TRANS_ORANGE",
    28: "BROWN",
    46: "TRANS_YELLOW",
    70: "DARK_BROWN",
    71: "LIGHT_GRAY",
    72: "DARK_GRAY",
    191: "GOLD",
    272: "BLUE",
    288: "GREEN",
    297: "GOLD",
    320: "RED",
    334: "GOLD",
}

# Map common LDraw part IDs (without .dat) -> (part_type, w, d, h_plates)
LDRAW_PARTS = {
    # Bricks
    "3001": ("brick", 4, 2, 3),
    "3002": ("brick", 3, 2, 3),
    "3003": ("brick", 2, 2, 3),
    "3004": ("brick", 2, 1, 3),
    "3005": ("brick", 1, 1, 3),
    "3008": ("brick", 8, 1, 3),
    "3009": ("brick", 6, 1, 3),
    "3010": ("brick", 4, 1, 3),
    "3622": ("brick", 3, 1, 3),
    "2456": ("brick", 6, 2, 3),
    "3007": ("brick", 8, 2, 3),
    "3062b": ("round_brick", 1, 1, 3),
    "3062a": ("round_brick", 1, 1, 3),
    # Plates
    "3020": ("plate", 4, 2, 1),
    "3021": ("plate", 3, 2, 1),
    "3022": ("plate", 2, 2, 1),
    "3023": ("plate", 2, 1, 1),
    "3024": ("plate", 1, 1, 1),
    "3031": ("plate", 4, 4, 1),
    "3032": ("plate", 6, 4, 1),
    "3034": ("plate", 8, 2, 1),
    "3035": ("plate", 8, 4, 1),
    "3036": ("plate", 8, 6, 1),
    "3460": ("plate", 8, 1, 1),
    "3666": ("plate", 6, 1, 1),
    "3710": ("plate", 4, 1, 1),
    "3795": ("plate", 6, 2, 1),
    "3832": ("plate", 10, 2, 1),
    "3958": ("plate", 6, 6, 1),
    # Tiles
    "3068b": ("tile", 2, 2, 1),
    "3069b": ("tile", 2, 1, 1),
    "3070b": ("tile", 1, 1, 1),
    "2431": ("tile", 4, 1, 1),
    "6636": ("tile", 6, 1, 1),
    # Slopes
    "3037": ("slope", 4, 2, 3),
    "3038": ("slope", 3, 2, 3),
    "3039": ("slope", 2, 2, 3),
    "3040": ("slope", 2, 1, 3),
    "3040b": ("slope", 2, 1, 3),
    "3298": ("slope", 3, 2, 3),
    "3660": ("slope_inv", 2, 2, 3),
    "3665": ("slope_inv", 2, 1, 3),
    # Arches, fences, nautical & special
    "4490": ("arch", 3, 1, 3),
    "3659": ("arch", 4, 1, 3),
    "3307": ("arch", 6, 1, 6),
    "3633": ("fence", 4, 1, 6),
    "60594": ("window", 4, 1, 9),
    "60616": ("door", 3, 1, 10),
    "2335": ("flag", 3, 1, 4),
    "4495": ("flag", 4, 1, 3),
    "2546": ("barrel", 2, 2, 5),
    "2489": ("barrel", 2, 2, 5),
    "2515": ("cannon", 4, 2, 4),
    "2516": ("cannon", 4, 2, 4),
}


def _rot_matrix_to_z_deg(r00, r02, r20, r22):
    # Extract yaw around vertical axis from LDraw 3x3 rotation matrix
    return round(math.degrees(math.atan2(r20, r00)), 1)


def parse_ldraw(filepath):
    """Parse a .ldr or .mpd file into a list of part dicts."""
    parts = []
    current_step = 1
    stem = os.path.splitext(os.path.basename(filepath))[0]
    set_id = re.sub(r"[^0-9A-Za-z]+", "", stem)[:6].upper() or "SET"

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue
            if line.upper().startswith("0 STEP"):
                current_step += 1
                continue
            if line.startswith("1 "):
                tokens = line.split()
                if len(tokens) < 15:
                    continue
                color_code = int(tokens[1])
                lx, ly, lz = float(tokens[2]), float(tokens[3]), float(tokens[4])
                r00, r01, r02 = float(tokens[5]), float(tokens[6]), float(tokens[7])
                r10, r11, r12 = float(tokens[8]), float(tokens[9]), float(tokens[10])
                r20, r21, r22 = float(tokens[11]), float(tokens[12]), float(tokens[13])
                part_file = " ".join(tokens[14:]).lower()
                part_id_raw = os.path.splitext(os.path.basename(part_file))[0]

                ptype, w, d, hp = LDRAW_PARTS.get(part_id_raw, ("brick", 2, 2, 3))
                color_name = LDRAW_COLORS.get(color_code, "LIGHT_GRAY")

                # LDU -> stud grid (Y is down in LDraw, so negate for Z-up)
                sx = round(lx / 20.0, 2)
                sy = round(lz / 20.0, 2)
                sz = round(-ly / 8.0, 2)
                yaw = _rot_matrix_to_z_deg(r00, r02, r20, r22)

                parts.append({
                    "orig_step": current_step,
                    "ldraw_id": part_id_raw,
                    "part_type": ptype,
                    "w": w,
                    "d": d,
                    "h_plates": hp,
                    "color": color_name,
                    "loc": [sx, sy, sz],
                    "rot_deg": [0.0, 0.0, yaw],
                    "part_key": f"{ptype}_{w}x{d}x{hp}_{color_name}",
                })

    # Normalize Z so bottom-most brick sits at Z = 0
    if parts:
        min_z = min(p["loc"][2] for p in parts)
        for p in parts:
            p["loc"][2] = round(p["loc"][2] - min_z, 2)

    return {
        "set_id": set_id,
        "age": "7+",
        "source_file": os.path.basename(filepath),
        "orig_step_count": current_step,
        "parts": parts,
    }
