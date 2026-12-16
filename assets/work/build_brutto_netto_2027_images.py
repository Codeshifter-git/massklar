#!/usr/bin/env python3
"""Build the two Brutto-Netto 2027 table images (SVG source + render wrappers).

Images follow the site rule: SVG source in assets/, PNG 2400 wide, alt text
carries the full table content, caption under each, HTML table stays in place.
Style tokens copied from assets/massstab-tabelle-1-cm.svg (Bitter/DM Sans/
DM Mono, paper #fffefa, green #193f34 header, ink #1d2925).

Run: python3 assets/work/build_brutto_netto_2027_images.py
Then render the PNGs with headless Chrome (see _render_*.html wrappers it
writes next to the SVGs, delete the wrappers after rendering).
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
REPO = os.path.dirname(ASSETS)

STYLE = """
      @font-face { font-family: 'Bitter'; src: url('../fonts/bitter-latin.woff2') format('woff2'); font-weight: 700; font-display: swap; }
      @font-face { font-family: 'DM Sans'; src: url('../fonts/dm-sans-latin.woff2') format('woff2'); font-weight: 400; font-display: swap; }
      @font-face { font-family: 'DM Sans'; src: url('../fonts/dm-sans-latin.woff2') format('woff2'); font-weight: 700; font-display: swap; }
      @font-face { font-family: 'DM Mono'; src: url('../fonts/dm-mono-400-latin.woff2') format('woff2'); font-weight: 400; font-display: swap; }
      .title { font-family: 'Bitter', Georgia, serif; font-weight: 700; font-size: 40px; fill: #1d2925; }
      .subtitle { font-family: 'DM Sans', Arial, sans-serif; font-size: 20px; fill: #5a6a62; }
      .th { font-family: 'Bitter', Georgia, serif; font-weight: 700; font-size: 22px; fill: #fffefa; }
      .label { font-family: 'Bitter', Georgia, serif; font-weight: 700; font-size: 21px; fill: #193f34; }
      .val { font-family: 'DM Sans', Arial, sans-serif; font-size: 22px; fill: #1d2925; }
      .pill { font-family: 'DM Sans', Arial, sans-serif; font-weight: 700; font-size: 18px; }
      .footer { font-family: 'DM Mono', monospace; font-size: 16px; fill: #5a6a62; }
"""

PILL = {
    'Beschlossen': ('#dcead9', '#1e4d2b'),
    'Geplant': ('#fdf0d5', '#7a4d00'),
    'Offen': ('#e8e6de', '#4f5f56'),
    'Bundestag ja': ('#fdf0d5', '#7a4d00'),
}

# (label lines, value, status) - same 16 rows as the HTML table in #tabelle
TABLE_A = [
    (['Mindestlohn je Stunde'], '13,90 \u20ac \u2192 14,60 \u20ac', 'Beschlossen'),
    (['Minijob-Grenze im Monat'], '603 \u20ac \u2192 633 \u20ac', 'Beschlossen'),
    (['Midijob (\u00dcbergangsbereich)'], '603,01\u20132.000 \u20ac \u2192 633,01\u20132.000 \u20ac', 'Beschlossen'),
    (['Beitragsbemessungsgrenze Kranken- und', 'Pflegeversicherung'], '5.812,50 \u20ac \u2192 6.375 \u20ac im Monat', 'Beschlossen'),
    (['Beitragsbemessungsgrenze Renten- und', 'Arbeitslosenversicherung'], '8.450 \u20ac \u2192 8.850 \u20ac im Monat', 'Beschlossen'),
    (['Versicherungspflichtgrenze', '(Wechsel in die PKV)'], '77.400 \u20ac \u2192 84.150 \u20ac im Jahr', 'Beschlossen'),
    (['Zusatzbeitrag Krankenkasse (Durchschnitt)'], '2,9 % \u2192 2,9 %', 'Beschlossen'),
    (['Rentenbeitragssatz'], '18,6 % \u2192 18,6 %', 'Beschlossen'),
    (['Grundfreibetrag'], '12.348 \u20ac \u2192 12.564 \u20ac', 'Geplant'),
    (['Arbeitnehmer-Pauschbetrag'], '1.230 \u20ac \u2192 1.430 \u20ac', 'Geplant'),
    (['Kindergeld je Kind und Monat'], '259 \u20ac \u2192 267 \u20ac', 'Geplant'),
    (['Kinderfreibetrag (beide Eltern)'], '9.756 \u20ac \u2192 10.056 \u20ac', 'Geplant'),
    (['Spitzensteuersatz 42 % ab'], '69.879 \u20ac \u2192 70.601 \u20ac', 'Geplant'),
    (['Pflegebeitrag Kinderlose', '(dein Anteil)'], '2,4 % \u2192 2,7 %', 'Geplant'),
    (['Midijob-Faktor F'], '0,6619 \u2192 noch unbekannt', 'Offen'),
    (['Regelsatz Grundsicherungsgeld', '(Alleinstehende)'], '563 \u20ac \u2192 563 \u20ac (Nullrunde)', 'Bundestag ja'),
]

# (label lines, netto 2026, netto 2027, unterschied) - same 7 rows as #haushalte
TABLE_B = [
    (['Single, 3.500 \u20ac brutto (StKl I)'], '2.333,25 \u20ac', '2.334,42 \u20ac', '+1,17 \u20ac'),
    (['Familie, 4.500 \u20ac brutto, 2 Kinder', '(StKl III)*'], '3.767,67 \u20ac', '3.794,84 \u20ac', '+27,17 \u20ac'),
    (['Vollzeit zum Mindestlohn (40 Std.)'], '1.716,47 \u20ac', '1.788,75 \u20ac', '+72,28 \u20ac'),
    (['Minijob an der Verdienstgrenze'], '581,29 \u20ac', '610,21 \u20ac', '+28,92 \u20ac'),
    (['Midijob, 1.500 \u20ac brutto (StKl I)'], '1.214,43 \u20ac', '1.221,23 \u20ac', '+6,80 \u20ac'),
    (['Gutverdiener, 7.500 \u20ac brutto (StKl I)'], '4.437,08 \u20ac', '4.404,74 \u20ac', '\u221232,34 \u20ac'),
    (['Rentnerin, 1.200 \u20ac gesetzliche Rente'], '1.044,60 \u20ac', '1.041,00 \u20ac', '\u22123,60 \u20ac'),
]

ALT_A = ('Tabelle: Brutto-Netto 2027, beschlossen oder geplant. '
    'Mindestlohn je Stunde: 13,90 Euro auf 14,60 Euro, beschlossen. '
    'Minijob-Grenze im Monat: 603 Euro auf 633 Euro, beschlossen. '
    'Midijob, \u00dcbergangsbereich: 603,01 bis 2.000 Euro auf 633,01 bis 2.000 Euro, beschlossen. '
    'Beitragsbemessungsgrenze Kranken- und Pflegeversicherung: 5.812,50 Euro auf 6.375 Euro im Monat, beschlossen. '
    'Beitragsbemessungsgrenze Renten- und Arbeitslosenversicherung: 8.450 Euro auf 8.850 Euro im Monat, beschlossen. '
    'Versicherungspflichtgrenze, Wechsel in die PKV: 77.400 Euro auf 84.150 Euro im Jahr, beschlossen. '
    'Zusatzbeitrag Krankenkasse, Durchschnitt: 2,9 Prozent auf 2,9 Prozent, beschlossen. '
    'Rentenbeitragssatz: 18,6 Prozent auf 18,6 Prozent, beschlossen. '
    'Grundfreibetrag: 12.348 Euro auf 12.564 Euro, geplant. '
    'Arbeitnehmer-Pauschbetrag: 1.230 Euro auf 1.430 Euro, geplant. '
    'Kindergeld je Kind und Monat: 259 Euro auf 267 Euro, geplant. '
    'Kinderfreibetrag, beide Eltern: 9.756 Euro auf 10.056 Euro, geplant. '
    'Spitzensteuersatz 42 Prozent ab: 69.879 Euro auf 70.601 Euro, geplant. '
    'Pflegebeitrag Kinderlose, dein Anteil: 2,4 Prozent auf 2,7 Prozent, geplant. '
    'Midijob-Faktor F: 0,6619 auf noch unbekannt, offen. '
    'Regelsatz Grundsicherungsgeld, Alleinstehende: 563 Euro auf 563 Euro, Nullrunde, Bundestag beschlossen, Bundesrat am 18. Dezember noch offen.')

ALT_B = ('Tabelle: 7 Haushalte, Netto 2026 und 2027. '
    'Single, 3.500 Euro brutto, Steuerklasse I: 2.333,25 Euro auf 2.334,42 Euro, plus 1,17 Euro. '
    'Familie, 4.500 Euro brutto, 2 Kinder, Steuerklasse III: 3.767,67 Euro auf 3.794,84 Euro, plus 27,17 Euro. '
    'Vollzeit zum Mindestlohn, 40 Stunden: 1.716,47 Euro auf 1.788,75 Euro, plus 72,28 Euro. '
    'Minijob an der Verdienstgrenze: 581,29 Euro auf 610,21 Euro, plus 28,92 Euro. '
    'Midijob, 1.500 Euro brutto, Steuerklasse I: 1.214,43 Euro auf 1.221,23 Euro, plus 6,80 Euro. '
    'Gutverdiener, 7.500 Euro brutto, Steuerklasse I: 4.437,08 Euro auf 4.404,74 Euro, minus 32,34 Euro. '
    'Rentnerin, 1.200 Euro gesetzliche Rente: 1.044,60 Euro auf 1.041,00 Euro, minus 3,60 Euro.')

def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def build_svg(fname, title, subtitle, desc, headers, rows, col_x, height_hint=None):
    """headers: list of (text, x). rows: list of dicts with label lines, cells, pill."""
    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{H}" viewBox="0 0 1200 {H}" role="img" aria-labelledby="table-title table-desc">')
    parts.append('  <title id="table-title">' + esc(title) + '</title>')
    parts.append('  <desc id="table-desc">' + esc(desc) + '</desc>')
    parts.append('  <defs><style>' + STYLE + '    </style></defs>')
    parts.append('')
    parts.append('  <rect width="1200" height="{H}" fill="#fffefa"/>')
    parts.append('')
    parts.append('  <!-- Title -->')
    parts.append('  <text class="title" x="64" y="78">' + esc(title) + '</text>')
    parts.append('  <text class="subtitle" x="64" y="116">' + esc(subtitle) + '</text>')
    parts.append('')
    parts.append('  <!-- Header -->')
    parts.append('  <rect x="64" y="160" width="1072" height="56" fill="#193f34"/>')
    for text, x in headers:
        parts.append('  <text class="th" x="%d" y="197">%s</text>' % (x, esc(text)))
    parts.append('')
    y = 216
    for i, row in enumerate(rows):
        h = 88 if len(row['label']) > 1 else 62
        fill = '#fffefa' if i % 2 == 0 else '#f5f4ed'
        parts.append('  <!-- Row %d -->' % (i + 1))
        parts.append('  <rect x="64" y="%d" width="1072" height="%d" fill="%s"/>' % (y, h, fill))
        if len(row['label']) > 1:
            parts.append('  <text class="label" x="88" y="%d">%s</text>' % (y + 34, esc(row['label'][0])))
            parts.append('  <text class="label" x="88" y="%d">%s</text>' % (y + 60, esc(row['label'][1])))
            base = y + 46
        else:
            parts.append('  <text class="label" x="88" y="%d">%s</text>' % (y + 40, esc(row['label'][0])))
            base = y + 40
        for (text, x) in row['cells']:
            parts.append('  <text class="val" x="%d" y="%d">%s</text>' % (x, base, esc(text)))
        if row.get('pill'):
            bg, fg = PILL[row['pill']]
            py = y + 13 if h == 62 else y + 26
            parts.append('  <rect x="920" y="%d" width="180" height="36" rx="18" fill="%s"/>' % (py, bg))
            parts.append('  <text class="pill" x="1010" y="%d" fill="%s" text-anchor="middle">%s</text>' % (py + 24, fg, esc(row['pill'])))
        y += h
        parts.append('')
    footer_y = y + 44
    parts.append('  <text class="footer" x="64" y="%d">ma\u00dfklar \u00b7 Stand 14. Dezember 2026</text>' % footer_y)
    total_h = footer_y + 28
    parts.append('</svg>')
    out = '\n'.join(parts).replace('{H}', str(total_h)) + '\n'
    path = os.path.join(ASSETS, fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(out)
    print('wrote %s (%d rows, height %d)' % (path, len(rows), total_h))
    return total_h


def build_wrapper(svg_fname, html_fname, height):
    """HTML wrapper that inlines the SVG at 2400 px wide for the Chrome screenshot render."""
    with open(os.path.join(ASSETS, svg_fname), encoding='utf-8') as f:
        svg = f.read()
    svg = svg.replace('width="1200" height="%d"' % height, 'width="2400"', 1)
    svg = svg.replace('<svg xmlns=', '<svg style="width:2400px;height:auto;display:block" xmlns=', 1)
    html = ('<!doctype html><html><head><meta charset="utf-8">'
            '<style>html,body{margin:0;padding:0;background:#fffefa}</style></head>'
            '<body>' + svg + '</body></html>\n')
    path = os.path.join(ASSETS, html_fname)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(html)
    print('wrote %s (render at 2400x%d)' % (path, height * 2))
    return height * 2


def main():
    rows_a = [{'label': lab, 'cells': [(val, 560)], 'pill': st} for (lab, val, st) in TABLE_A]
    h_a = build_svg(
        'brutto-netto-2027-tabelle.svg',
        'Brutto-Netto 2027: beschlossen oder geplant',
        'Sechzehn Werte, jeder mit Stand: beschlossen, geplant oder offen.',
        ALT_A,
        [('Änderung', 88), ('2026 \u2192 2027', 560), ('Status', 920)],
        rows_a, None)
    rows_b = [{'label': lab, 'cells': [(v26, 580), (v27, 780), (diff, 980)]} for (lab, v26, v27, diff) in TABLE_B]
    h_b = build_svg(
        'brutto-netto-2027-haushalte.svg',
        'Die 7 Haushalte: was 2027 in Euro hei\u00dft',
        'Netto 2026 gegen Netto 2027, gleiche Annahmen f\u00fcr alle.',
        ALT_B,
        [('Haushalt', 88), ('Netto 2026', 580), ('Netto 2027', 780), ('Unterschied', 980)],
        rows_b, None)
    build_wrapper('brutto-netto-2027-tabelle.svg', 'work/_render_tabelle.html', h_a)
    build_wrapper('brutto-netto-2027-haushalte.svg', 'work/_render_haushalte.html', h_b)


if __name__ == '__main__':
    main()
