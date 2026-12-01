#!/usr/bin/env python3
"""Social media promo images for the workshop, in the style of public/og.svg.

Run from the repo root:
    /Users/paxcalpt/.virtualenvs/global/bin/python -B scripts/make_promo.py
Writes public/promo/promo-<format>.png (needs rsvg-convert).
"""
import base64
import html
import os
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_hero as mh  # noqa: E402

ROOT = mh.ROOT
OUT = os.path.join(ROOT, "public", "promo")
PEOPLE = sorted([
    ("Estibaliz", "Gómez-de-Mariscal", "estibaliz-gomez-de-mariscal"),
    ("Ricardo", "Henriques", "ricardo-henriques"),
    ("Caron", "Jacobs", "caron-jacobs"),
    ("Guillaume", "Jacquemet", "guillaume-jacquemet"),
    ("Anna", "Kreshuk", "anna-kreshuk"),
    ("Adán", "Olguín Olguín", "adan-olguin-olguin"),
    ("Bruno M.", "Saraiva", "bruno-saraiva"),
    ("Tayla", "Shakespeare", "tayla-shakespeare"),
    ("Rensu", "Theart", "rensu-theart"),
    ("Kristy", "Winkler", "kristy-winkler"),
])  # by first name
HASHTAG = "#AI4Mic2027"  # same as event.yaml
FUNDERS = "Supported by Wellcome, the Chan Zuckerberg Initiative and The Company of Biologists"

# name: (width, height, layout, top offset of the text block)
FORMATS = {
    "landscape": (1600, 900, "wide", 0),     # X, Bluesky, LinkedIn, Facebook
    "square": (1080, 1080, "tall", 0),       # Instagram, LinkedIn, WhatsApp
    "portrait": (1080, 1350, "tall", 250),   # Instagram and LinkedIn feed
    "story": (1080, 1920, "tall", 520),      # Instagram and WhatsApp stories
}


def photo(slug):
    with open(os.path.join(ROOT, "public/people", slug + ".jpg"), "rb") as fh:
        return "data:image/jpeg;base64," + base64.b64encode(fh.read()).decode()


def nuclei_svg(w, h, seed, clear, dim_below_x):
    """Nuclei over the whole canvas, minus any whose centre falls in a clear box (x0, y0, x1, y1)."""
    s = 2 / 3
    mh.FIELD_W, mh.FIELD_H = w / s, h / s
    mh.N_NUCLEI = int(2.9e-5 * mh.FIELD_W * mh.FIELD_H)
    field = mh.place_nuclei(seed, sparse_left_frac=0.0, sparse_keep=1.0)
    nuclei = [n for n in mh.scaled(field, s, dy=0)
              if not any(x0 < n[0] < x1 and y0 < n[1] < y1 for x0, y0, x1, y1 in clear)]
    fills, outlines, _ = mh.render_nuclei(nuclei, dim_right_below=dim_below_x, dim_scale=0.35,
                                         outline_start=w * 0.6, outline_end=w * 0.9, with_labels=False)
    return fills + "\n" + outlines


def speakers(x0, x1, y, per_row, r, fs, row_gap):
    clips, faces = [], []
    step = (x1 - x0) / per_row
    for i, (first, last, slug) in enumerate(PEOPLE):
        cx = x0 + step * (i % per_row + 0.5)
        cy = y + r + (i // per_row) * row_gap
        clips.append('<clipPath id="c%d"><circle cx="%.1f" cy="%.1f" r="%d"/></clipPath>' % (i, cx, cy, r))
        faces.append('<image href="%s" x="%.1f" y="%.1f" width="%d" height="%d" clip-path="url(#c%d)" '
                     'preserveAspectRatio="xMidYMid slice"/>' % (photo(slug), cx - r, cy - r, 2 * r, 2 * r, i))
        faces.append('<circle cx="%.1f" cy="%.1f" r="%d" fill="none" stroke="%s" stroke-width="2.5"/>'
                     % (cx, cy, r, mh.CYAN))
        faces.append('<text x="%.1f" y="%.1f" font-size="%d" fill="#ffffff" text-anchor="middle">%s</text>'
                     % (cx, cy + r + fs * 1.6, fs, html.escape(first)))
        faces.append('<text x="%.1f" y="%.1f" font-size="%d" fill="#cbd5e1" text-anchor="middle">%s</text>'
                     % (cx, cy + r + fs * 2.9, fs, html.escape(last)))
    return "".join(clips), "\n".join(faces)


def text_block(x, top, k):
    """Badge, title and facts; k scales every size."""
    def t(y, size, fill, body, bold=False, extra=""):
        return ('<text x="%d" y="%.0f" font-size="%.0f"%s fill="%s"%s>%s</text>'
                % (x, top + y * k, size * k, ' font-weight="bold"' if bold else "", fill, extra, body))
    lime, cyan = mh.LIME, mh.CYAN
    return "\n".join([
        '<rect x="%d" y="%.0f" width="%.0f" height="%.0f" rx="%.0f" fill="%s"/>'
        % (x, top + 78 * k, 300 * k, 46 * k, 23 * k, lime),
        '<text x="%.0f" y="%.0f" font-size="%.0f" font-weight="bold" fill="%s" text-anchor="middle" '
        'letter-spacing="1.5">APPLICATIONS OPEN</text>' % (x + 150 * k, top + 109 * k, 22 * k, mh.BG),
        '<text x="%.0f" y="%.0f" font-size="%.0f" font-weight="bold" fill="%s">%s</text>'
        % (x + 322 * k, top + 110 * k, 28 * k, cyan, HASHTAG),
        t(240, 112, "#ffffff", "AI in Action", True, ' dx="-2"'),
        t(300, 38, "#ffffff", "A hands-on bootcamp in machine learning"),
        t(348, 38, "#ffffff", "for bioimage analysis"),
        t(430, 34, cyan, "13–15 April 2027 · University of Cape Town", True),
        t(482, 27, "#e2e8f0", "16 in-person and 16 online places · fellowships available"),
        t(524, 27, "#e2e8f0", 'Apply by 15 January 2027 at <tspan fill="%s" font-weight="bold">ai4mic.github.io</tspan>'
          % lime),
    ])


def render(w, h, layout, top):
    if layout == "wide":
        k, x, sy = 1.0, 80, 640
        art = nuclei_svg(w, h, 41, clear=[(0, 0, 860, 590)], dim_below_x=w * 0.6)
        clips, faces = speakers(80, w - 80, sy + 26, 10, 44, 17, 0)
        fade_y, label_y, fund_y = sy - 90, sy + 2, h - 34
    else:
        k, x = 0.95, 70
        block = top + 524 * k
        sy = block + 70
        art = nuclei_svg(w, h, 17, clear=[(0, top + 50, 820, block + 20)], dim_below_x=w * 0.5)
        clips, faces = speakers(x - 10, w - x + 10, sy + 26, 5, 58, 19, 205)
        fade_y, label_y = sy - 80, sy + 2
        fund_y = min(h - 40, sy + 26 + 2 * 58 + 205 + 120)
    svg = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
{defs}
  <defs>{clips}
    <linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{bg}" stop-opacity="0"/>
      <stop offset="{fs}" stop-color="{bg}" stop-opacity="0.92"/>
      <stop offset="{fe}" stop-color="{bg}" stop-opacity="0.95"/>
      <stop offset="1" stop-color="{bg}" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <rect width="{w}" height="{h}" fill="{bg}"/>
  <g filter="url(#glow)">
{art}
  </g>
  <rect x="0" y="{fade_y:.0f}" width="{w}" height="{fade_h:.0f}" fill="url(#fade)"/>
  <g font-family="Helvetica, Arial, sans-serif">
{text}
    <text x="{x}" y="{label_y:.0f}" font-size="18" fill="#94a3b8" letter-spacing="2">SPEAKERS AND TRAINERS</text>
{faces}
    <text x="{cx}" y="{fund_y:.0f}" font-size="{ffs}" fill="#94a3b8" text-anchor="middle">{funders}</text>
  </g>
</svg>
'''.format(w=w, h=h, defs=mh.DEFS, clips=clips, bg=mh.BG, art=art, text=text_block(x, top, k), x=x,
           fade_y=fade_y, fade_h=fund_y + 130 - fade_y, fs=90 / (fund_y + 130 - fade_y),
           fe=1 - 90 / (fund_y + 130 - fade_y),
           label_y=label_y, faces=faces, cx=w // 2, fund_y=fund_y, ffs=17 if layout == "wide" else 16,
           funders=FUNDERS)
    return svg


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, (w, h, layout, top) in FORMATS.items():
            src = os.path.join(tmp, name + ".svg")
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(render(w, h, layout, top))
            png = os.path.join(OUT, "promo-%s.png" % name)
            subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), src, "-o", png], check=True)
            print("%-36s %dx%d  %7d bytes" % (os.path.relpath(png, ROOT), w, h, os.path.getsize(png)))
