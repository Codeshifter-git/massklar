#!/usr/bin/env python3
"""Build 5 Instagram feed posts (1080x1350, 4:5) for massklar.

Adapted from assets/social/work/build_pinterest_pins.py (1000x1500 pins).
Same 5 designs, same content, reflowed for the shorter 4:5 canvas.
Pinterest original is NOT touched.

Brand: ivory bg #F2ECDF, deep teal #0B383B, gold #C7A15C, ink #1D2925,
muted #5A6A62. Logo mark reused from assets/social/profile-1000.png.
Fonts: Bitter Bold for titles if a TTF/OTF exists on the system, else
Montserrat-Static-800; DM Sans / OpenSans for body.
Outputs: assets/social/instagram-posts/post-0N-<slug>.png
"""
import os
import subprocess
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SOCIAL = os.path.dirname(HERE)
OUT = os.path.join(SOCIAL, "instagram-posts")
os.makedirs(OUT, exist_ok=True)

IVORY = (242, 236, 223)
TEAL = (11, 56, 59)
TEAL_DARK = (25, 63, 52)
GOLD = (199, 161, 92)
INK = (29, 41, 37)
MUTED = (90, 106, 98)
WHITE = (255, 255, 255)
CARD = (255, 254, 250)

BRAND_FONTS = os.path.expanduser("~/workspace/fonts/brand")


def find_font(names):
    """Return first existing path among candidate (name, size-agnostic) files."""
    cands = []
    try:
        out = subprocess.run(["fc-list", ":family", "file"], capture_output=True,
                             text=True, timeout=20).stdout
        for line in out.splitlines():
            for name in names:
                if name.lower() in line.lower() and (line.endswith(".ttf") or line.endswith(".otf")):
                    cands.append(line.rsplit(":", 1)[-1].strip())
    except Exception:
        pass
    for name in names:
        for base in (BRAND_FONTS,):
            for f in os.listdir(base):
                if name.lower().replace(" ", "") in f.lower().replace(" ", "") and f.lower().endswith((".ttf", ".otf")):
                    cands.append(os.path.join(base, f))
    return cands[0] if cands else None


TITLE_FONT_PATH = find_font(["Bitter", "Montserrat-Static-800", "Montserrat-ExtraBold", "Montserrat-Bold"])
BODY_FONT_PATH = find_font(["DM Sans", "OpenSans-Static-600", "OpenSans-Static-400"])
print("title font:", TITLE_FONT_PATH)
print("body font:", BODY_FONT_PATH)


def font(path, size):
    return ImageFont.truetype(path, size)


def _split_long_word(draw, word, fnt, max_w):
    """Split one word that is wider than max_w: at hyphens first, then chars."""
    pieces = []
    parts = word.split("-")
    for i, part in enumerate(parts):
        piece = part + ("-" if i < len(parts) - 1 else "")
        while draw.textlength(piece, font=fnt) > max_w and len(piece) > 1:
            k = 1
            while k < len(piece) and draw.textlength(piece[:k], font=fnt) <= max_w:
                k += 1
            pieces.append(piece[:k - 1])
            piece = piece[k - 1:]
        pieces.append(piece)
    return pieces


def wrap(draw, text, fnt, max_w):
    tokens = []
    for w in text.split():
        if draw.textlength(w, font=fnt) <= max_w:
            tokens.append(w)
        else:
            tokens.extend(_split_long_word(draw, w, fnt, max_w))
    lines, cur = [], ""
    for w in tokens:
        trial = (cur + " " + w).strip()
        if draw.textlength(trial, font=fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_centered(draw, cx, y, lines, fnt, fill, leading=None):
    if leading is None:
        leading = int(fnt.size * 1.18)
    for line in lines:
        w = draw.textlength(line, font=fnt)
        draw.text((cx - w / 2, y), line, font=fnt, fill=fill)
        y += leading
    return y


def rounded_rect(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


PINS = [
    {
        "slug": "massstab-berechnen",
        "kicker": "MASSKLAR-RECHNER.DE",
        "title": "Maßstab berechnen",
        "card": "equals",
        "sub": "Kostenlos online — für Karten, Grundrisse & Modelle",
        "pin_title": "Maßstab berechnen – kostenlos & ohne Anmeldung",
        "pin_desc": "Maßstab berechnen, umrechnen und verstehen: Gib eine Länge auf dem Plan ein und sieh sofort, wie groß sie in echt ist – für Karten, Grundrisse und Modelle. Kostenlos, ohne Anmeldung.",
        "link": "https://massklar-rechner.de/massstabsrechner/",
    },
    {
        "slug": "was-ist-ein-massstab",
        "kicker": "MASSKLAR-RECHNER.DE",
        "title": "Was ist ein Maßstab?",
        "card": "chips",
        "sub": "Einfach erklärt — mit Beispielen aus dem Alltag",
        "pin_title": "Was ist ein Maßstab? Einfach erklärt",
        "pin_desc": "1:50, 1:100, 1:500 – was bedeuten die Zahlen? Der Guide erklärt den Maßstab an echten Beispielen: vom Grundriss bis zum Modellbau.",
        "link": "https://massklar-rechner.de/ratgeber/was-ist-ein-massstab/",
    },
    {
        "slug": "massstab-tabelle",
        "kicker": "MASSKLAR-RECHNER.DE",
        "title": "Maßstab-Tabelle",
        "card": "rows",
        "rows": [("1:50", "1 cm = 50 cm"), ("1:100", "1 cm = 1 m"), ("1:500", "1 cm = 5 m")],
        "sub": "Auf einen Blick: 1 cm auf dem Plan in echt",
        "pin_title": "Maßstab-Tabelle: 1 cm auf dem Plan = wie viel in echt?",
        "pin_desc": "Die Tabelle zeigt auf einen Blick: 1 cm auf dem Plan sind bei 1:50 genau 50 cm in echt, bei 1:100 ein Meter, bei 1:500 fünf Meter. Zum Nachschlagen und Merken.",
        "link": "https://massklar-rechner.de/massstabsrechner/",
    },
    {
        "slug": "modellbahn-massstaebe",
        "kicker": "MASSKLAR-RECHNER.DE",
        "title": "Modellbahn-Maßstäbe",
        "card": "rows",
        "rows": [("H0  1:87", "16,5 mm"), ("N  1:160", "9 mm"), ("TT  1:120", "12 mm")],
        "sub": "Alle Spuren nach NEM 010 — plus Spielzeug-Maßstäbe",
        "pin_title": "Modellbahn-Maßstäbe im Überblick: Spur Z bis G",
        "pin_desc": "Von Spur Z (1:220) bis Spur G (1:22,5): alle Modellbahn-Spuren mit Spurweite nach NEM 010 – plus Spielzeug-Maßstäbe von Bruder bis Hot Wheels.",
        "link": "https://massklar-rechner.de/#modellbau-spielzeug",
    },
    {
        "slug": "bauplaene-massstab",
        "kicker": "MASSKLAR-RECHNER.DE",
        "title": "Baupläne: Welcher Maßstab?",
        "card": "rows",
        "rows": [("Lageplan", "1:500"), ("Entwurf", "1:100"), ("Ausführung", "1:50")],
        "sub": "Nach DIN 1356 — mit AutoCAD- & Excel-Tipps",
        "pin_title": "Baupläne: Welcher Maßstab für welchen Plan?",
        "pin_desc": "Lageplan 1:500, Entwurf 1:100, Ausführung 1:50, Details 1:20: Welcher Maßstab gehört auf welchen Bauplan – nach DIN 1356, mit AutoCAD- und Excel-Tipps.",
        "link": "https://massklar-rechner.de/#bauplaene",
    },
]

# 4:5 canvas
W, H = 1080, 1350
FOOTER_H = 150
LOGO_SIZE = 160
CARD_H = 340
CARD_X = 80
TITLE_Y = 296
TITLE_MAX_W = 920
SUB_MAX_W = 900

logo = Image.open(os.path.join(SOCIAL, "profile-1000.png")).convert("RGBA")
logo_small = logo.resize((LOGO_SIZE, LOGO_SIZE), Image.LANCZOS)


def build(pin, idx):
    img = Image.new("RGB", (W, H), IVORY)
    d = ImageDraw.Draw(img)

    # logo, centered top
    img.paste(logo_small, ((W - LOGO_SIZE) // 2, 56), logo_small)

    # kicker
    kf = font(BODY_FONT_PATH, 32)
    y = draw_centered(d, W // 2, 240, [pin["kicker"]], kf, GOLD, leading=42)

    # title, auto-fit: shrink until title (<=3 lines, every line fits the
    # width) AND the whole stack (title + divider + card + subtitle) ends
    # above the footer band
    sf = font(BODY_FONT_PATH, 40)
    sub_lines = wrap(d, pin["sub"], sf, SUB_MAX_W)
    sub_h = len(sub_lines) * 52
    size = 96
    while True:
        tf = font(TITLE_FONT_PATH, size)
        lines = wrap(d, pin["title"], tf, TITLE_MAX_W)
        ok_width = all(d.textlength(ln, font=tf) <= TITLE_MAX_W for ln in lines)
        title_h = len(lines) * int(size * 1.12)
        total_end = TITLE_Y + title_h + 18 + 8 + 40 + CARD_H + 48 + sub_h
        if len(lines) <= 3 and ok_width and total_end <= H - FOOTER_H:
            break
        size -= 4
        if size < 48:
            break
    tf = font(TITLE_FONT_PATH, size)
    lines = wrap(d, pin["title"], tf, TITLE_MAX_W)
    print("post %d title size %d lines %d: %s" % (idx, size, len(lines), lines))
    y = draw_centered(d, W // 2, TITLE_Y, lines, tf, TEAL, leading=int(size * 1.12))
    y += 18

    # gold divider
    d.rectangle([W // 2 - 60, y, W // 2 + 60, y + 8], fill=GOLD)
    y += 48

    # white card
    card_top, card_h = y, CARD_H
    rounded_rect(d, [CARD_X, card_top, W - CARD_X, card_top + card_h], 26, CARD,
                 outline=(223, 214, 196), width=2)

    if pin["card"] == "equals":
        bf = font(TITLE_FONT_PATH, 88)
        mf = font(BODY_FONT_PATH, 38)
        # center the whole equation horizontally
        w1 = d.textlength("1 cm", font=bf)
        we = d.textlength("=", font=bf)
        w2 = d.textlength("1 m", font=bf)
        total = w1 + 44 + we + 44 + w2
        x0 = (W - total) / 2
        d.text((x0, card_top + 62), "1 cm", font=bf, fill=TEAL)
        d.text((x0 + w1 + 44, card_top + 62), "=", font=bf, fill=GOLD)
        d.text((x0 + w1 + 44 + we + 44, card_top + 62), "1 m", font=bf, fill=TEAL)
        lab1 = "auf dem Plan"
        lab2 = "in echt"
        d.text((x0 + (w1 - d.textlength(lab1, font=mf)) / 2, card_top + 178),
               lab1, font=mf, fill=MUTED)
        d.text((x0 + w1 + 44 + we + 44 + (w2 - d.textlength(lab2, font=mf)) / 2,
                card_top + 178), lab2, font=mf, fill=MUTED)
        d.text((W // 2 - d.textlength("bei 1:100", font=mf) / 2, card_top + 262),
               "bei 1:100", font=mf, fill=TEAL)
    elif pin["card"] == "chips":
        chips = ["1:50", "1:100", "1:500"]
        cf = font(TITLE_FONT_PATH, 60)
        widths = [d.textlength(c, font=cf) + 52 for c in chips]
        total = sum(widths) + 2 * 26
        x = (W - total) // 2
        cy = card_top + 118
        for c, cw in zip(chips, widths):
            rounded_rect(d, [x, cy, x + cw, cy + 100], 22, TEAL)
            tw = d.textlength(c, font=cf)
            d.text((x + (cw - tw) / 2, cy + 20), c, font=cf, fill=WHITE)
            x += cw + 26
        mf = font(BODY_FONT_PATH, 38)
        label = "die gängigsten Maßstäbe"
        d.text((W // 2 - d.textlength(label, font=mf) / 2, card_top + 258),
               label, font=mf, fill=MUTED)
    elif pin["card"] == "rows":
        rf = font(TITLE_FONT_PATH, 54)
        vf = font(BODY_FONT_PATH, 48)
        ry = card_top + 52
        for i, (left, right) in enumerate(pin["rows"]):
            d.text((140, ry), left, font=rf, fill=TEAL)
            rw = d.textlength(right, font=vf)
            d.text((W - 140 - rw, ry + 4), right, font=vf, fill=INK)
            ry += 100
            if i < len(pin["rows"]) - 1:
                d.line([140, ry - 20, W - 140, ry - 20], fill=(223, 214, 196), width=2)

    y = card_top + card_h + 48

    # subtitle
    sf = font(BODY_FONT_PATH, 40)
    lines = wrap(d, pin["sub"], sf, SUB_MAX_W)
    print("post %d subtitle lines %d: %s" % (idx, len(lines), lines))
    y = draw_centered(d, W // 2, y, lines, sf, MUTED, leading=52)

    # footer band
    d.rectangle([0, H - FOOTER_H, W, H], fill=TEAL)
    ff = font(BODY_FONT_PATH, 44)
    label = "Kostenlos · Ohne Anmeldung"
    d.text((W // 2 - d.textlength(label, font=ff) / 2, H - 118), label, font=ff, fill=WHITE)
    ff2 = font(BODY_FONT_PATH, 34)
    label2 = "massklar-rechner.de"
    d.text((W // 2 - d.textlength(label2, font=ff2) / 2, H - 58), label2, font=ff2, fill=GOLD)

    out = os.path.join(OUT, "post-%02d-%s.png" % (idx, pin["slug"]))
    img.save(out)
    print("wrote", out, img.size)
    return out


for i, p in enumerate(PINS, 1):
    build(p, i)
print("done")
