"""
Set-number lookup for LEGO-to-3D-CAD & Extended Visual Manual Studio.
Checks local built-in `sets/` first, then optionally queries the public
LDraw Official Model Repository (OMR) for any other set number.
"""

import json
import os
import re
import urllib.request

from core.ldraw_parser import parse_ldraw

STUDIO_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SETS_DIR = os.path.join(STUDIO_DIR, "sets")


def extract_set_number_from_filename(filepath):
    """Extract a numeric set ID like '307' or '6285' from a filename."""
    stem = os.path.splitext(os.path.basename(filepath))[0]
    m = re.search(r"\b(\d{3,6})\b", stem)
    return m.group(1) if m else None


def _try_omr_download(set_number, cache_dir):
    """Try downloading <set_number>.mpd/.ldr from LDraw OMR if online."""
    os.makedirs(cache_dir, exist_ok=True)
    # Check common OMR direct URL pattern
    candidates = [
        f"https://library.ldraw.org/omr/sets/{set_number}-1.mpd",
        f"https://library.ldraw.org/omr/sets/{set_number}.mpd",
        f"https://library.ldraw.org/omr/sets/{set_number}.ldr",
    ]
    for url in candidates:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "LEGO-CAD-Manual-Studio/1.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if len(data) > 100:
                        out = os.path.join(cache_dir, os.path.basename(url))
                        with open(out, "wb") as f:
                            f.write(data)
                        return out
        except Exception:
            continue
    return None


def resolve_set_number(set_number, cache_dir=None):
    """
    Resolve a set number (e.g. '307', '6285') into a raw build spec dict.
    Returns (raw_spec, source_description) or (None, reason).
    """
    sid = re.sub(r"[^0-9A-Za-z_-]", "", str(set_number)).strip()
    if not sid:
        return None, "empty_set_number"

    # 1. Local JSON preset
    json_path = os.path.join(SETS_DIR, f"{sid}.json")
    if os.path.isfile(json_path):
        with open(json_path, "r", encoding="utf-8") as f:
            return json.load(f), f"local_preset:{json_path}"

    # 2. Local LDraw preset
    for ext in (".ldr", ".mpd"):
        ldr_path = os.path.join(SETS_DIR, f"{sid}{ext}")
        if os.path.isfile(ldr_path):
            return parse_ldraw(ldr_path), f"local_ldraw:{ldr_path}"

    # 3. Online LDraw OMR download
    cdir = cache_dir or os.path.join(STUDIO_DIR, "output", "_cache")
    downloaded = _try_omr_download(sid, cdir)
    if downloaded:
        return parse_ldraw(downloaded), f"ldraw_omr:{downloaded}"

    return None, f"set_{sid}_not_found_locally_or_omr"
