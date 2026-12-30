"""
Unified CLI for LEGO-to-3D-CAD & Extended Visual Manual Studio.
Pass EITHER one PDF/model file OR a set number:
  python cli.py --set 307 --max-per-step 3
  python cli.py --input path/to/307.pdf --max-per-step 3
"""

import argparse
import json
import os
import subprocess
import sys
import zipfile

STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from core.ldraw_parser import parse_ldraw
from core.set_lookup import resolve_set_number
from core.step_splitter import split_steps, save_spec
from core.pdf_ingestor import ingest_pdf
from core.pdf_composer import compose_pdf

DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"


def run_pipeline(input_path=None, set_number=None, output_dir=None, max_per_step=3, blender_bin=DEFAULT_BLENDER):
    if set_number:
        raw, src = resolve_set_number(set_number)
        if raw is None:
            raise ValueError(f"Could not find set '{set_number}' locally or in LDraw OMR ({src}).")
        print(f"Resolved set {set_number} from {src}")
        default_name = f"set_{set_number}"
    elif input_path:
        ext = os.path.splitext(input_path)[1].lower()
        if ext in (".ldr", ".mpd"):
            raw = parse_ldraw(input_path)
        elif ext == ".pdf":
            raw = ingest_pdf(input_path)
            if raw.get("resolved_from"):
                print(f"Auto-matched PDF to {raw['resolved_from']}")
        elif ext == ".json":
            with open(input_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        else:
            raise ValueError(f"Unsupported input format: {ext} (use .pdf, .ldr, .mpd, or .json)")
        default_name = os.path.splitext(os.path.basename(input_path))[0]
    else:
        raise ValueError("Provide either --input <file> or --set <set_number>.")

    if not output_dir:
        output_dir = os.path.join(STUDIO_DIR, "output", default_name)
    os.makedirs(output_dir, exist_ok=True)

    spec = split_steps(raw, max_bricks_per_step=max_per_step)
    spec_path = save_spec(spec, os.path.join(output_dir, "build_spec.json"))
    print(f"Split {raw.get('orig_step_count', 1)} original step(s) -> "
          f"{spec['total_steps']} child-friendly step(s) ({spec['total_parts']} parts).")

    render_script = os.path.join(STUDIO_DIR, "core", "render_pipeline.py")
    cmd = [blender_bin, "-b", "--factory-startup", "--python", render_script,
           "--", "--spec", spec_path, "--out", output_dir]
    res = subprocess.run(cmd, check=True)
    if res.returncode != 0:
        raise RuntimeError(f"Blender failed with code {res.returncode}")

    pdf_path = compose_pdf(spec_path, output_dir)

    cad_parts_dir = os.path.join(output_dir, "cad", "parts")
    zip_path = os.path.join(output_dir, "cad_parts.zip")
    if os.path.isdir(cad_parts_dir):
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for fname in sorted(os.listdir(cad_parts_dir)):
                zf.write(os.path.join(cad_parts_dir, fname), fname)

    return {
        "spec_path": spec_path,
        "pdf_path": pdf_path,
        "glb_path": os.path.join(output_dir, "cad", "assembly_complete.glb"),
        "stl_path": os.path.join(output_dir, "cad", "assembly_complete.stl"),
        "parts_zip": zip_path,
        "total_steps": spec["total_steps"],
        "total_parts": spec["total_parts"],
    }


def main():
    p = argparse.ArgumentParser(description="LEGO-to-3D-CAD & Extended Visual Manual Studio")
    p.add_argument("--input", help="Path to ONE .pdf, .ldr, .mpd, or .json file")
    p.add_argument("--set", dest="set_number", help="LEGO/set number (e.g. 307, 6285)")
    p.add_argument("--output", help="Output directory (defaults to output/<name>)")
    p.add_argument("--max-per-step", type=int, default=3, help="Max bricks per visual step")
    p.add_argument("--blender", default=DEFAULT_BLENDER, help="Path to Blender 5.2+ executable")
    args = p.parse_args()
    result = run_pipeline(input_path=args.input, set_number=args.set_number,
                          output_dir=args.output, max_per_step=args.max_per_step,
                          blender_bin=args.blender)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
