r"""
Generic 100% visual (ZERO written text), LEGO-style printable PDF manual composer.
Reads build_spec.json + renders/ and outputs manual_visual.pdf.
"""

import json
import math
import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance, ImageChops

W, H = 1754, 1240  # Landscape A4 @ 150 DPI


def _font(size):
    for p in (r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_BADGE_LG = _font(88)
F_BADGE_MD = _font(46)
F_STEP = _font(78)
F_QTY = _font(28)
F_PAGE = _font(22)


def _sky_bg(top=(236, 246, 253), bot=(196, 226, 246)):
    img = Image.new("RGB", (W, H), top)
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / (H - 1)
        d.line((0, y, W, y), fill=(
            int(top[0] + (bot[0] - top[0]) * t),
            int(top[1] + (bot[1] - top[1]) * t),
            int(top[2] + (bot[2] - top[2]) * t),
        ))
    return img.convert("RGBA")


def _card(canvas, box, radius=24, fill=(198, 227, 247, 246), outline=(255, 255, 255, 255), bw=4):
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0 + 5, y0 + 7, x1 + 5, y1 + 7), radius=radius, fill=(20, 60, 100, 48))
    canvas.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    ImageDraw.Draw(canvas).rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=bw)


def _arrow(draw, tx, ty, dx=-30, dy=-80):
    sx, sy = tx + dx, ty + dy
    L = math.hypot(tx - sx, ty - sy)
    if L < 10:
        return
    ux, uy = (tx - sx) / L, (ty - sy) / L
    px, py = -uy, ux
    hl, hw, sw = 28, 18, 7
    bx, by = tx - ux * hl, ty - uy * hl
    poly = [(sx + px * sw, sy + py * sw), (bx + px * sw, by + py * sw),
            (bx + px * hw, by + py * hw), (tx, ty),
            (bx - px * hw, by - py * hw), (bx - px * sw, by - py * sw),
            (sx - px * sw, sy - py * sw)]
    for i in range(len(poly)):
        draw.line([poly[i], poly[(i + 1) % len(poly)]], fill=(255, 255, 255, 255), width=6)
    draw.polygon(poly, fill=(228, 30, 38, 255))


def _halo(full_img, mask_img):
    if mask_img.size != full_img.size:
        mask_img = mask_img.resize(full_img.size, Image.BILINEAR)
    a = mask_img.split()[3]
    ring = ImageChops.subtract(a.filter(ImageFilter.MaxFilter(15)), a)
    glow = ring.filter(ImageFilter.GaussianBlur(4))
    halo = Image.new("RGBA", full_img.size, (255, 195, 0, 0))
    halo.putalpha(glow.point(lambda p: min(255, int(p * 1.8))))
    bright = ImageEnhance.Brightness(full_img).enhance(1.16)
    boosted = Image.composite(bright, full_img, a)
    out = Image.new("RGBA", full_img.size, (0, 0, 0, 0))
    out.alpha_composite(boosted)
    out.alpha_composite(halo)
    return out


def compose_pdf(spec_path, out_dir, pdf_path=None):
    with open(spec_path, "r", encoding="utf-8") as f:
        spec = json.load(f)
    anchors_path = os.path.join(out_dir, "renders", "step_anchors.json")
    anchors = {}
    if os.path.exists(anchors_path):
        with open(anchors_path, "r", encoding="utf-8") as f:
            anchors = json.load(f)

    set_id = str(spec.get("set_id", "SET"))[:6]
    age = str(spec.get("age", "7+"))
    steps_dir = os.path.join(out_dir, "renders", "steps")
    parts_dir = os.path.join(out_dir, "renders", "parts")
    pages = []

    # Cover Page
    cov = _sky_bg((28, 128, 206), (12, 68, 128))
    hp = os.path.join(out_dir, "renders", "hero_cover.png")
    if os.path.exists(hp):
        im = Image.open(hp).convert("RGBA")
        im.thumbnail((1480, 1020), Image.LANCZOS)
        cov.alpha_composite(im, ((W - im.width) // 2 + 40, (H - im.height) // 2 + 40))
    bbox = F_BADGE_LG.getbbox(set_id)
    badge_w = max(240, (bbox[2] - bbox[0]) + 90)
    _card(cov, (56, 48, 56 + badge_w, 174), radius=26, fill=(228, 30, 38, 255), bw=7)
    ImageDraw.Draw(cov).text((56 + badge_w // 2, 111), set_id, font=F_BADGE_LG, fill=(255, 255, 255, 255), anchor="mm")
    _card(cov, (W - 210, 48, W - 56, 152), radius=22, fill=(248, 198, 0, 255), bw=6)
    ImageDraw.Draw(cov).text((W - 133, 100), age, font=F_BADGE_MD, fill=(25, 38, 56, 255), anchor="mm")
    pages.append(cov.convert("RGB"))

    # Step Pages
    for st in spec.get("steps", []):
        s = int(st["step"])
        pdict = st.get("part_counts", {})
        page = _sky_bg()

        n = max(1, len(pdict))
        cols = min(n, 3)
        rows = math.ceil(n / cols)
        cw, ch = 122, 118
        bw_box, bh_box = cols * cw + 36, rows * ch + 32
        bx0, by0 = 46, 42
        _card(page, (bx0, by0, bx0 + bw_box, by0 + bh_box), radius=22)
        d = ImageDraw.Draw(page)
        for idx, (pk, qty) in enumerate(pdict.items()):
            r, c = divmod(idx, cols)
            cx = bx0 + 18 + c * cw + cw // 2
            cy = by0 + 12 + r * ch + 44
            tp = os.path.join(parts_dir, f"{pk}.png")
            if os.path.exists(tp):
                th = Image.open(tp).convert("RGBA")
                th.thumbnail((96, 86), Image.LANCZOS)
                page.alpha_composite(th, (cx - th.width // 2, cy - th.height // 2))
            d.text((cx, cy + 50), f"{qty}\u00d7", font=F_QTY, fill=(18, 42, 74, 255), anchor="mm")

        d.text((bx0 + 16, by0 + bh_box + 18), str(s), font=F_STEP, fill=(14, 42, 82, 255), anchor="lt")

        fp = os.path.join(steps_dir, f"step_{s:02d}_full.png")
        mp = os.path.join(steps_dir, f"step_{s:02d}_mask.png")
        if os.path.exists(fp):
            full_img = Image.open(fp).convert("RGBA")
            comp = _halo(full_img, Image.open(mp).convert("RGBA")) if os.path.exists(mp) else full_img
            ratio = min(1320 / comp.width, 945 / comp.height)
            nw, nh = int(comp.width * ratio), int(comp.height * ratio)
            comp = comp.resize((nw, nh), Image.LANCZOS)
            ox, oy = W - nw - 60, (H - nh) // 2 + 30
            page.alpha_composite(comp, (ox, oy))
            d = ImageDraw.Draw(page)
            for i, pt in enumerate(anchors.get(str(s), [])[:3]):
                ax, ay = ox + pt[0] * ratio, oy + pt[1] * ratio
                if 100 < ax < W - 40 and 70 < ay < H - 40:
                    _arrow(d, ax, ay, dx=(-28 if i % 2 == 0 else 28), dy=-78)

        d.text((W - 44, H - 36), str(s + 1), font=F_PAGE, fill=(40, 72, 108, 255), anchor="rb")
        pages.append(page.convert("RGB"))

    # Final Page
    fin = _sky_bg((20, 118, 196), (12, 62, 118))
    fp_hero = os.path.join(out_dir, "renders", "hero_final.png")
    if os.path.exists(fp_hero):
        im = Image.open(fp_hero).convert("RGBA")
        im.thumbnail((1560, 1060), Image.LANCZOS)
        fin.alpha_composite(im, ((W - im.width) // 2, (H - im.height) // 2 + 20))
    _card(fin, (56, 48, 260, 146), radius=22, fill=(228, 30, 38, 255), bw=6)
    ImageDraw.Draw(fin).text((158, 97), set_id, font=F_BADGE_MD, fill=(255, 255, 255, 255), anchor="mm")
    pages.append(fin.convert("RGB"))

    out_pdf = pdf_path or os.path.join(out_dir, "manual_visual.pdf")
    pages[0].save(out_pdf, "PDF", resolution=150.0, save_all=True, append_images=pages[1:])
    print(f"PDF COMPLETE: {out_pdf} ({len(pages)} pages)")
    return out_pdf
