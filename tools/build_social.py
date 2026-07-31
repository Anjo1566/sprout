#!/usr/bin/env python3
"""Render Sprout's social-profile artwork (Reddit banner + avatar).

Same pipeline as tools/build_pins.py: SVG -> `qlmanage -t` (square box) ->
`sips -c` centre-crop. Reddit rejects banners over 500 KB, so the banner is
written as JPEG and the quality is stepped down until it fits.

    python3 tools/build_social.py

Outputs into img/social/:
  reddit-banner.jpg   1920x384   (Reddit profile banner, <500 KB)
  avatar-512.png       512x512   (Reddit/Pinterest profile picture)
"""

import base64
import os
import subprocess
import tempfile

FOREST = "#284A38"
BRAND_SOFT = "#6BAE80"
CREAM = "#F9F6EF"

HEAD = "Arial Rounded MT Bold, Avenir Next, Helvetica Neue, sans-serif"
BODY = "Helvetica Neue, Avenir Next, sans-serif"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "img", "social")
ICON = os.path.expanduser(
    "~/Desktop/Sprout/Sprout/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
)

BANNER_W, BANNER_H = 1920, 384
MAX_BYTES = 500 * 1024


def icon_b64():
    with open(ICON, "rb") as f:
        return base64.b64encode(f.read()).decode()


def leaf(x, y, s, fill, op):
    return (
        f'<g transform="translate({x},{y}) scale({s})" opacity="{op}">'
        f'<path d="M0,0 C0,-46 30,-84 74,-96 C74,-46 46,-10 0,0 Z" fill="{fill}"/>'
        f'<path d="M0,0 C0,-46 -30,-84 -74,-96 C-74,-46 -46,-10 0,0 Z" fill="{fill}"/>'
        f"</g>"
    )


def banner_svg():
    """Authored on a 1920x1920 square; the live band is the middle 384 px."""
    S = BANNER_W
    mid = S // 2
    top = mid - BANNER_H // 2
    ic = icon_b64()
    return f"""<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{S}" height="{S}" viewBox="0 0 {S} {S}">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#2f5741"/>
      <stop offset="55%" stop-color="{FOREST}"/>
      <stop offset="100%" stop-color="#1b3527"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="{S}" height="{S}" fill="{FOREST}"/>
  <rect x="0" y="{top}" width="{S}" height="{BANNER_H}" fill="url(#g)"/>

  <!-- decorative leaves, kept far right so they never fight the wordmark -->
  {leaf(S - 250, top + 330, 1.5, BRAND_SOFT, 0.13)}
  {leaf(S - 430, top + 250, 0.95, BRAND_SOFT, 0.09)}
  {leaf(S - 120, top + 200, 0.7, BRAND_SOFT, 0.10)}

  <image x="120" y="{top + 108}" width="168" height="168"
         clip-path="inset(0 round 38)"
         xlink:href="data:image/png;base64,{ic}"/>

  <text x="332" y="{top + 178}" font-family="{HEAD}" font-size="82"
        font-weight="700" fill="{CREAM}">Sprout</text>
  <text x="336" y="{top + 240}" font-family="{BODY}" font-size="38"
        fill="{BRAND_SOFT}">Watering for your climate</text>

  <text x="{S - 120}" y="{top + 160}" text-anchor="end" font-family="{BODY}"
        font-size="30" fill="#9dc4ac">195 species &#183; no account &#183; no tracking</text>
  <text x="{S - 120}" y="{top + 214}" text-anchor="end" font-family="{BODY}"
        font-size="30" fill="#9dc4ac">iPhone &#183; free with in-app purchases</text>
</svg>"""


def render_banner():
    tmp = tempfile.mkdtemp(prefix="sproutbanner-")
    svg = os.path.join(tmp, "banner.svg")
    with open(svg, "w", encoding="utf-8") as f:
        f.write(banner_svg())
    subprocess.run(["qlmanage", "-t", "-s", str(BANNER_W), "-o", tmp, svg],
                   check=True, capture_output=True)
    png = os.path.join(tmp, "banner.svg.png")
    cropped = os.path.join(tmp, "cropped.png")
    subprocess.run(["sips", "-c", str(BANNER_H), str(BANNER_W), png,
                    "--out", cropped], check=True, capture_output=True)

    os.makedirs(OUT, exist_ok=True)
    final = os.path.join(OUT, "reddit-banner.jpg")
    # Step the quality down until Reddit's 500 KB ceiling is cleared.
    for q in (85, 75, 65, 55, 45):
        subprocess.run(["sips", "-s", "format", "jpeg",
                        "-s", "formatOptions", str(q), cropped, "--out", final],
                       check=True, capture_output=True)
        if os.path.getsize(final) <= MAX_BYTES:
            return final, q, os.path.getsize(final)
    return final, q, os.path.getsize(final)


def render_avatar():
    os.makedirs(OUT, exist_ok=True)
    final = os.path.join(OUT, "avatar-512.png")
    subprocess.run(["sips", "-Z", "512", "-s", "format", "png", ICON,
                    "--out", final], check=True, capture_output=True)
    return final, os.path.getsize(final)


if __name__ == "__main__":
    p, q, size = render_banner()
    print(f"banner  {BANNER_W}x{BANNER_H}  q={q}  {size // 1024} KB  -> {p}")
    p, size = render_avatar()
    print(f"avatar  512x512              {size // 1024} KB  -> {p}")
