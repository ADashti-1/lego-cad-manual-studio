"""
Automatic step-splitter: turns dense LEGO instructions into longer, child-friendly
bite-sized visual steps sorted bottom-up (Z layer -> X -> Y).
"""

import json
import os


def split_steps(raw_spec, max_bricks_per_step=4):
    """
    Given a raw spec dict with `parts` (each having `orig_step`, `loc`, ...),
    return a normalized `build_spec` with `steps` list where every step has
    at most `max_bricks_per_step` parts.
    """
    max_b = max(1, int(max_bricks_per_step))
    parts = raw_spec.get("parts", [])

    # Group by original step order
    by_orig = {}
    for p in parts:
        s = int(p.get("orig_step", 1))
        by_orig.setdefault(s, []).append(p)

    new_steps = []
    step_num = 1
    for orig_s in sorted(by_orig.keys()):
        group = sorted(
            by_orig[orig_s],
            key=lambda p: (p["loc"][2], p["loc"][0], p["loc"][1])
        )
        for i in range(0, len(group), max_b):
            chunk = group[i:i + max_b]
            counts = {}
            for p in chunk:
                key = p.get("part_key") or f"{p['part_type']}_{p['w']}x{p['d']}x{p['h_plates']}_{p['color']}"
                p["part_key"] = key
                p["step"] = step_num
                counts[key] = counts.get(key, 0) + 1
            new_steps.append({
                "step": step_num,
                "orig_step": orig_s,
                "parts": chunk,
                "part_counts": counts,
            })
            step_num += 1

    return {
        "set_id": str(raw_spec.get("set_id", "LEGO")),
        "age": str(raw_spec.get("age", "7+")),
        "source_file": raw_spec.get("source_file", ""),
        "orig_step_count": raw_spec.get("orig_step_count", len(by_orig)),
        "max_bricks_per_step": max_b,
        "total_steps": len(new_steps),
        "total_parts": len(parts),
        "steps": new_steps,
    }


def save_spec(spec, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec, f, indent=2)
    return path
