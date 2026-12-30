# LEGO-to-3D-CAD & Visual Manual Studio

Turn **any** LEGO set number (like `307`) or **one PDF manual** into:
- A **longer, child-friendly, zero-text visual PDF instruction manual** with bright highlight halos & placement arrows
- **Individual 3D CAD parts** (`.glb` and `.stl` zipped together) + a complete 3D assembly

---

## Quick Start (No Coding Required!)

1. **Install [Python 3](https://www.python.org/downloads/)** and **[Blender](https://www.blender.org/download/)** (free).
2. **Download this folder** and double-click **`START_HERE.bat`** (Windows).
3. Your browser opens automatically at `http://127.0.0.1:8765`:
   - Click a **One-Click Demo** (*Set 307 Pirate Ship* or *Pirate Watchtower*), **OR**
   - Type a **Set Number**, **OR**
   - Upload **one PDF** (`.pdf`, `.ldr`, `.mpd`, or `.json`).
4. Pick **Max Bricks Per Step** (`1`–`8`) and click **Generate 3D CAD + Visual Manual**.

---

## Command Line (Optional)

```powershell
# By Set Number
python cli.py --set 307 --max-per-step 3

# By One PDF
python cli.py --input 307.pdf --max-per-step 3
```

## License
MIT
