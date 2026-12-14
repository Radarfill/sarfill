"""Render the SARFill brand files from branding/mark.svg.

    .venv/bin/python branding/make_brand.py      (needs cairosvg: uv pip install cairosvg)

Writes mark-512.png, mark-64.png, banner.svg/.png (dark), banner-light.svg/.png (light),
and copies the 512 px mark to the organization profile (.org-profile/profile/logo.png) if present.
"""

import re
import shutil
from pathlib import Path

import cairosvg

HERE = Path(__file__).resolve().parent
FONT = "Inter, DejaVu Sans, sans-serif"

THEMES = {
    "banner": dict(  # dark: README in dark mode, social preview
        bg=('<linearGradient id="page" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0" stop-color="#2C1052"/><stop offset="1" stop-color="#12061F"/></linearGradient>'),
        page="url(#page)", sar="#FF6FB5", fill="#6FE39A", tagline="#FFFFFF", sub="#C9B2F0", waves="#FF6FB5",
        wave_opacity=0.10),
    "banner-light": dict(  # light: README in light mode
        bg="", page="#FFFFFF", sar="#C2257A", fill="#17914A", tagline="#2A1248", sub="#6B34A8", waves="#7A3FB8",
        wave_opacity=0.08),
}


def mark_body():
    svg = (HERE / "mark.svg").read_text()
    body = svg[svg.index(">", svg.index("<svg")) + 1: svg.rindex("</svg>")]
    return re.sub(r"<title>.*?</title>", "", body, flags=re.S)


def banner(name, t):
    waves = "".join(f'<circle cx="1280" cy="640" r="{r}"/>' for r in range(160, 900, 110))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 640" width="1280" height="640">
  <title>SARFill: seeing crops through the clouds</title>
  <defs>{t['bg']}</defs>
  <rect width="1280" height="640" fill="{t['page']}"/>
  <g fill="none" stroke="{t['waves']}" stroke-width="18" stroke-opacity="{t['wave_opacity']}">{waves}</g>
  <g transform="translate(110 160) scale(0.625)">{mark_body()}</g>
  <text x="480" y="300" font-family="{FONT}" font-weight="800" font-size="116" letter-spacing="-3" fill="{t['sar']}">SAR<tspan fill="{t['fill']}">Fill</tspan></text>
  <text x="484" y="372" font-family="{FONT}" font-weight="500" font-size="34" fill="{t['tagline']}">Seeing crops through the clouds</text>
  <text x="484" y="438" font-family="{FONT}" font-weight="600" font-size="18" letter-spacing="2.5" fill="{t['sub']}">SENTINEL-1 RADAR · SENTINEL-2 OPTICAL · PAST DATA ONLY</text>
</svg>
"""


def main():
    cairosvg.svg2png(url=str(HERE / "mark.svg"), write_to=str(HERE / "mark-512.png"), output_width=512, output_height=512)
    cairosvg.svg2png(url=str(HERE / "mark.svg"), write_to=str(HERE / "mark-64.png"), output_width=64, output_height=64)
    for name, t in THEMES.items():
        svg = banner(name, t)
        (HERE / f"{name}.svg").write_text(svg)
        cairosvg.svg2png(bytestring=svg.encode(), write_to=str(HERE / f"{name}.png"), output_width=1280, output_height=640)
    org = HERE.parent / ".org-profile" / "profile"
    if org.exists():
        shutil.copy(HERE / "mark-512.png", org / "logo.png")
    print("rendered mark-512.png, mark-64.png, banner(.svg/.png), banner-light(.svg/.png)")


if __name__ == "__main__":
    main()
