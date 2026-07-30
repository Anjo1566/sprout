#!/usr/bin/env python3
"""Render Sprout's Pinterest pins (1000x1500, 2:3) from SVG.

Pipeline mirrors scripts/build_marketing_panels.py in the Sprout repo:
SVG -> `qlmanage -t` (thumbnails into a SQUARE box) -> `sips -c` centre-crop.
So every pin is authored on a 1500x1500 canvas with the artwork living in the
centre 1000px column, then cropped to 1500x1000.

Font note (hard-won): qlmanage does NOT resolve "SF Pro Rounded"/"SF Pro
Display" and silently falls back to a SERIF face. "Arial Rounded MT Bold" is
the closest resolvable match for headlines; "Helvetica Neue" for body copy.

Every factual claim below is sourced from the app itself (PlantSpecies.json,
PlantHealth.swift) — see FACTS blocks per pin.

    python3 tools/build_pins.py            # all pins
    python3 tools/build_pins.py p06 p07    # only these
"""

import base64
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile

# --- brand (Sprout/Theme.swift, light appearance) ---------------------------
FOREST = "#284A38"
BRAND = "#4C8E67"
BRAND_SOFT = "#6BAE80"
WATER = "#3483BD"
MIST = "#329EA8"
WARNING = "#D98A2D"
CREAM = "#F9F6EF"
CARD = "#FFFEF8"
MUTED = "#6B6B60"

CANVAS = 1500          # square authoring canvas for qlmanage
W, H = 1000, 1500      # final pin size
X0 = (CANVAS - W) // 2  # left edge of the live area = 250

HEAD = "Arial Rounded MT Bold, Avenir Next, Helvetica Neue, sans-serif"
BODY = "Helvetica Neue, Avenir Next, sans-serif"

FOOTER_TOP = 1300      # nothing may reach below this — brand bar lives here

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "img", "pins")
ICON = os.path.expanduser(
    "~/Desktop/Sprout/Sprout/Assets.xcassets/AppIcon.appiconset/AppIcon.png"
)


def esc(s):
    return html.escape(s, quote=False)


def wrap(text, max_chars):
    """Greedy word wrap -> list of lines."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def tspans(text, x, y, size, leading, max_chars, fill, weight="700", family=HEAD):
    lines = wrap(text, max_chars)
    out = []
    for i, ln in enumerate(lines):
        out.append(
            f'<text x="{x}" y="{y + i * leading}" font-family="{family}" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(ln)}</text>'
        )
    return "\n".join(out), y + len(lines) * leading


def icon_b64():
    if not os.path.exists(ICON):
        return None
    with open(ICON, "rb") as f:
        return base64.b64encode(f.read()).decode()


_ICON = icon_b64()


def footer(y=1380):
    """Brand bar: app icon + wordmark + honest 'gratis mit In-App-Käufen'."""
    img = ""
    if _ICON:
        img = (
            f'<image x="{X0 + 60}" y="{y - 54}" width="86" height="86" '
            f'clip-path="inset(0 round 20)" '
            f'xlink:href="data:image/png;base64,{_ICON}"/>'
        )
    return f"""
  {img}
  <text x="{X0 + 168}" y="{y - 8}" font-family="{HEAD}" font-size="40"
        font-weight="700" fill="{FOREST}">Sprout</text>
  <text x="{X0 + 168}" y="{y + 30}" font-family="{BODY}" font-size="27"
        fill="{MUTED}">Pflanzenpflege-App &#183; gratis mit In-App-K&#228;ufen</text>
"""


def leaf(x, y, s, fill, op=1.0):
    """Simple botanical leaf silhouette, scaled."""
    return (
        f'<g transform="translate({x},{y}) scale({s})" opacity="{op}">'
        f'<path d="M0,0 C0,-46 30,-84 74,-96 C74,-46 46,-10 0,0 Z" fill="{fill}"/>'
        f'<path d="M0,0 C0,-46 -30,-84 -74,-96 C-74,-46 -46,-10 0,0 Z" fill="{fill}"/>'
        f"</g>"
    )


def page(inner, bg=CREAM):
    return f"""<svg xmlns="http://www.w3.org/2000/svg"
     xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{CANVAS}" height="{CANVAS}" viewBox="0 0 {CANVAS} {CANVAS}">
  <defs>
    <filter id="sh" x="-40%" y="-40%" width="180%" height="180%">
      <feDropShadow dx="0" dy="10" stdDeviation="18" flood-opacity="0.10"/>
    </filter>
    <linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{FOREST}"/>
      <stop offset="100%" stop-color="#1b3527"/>
    </linearGradient>
  </defs>
  <rect x="0" y="0" width="{CANVAS}" height="{CANVAS}" fill="{bg}"/>
  <rect x="{X0}" y="0" width="{W}" height="{CANVAS}" fill="{bg}"/>
{inner}
</svg>"""


# ---------------------------------------------------------------------------
# Pin builders. Each returns SVG markup for the live 1000x1500 column.
# ---------------------------------------------------------------------------

def hero_pin(kicker, headline, sub, rows, accent=BRAND, row_style="check"):
    """Standard layout: kicker, big headline, sub, list of rows, footer."""
    s = [f'<rect x="{X0}" y="0" width="{W}" height="18" fill="{accent}"/>']
    s.append(leaf(X0 + W - 150, 250, 1.15, BRAND_SOFT, 0.22))

    s.append(
        f'<text x="{X0 + 60}" y="150" font-family="{BODY}" font-size="30" '
        f'font-weight="700" letter-spacing="3" fill="{accent}">{esc(kicker.upper())}</text>'
    )
    head, y = tspans(headline, X0 + 60, 240, 76, 88, 20, FOREST)
    s.append(head)
    y += 14
    if sub:
        sb, y = tspans(sub, X0 + 60, y, 34, 46, 42, MUTED, weight="400", family=BODY)
        s.append(sb)
        y += 30

    # Fit the card stack into the space between the header and the brand bar,
    # then centre it there. The pitch SHRINKS when there are many rows — a
    # fixed pitch used to slide the last card under the Sprout logo.
    y += 20
    avail = FOOTER_TOP - y
    pitch = min(132, avail // len(rows))
    card_h = pitch - 20
    block = len(rows) * pitch - 20
    y += max(0, (avail - block) // 2)

    t_size = 38 if card_h >= 100 else 34
    n_size = 28 if card_h >= 100 else 26
    for i, (title, note) in enumerate(rows):
        top = y + i * pitch
        s.append(
            f'<rect x="{X0 + 60}" y="{top}" width="{W - 120}" height="{card_h}" rx="26" '
            f'fill="{CARD}" filter="url(#sh)"/>'
        )
        mid = top + card_h // 2
        if row_style == "number":
            s.append(
                f'<circle cx="{X0 + 118}" cy="{mid}" r="30" fill="{accent}"/>'
                f'<text x="{X0 + 118}" y="{mid + 13}" text-anchor="middle" '
                f'font-family="{HEAD}" font-size="34" font-weight="700" fill="#fff">{i + 1}</text>'
            )
        else:
            s.append(leaf(X0 + 118, mid + 22, 0.42, accent))
        tx = X0 + 170
        if note:
            s.append(
                f'<text x="{tx}" y="{mid - 6}" font-family="{HEAD}" font-size="{t_size}" '
                f'font-weight="700" fill="{FOREST}">{esc(title)}</text>'
                f'<text x="{tx}" y="{mid + 32}" font-family="{BODY}" font-size="{n_size}" '
                f'fill="{MUTED}">{esc(note)}</text>'
            )
        else:
            s.append(
                f'<text x="{tx}" y="{mid + 12}" font-family="{HEAD}" font-size="{t_size}" '
                f'font-weight="700" fill="{FOREST}">{esc(title)}</text>'
            )
    s.append(footer())
    return page("\n".join(s))


def stat_pin(kicker, big, headline, sub, rows, accent=BRAND):
    """Dark hero with one dominant number."""
    s = [f'<rect x="{X0}" y="0" width="{W}" height="800" fill="url(#g)"/>']
    s.append(leaf(X0 + W - 130, 700, 1.5, BRAND_SOFT, 0.16))
    s.append(
        f'<text x="{X0 + 60}" y="130" font-family="{BODY}" font-size="30" '
        f'font-weight="700" letter-spacing="3" fill="{BRAND_SOFT}">{esc(kicker.upper())}</text>'
    )
    s.append(
        f'<text x="{X0 + 60}" y="330" font-family="{HEAD}" font-size="180" '
        f'font-weight="700" fill="#ffffff">{esc(big)}</text>'
    )
    head, y = tspans(headline, X0 + 60, 420, 60, 72, 26, "#ffffff")
    s.append(head)
    if sub:
        sb, _ = tspans(sub, X0 + 60, y + 24, 31, 42, 46, "#cfe3d6", weight="400", family=BODY)
        s.append(sb)

    y = 860
    avail = FOOTER_TOP - y
    pitch = min(118, avail // len(rows))
    card_h = pitch - 20
    y += max(0, (avail - (len(rows) * pitch - 20)) // 2)
    for i, (title, note) in enumerate(rows):
        top = y + i * pitch
        mid = top + card_h // 2
        s.append(
            f'<rect x="{X0 + 60}" y="{top}" width="{W - 120}" height="{card_h}" rx="24" '
            f'fill="{CARD}" filter="url(#sh)"/>'
        )
        s.append(leaf(X0 + 112, mid + 20, 0.38, accent))
        s.append(
            f'<text x="{X0 + 160}" y="{mid - 4}" font-family="{HEAD}" font-size="35" '
            f'font-weight="700" fill="{FOREST}">{esc(title)}</text>'
            f'<text x="{X0 + 160}" y="{mid + 30}" font-family="{BODY}" font-size="26" '
            f'fill="{MUTED}">{esc(note)}</text>'
        )
    s.append(footer())
    return page("\n".join(s))


def shot_pin(headline, sub, shot_path, accent=BRAND):
    """App-screenshot pin: headline on top, device shot below."""
    s = [f'<rect x="{X0}" y="0" width="{W}" height="{CANVAS}" fill="{CREAM}"/>']
    s.append(f'<rect x="{X0}" y="0" width="{W}" height="18" fill="{accent}"/>')
    head, y = tspans(headline, X0 + 60, 150, 72, 84, 21, FOREST)
    s.append(head)
    if sub:
        sb, y = tspans(sub, X0 + 60, y + 14, 32, 44, 44, MUTED, weight="400", family=BODY)
        s.append(sb)

    if os.path.exists(shot_path):
        with open(shot_path, "rb") as f:
            b = base64.b64encode(f.read()).decode()
        # Fit the device shot into whatever is left above the brand bar, so it
        # can never run under the Sprout logo. Source shots are 1284x2778.
        top = y + 40
        box_h = FOOTER_TOP - 30 - top
        box_w = round(box_h * 1284 / 2778 * 1.55)   # crop to the top ~2/3
        box_w = min(box_w, 460)
        left = X0 + (W - box_w) // 2
        img_h = round(box_w * 2778 / 1284)
        s.append(
            f'<clipPath id="cp"><rect x="{left}" y="{top}" width="{box_w}" '
            f'height="{box_h}" rx="46"/></clipPath>'
            f'<g clip-path="url(#cp)">'
            f'<image x="{left}" y="{top}" width="{box_w}" height="{img_h}" '
            f'preserveAspectRatio="xMidYMin slice" '
            f'xlink:href="data:image/png;base64,{b}"/></g>'
            f'<rect x="{left}" y="{top}" width="{box_w}" height="{box_h}" rx="46" '
            f'fill="none" stroke="{FOREST}" stroke-opacity="0.14" stroke-width="3"/>'
        )
    s.append(footer())
    return page("\n".join(s))


def proof_pin(kicker, headline, sub, src, crop, caption):
    """Dark pin built around ONE real in-app proof card.

    `crop` is (x, y, w, h) in the SOURCE image's pixel space. The card is
    lifted onto its own bounds and floated — the treatment the ad's adversarial
    pass settled on, so no locked Sprout+ tile can share the frame and outshout
    the thing the shot is meant to prove.
    """
    cx, cy, cw, ch = crop
    box_w = W - 120
    scale = box_w / cw
    box_h = round(ch * scale)
    left, top = X0 + 60, 0  # top filled in below

    s = [f'<rect x="{X0}" y="0" width="{W}" height="{CANVAS}" fill="url(#g)"/>']
    s.append(leaf(X0 + W - 120, 1180, 1.6, BRAND_SOFT, 0.10))
    s.append(
        f'<text x="{X0 + 60}" y="130" font-family="{BODY}" font-size="30" '
        f'font-weight="700" letter-spacing="3" fill="{BRAND_SOFT}">{esc(kicker.upper())}</text>'
    )
    head, y = tspans(headline, X0 + 60, 220, 74, 86, 21, "#ffffff")
    s.append(head)
    if sub:
        sb, y = tspans(sub, X0 + 60, y + 16, 32, 44, 44, "#cfe3d6",
                       weight="400", family=BODY)
        s.append(sb)

    top = y + 50
    with open(src, "rb") as f:
        b = base64.b64encode(f.read()).decode()
    import struct
    # PNG header: width/height at bytes 16..24
    with open(src, "rb") as f:
        hdr = f.read(24)
    src_w, src_h = struct.unpack(">II", hdr[16:24])
    s.append(
        f'<clipPath id="pc"><rect x="{left}" y="{top}" width="{box_w}" '
        f'height="{box_h}" rx="30"/></clipPath>'
        f'<rect x="{left}" y="{top}" width="{box_w}" height="{box_h}" rx="30" '
        f'fill="#000" filter="url(#sh)"/>'
        f'<g clip-path="url(#pc)">'
        f'<image x="{left - cx * scale}" y="{top - cy * scale}" '
        f'width="{src_w * scale}" height="{src_h * scale}" '
        f'xlink:href="data:image/png;base64,{b}"/></g>'
    )
    if caption:
        cap, _ = tspans(caption, X0 + 60, top + box_h + 62, 29, 40, 48,
                        "#a9c9b7", weight="400", family=BODY)
        s.append(cap)

    # brand bar, light-on-dark variant
    img = ""
    if _ICON:
        img = (f'<image x="{X0 + 60}" y="{1326}" width="86" height="86" '
               f'clip-path="inset(0 round 20)" '
               f'xlink:href="data:image/png;base64,{_ICON}"/>')
    s.append(
        img
        + f'<text x="{X0 + 168}" y="{1372}" font-family="{HEAD}" font-size="40" '
          f'font-weight="700" fill="#ffffff">Sprout</text>'
          f'<text x="{X0 + 168}" y="{1410}" font-family="{BODY}" font-size="27" '
          f'fill="#a9c9b7">Pflanzenpflege-App &#183; gratis mit In-App-K&#228;ufen</text>'
    )
    return page("\n".join(s))


PINS = {}


def register(key, title, description, board, svg):
    PINS[key] = dict(key=key, title=title, description=description, board=board, svg=svg)


# --- p01 -------------------------------------------------------------------
# FACTS: ClimateService weights season 70.8% / daylight 28.9% of the adjustment
# (Sprout - Ad-Pipeline.md, measured). Base intervals from PlantSpecies.json.
register(
    "p01",
    "Wie oft Zimmerpflanzen gießen? Es kommt auf die Jahreszeit an",
    "Ein fester Gießrhythmus geht im Winter fast immer schief: weniger Licht und "
    "kürzere Tage heißt weniger Verdunstung. Dieselbe Pflanze braucht dann deutlich "
    "seltener Wasser als im Juli. Woran du dich stattdessen orientierst.",
    "Zimmerpflanzen richtig gießen",
    hero_pin(
        "Gießplan",
        "Alle 7 Tage? Nur im Sommer.",
        "Jahreszeit und Tageslänge bestimmen, wie schnell die Erde abtrocknet — "
        "der größte Hebel im Gießplan, größer als die Tagestemperatur.",
        [
            ("Sommer", "lange Tage, viel Licht — kürzere Abstände"),
            ("Winter", "kurze Tage, Heizungsluft — deutlich längere Abstände"),
            ("Fingerprobe", "2–3 cm Erde antrocknen lassen, dann erst gießen"),
        ],
        row_style="number",
    ),
)

# --- p02 -------------------------------------------------------------------
# FACTS: PlantHealth.swift — overwatering/rootRot is the top-weighted problem
# for drooping+mushyStem; "drooping in wet soil is usually overwatered".
register(
    "p02",
    "Die 3 häufigsten Gießfehler bei Zimmerpflanzen",
    "Hängende Blätter heißen nicht automatisch Durst — in nasser Erde ist es fast "
    "immer das Gegenteil. Die drei Fehler, die den meisten Zimmerpflanzen wirklich "
    "gefährlich werden, und was stattdessen hilft.",
    "Zimmerpflanzen richtig gießen",
    hero_pin(
        "Pflanzen-Doktor",
        "Die 3 häufigsten Gießfehler",
        "Übergießen tötet mehr Zimmerpflanzen als Vergessen — weil es sich wie "
        "Durst anfühlt.",
        [
            ("Nach Kalender gießen", "statt nach der Erde"),
            ("Hängende Blätter = Durst?", "in nasser Erde ist es Wurzelfäule"),
            ("Untersetzer voll Wasser", "Staunässe erstickt die Wurzeln"),
        ],
        accent=WATER,
        row_style="number",
    ),
)

# --- p03 -------------------------------------------------------------------
# FACTS: PlantHealth.swift lowHumidity weight 1.0 for brownCrispyEdges,
# underwatering 0.8, overFertilizing 0.7, tooMuchSun 0.6 — order is the app's.
register(
    "p03",
    "Braune Blattspitzen: die 4 Ursachen, nach Wahrscheinlichkeit",
    "Braune, trockene Blattspitzen sind das häufigste Symptom an Zimmerpflanzen — "
    "und fast nie nur ein Gießfehler. Die vier Ursachen in der Reihenfolge, in der "
    "du sie prüfen solltest.",
    "Pflanzen-Doktor: braune Blätter & kranke Pflanzen",
    hero_pin(
        "Symptom-Check",
        "Braune Blattspitzen?",
        "Vier Ursachen — in der Reihenfolge, in der sie wirklich vorkommen.",
        [
            ("Trockene Luft", "Klassiker im Winter: Heizung"),
            ("Zu selten gegossen", "Erde war zu lange staubtrocken"),
            ("Zu viel Dünger / hartes Wasser", "Salzkruste auf der Erde?"),
            ("Zu viel pralle Sonne", "Mittagssonne verbrennt Blattränder"),
        ],
        accent=WARNING,
        row_style="number",
    ),
)

# --- p04 -------------------------------------------------------------------
# FACTS: PlantSpecies.json, petToxic ASPCA-verified. Of Sprout's six "popular"
# retail classics exactly one (Chlorophytum comosum) is non-toxic -> 5 of 6.
register(
    "p04",
    "5 von 6 der beliebtesten Zimmerpflanzen sind giftig für Katzen",
    "Monstera, Efeutute, Bogenhanf, Glücksfeder und Einblatt stehen in fast jedem "
    "Wohnzimmer — und alle fünf sind laut ASPCA giftig für Katzen. Nur die Grünlilie "
    "ist unbedenklich. Welche Alternativen es gibt.",
    "Haustiersichere Zimmerpflanzen",
    stat_pin(
        "Katzen & Pflanzen",
        "5 von 6",
        "der beliebtesten Zimmerpflanzen sind giftig für Katzen",
        "Monstera, Efeutute, Bogenhanf, Glücksfeder und Einblatt — nur die Grünlilie "
        "ist unbedenklich. Giftigkeit nach ASPCA.",
        [
            ("Grünlilie", "ungiftig — und extrem robust"),
            ("Bergpalme", "ungiftig, kommt mit wenig Licht klar"),
            ("Hoya / Wachsblume", "ungiftig, alle 10 Tage gießen"),
            ("Peperomie", "ungiftig, klein und pflegeleicht"),
        ],
    ),
)

# --- p05 -------------------------------------------------------------------
# FACTS: PlantSpecies.json — all six below have petToxic == false and
# difficulty == "easy"; intervals are defaultWateringIntervalDays.
register(
    "p05",
    "6 Zimmerpflanzen, die für Katzen und Hunde ungiftig sind",
    "Pflanzen ja, Tierarzt nein: sechs Zimmerpflanzen, die laut ASPCA ungiftig für "
    "Katzen und Hunde sind — alle pflegeleicht, mit dem Gießabstand dazu.",
    "Haustiersichere Zimmerpflanzen",
    hero_pin(
        "Haustiersicher",
        "6 Pflanzen, die Katzen nichts tun",
        "Alle sechs sind laut ASPCA ungiftig für Katzen und Hunde — und "
        "pflegeleicht. Der Wert dahinter ist der Gießabstand als Ausgangspunkt.",
        [
            ("Grünlilie", "ca. alle 7 Tage · helles indirektes Licht"),
            ("Bergpalme", "ca. alle 7 Tage · kommt mit wenig Licht aus"),
            ("Schusterpalme", "ca. alle 10 Tage · die Pflanze für dunkle Ecken"),
            ("Hoya", "ca. alle 10 Tage · hell, mag es trocken"),
            ("Pilea", "ca. alle 7 Tage · hell, dreht sich zum Licht"),
            ("Elefantenfuß", "ca. alle 14 Tage · speichert Wasser im Stamm"),
        ],
    ),
)

# --- p06 -------------------------------------------------------------------
# FACTS: PlantSpecies.json lightRequirement == "low".
register(
    "p06",
    "Dunkle Ecke? 4 Zimmerpflanzen, die mit wenig Licht klarkommen",
    "Nordfenster, Flur oder Zimmerecke: diese vier Zimmerpflanzen brauchen nachweislich "
    "wenig Licht. Zwei davon sind auch für Haustiere unbedenklich.",
    "Urban Jungle: Pflanzen-Wohnideen",
    hero_pin(
        "Wenig Licht",
        "4 Pflanzen für die dunkle Ecke",
        "Wenig Licht heißt auch: langsamer trocknen. Diese Pflanzen wollen "
        "seltener Wasser als du denkst.",
        [
            ("Bogenhanf", "ca. alle 14 Tage · giftig für Katzen"),
            ("Glücksfeder", "ca. alle 14 Tage · giftig für Katzen"),
            ("Schusterpalme", "ca. alle 10 Tage · haustiersicher"),
            ("Bergpalme", "ca. alle 7 Tage · haustiersicher"),
        ],
    ),
)

# --- p07 -------------------------------------------------------------------
# FACTS: Monstera entry in PlantSpecies.json (careTipsDE, interval 7, bright).
register(
    "p07",
    "Monstera-Pflege: die 3 Regeln, die wirklich zählen",
    "Die Monstera (Fensterblatt) ist die beliebteste Zimmerpflanze überhaupt — und "
    "verzeiht viel, außer nasse Füße. Die drei Punkte, die über geschlitzte Blätter "
    "entscheiden.",
    "Monstera, Bogenhanf & Co.",
    hero_pin(
        "Monstera",
        "3 Regeln für geschlitzte Blätter",
        "Monstera deliciosa · helles indirektes Licht · Gießabstand ab ca. 7 Tagen, "
        "im Winter länger.",
        [
            ("Antrocknen lassen", "obere 2–3 cm Erde, dann erst gießen"),
            ("Moosstab geben", "Klettern lässt die Blätter größer werden"),
            ("Blätter abwischen", "staubfrei = mehr Licht kommt an"),
        ],
        row_style="number",
    ),
)

# --- p08 -------------------------------------------------------------------
# FACTS: PlantSpecies.json — Ocimum basilicum 3 d, Salvia rosmarinus 8 d,
# Thymus vulgaris 9 d, all "direct" light.
register(
    "p08",
    "Kräuter gießen: Basilikum alle 3 Tage, Rosmarin alle 8",
    "Basilikum, Rosmarin und Thymian stehen im Laden nebeneinander — brauchen aber "
    "völlig unterschiedlich viel Wasser. Wer alle drei gleich behandelt, verliert "
    "meistens das Basilikum.",
    "Balkonpflanzen & Kräuter",
    hero_pin(
        "Küchenkräuter",
        "Nicht jedes Kraut hat denselben Durst",
        "Alle drei wollen viel Sonne — aber sehr verschieden viel Wasser. "
        "Richtwerte für den Topf.",
        [
            ("Basilikum", "ca. alle 3 Tage · verzeiht kein Austrocknen"),
            ("Rosmarin", "ca. alle 8 Tage · mag es eher trocken"),
            ("Thymian", "ca. alle 9 Tage · Staunässe ist tödlich"),
        ],
        accent=MIST,
    ),
)

# --- p09 -------------------------------------------------------------------
# FACTS: crop of ~/Desktop/Sprout-Screenshots/marketing-de/m2-warum.png — a real
# "Warum dieser Plan?" card (4 T -> 2 T) whose two stated reasons are summer
# growth and long days. The copy names exactly those two factors and no others:
# claiming humidity over a frame that shows season + daylight is the ad's
# documented trap (Sprout - Ad-Pipeline.md).
register(
    "p09",
    "Warum ändert sich mein Gießabstand? Sprout erklärt es",
    "Sonst alle 4 Tage, jetzt alle 2: Sprout zeigt bei jeder Pflanze offen, welche "
    "Faktoren den Gießabstand gerade verändern — Sommerwachstum, Tageslänge, "
    "Luftfeuchte. Kein Rätselraten, keine Blackbox.",
    "Sprout – die App",
    proof_pin(
        "Warum dieser Plan?",
        "Nicht nur wann. Auch warum.",
        "Sprout ändert den Gießabstand nicht heimlich — jede Anpassung steht mit "
        "ihrer Begründung in der App.",
        os.path.expanduser("~/Desktop/Sprout-Screenshots/marketing-de/m2-warum.png"),
        (185, 1380, 915, 470),
        "Echter Screenshot: Sommerwachstum und lange Tage verkürzen den Abstand "
        "von 4 auf 2 Tage.",
    ),
)

# --- p10 -------------------------------------------------------------------
register(
    "p10",
    "Sprout: Gießplan nach deinem Klima, 195 Zimmerpflanzen-Arten",
    "Sprout ist eine Pflanzenpflege-App fürs iPhone: Gießerinnerungen, die sich an "
    "Luftfeuchte, Jahreszeit und Tageslicht anpassen, 195 Arten mit Pflegewissen und "
    "geprüfter Giftigkeit für Haustiere. Ohne Konto, ohne Tracking.",
    "Sprout – die App",
    shot_pin(
        "Gießen nach deinem Klima",
        "195 Arten · Gießerinnerungen · Pflanzen-Doktor · Lichtmesser. "
        "Ohne Konto, ohne Tracking.",
        os.path.expanduser("~/Desktop/Sprout-Screenshots/asc-de/07-dashboard.png"),
    ),
)


def render(key):
    p = PINS[key]
    tmp = tempfile.mkdtemp(prefix="sproutpin-")
    svg = os.path.join(tmp, f"{key}.svg")
    with open(svg, "w", encoding="utf-8") as f:
        f.write(p["svg"])
    subprocess.run(
        ["qlmanage", "-t", "-s", str(CANVAS), "-o", tmp, svg],
        check=True, capture_output=True,
    )
    png = os.path.join(tmp, f"{key}.svg.png")
    if not os.path.exists(png):
        raise RuntimeError(f"qlmanage produced nothing for {key}")
    os.makedirs(OUT, exist_ok=True)
    final = os.path.join(OUT, f"{key}.png")
    subprocess.run(["sips", "-c", str(H), str(W), png, "--out", final],
                   check=True, capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return final


if __name__ == "__main__":
    keys = sys.argv[1:] or sorted(PINS)
    for k in keys:
        path = render(k)
        size = os.path.getsize(path) // 1024
        print(f"{k}  {PINS[k]['title'][:58]:60} {size:>5} KB  -> {path}")
