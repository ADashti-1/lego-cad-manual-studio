"""
PDF manual ingestor: inspects any uploaded PDF instruction booklet and emits
a structured build_spec.json skeleton (ready for AI/vision brick extraction or
custom JSON editing). For quick inspection without heavy PDF libraries.
"""

import os
import re


def _count_pdf_pages_fast(filepath):
    with open(filepath, "rb") as f:
        data = f.read()
    # Count /Type /Page (excluding /Pages)
    matches = re.findall(rb"/Type\s*/Page\b(?!\s*s)", data)
    return max(1, len(matches))


def ingest_pdf(filepath):
    from core.set_lookup import extract_set_number_from_filename, resolve_set_number

    detected = extract_set_number_from_filename(filepath)
    if detected:
        spec, src = resolve_set_number(detected)
        if spec is not None:
            spec["source_file"] = os.path.basename(filepath)
            spec["resolved_from"] = src
            return spec

    stem = os.path.splitext(os.path.basename(filepath))[0]
    set_id = re.sub(r"[^0-9A-Za-z]+", "", stem)[:6].upper() or "PDFSET"
    page_count = _count_pdf_pages_fast(filepath)

    # Create a starter parametric block representation proportional to page count
    # (Users or vision-extraction plug-ins can replace `parts` with exact detected bricks.)
    parts = []
    n_layers = min(8, max(3, page_count // 3))
    for z_idx in range(n_layers):
        z_plate = z_idx * 3
        parts.append({
            "orig_step": z_idx + 1,
            "ldraw_id": "3001",
            "part_type": "brick",
            "w": 4,
            "d": 2,
            "h_plates": 3,
            "color": ["BROWN", "LIGHT_GRAY", "DARK_GRAY", "YELLOW", "RED", "BLUE"][z_idx % 6],
            "loc": [0.0, 0.0, float(z_plate)],
            "rot_deg": [0.0, 0.0, 0.0 if z_idx % 2 == 0 else 90.0],
            "part_key": f"brick_4x2x3_{['BROWN', 'LIGHT_GRAY', 'DARK_GRAY', 'YELLOW', 'RED', 'BLUE'][z_idx % 6]}",
        })

    return {
        "set_id": set_id,
        "age": "7+",
        "source_file": os.path.basename(filepath),
        "pdf_page_count": page_count,
        "orig_step_count": n_layers,
        "parts": parts,
    }
