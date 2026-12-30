"""
Zero-dependency, beginner-friendly local web app for LEGO-to-3D-CAD & Extended Visual Manual Studio.
Run via START_HERE.bat or `python app.py` -> http://127.0.0.1:8765
"""

import cgi
import html
import os
import shutil
import sys
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import unquote

STUDIO_DIR = os.path.dirname(os.path.abspath(__file__))
if STUDIO_DIR not in sys.path:
    sys.path.insert(0, STUDIO_DIR)

from cli import run_pipeline

OUTPUT_ROOT = os.path.join(STUDIO_DIR, "output", "web_jobs")
os.makedirs(OUTPUT_ROOT, exist_ok=True)


def find_blender():
    if os.environ.get("BLENDER_PATH") and os.path.isfile(os.environ["BLENDER_PATH"]):
        return os.environ["BLENDER_PATH"]
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    candidates = [
        r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 5.1\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 5.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
        "/Applications/Blender.app/Contents/MacOS/Blender",
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8"><title>LEGO CAD Manual Studio</title>
<style>
  body{font-family:system-ui,Segoe UI,sans-serif;background:linear-gradient(#e8f4fc,#c8e2f6);margin:0;padding:40px 20px;color:#123}
  .card{max-width:700px;margin:0 auto;background:#fff;border-radius:22px;padding:34px;box-shadow:0 14px 36px rgba(15,50,90,.12)}
  h1{margin:0 0 8px;font-size:28px;color:#0e2a52}
  p{margin:0 0 18px;color:#456;line-height:1.5}
  .demos{display:flex;gap:12px;margin-bottom:22px;flex-wrap:wrap}
  .demo-btn{flex:1;min-width:180px;padding:12px 16px;border:2px solid #1b6ec2;background:#f0f7fd;color:#0e4a8a;border-radius:12px;font-weight:700;cursor:pointer;font-size:14px}
  .demo-btn:hover{background:#dceefa}
  label{display:block;font-weight:600;margin:16px 0 6px}
  input[type=text],input[type=file],input[type=range]{width:100%;box-sizing:border-box}
  input[type=text]{padding:11px 14px;border:1px solid #b8cde0;border-radius:10px;font-size:16px}
  .or{text-align:center;font-weight:700;color:#678;margin:14px 0 4px}
  button.primary{margin-top:24px;width:100%;padding:15px;border:0;border-radius:12px;background:#e41e26;color:#fff;font-size:17px;font-weight:700;cursor:pointer}
  button.primary:hover{background:#c8161d}
</style>
</head>
<body>
<div class="card">
  <h1>LEGO-to-3D-CAD &amp; Visual Manual Studio</h1>
  <p>Enter a <b>Set Number</b> or upload <b>one PDF</b> to get individual 3D CAD parts (<b>.glb/.stl</b>) and a longer, zero-text visual PDF instruction manual.</p>

  <div class="demos">
    <form method="POST" action="/build" enctype="multipart/form-data" style="flex:1">
      <input type="hidden" name="set_number" value="307">
      <input type="hidden" name="max_per_step" value="3">
      <button class="demo-btn" type="submit">Try Set 307 Pirate Ship</button>
    </form>
    <form method="POST" action="/build" enctype="multipart/form-data" style="flex:1">
      <input type="hidden" name="set_number" value="pirate_watchtower">
      <input type="hidden" name="max_per_step" value="3">
      <button class="demo-btn" type="submit">Try Pirate Watchtower</button>
    </form>
  </div>

  <form method="POST" action="/build" enctype="multipart/form-data">
    <label>Option A — Set Number (e.g. 307, 6285)</label>
    <input type="text" name="set_number" placeholder="307">
    <div class="or">OR</div>
    <label>Option B — Upload One PDF (also accepts .ldr / .mpd / .json)</label>
    <input type="file" name="model" accept=".pdf,.ldr,.mpd,.json">
    <label>Max Bricks Per Step: <span id="val">3</span></label>
    <input type="range" name="max_per_step" min="1" max="8" value="3" oninput="document.getElementById('val').textContent=this.value">
    <button class="primary" type="submit">Generate 3D CAD + Visual Manual</button>
  </form>
</div>
</body>
</html>
"""


def _error_page(title, msg):
    return f"""<!doctype html><html><body style="font-family:system-ui;padding:40px;background:#e8f4fc">
    <div style="max-width:620px;margin:0 auto;background:#fff;padding:30px;border-radius:18px;box-shadow:0 10px 28px rgba(0,0,0,.08)">
      <h2 style="color:#c8161d;margin-top:0">{html.escape(title)}</h2>
      <p style="color:#345;line-height:1.5">{html.escape(msg)}</p>
      <p><a href="/" style="color:#1b6ec2;font-weight:700">&larr; Go back and try again</a></p>
    </div></body></html>""".encode("utf-8")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/files/"):
            rel = unquote(self.path[len("/files/"):]).lstrip("/")
            full = os.path.abspath(os.path.join(OUTPUT_ROOT, rel))
            if full.startswith(os.path.abspath(OUTPUT_ROOT)) and os.path.isfile(full):
                self.send_response(200)
                self.send_header("Content-Disposition", f'attachment; filename="{os.path.basename(full)}"')
                self.end_headers()
                with open(full, "rb") as f:
                    self.wfile.write(f.read())
                return
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML.encode("utf-8"))

    def do_POST(self):
        if self.path != "/build":
            self.send_error(404)
            return
        blender = find_blender()
        if not blender:
            self.send_response(500)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(_error_page(
                "Blender Not Found",
                "Please install the free Blender app from https://www.blender.org/download/ and restart START_HERE.bat."
            ))
            return

        try:
            form = cgi.FieldStorage(fp=self.rfile, headers=self.headers,
                                    environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": self.headers["Content-Type"]})
            set_num = (form.getvalue("set_number", "") or "").strip()
            max_b = int(form.getvalue("max_per_step", "3"))
            job_id = uuid.uuid4().hex[:8]
            job_dir = os.path.join(OUTPUT_ROOT, job_id)
            os.makedirs(job_dir, exist_ok=True)

            if set_num:
                res = run_pipeline(set_number=set_num, output_dir=job_dir, max_per_step=max_b, blender_bin=blender)
            elif "model" in form and form["model"].filename:
                file_item = form["model"]
                in_path = os.path.join(job_dir, os.path.basename(file_item.filename))
                with open(in_path, "wb") as f:
                    f.write(file_item.file.read())
                res = run_pipeline(input_path=in_path, output_dir=job_dir, max_per_step=max_b, blender_bin=blender)
            else:
                raise ValueError("Please enter a Set Number or choose a file to upload.")

            body = f"""<!doctype html><html><body style="font-family:system-ui;padding:40px;background:#e8f4fc">
            <div style="max-width:640px;margin:0 auto;background:#fff;padding:30px;border-radius:18px;box-shadow:0 10px 28px rgba(0,0,0,.08)">
              <h2 style="margin-top:0;color:#0e2a52">Done! ({res['total_parts']} parts &rarr; {res['total_steps']} steps)</h2>
              <p style="line-height:2.2">
                <a href="/files/{job_id}/manual_visual.pdf" style="padding:10px 14px;background:#e41e26;color:#fff;border-radius:8px;text-decoration:none;font-weight:700;margin-right:6px">Visual PDF Manual</a>
                <a href="/files/{job_id}/cad/assembly_complete.glb" style="padding:10px 14px;background:#1b6ec2;color:#fff;border-radius:8px;text-decoration:none;font-weight:700;margin-right:6px">3D Model (.glb)</a>
                <a href="/files/{job_id}/cad/assembly_complete.stl" style="padding:10px 14px;background:#1b6ec2;color:#fff;border-radius:8px;text-decoration:none;font-weight:700;margin-right:6px">3D Print (.stl)</a>
                <a href="/files/{job_id}/cad_parts.zip" style="padding:10px 14px;background:#2a8c4a;color:#fff;border-radius:8px;text-decoration:none;font-weight:700">All CAD Parts (.zip)</a>
              </p>
              <p><a href="/" style="color:#1b6ec2;font-weight:600">&larr; Build another set</a></p>
            </div></body></html>"""
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
        except Exception as e:
            self.send_response(400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(_error_page("Could Not Build Set", str(e)))


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8765), Handler)
    print("LEGO CAD Manual Studio running at http://127.0.0.1:8765")
    server.serve_forever()
