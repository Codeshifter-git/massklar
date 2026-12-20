#!/usr/bin/env python3
"""Build the per-scale Maßstab pages for maßklar.

Template: massstabsrechner/index.html + massstabsrechner/app.js
Output:   massstabsrechner/<num>-zu-<den>/index.html + app.js
          for reductions (1, N) and enlargements (N, 1).

Scales are (numerator, denominator) ratios: (1, 50) is 1:50, (2, 1) is
2:1. The drawing->real multiplier is factor = den / num (50 for 1:50,
0.5 for 2:1); the calculator's scale-denominator preset is that same
factor (below 1 it means enlargement, which app.js already displays
as "2 : 1").

After re-running, run assets/work/build_scale_differentiate.py
(audit fixes: trim shared sections, Praxis-Check, Fazit, Quellen).
Re-run any time: the build is deterministic and idempotent (same input
template -> byte-identical output). Do NOT edit the generated pages by
hand - change the data below (or the template) and re-run.

Rules the generator enforces:
- German simple enough for a 5th grader to understand, but the words
  "Klasse 5" / "5. Klasse" / "fifth grader" never appear anywhere.
- No stuffed terms, no hidden text, no copied text.
- Title/H1/meta/guide prose use the form "1:1000" (no dot);
  values the JS renders (length-table title, result context/formula,
  scale table) use de-DE formatting ("1:1.000"), matching Intl.
- Hub-only content (Baupläne / Modellbau reference blocks) is wrapped in
  <!-- HUB-ONLY-START --> ... <!-- HUB-ONLY-END --> in the template and
  stripped in build_page, so it never repeats on the 33 scale pages.
- The compare tool keeps its generic 1:25.000 vs 1:50.000 example.
- Area/volume guide steps keep their 1:100 example, framed as
  "Zum Beispiel bei 1:100" so it can't be misread as the page's scale.
- The worked example (#rechenweg) is per-scale: same shape, own numbers
  (title scale, formula line, result), computed from factor/four_real.
"""
import html as htmlmod
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

from scale_world import WORLD

BASE = Path(__file__).resolve().parent.parent  # massstabsrechner/
TEMPLATE_HTML = BASE / "index.html"
TEMPLATE_JS = BASE / "app.js"
# (num, den) ratios, display order: reductions by growing den, then
# enlargements by growing num. 13 of these are new (2026-11-30):
# 2:1, 3:1, 5:1, 10:1, 1:12, 1:16, 1:75, 1:150, 1:300, 1:2000, 1:2500,
# 1:10000, 1:200000. 2 more new (2026-12-05): 1:160, 1:220.
SCALES = [(1, 1), (1, 2), (1, 5), (1, 10), (1, 12), (1, 16), (1, 20), (1, 24), (1, 25), (1, 35),
          (1, 50), (1, 72), (1, 75), (1, 87), (1, 100), (1, 150), (1, 160), (1, 200), (1, 220),
          (1, 250), (1, 300), (1, 500), (1, 1000), (1, 2000), (1, 2500), (1, 5000),
          (1, 10000), (1, 25000), (1, 50000), (1, 100000), (1, 200000),
          (2, 1), (3, 1), (5, 1), (10, 1)]
LENGTH_CM = [0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9,
             10, 12, 14, 15, 16, 18, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, 100]

# Per-scale data. one_cm / ten_cm are the brief's values; everything else is
# computed from them (or written out in plain German below).
DATA = {
    (1, 1): dict(
        one_cm="1 cm", ten_cm="10 cm",
        use_line="Für Originalgröße - nichts wird kleiner oder größer.",
        use_short="Originalgröße",
        map_label="ORIGINALGRÖSSE",
        meta_on="auf der Zeichnung",
        example="Ein Beispiel: Ein Bauteil von 8,5 cm auf der Vorlage ist in echt auch 8,5 cm groß (8,5 × 1 = 8,5 cm).",
        wofuer="1:1 ist der Originalmaßstab: Die Zeichnung ist genauso groß wie das echte Teil. Er ist der neutrale Punkt zwischen Verkleinerung und Vergrößerung, links davon steht 1:2, rechts davon 2:1. Technische Werkstatt- und Detailzeichnungen zeigen Bauteile in 1:1, wenn sie in Originalgröße auf das Blatt passen. Dazu kommen Schnittmuster in der Schneiderei, die direkt auf den Stoff übertragen werden, Schablonen im Holz- und Modellbau, die 1:1 ausgedruckt und auf das Werkstück gelegt werden, und lebensgroße Mockups und Prototypen, zum Beispiel von Möbeln, Geräten oder Bedienoberflächen. Auch bemaßte Vorlagen für Gravur, Zuschnitt oder Bohrbilder sind oft in 1:1. Die Norm DIN ISO 5455 nennt 1:1 den „Natürlichen Maßstab“.",
        tipp="Tipp: Bei 1:1 musst du gar nichts rechnen: 1 cm auf der Zeichnung sind genau 1 cm in echt. Lege einfach dein Lineal an die Zeichnung, was du misst, ist die echte Größe. Pass aber auf: Wenn die Zeichnung kopiert oder ausgedruckt wurde, stimmt der Maßstab nur, wenn sie nicht skaliert wurde. Druck sie in Originalgröße (100 %), sonst misst du falsch.",
        step1=("Bei 1:1 musst du gar nichts rechnen: Die Länge auf der Zeichnung ist schon die echte Länge. Ein Bauteil von 8,5 cm auf der Vorlage ist in echt auch 8,5 cm groß.",
               "8,5 cm × 1 = 8,5 cm"),
        step2=("Auch umgekehrt bleibt alles gleich: Ein Werkstück von 1,20 m zeichnest du im Maßstab 1:1 mit 1,20 m, in voller Originalgröße.",
               "1,20 m ÷ 1 = 1,20 m"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 30 cm zu 30 cm, das ist 1:1.",
               "30 cm : 30 cm = 1 : 1"),
    ),
    (1, 2): dict(
        one_cm="2 cm", ten_cm="20 cm",
        use_line="Für technische Zeichnungen mittelgroßer Bauteile.",
        use_short="Technische Zeichnung",
        map_label="TECHNISCHE ZEICHNUNG",
        example="Ein Beispiel: Ein Bauteil ist auf der Zeichnung 7,5 cm lang, in echt sind das 15 cm (7,5 × 2 = 15 cm).",
        wofuer="1:2 ist der Maßstab für technische Zeichnungen mittelgroßer Bauteile, die für die Originalgröße (1:1) zu groß wären: Werkzeuge, Maschinenelemente, Möbelbeschläge und Profile. Auch Konstruktionszeichnungen im Maschinenbau nutzen 1:2, wenn ein Teil zur Hälfte gezeichnet wird, damit es auf das Blatt passt. Dazu kommen sehr große Modelle im Modellbau, zum Beispiel RC-Fahrzeuge, Flugmodelle und Schiffsmodelle in der Größenklasse „halb so groß wie das Original“ und Anschauungsobjekte in Schule, Museum oder Ausstellung. Für Karten ist 1:2 nicht üblich: Dort wird viel stärker verkleinert. Die Norm DIN ISO 5455 führt 1:2 als Verkleinerungsmaßstab. Nicht verwechseln mit 2:1: Das ist eine Vergrößerung, keine Verkleinerung.",
        tipp="Tipp: Bei 1:2 sind 5 cm auf dem Plan genau 10 cm in echt, 1 cm auf der Zeichnung sind 2 cm in echt. Wenn du eine Länge auf der Zeichnung verdoppelst, hast du die echte Länge. Achtung: 1:2 und 2:1 sehen fast gleich aus, bedeuten aber das Gegenteil, 1:2 macht kleiner, 2:1 macht größer.",
        step1=("Nimm die Länge auf der Zeichnung mal 2. Bei 1:2 werden aus 7,5 cm auf der Zeichnung 15 cm in echt.",
               "7,5 cm × 2 = 15 cm"),
        step2=("Teile die echte Länge durch 2. Ein Schraubenschlüssel, der 24 cm lang ist, ist im Maßstab 1:2 dann 12 cm lang auf der Zeichnung.",
               "24 cm ÷ 2 = 12 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 5 cm zu 10 cm, das ist 1:2.",
               "5 cm : 10 cm = 1 : 2"),
    ),
    (1, 5): dict(
        one_cm="5 cm", ten_cm="50 cm",
        use_line="Für feinste Werkdetails in Architektur und Bau.",
        use_short="Werkdetails",
        map_label="WERKDETAIL",
        example="Ein Beispiel: Ein Profil ist auf dem Plan 2,4 cm breit, in echt sind das 12 cm (2,4 × 5 = 12 cm).",
        wofuer="1:5 ist der feinste gängige Werkdetailmaßstab in Architektur und Bauwesen: Er zeigt einzelne Bauteile und Verbindungen extrem genau, dort wo ein Werkdetail in 1:10 noch zu grob wäre. Dazu gehören Profile und Querschnitte von Rahmen, Bauteilen und Konstruktionselementen, Knotenpunkte und Anschlussdetails wie Fenster-, Tür- oder Sockelanschlüsse mit allen Schichten und Tischler- und Schlosserarbeiten, zum Beispiel Profile von Türen, Fenstern, Geländern und Einbauten. Auch Möbel- und Innenausbaudetails und größerer Modellbau mit detailgenauen Aufbauten nutzen 1:5. Die Norm DIN ISO 5455 führt 1:5 als Verkleinerungsmaßstab.",
        tipp="Tipp: Bei 1:5 sind 20 cm auf dem Plan genau 1 m in echt. Eine Tür, die 2,10 m hoch ist, ist auf dem Plan 42 cm hoch. Wenn du ein Detail in 1:10 nicht mehr lesen kannst, ist 1:5 der richtige Maßstab, fünfmal größer auf dem Blatt, aber immer noch ein Fünftel der Wirklichkeit.",
        step1=("Nimm die Länge auf dem Plan mal 5. Bei 1:5 werden aus 2,4 cm auf dem Plan 12 cm in echt.",
               "2,4 cm × 5 = 12 cm"),
        step2=("Teile die echte Länge durch 5. Eine Tür, die 2,10 m hoch ist, ist im Maßstab 1:5 dann 42 cm hoch auf dem Plan.",
               "210 cm ÷ 5 = 42 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 4 cm zu 20 cm, das ist 1:5.",
               "4 cm : 20 cm = 1 : 5"),
    ),
    (1, 10): dict(
        one_cm="10 cm", ten_cm="1 m",
        use_line="Für Detailpläne und Modelle.", use_short="Detailpläne",
        map_label="DETAILPLAN",
        example="Ein Beispiel: Ein Modellauto ist auf dem Plan 12 cm lang, in echt sind das 1,2 m (12 × 10 = 120 cm).",
        wofuer=("1:10 ist der Maßstab fürs ganz genaue Hinsehen. Architekten zeichnen damit Details, die man auf einem Grundriss gar nicht sehen würde: einen Türanschlag, einen Fensterrahmen oder den Anschluss einer Treppe an die Wand. Auf einem A4-Blatt passt ein Ausschnitt von etwa 2 m × 3 m, genug für ein ganzes Fenster mit Rahmen und Laibung. Auch Schreiner und Möbelbauer arbeiten mit 1:10, wenn sie einen Schrank oder einen Tisch erst auf Papier durchdenken, bevor sie Holz schneiden. Ein Stuhl von 90 cm Höhe ist auf dem Plan 9 cm hoch, groß genug, um jede Lehne und jedes Bein zu zeichnen."),
        tipp="Tipp: Wenn du einen Detailplan liest, such zuerst die Angabe „1:10“ unten auf dem Blatt. Viele Detailpläne haben zusätzlich echte Maße direkt an den Linien stehen, die gelten immer, auch wenn der Plan beim Kopieren etwas größer oder kleiner geworden ist. Ein Plan, der nur 1 mm falsch kopiert wurde, ist bei 1:10 schon 1 cm daneben.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:10 werden aus 3 cm auf dem Plan 30 cm in echt.",
               "3 cm × 10 = 30 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Modellauto, das 50 cm lang ist, ist im Maßstab 1:10 dann 5 cm lang.",
               "50 cm ÷ 10 = 5 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 10 cm zu 1 m, das ist 1:10.",
               "10 cm : 100 cm = 1 : 10"),
    ),
    (1, 20): dict(
        one_cm="20 cm", ten_cm="2 m",
        use_line="Für Treppen und Innenausbau.", use_short="Treppen, Ausbau",
        map_label="TREPPE",
        example="Ein Beispiel: Eine Treppe ist auf dem Plan 15 cm lang, in echt sind das 3 m (15 × 20 = 300 cm).",
        wofuer=("Treppen sind das klassische Beispiel für 1:20. Eine Treppe ist zu lang für einen Grundriss in 1:50, aber zu kurz für eine eigene große Zeichnung, 1:20 liegt genau dazwischen. Auf einem A3-Blatt passt eine Treppe von 3 m Länge locker drauf: Sie ist dort 15 cm lang, und jede Stufe lässt sich noch einzeln zeichnen. Darum nutzen Architekten 1:20 auch für den Innenausbau: für eine Küche mit allen Schränken, für ein Bad mit Wanne und Dusche oder für einen Flur mit Einbauschrank. Wer eine Treppe plant, rechnet mit Stufen von etwa 17 cm Höhe und 29 cm Tiefe, auf dem Plan sind das knapp 1 cm hoch und etwa 1,5 cm tief."),
        tipp="Tipp: Zähl bei einer Treppenzeichnung die Stufen nach, statt nur die Gesamtlänge zu messen. Eine Treppe mit 17 Stufen zu je 17 cm Steigung ist 2,89 m hoch, auf dem Plan sind das 14,45 cm. Wenn die Stufenzahl nicht zur Höhe passt, stimmt etwas mit dem Plan nicht.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:20 werden aus 3 cm auf dem Plan 60 cm in echt.",
               "3 cm × 20 = 60 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Zimmer, das 5 m lang ist, ist auf einem Plan im Maßstab 1:20 dann 25 cm lang.",
               "500 cm ÷ 20 = 25 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 5 cm zu 1 m, das ist 1:20.",
               "5 cm : 100 cm = 1 : 20"),
    ),
    (1, 25): dict(
        one_cm="25 cm", ten_cm="2,5 m",
        use_line="Für Zimmer und Wohnungen.", use_short="Zimmer, Wohnungen",
        map_label="ZIMMERPLAN",
        example="Ein Beispiel: Ein Zimmer ist auf dem Plan 16 cm lang, in echt sind das 4 m (16 × 25 = 400 cm).",
        wofuer=("1:25 ist der Maßstab für ein einzelnes Zimmer. Ein Zimmer von 4 m × 3 m ist auf dem Plan 16 cm × 12 cm groß, das passt auf ein A4-Blatt, und man kann noch jeden Schrank und jedes Bett einzeichnen. Wer eine Wohnung einrichten will, zeichnet <a href=\"../../quadratmeter-rechner/\">jedes Zimmer</a> in 1:25 und schiebt die Möbel auf dem Papier hin und her, statt sie in echt zu rücken. Ein Bett von 2 m Länge ist auf dem Plan 8 cm lang, ein Kleiderschrank von 60 cm Tiefe nur 2,4 cm. Auch Modellautos gibt es in 1:25, vor allem in den USA, ein Auto von 4,5 m wird dort 18 cm lang."),
        tipp="Tipp: Bei 1:25 ist 1 cm auf dem Plan genau 25 cm in echt, ein Viertelmeter. Das macht das Rechnen im Kopf leicht: 4 cm sind ein Meter, 8 cm sind zwei Meter, 12 cm sind drei Meter. Wenn du einen Raumplan schnell prüfen willst, zähl einfach die Zentimeter und teil sie durch vier, das Ergebnis ist die Länge in Metern.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:25 werden aus 3 cm auf dem Plan 75 cm in echt.",
               "3 cm × 25 = 75 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Zimmer, das 5 m lang ist, ist auf einem Zimmerplan im Maßstab 1:25 dann 20 cm lang.",
               "500 cm ÷ 25 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 4 cm zu 1 m, das ist 1:25.",
               "4 cm : 100 cm = 1 : 25"),
    ),
    (1, 50): dict(
        one_cm="50 cm", ten_cm="5 m",
        use_line="Für Grundrisse und Wohnungen.", use_short="Wohnungsgrundrisse",
        map_label="GRUNDRISS",
        example="Ein Beispiel: Eine Wand ist auf dem Plan 6 cm lang, in echt sind das 3 m (6 × 50 = 300 cm).",
        wofuer=("1:50 ist der Standardmaßstab für <a href=\"../../quadratmeter-rechner/\">Wohnungsgrundrisse</a>, in Deutschland und in fast ganz Europa. Eine Wohnung von 10 m × 8 m ist auf dem Plan 20 cm × 16 cm groß und passt damit genau auf ein A4-Blatt. Darum liegt fast jedem Mietvertrag und jeder Wohnungsanzeige ein Grundriss in 1:50 bei: Man sieht auf einen Blick, wo die Küche ist, wie groß das Bad ist und ob das Sofa an die Wand passt. Ein Sofa von 2,20 m ist auf dem Plan 4,4 cm lang, eine Tür von 90 cm Breite nur 1,8 cm. Wer Möbel kaufen will, misst sie zu Hause nach und zeichnet sie in den Grundriss ein, bevor er sie bestellt."),
        tipp="Tipp: Bei 1:50 ist 1 cm auf dem Plan genau ein halber Meter in echt. 2 cm sind ein Meter, 10 cm sind fünf Meter, darum lässt sich mit 1:50 so leicht im Kopf rechnen. Achtung bei alten Plänen: Manche wurden beim Kopieren verkleinert, dann stimmt der Maßstab nicht mehr. Verlass dich in dem Fall auf die Maßangaben, die auf dem Plan stehen, nicht auf dein Lineal.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:50 werden aus 3 cm auf dem Plan 150 cm, also 1,5 m, in echt.",
               "3 cm × 50 = 150 cm = 1,5 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Zimmer, das 5 m lang ist, ist auf einem Grundriss im Maßstab 1:50 dann 10 cm lang.",
               "500 cm ÷ 50 = 10 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 2 cm zu 1 m, das ist 1:50.",
               "2 cm : 100 cm = 1 : 50"),
    ),
    (1, 100): dict(
        one_cm="1 m", ten_cm="10 m",
        use_line="Für Baupläne und Grundrisse.", use_short="Baupläne, Grundrisse",
        map_label="BAUPLAN",
        example="Ein Beispiel: Eine Wand ist auf dem Grundriss 5 cm lang, in echt sind das 5 m (5 × 100 = 500 cm).",
        wofuer=("1:100 ist der Maßstab, in dem die meisten Häuser geplant werden. Ein Haus von 10 m × 8 m ist auf dem Plan 10 cm × 8 cm groß, das passt auf ein A4-Blatt, und man sieht trotzdem <a href=\"../../quadratmeter-rechner/\">jedes Zimmer</a>. Bauanträge enthalten fast immer Grundrisse in 1:100, weil das Bauamt damit arbeiten kann, ohne dass der Plan riesig wird. Eine Wand von 5 m ist auf dem Plan 5 cm lang, ein Fenster von 1,20 m nur 1,2 cm. Wer ein Haus kauft oder baut, bekommt die Pläne in 1:100 und wer sie liest, muss nur die Zentimeter mal 100 nehmen, um die echten Meter zu bekommen."),
        tipp="Tipp: 1:100 ist der leichteste Maßstab zum Rechnen: 1 cm auf dem Plan ist genau 1 m in echt. Ein Zimmer, das auf dem Plan 4 cm breit ist, ist in echt 4 m breit, du musst gar nichts rechnen, nur die Einheit wechseln. Der häufigste Fehler ist, 1:100 mit 1:10 zu verwechseln: Bei 1:10 ist 1 cm nur 10 cm in echt, also zehnmal weniger.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:100 werden aus 3 cm auf dem Plan 300 cm, also 3 m, in echt.",
               "3 cm × 100 = 300 cm = 3 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Zimmer, das 5 m lang ist, ist auf einem Grundriss im Maßstab 1:100 dann 5 cm lang.",
               "500 cm ÷ 100 = 5 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 1 m, das ist 1:100.",
               "1 cm : 100 cm = 1 : 100"),
    ),
    (1, 200): dict(
        one_cm="2 m", ten_cm="20 m",
        use_line="Für Lagepläne.", use_short="Lagepläne",
        map_label="LAGEPLAN",
        example="Ein Beispiel: Ein Lageplan ist 10 cm lang, in echt sind das 20 m (10 × 200 = 2.000 cm).",
        wofuer=("1:200 ist der Maßstab für große Gebäude und Grundstücke. Ein Grundstück von 20 m × 15 m ist auf dem Plan 10 cm × 7,5 cm groß, das passt auf ein A4-Blatt, und man sieht das ganze Grundstück mit Haus, Garten und Zufahrt auf einmal. Architekten nutzen 1:200 auch für die ersten Entwürfe: Wenn ein Haus noch nicht fest geplant ist, zeichnet man es erst einmal grob in 1:200, bevor man die Details in 1:100 oder 1:50 ausarbeitet. Ein Haus von 12 m Länge ist auf dem Plan 6 cm lang, ein Garten von 10 m Tiefe nur 5 cm. Ein Lageplan für den Bauantrag ist dagegen meist 1:500 oder 1:1000, je nachdem, wie groß das Grundstück ist."),
        tipp="Tipp: Bei 1:200 ist 1 cm auf dem Plan genau 2 m in echt. Das ist praktisch, wenn du einen Plan schnell prüfen willst: 5 cm sind 10 m, 25 cm sind 50 m. Und wenn du einen Plan in 1:100 hast und ihn auf 1:200 verkleinern willst, druckst du ihn mit 50 Prozent, dann ist alles halb so groß.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:200 werden aus 3 cm auf dem Plan 600 cm, also 6 m, in echt.",
               "3 cm × 200 = 600 cm = 6 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Grundstück, das 10 m lang ist, ist auf einem Lageplan im Maßstab 1:200 dann 5 cm lang.",
               "1.000 cm ÷ 200 = 5 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 2 m, das ist 1:200.",
               "1 cm : 200 cm = 1 : 200"),
    ),
    (1, 250): dict(
        one_cm="2,5 m", ten_cm="25 m",
        use_line="Für Grundstücke und Lagepläne.", use_short="Grundstücke",
        map_label="LAGEPLAN",
        example="Ein Beispiel: Ein Grundstück ist auf dem Plan 12 cm lang, in echt sind das 30 m (12 × 250 = 3.000 cm).",
        wofuer=("1:250 ist der Maßstab für Grundstücke, die etwas größer sind als der Durchschnitt. Ein Grundstück von 25 m × 20 m ist auf dem Plan 10 cm × 8 cm groß, genau wie ein Grundstück von 20 m × 15 m in 1:200, nur dass bei 1:250 noch ein Stück mehr draufpasst. Darum nutzen Vermesser und Architekten 1:250 für Lagepläne von Grundstücken, bei denen 1:200 schon zu groß und 1:500 schon zu klein wäre. Ein Haus von 15 m Länge ist auf dem Plan 6 cm lang, ein Weg von 5 m Breite nur 2 cm. Wer ein Grundstück kauft, findet den Lageplan oft in 1:250 oder 1:500, der Maßstab steht immer unten auf dem Blatt."),
        tipp="Tipp: 1:250 und 1:200 werden oft verwechselt, weil sie nah beieinander liegen. Der Unterschied ist ein Viertel: 10 cm auf dem Plan sind bei 1:250 genau 25 m in echt, bei 1:200 nur 20 m. Wenn du zwei Pläne vergleichst, schau zuerst auf den Maßstab, ein Haus, das auf beiden Plänen gleich groß aussieht, ist in echt fünf Meter länger oder kürzer.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:250 werden aus 3 cm auf dem Plan 750 cm, also 7,5 m, in echt.",
               "3 cm × 250 = 750 cm = 7,5 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Grundstück, das 10 m lang ist, ist auf einem Lageplan im Maßstab 1:250 dann 4 cm lang.",
               "1.000 cm ÷ 250 = 4 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 2,5 m, das ist 1:250.",
               "1 cm : 250 cm = 1 : 250"),
    ),
    (1, 500): dict(
        one_cm="5 m", ten_cm="50 m",
        use_line="Für Bebauungspläne.", use_short="Bebauungspläne",
        map_label="BEBAUUNGSPLAN",
        example="Ein Beispiel: Ein Bebauungsplan ist 4 cm lang, in echt sind das 20 m (4 × 500 = 2.000 cm).",
        wofuer=("1:500 ist der Maßstab der Bebauungspläne, zumindest dort, wo es eng wird. Ein Bebauungsplan wird in der Regel in 1:1000 gezeichnet, aber in dicht bebauten Gebieten oder bei schwierigen Festsetzungen nehmen die Planer 1:500, damit man die einzelnen Grundstücke noch erkennen kann. Ein Haus von 20 m Länge ist auf dem Plan 4 cm lang, eine Straße von 10 m Breite nur 2 cm. Auf einem A3-Blatt passt in 1:500 ein Gebiet von etwa 150 m × 210 m, ein ganzes Baugebiet mit mehreren Straßen und Dutzenden Grundstücken. Wer wissen will, was auf seinem Grundstück gebaut werden darf, schaut in den Bebauungsplan, der liegt im Rathaus oder online aus."),
        tipp="Tipp: Ein Bebauungsplan ist kein Lageplan, er ist ein Gesetz. Er legt fest, was auf einem Grundstück gebaut werden darf: wie hoch, wie groß, wo genau. Die Linien auf dem Plan sind verbindlich, und wer dagegen baut, riskiert den Abriss. Wenn du einen Bebauungsplan liest, such zuerst die Baugrenze: Alles, was du bauen willst, muss innerhalb dieser Linie liegen.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:500 werden aus 3 cm auf dem Plan 1.500 cm, also 15 m, in echt.",
               "3 cm × 500 = 1.500 cm = 15 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Haus, das 20 m lang ist, ist auf einem Bebauungsplan im Maßstab 1:500 dann 4 cm lang.",
               "2.000 cm ÷ 500 = 4 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 5 m, das ist 1:500.",
               "1 cm : 500 cm = 1 : 500"),
    ),
    (1, 1000): dict(
        one_cm="10 m", ten_cm="100 m",
        use_line="Für Stadtpläne und Karten.", use_short="Stadtpläne, Karten",
        map_label="STADTPLAN",
        example="Ein Beispiel: Eine Straße ist auf dem Stadtplan 7 cm lang, in echt sind das 70 m (7 × 1.000 = 7.000 cm).",
        wofuer=("1:1000 ist der Maßstab der Bebauungspläne und der Stadtpläne. Ein Bebauungsplan wird in der Regel in 1:1000 gezeichnet, und die Planunterlagen dafür sollen im Maßstab 1:1000 gefertigt werden. Ein Viertel von 100 m × 100 m ist auf dem Plan 10 cm × 10 cm groß, ein ganzer Straßenzug passt auf ein Blatt. Auch Stadtpläne und Übersichtskarten von Stadtteilen nutzen 1:1000, weil man dort noch einzelne Häuser sieht, aber schon ein ganzes Viertel überblickt. Eine Straße von 70 m Länge ist auf dem Plan 7 cm lang, ein Platz von 50 m × 50 m nur 5 cm × 5 cm."),
        tipp="Tipp: Bei 1:1000 ist 1 cm auf dem Plan genau 10 m in echt, ein Zentimeter ist etwa eine Hauslänge. Wer einen Stadtplan liest, kann Entfernungen grob schätzen, ohne zu messen: Zwei Fingerbreit auf dem Plan sind etwa 20 m, eine Handbreit etwa 100 m. Und wenn du eine Strecke genau wissen willst, miss sie in Zentimetern und häng eine Null dran, 7 cm sind 70 m.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:1000 werden aus 3 cm auf dem Plan 3.000 cm, also 30 m, in echt.",
               "3 cm × 1.000 = 3.000 cm = 30 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Straße, die 50 m lang ist, ist auf einem Stadtplan im Maßstab 1:1000 dann 5 cm lang.",
               "5.000 cm ÷ 1.000 = 5 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 10 m, das ist 1:1000.",
               "1 cm : 1.000 cm = 1 : 1.000"),
    ),
    # --- Modellbau-Maßstäbe (neu, 2026-11-06) ---
    (1, 87): dict(
        one_cm="87 cm", ten_cm="8,7 m",
        use_line="Für Modelleisenbahn Spur H0.",
        use_short="Modelleisenbahn H0",
        map_label="MODELLBAHN H0",
        meta_on="im Modell",
        example="Ein Beispiel: Eine Lok ist im Modell 13,8 cm lang, in echt sind das etwa 12 m (13,8 × 87 = 1.200,6 cm).",
        wofuer="1:87 ist die Spur H0, die beliebteste Modelleisenbahn der Welt. Der Name H0 heißt „Halb-Null“, weil die Modelle halb so groß sind wie die alte Spur 0, und die Gleise haben 16,5 mm Abstand: Das entspricht der normalen Eisenbahnspur von 1.435 mm in echt. Eine Lok wie die BR 103 ist im Original etwa 20,2 m lang und im Modell rund 23 cm, groß genug für Details, klein genug für eine Anlage im Wohnzimmer. In Europa ist H0 seit Jahrzehnten die mit Abstand meistgebaute Nenngröße, und fast jeder Hersteller baut Fahrzeuge, Gleise und Häuser in diesem Maßstab.",
        tipp="Tipp: H0 ist nicht das Gleiche wie die britische Spur 00. Beide fahren auf 16,5-mm-Gleisen, aber 00 ist 1:76 und damit etwas größer. Ein Wagen von 12 m Länge ist in 00 etwa 15,7 cm lang, in H0 nur 13,8 cm, fast zwei Zentimeter Unterschied. Wer in Deutschland kauft, bekommt fast immer echtes H0 in 1:87; wer aus Großbritannien bestellt, sollte auf die Angabe „1:76“ achten.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:87 werden aus 2 cm im Modell 174 cm, also 1,74 m, in echt.",
               "2 cm × 87 = 174 cm = 1,74 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Wagen, der 1,74 m lang ist, ist im Maßstab 1:87 dann 2 cm lang.",
               "174 cm ÷ 87 = 2 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 2 cm zu 1,74 m, das ist 1:87.",
               "2 cm : 174 cm = 1 : 87"),
    ),
    # --- Modellbau-Maßstäbe (neu, 2026-12-05) ---
    (1, 160): dict(
        one_cm="1,6 m", ten_cm="16 m",
        use_line="Für Modelleisenbahn Spur N.",
        use_short="Modelleisenbahn N",
        map_label="MODELLBAHN N",
        meta_on="im Modell",
        example="Ein Beispiel: Eine Lok ist im Modell 12,6 cm lang, in echt sind das etwa 20 m (12,6 × 160 = 2.016 cm).",
        wofuer="1:160 ist die Spur N. Das N steht für neun, denn die Gleise haben nur 9 mm Abstand. Arnold hat Spur N im Jahr 1962 eingeführt. Heute ist sie in Deutschland die zweitbeliebteste Modelleisenbahn nach H0, weil eine ganze Anlage auf ein Regal oder einen Schreibtisch passt.",
        tipp="Tipp: Die britische Spur N ist nicht 1:160, sondern 1:148. Sie fährt trotzdem auf 9-mm-Gleisen. Ein Wagen von 12 m Länge ist in 1:160 etwa 7,5 cm lang, in 1:148 aber etwa 8,1 cm. Wer in Großbritannien bestellt, sollte auf die Angabe 1:148 achten.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:160 werden aus 2 cm im Modell 320 cm, also 3,2 m, in echt.",
               "2 cm × 160 = 320 cm = 3,2 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Wagen, der 3,2 m lang ist, ist im Maßstab 1:160 dann 2 cm lang.",
               "320 cm ÷ 160 = 2 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 2 cm zu 3,2 m, das ist 1:160.",
               "2 cm : 320 cm = 1 : 160"),
    ),
    (1, 220): dict(
        one_cm="2,2 m", ten_cm="22 m",
        use_line="Für Modelleisenbahn Spur Z.",
        use_short="Modelleisenbahn Z",
        map_label="MODELLBAHN Z",
        meta_on="im Modell",
        example="Ein Beispiel: Eine Lok ist im Modell 9,2 cm lang, in echt sind das etwa 20 m (9,2 × 220 = 2.024 cm).",
        wofuer="1:220 ist die Spur Z, die kleinste serienmäßige Modelleisenbahn der Welt. Märklin hat sie im Jahr 1972 eingeführt. Die Gleise haben nur 6,5 mm Abstand. Eine ganze Anlage passt in einen Koffer, also ist sie für Leute mit sehr wenig Platz, und fast nur Märklin baut Fahrzeuge in diesem Maßstab.",
        tipp="Tipp: Spur Z ist winzig. Eine Lok ist nur etwa 9 cm lang. Feine Arbeit braucht ruhige Hände und eine Lupe. Saubere Gleise sind hier besonders wichtig, weil die Kontaktfläche klein ist. Mische die Gleise nicht: Z-Gleise haben 6,5 mm Abstand, N-Gleise haben 9 mm Abstand.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:220 werden aus 2 cm im Modell 440 cm, also 4,4 m, in echt.",
               "2 cm × 220 = 440 cm = 4,4 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Wagen, der 4,4 m lang ist, ist im Maßstab 1:220 dann 2 cm lang.",
               "440 cm ÷ 220 = 2 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 2 cm zu 4,4 m, das ist 1:220.",
               "2 cm : 440 cm = 1 : 220"),
    ),
    (1, 24): dict(
        one_cm="24 cm", ten_cm="2,4 m",
        use_line="Für Modellautos und Puppenhäuser.",
        use_short="Modellautos",
        map_label="MODELLAUTO",
        meta_on="im Modell",
        example="Ein Beispiel: Ein Auto ist im Modell 18,75 cm lang, in echt sind das 4,5 m (18,75 × 24 = 450 cm).",
        wofuer="1:24 ist der Maßstab der Modellautos. Die großen Hersteller bauen ihre Bausätze seit Jahrzehnten in diesem Maßstab, und ein Auto von 4,5 m Länge wird dabei 18,75 cm lang, groß genug, dass sich Türen öffnen lassen und der Motor unter der Haube Platz hat. Ein VW Käfer von 4,07 m wird 17 cm lang, ein Porsche 911 mit 4,53 m knapp 19 cm. Der gleiche Maßstab gilt im Puppenhaus: Dort heißt er „Half Scale“, weil ein halber Zoll einem Fuß entspricht, und eine Figur von 1,80 m ist dort 7,5 cm groß. Wer ein Auto und ein Puppenhaus im gleichen Maßstab hat, kann die Figuren sogar tauschen.",
        tipp="Tipp: 1:24 und 1:25 sehen fast gleich aus, sind es aber nicht. Ein Auto von 4,5 m ist in 1:24 genau 18,75 cm lang, in 1:25 nur 18 cm, der Unterschied ist ein Dreiviertel-Zentimeter, und wer beide Maßstäbe in einer Vitrine mischt, sieht es sofort. Kauf Zubehör immer im gleichen Maßstab wie das Auto.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:24 werden aus 3 cm im Modell 72 cm in echt.",
               "3 cm × 24 = 72 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Auto, das 4,5 m lang ist, ist im Maßstab 1:24 dann 18,75 cm lang.",
               "450 cm ÷ 24 = 18,75 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 3 cm zu 72 cm, das ist 1:24.",
               "3 cm : 72 cm = 1 : 24"),
    ),
    (1, 35): dict(
        one_cm="35 cm", ten_cm="3,5 m",
        use_line="Für Militärmodelle und Figuren.",
        use_short="Militärmodelle",
        map_label="MILITÄRMODELL",
        meta_on="im Modell",
        example="Ein Beispiel: Ein Panzer ist im Modell 20 cm lang, in echt sind das 7 m (20 × 35 = 700 cm).",
        wofuer="1:35 ist der Maßstab der Militärmodelle und das seit den 1960er-Jahren, als Tamiya seine ersten motorisierten Panzerbausätze in diesem Maßstab verkaufte. Seitdem ist 1:35 der Standard: Fast jeder Panzer, jedes Fahrzeug und jede Figur gibt es in 1:35, und das Zubehör passt untereinander. Ein Tiger I von 8,45 m Länge wird 24,1 cm lang, ein M1 Abrams von 9,83 m sogar 28,1 cm, groß genug für einzelne Kettenglieder, Werkzeug und Tarnnetze. Eine Soldatenfigur von 1,80 m ist 5,1 cm groß, also etwa so hoch wie ein Daumen. Wer ein Diorama baut, stellt Panzer und Figuren im gleichen Maßstab zusammen, damit die Größen stimmen.",
        tipp="Tipp: Figuren sind der schnellste Test, ob ein Modell wirklich 1:35 ist. Eine Figur von 1,80 m muss 5,1 cm groß sein, ist sie nur 2,5 cm, gehört sie zu 1:72, und ist sie 7,5 cm, ist es 1:24. Wer Figuren aus verschiedenen Bausätzen mischt, misst am besten vorher nach: Ein Zentimeter Unterschied bei der Figur sind in echt schon 35 cm.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:35 werden aus 3 cm im Modell 105 cm in echt.",
               "3 cm × 35 = 105 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Panzer, der 7 m lang ist, ist im Maßstab 1:35 dann 20 cm lang.",
               "700 cm ÷ 35 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 3 cm zu 105 cm, das ist 1:35.",
               "3 cm : 105 cm = 1 : 35"),
    ),
    (1, 72): dict(
        one_cm="72 cm", ten_cm="7,2 m",
        use_line="Für Flugzeugmodelle.",
        use_short="Flugzeugmodelle",
        map_label="FLUGZEUGMODELL",
        meta_on="im Modell",
        example="Ein Beispiel: Ein Flugzeug ist im Modell 50 cm lang, in echt sind das 36 m (50 × 72 = 3.600 cm).",
        wofuer="1:72 ist der meistgebaute Maßstab für Flugzeugmodelle aus Plastik, weltweit. Ein Jagdflugzeug wie die Spitfire hat eine Spannweite von 11,23 m, im Modell sind das 15,6 cm, also etwa eine Handbreit. Größere Maschinen bleiben trotzdem handlich: Eine B-17 Flying Fortress wird 31,7 cm lang und hat 44 cm Spannweite, eine F-15C ist 27 cm lang. Der Maßstab stammt aus Großbritannien, wo ein Sechstel Zoll einem Fuß entsprach, und hat sich seit den 1930er-Jahren gehalten. Wer viele Flugzeuge sammelt, nimmt 1:72, weil auch große Bomber noch in die Vitrine passen.",
        tipp="Tipp: Bei Flugzeugen misst man meistens die Spannweite, nicht die Länge, und die steht selten auf der Packung. Eine Spitfire mit 15,6 cm Spannweite ist in 1:72 gebaut; misst du nur 7,8 cm, ist es 1:144, und misst du 23,4 cm, ist es 1:48. Wer zwei Modelle nebeneinander stellt, sollte immer den gleichen Maßstab nehmen, sonst wirkt das kleinere Flugzeug wie ein Spielzeug neben dem größeren.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:72 werden aus 3 cm im Modell 216 cm in echt.",
               "3 cm × 72 = 216 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Flugzeug, das 36 m lang ist, ist im Maßstab 1:72 dann 50 cm lang.",
               "3.600 cm ÷ 72 = 50 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 3 cm zu 216 cm, das ist 1:72.",
               "3 cm : 216 cm = 1 : 72"),
    ),
    # --- Karten-Maßstäbe (neu, 2026-11-06) ---
    (1, 25000): dict(
        one_cm="250 m", ten_cm="2,5 km",
        use_line="Für Wanderkarten (TK25).",
        use_short="Wanderkarten",
        map_label="WANDERKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Ein Wanderweg ist auf der Karte 20 cm lang, in echt sind das 5 km (20 × 25.000 = 500.000 cm).",
        wofuer="1:25.000 ist der Maßstab der Wanderkarten, die TK25 ist die detaillierteste amtliche Karte in Deutschland. Auf ihr sieht man einzelne Häuser, Feldwege und sogar kleine Bäche, weil 1 cm auf der Karte nur 250 m in der Natur sind. 4 cm auf der Karte sind genau 1 km: Wer wandert, kann die Strecke mit den Fingern abmessen und weiß sofort, wie weit es noch ist. Die Karte zeigt auch Höhenlinien, damit man sieht, ob es bergauf oder bergab geht. In Bayern stellen 237 Blätter die ganze Fläche dar, und ein Blatt deckt etwa 21 km × 22 km ab, genug für eine Tageswanderung mit allem drumherum.",
        tipp="Tipp: Die TK25 ist detaillierter als die TK50, obwohl die Zahl kleiner ist, genau andersherum, als man denkt. Kleine Zahl hinter dem Doppelpunkt heißt: großes Bild, viele Details. Wer nur grob wissen will, wo es langgeht, nimmt die TK50; wer jeden Weg und jede Abzweigung sehen will, nimmt die TK25. Und ein Blatt der TK50 deckt genau vier Blätter der TK25 ab.",
        step1=("Nimm die Länge auf der Karte mal die Maßstabszahl. Bei 1:25.000 werden aus 3 cm auf der Karte 750 m in echt.",
               "3 cm × 25.000 = 75.000 cm = 750 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Weg, der 5 km lang ist, ist auf einer Wanderkarte im Maßstab 1:25.000 dann 20 cm lang.",
               "500.000 cm ÷ 25.000 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 3 cm zu 750 m, das ist 1:25000.",
               "3 cm : 75.000 cm = 1 : 25.000"),
    ),
    (1, 50000): dict(
        one_cm="500 m", ten_cm="5 km",
        use_line="Für Radkarten (TK50).",
        use_short="Radkarten TK50",
        map_label="RADKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Eine Strecke ist auf der Karte 20 cm lang, in echt sind das 10 km (20 × 50.000 = 1.000.000 cm).",
        wofuer="1:50.000 ist der Maßstab fürs Radfahren und für längere Wanderungen, die TK50 ist die Karte, die man nimmt, wenn die TK25 zu klein wird. 1 cm auf der Karte sind 500 m in der Natur, und 2 cm sind genau 1 km: Eine Radtour von 40 km ist auf der Karte 80 cm lang und passt damit auf zwei Blätter nebeneinander. Die TK50 zeigt die Landschaft etwas vereinfacht, dafür sieht man ein viel größeres Gebiet auf einmal, ein Blatt deckt vier Blätter der TK25 ab, in Niedersachsen etwa 22 km × 22 km. Wer eine Tagestour mit dem Rad plant, kommt mit der TK50 am weitesten.",
        tipp="Tipp: Auf der TK50 ist 1 cm² auf der Karte genau 25 Hektar in der Natur, ein Viertel Quadratkilometer. Wer wissen will, wie groß ein Wald oder ein See ist, misst die Fläche auf der Karte in Quadratzentimetern und nimmt sie mal 25: Das Ergebnis ist die Fläche in Hektar. Und wenn du die TK25 gewohnt bist, denk dran: Bei der TK50 ist alles nur halb so groß auf dem Papier, dafür siehst du viermal so viel Land.",
        step1=("Nimm die Länge auf der Karte mal die Maßstabszahl. Bei 1:50.000 werden aus 3 cm auf der Karte 1,5 km in echt.",
               "3 cm × 50.000 = 150.000 cm = 1,5 km"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Strecke, die 10 km lang ist, ist auf einer Radkarte im Maßstab 1:50.000 dann 20 cm lang.",
               "1.000.000 cm ÷ 50.000 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 3 cm zu 1,5 km, das ist 1:50000.",
               "3 cm : 150.000 cm = 1 : 50.000"),
    ),
    (1, 100000): dict(
        one_cm="1 km", ten_cm="10 km",
        use_line="Für Übersichtskarten, Autokarten und die TK100.",
        use_short="Autokarten",
        map_label="ÜBERSICHTSKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Zwei Städte liegen auf der Karte 6,5 cm auseinander, in echt sind das 6,5 km (6,5 × 100.000 = 650.000 cm).",
        wofuer="1:100.000 ist der Übersichtsmaßstab der amtlichen Kartografie: Die amtliche topografische Übersichtskarte TK100, digital als DTK100, ist das Kartenwerk in diesem Maßstab, in Bayern heißt es ATK100. Dazu kommen Straßen- und Autokarten und Motorradkarten, Radfernwege und Tourenplanung über größere Distanzen mit mehrtägigen Etappen, Regional- und Landesplanung mit Verwaltungs- und Zuständigkeitskarten und Übersichten ganzer Landkreise und thematische Karten, zum Beispiel Geologie, Boden, Klima und Naturschutz. Zum Wandern ist 1:100.000 nicht geeignet: Die Karte ist zu grob, Pfade und Wegmarkierungen fehlen. Dafür nimm 1:25.000 oder 1:50.000.",
        tipp="Tipp: Bei 1:100000 sind Zentimeter auf der Karte mal 1 gleich Kilometer in echt: 1 cm sind genau 1 km. Eine Tagesetappe von 42 km ist auf der Karte 42 cm lang, darum passt eine lange Tour selten auf ein Blatt. Zum Wandern nimm lieber 1:25.000: Bei 1:100.000 fehlen Feldwege und Pfade ganz.",
        step1=("Nimm die Länge auf der Karte mal 100.000. Bei 1:100.000 werden aus 6,5 cm auf der Karte 650.000 cm, also 6,5 km, in echt.",
               "6,5 cm × 100.000 = 650.000 cm = 6,5 km"),
        step2=("Teile die echte Länge durch 100.000. Eine Tagesetappe von 42 km ist im Maßstab 1:100.000 dann 42 cm lang auf der Karte.",
               "4.200.000 cm ÷ 100.000 = 42 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 1 cm zu 1 km, das ist 1:100.000.",
               "1 cm : 100.000 cm = 1 : 100.000"),
    ),
    (2, 1): dict(
        one_cm="5 mm", ten_cm="5 cm",
        use_line="Für kleine Teile in der technischen Zeichnung.",
        use_short="Feinmechanik",
        map_label="TECHNISCHE ZEICHNUNG",
        meta_on="auf der Zeichnung",
        example="Ein Beispiel: Eine Unterlegscheibe ist in echt 12 mm breit, auf der Zeichnung sind das 24 mm (12 × 2 = 24 mm).",
        wofuer="2:1 heißt: Das Bild ist doppelt so groß wie das Original. Der Maßstab ist für kleine Bauteile in der technischen Zeichnung, wenn die Details in Originalgröße nicht mehr lesbar wären: Feinmechanik und Präzisionsteile wie Wellen, Lager und Federn, Uhrenbau mit Zahnrädern und Mikroschrauben, Schmuckdesign, Mikroelektronik und Leiterplatten, Zahntechnik und kleine Werkzeuge und Normteile wie Schrauben und Muttern. 2:1 gehört zu den genormten Vergrößerungen nach DIN ISO 5455. Die Felder überschneiden sich mit 3:1 und 5:1, der Unterschied ist praktisch nur, wie klein das Teil ist und was noch aufs Blatt passt.",
        tipp="Tipp: Bei 2:1 ist 1 cm auf der Zeichnung genau 5 mm in echt, ein Zentimeter wird zu einem halben Zentimeter. Ein Bauteil, das auf der Zeichnung 4 cm lang ist, ist in echt 2 cm lang. Und pass auf: 2:1 heißt, das Bild ist doppelt so groß, nicht das Teil. Auf dem Blatt sieht alles größer aus, als es in echt ist.",
        step1=("Nimm die Länge auf der Zeichnung und teil sie durch 2. Bei 2:1 werden aus 9 cm auf der Zeichnung 4,5 cm in echt.",
               "9 cm ÷ 2 = 4,5 cm"),
        step2=("Nimm die echte Länge mal 2. Eine Unterlegscheibe, die 12 mm breit ist, ist im Maßstab 2:1 dann 24 mm breit auf der Zeichnung.",
               "12 mm × 2 = 24 mm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 10 mm zu 5 mm, das ist 2:1.",
               "10 mm : 5 mm = 2 : 1"),
    ),
    (3, 1): dict(
        one_cm="3,33 mm", ten_cm="3,33 cm",
        use_line="Für sehr kleine Bauteile, dreimal so groß gezeichnet.",
        use_short="Bauteile",
        map_label="TECHNISCHE ZEICHNUNG",
        meta_on="auf der Zeichnung",
        example="Ein Beispiel: Ein Zahnrad-Zahn ist in echt 6 mm hoch, auf der Zeichnung sind das 18 mm (6 × 3 = 18 mm).",
        wofuer="3:1 ist die Zwischenstufe, wenn 2:1 zu klein und 5:1 zu groß fürs Blatt wäre. Die Felder sind die gleichen wie bei 2:1: Feinmechanik, Uhrenbau, Schmuckdesign, Mikroelektronik und Leiterplatten, Zahntechnik und kleine Werkzeuge und Normteile. Der Unterschied ist nur die Größe: Ein Teil, das bei 2:1 noch gut aufs Blatt passt, braucht bei 3:1 schon mehr Platz, dafür sieht man die Details noch besser. 3:1 steht nicht in der Norm DIN ISO 5455, dort gibt es nur 2:1, 5:1 und 10:1. Trotzdem ist 3:1 zulässig und wird in der Praxis oft benutzt.",
        tipp="Tipp: Bei 3:1 ist 3 cm auf der Zeichnung genau 1 cm in echt, die Faustregel ist leicht zu merken. Ein Bauteil, das auf der Zeichnung 21 cm lang ist, ist in echt 7 cm lang. Und denk dran: 3 cm auf der Zeichnung sind 1 cm in echt, nicht 3 cm, bei einer Vergrößerung ist die Zeichnung größer als das Teil.",
        step1=("Nimm die Länge auf der Zeichnung und teil sie durch 3. Bei 3:1 werden aus 21 cm auf der Zeichnung 7 cm in echt.",
               "21 cm ÷ 3 = 7 cm"),
        step2=("Nimm die echte Länge mal 3. Ein Zahnrad-Zahn, der 6 mm hoch ist, ist im Maßstab 3:1 dann 18 mm hoch auf der Zeichnung.",
               "6 mm × 3 = 18 mm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 9 mm zu 3 mm, das ist 3:1.",
               "9 mm : 3 mm = 3 : 1"),
    ),
    (5, 1): dict(
        one_cm="2 mm", ten_cm="2 cm",
        use_line="Für winzige Bauteile, fünfmal so groß gezeichnet.",
        use_short="Mikroelektronik",
        map_label="TECHNISCHE ZEICHNUNG",
        meta_on="auf der Zeichnung",
        example="Ein Beispiel: Ein SMD-Widerstand ist in echt 4 mm lang, auf der Zeichnung sind das 20 mm (4 × 5 = 20 mm).",
        wofuer="5:1 ist für besonders kleine Bauteile in der technischen Zeichnung: Mikroelektronik und Leiterplatten mit den kleinsten Bauelementen, Feinmechanik mit winzigen Wellen, Lagern und Federn, Uhrenbau, Schmuckdesign, Zahntechnik und kleinste Werkzeuge und Normteile wie Mikroschrauben. 5:1 gehört zu den genormten Vergrößerungen nach DIN ISO 5455. Die Felder überschneiden sich mit 2:1 und 3:1, 5:1 nimmt man, wenn das Teil so klein ist, dass man es bei 2:1 kaum noch erkennen würde.",
        tipp="Tipp: Bei 5:1 ist 1 cm auf der Zeichnung genau 2 mm in echt, ein Zentimeter wird zu zwei Millimetern. Ein Bauteil, das auf der Zeichnung 15 cm lang ist, ist in echt nur 3 cm lang. Wenn du mit 5:1 arbeitest, lohnt sich ein Lineal mit Millimeter-Teilung: Ein Millimeter daneben sind in echt schon 0,2 mm.",
        step1=("Nimm die Länge auf der Zeichnung und teil sie durch 5. Bei 5:1 werden aus 15 cm auf der Zeichnung 3 cm in echt.",
               "15 cm ÷ 5 = 3 cm"),
        step2=("Nimm die echte Länge mal 5. Ein SMD-Widerstand, der 4 mm lang ist, ist im Maßstab 5:1 dann 20 mm lang auf der Zeichnung.",
               "4 mm × 5 = 20 mm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 10 mm zu 2 mm, das ist 5:1.",
               "10 mm : 2 mm = 5 : 1"),
    ),
    (10, 1): dict(
        one_cm="1 mm", ten_cm="1 cm",
        use_line="Für kleinste Details, zehnmal so groß gezeichnet.",
        use_short="Uhrmacherei",
        map_label="TECHNISCHE ZEICHNUNG",
        meta_on="auf der Zeichnung",
        example="Ein Beispiel: Ein Gewinde M2 hat eine Steigung von 0,4 mm in echt, auf der Zeichnung sind das 4 mm (0,4 × 10 = 4 mm).",
        wofuer="10:1 ist für einzelne Details, die man aus der Gesamtansicht herauslöst und daneben vergrößert zeichnet: Freistich, Fase und Dichtungsnut, Gewinde und Verzahnungen, Leiterplatten und SMD-Bauteile, Uhrmacherei und Feinmechanik, Schmuck mit Fassungen und Verschlüssen und in Biologie und Schule Insekten, Samen und Blattdetails, zehnfach vergrößert gezeichnet. 10:1 gehört zu den genormten Vergrößerungen nach DIN ISO 5455. Flächen werden dabei hundertmal so groß, Volumen tausendmal: Ein Quadrat von 1 mm × 1 mm ist auf der Zeichnung 1 cm × 1 cm groß.",
        tipp="Tipp: Bei 10:1 bleibt die Zahl gleich, nur die Einheit wechselt: 1 mm in echt wird auf der Zeichnung zu 1 cm. Ein Detail, das auf der Zeichnung 6 cm misst, ist in echt 6 mm groß. Darum ist 10:1 so beliebt für winzige Details, du musst fast nichts rechnen.",
        step1=("Nimm die Länge auf der Zeichnung und teil sie durch 10. Bei 10:1 werden aus 6 cm auf der Zeichnung 6 mm in echt.",
               "6 cm ÷ 10 = 6 mm"),
        step2=("Nimm die echte Länge mal 10. Ein Gewinde mit 0,4 mm Steigung ist im Maßstab 10:1 dann 4 mm lang auf der Zeichnung.",
               "0,4 mm × 10 = 4 mm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Zeichnung durch die echte Länge. 10 mm zu 1 mm, das ist 10:1.",
               "10 mm : 1 mm = 10 : 1"),
    ),
    (1, 12): dict(
        one_cm="12 cm", ten_cm="1,2 m",
        use_line="Für Puppenhäuser und Motorradmodelle.",
        use_short="Puppenhäuser",
        map_label="PUPPENHAUS",
        meta_on="im Modell",
        example="Ein Beispiel: Ein Motorrad ist in echt 2,16 m lang, als Modell sind das 18 cm (216 ÷ 12 = 18 cm).",
        wofuer="1:12 ist die klassische Puppenhausgröße. Auf Englisch heißt sie „One-Inch-Scale\": 1 Zoll am Modell ist genau 1 Fuß in echt. Darum gibt es in 1:12 fast alles fürs Puppenhaus: Möbel, Figuren, Geschirr und ganze Häuser zum Selberbauen. Der gleiche Maßstab gilt für Motorradmodelle, Tamiya, Italeri und Hasegawa bauen ihre Motorrad-Bausätze in 1:12 und für große Automodell-Bausätze, Formel-1-Modelle und Actionfiguren von rund 15 cm Höhe. Auch Miniaturgitarren, Dioramen und Schaufensterdekoration gibt es in 1:12.",
        tipp="Tipp: Bei 1:12 ist 1 Zoll am Modell genau 1 Fuß in echt, darum heißt der Maßstab auf Englisch „One-Inch-Scale\". Eine Figur von 1,80 m ist am Modell 15 cm groß. Wenn du Puppenhausmöbel kaufst, achte auf die Angabe „1:12\": Möbel in 1:16 oder 1:24 sind viel kleiner und passen nicht dazu.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:12 werden aus 7,5 cm im Modell 90 cm in echt.",
               "7,5 cm × 12 = 90 cm"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Motorrad, das 2,16 m lang ist, ist im Maßstab 1:12 dann 18 cm lang.",
               "216 cm ÷ 12 = 18 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 7,5 cm zu 90 cm, das ist 1:12.",
               "7,5 cm : 90 cm = 1 : 12"),
    ),
    (1, 16): dict(
        one_cm="16 cm", ten_cm="1,6 m",
        use_line="Für RC-Modelle und Puppenhäuser.",
        use_short="Modellbau",
        map_label="RC-MODELL",
        meta_on="im Modell",
        example="Ein Beispiel: Ein Traktor ist in echt 4,48 m lang, als Modell sind das 28 cm (448 ÷ 16 = 28 cm).",
        wofuer="1:16 ist der Maßstab der ferngesteuerten Modelle: RC-Panzer von Heng Long, Torro und Tamiya, Traktoren und Landmaschinen von Bruder und Schuco, Baumaschinen und Nutzfahrzeuge wie Bagger und Radlader, manche sogar mit funktionierender Hydraulik. Dazu kommen militärische Standmodelle und Figuren von rund 11 cm Höhe. Der gleiche Maßstab gilt im Puppenhausbau: Dort heißt 1:16 „Three-Quarter-Inch-Scale\", weil ¾ Zoll einem Fuß entsprechen, ein alter Puppenhaus-Maßstab aus den 1930er- bis 1950er-Jahren. Wer ein RC-Modell und ein Puppenhaus im gleichen Maßstab hat, kann die Figuren sogar tauschen.",
        tipp="Tipp: Bei 1:16 ist 1 m in echt am Modell 6,25 cm lang. Ein Traktor von 4,48 m wird 28 cm lang, groß genug, dass man noch Türen und Räder einzeln bauen kann. Und pass auf: 1:16 ist auch ein alter Puppenhaus-Maßstab (¾ Zoll = 1 Fuß). Ein Puppenhaus in 1:16 und ein Modellauto in 1:16 passen zusammen, aber nicht zu 1:12, dort ist alles ein Drittel größer.",
        step1=("Nimm die Länge im Modell mal die Maßstabszahl. Bei 1:16 werden aus 25 cm im Modell 400 cm, also 4 m, in echt.",
               "25 cm × 16 = 400 cm = 4 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Traktor, der 4,48 m lang ist, ist im Maßstab 1:16 dann 28 cm lang.",
               "448 cm ÷ 16 = 28 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge im Modell durch die echte Länge. 25 cm zu 4 m, das ist 1:16.",
               "25 cm : 400 cm = 1 : 16"),
    ),
    (1, 75): dict(
        one_cm="75 cm", ten_cm="7,5 m",
        use_line="Für Grundrisse, wenn 1:50 zu groß ist.",
        use_short="Grundrisse",
        map_label="GRUNDRISS",
        meta_on="auf dem Plan",
        example="Ein Beispiel: Ein Zimmer ist auf dem Plan 8 cm breit, in echt sind das 6 m (8 × 75 = 600 cm).",
        wofuer="1:75 ist der Zwischenmaßstab zwischen 1:50 und 1:100. Man nimmt ihn, wenn ein Plan in 1:50 nicht mehr aufs Blatt passt und 1:100 zu wenig Details zeigt: Grundrisse und Innenausbaupläne größerer Wohnungen, Architektur- und Präsentationsmodelle, Dioramen und Geländemodelle und Schiffsmodellbau. Viele Dreikantmaßstäbe, die dreieckigen Lineale der Architekten, haben eine eigene 1:75-Kante. 1:75 steht nicht in der Norm DIN ISO 5455. Und nicht verwechseln mit 1:76,2: Das ist die britische Nenngröße OO für Modelleisenbahnen. Der Unterschied ist nur etwa 1,5 Prozent, Bauteile sehen daneben passend aus, maßlich stimmen sie aber nicht.",
        tipp="Tipp: Bei 1:75 sind 4 cm auf dem Plan genau 3 m in echt, die Faustregel ist leicht zu merken. Viele Dreikantmaßstäbe haben eine eigene 1:75-Kante: Dreh das Lineal, bis du die 75 siehst, dann musst du gar nicht rechnen. Und pass auf: 1:75 ist nicht das Gleiche wie 1:76,2 (britische Spur 00), der Unterschied ist klein, aber beim Modellbau zählt er.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:75 werden aus 8 cm auf dem Plan 600 cm, also 6 m, in echt.",
               "8 cm × 75 = 600 cm = 6 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Wand, die 7,50 m lang ist, ist auf einem Plan im Maßstab 1:75 dann 10 cm lang.",
               "750 cm ÷ 75 = 10 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 4 cm zu 3 m, das ist 1:75.",
               "4 cm : 300 cm = 1 : 75"),
    ),
    (1, 150): dict(
        one_cm="1,5 m", ten_cm="15 m",
        use_line="Für große Grundrisse und Hallenpläne.",
        use_short="Hallenpläne",
        map_label="HALLENPLAN",
        meta_on="auf dem Plan",
        example="Ein Beispiel: Eine Halle ist auf dem Plan 10 cm lang, in echt sind das 15 m (10 × 150 = 1.500 cm).",
        wofuer="1:150 ist der Zwischenmaßstab zwischen 1:100 und 1:200. Man nimmt ihn, wenn ein Plan in 1:100 nicht mehr aufs Blatt passt und 1:200 zu grob wäre: große Geschossgrundrisse von Mehrfamilienhäusern, Schulen und Bürogebäuden, Hallen- und Gewerbepläne für Produktions-, Lager- und Sporthallen, Bestands- und Inventarpläne im Facility Management und Architektur- und Städtebaumodelle. Auch Flucht- und Rettungspläne können in 1:150 gezeichnet sein, je nach Gebäudegröße liegt der Maßstab dort zwischen 1:100 und 1:350. 1:150 steht nicht in der Norm DIN ISO 5455.",
        tipp="Tipp: Bei 1:150 sind 2 cm auf dem Plan genau 3 m in echt, Plan-Zentimeter mal 1,5 ergibt echte Meter. Eine Halle, die auf dem Plan 40 cm lang ist, ist in echt 60 m lang. Und denk dran: 1:150 ist ein Praxis-Maßstab, wenn 1:100 zu groß und 1:200 zu grob ist, in der Norm steht er nicht.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:150 werden aus 10 cm auf dem Plan 1.500 cm, also 15 m, in echt.",
               "10 cm × 150 = 1.500 cm = 15 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Halle, die 60 m lang ist, ist auf einem Plan im Maßstab 1:150 dann 40 cm lang.",
               "6.000 cm ÷ 150 = 40 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 2 cm zu 3 m, das ist 1:150.",
               "2 cm : 300 cm = 1 : 150"),
    ),
    (1, 300): dict(
        one_cm="3 m", ten_cm="30 m",
        use_line="Für Wargaming-Figuren und Gebäudemodelle.",
        use_short="Wargaming",
        map_label="WARGAMING",
        meta_on="auf dem Plan",
        example="Ein Beispiel: Eine Gebäudekante ist auf dem Plan 7 cm lang, in echt sind das 21 m (7 × 300 = 2.100 cm).",
        wofuer="1:300 ist der Maßstab des Tabletop-Wargaming: Er gilt als „6 mm Figure Scale\" und ist der beliebteste Micro-Maßstab für große Landschlachten auf dem Spieltisch. Eine Person von 1,80 m ist in 1:300 genau 6 mm hoch, daher der Name. Daneben gibt es 1:300 auf dem Dreikantmaßstab, bei Gebäudemodellen und als Detail- oder Lupenmodell in Stadtmodellen. 1:300 steht nicht in der Norm DIN ISO 5455.",
        tipp="Tipp: Bei 1:300 ist 1 cm auf dem Plan genau 3 m in echt, Plan-Zentimeter mal 3 ergibt echte Meter. Eine Person von 1,80 m ist in 1:300 nur 6 mm groß, darum heißt der Maßstab im Wargaming „6 mm Figure Scale\". Wenn du Figuren kaufst, achte auf die Angabe „6 mm\" oder „1:300\", Figuren in anderen Größen passen nicht dazu.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:300 werden aus 7 cm auf dem Plan 2.100 cm, also 21 m, in echt.",
               "7 cm × 300 = 2.100 cm = 21 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Gebäude, das 90 m lang ist, ist im Maßstab 1:300 dann 30 cm lang.",
               "9.000 cm ÷ 300 = 30 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 3 m, das ist 1:300.",
               "1 cm : 300 cm = 1 : 300"),
    ),
    (1, 2000): dict(
        one_cm="20 m", ten_cm="200 m",
        use_line="Für Übersichtspläne und Erschließung.",
        use_short="Übersichtspläne",
        map_label="ÜBERSICHTSPLAN",
        meta_on="auf dem Plan",
        example="Ein Beispiel: Eine Straße ist auf dem Plan 7 cm lang, in echt sind das 140 m (7 × 2.000 = 14.000 cm).",
        wofuer="1:2000 ist der Übersichtsmaßstab zwischen Bebauungsplan und Grundkarte: Stadt- und Übersichtspläne von Ortsteilen, Quartieren und Innenstädten, Erschließungs- und Entwässerungspläne für Baugebiete, Ver- und Entsorgungsleitungen wie Wasser, Abwasser, Gas, Strom und Fernwärme, Übersichtslagepläne großer Areale wie Werksgelände, Kliniken, Hochschulcampus, Flughäfen und Häfen und Grünordnungs-, Freiflächen- und Parkpläne. 1:2000 ist nach DIN ISO 5455 genormt. Ein gedruckter Stadtplan zum Mitnehmen hat meist 1:10.000 oder 1:25.000, 1:2000 ist ein Planungsmaßstab, kein Faltplan für die Jackentasche.",
        tipp="Tipp: Bei 1:2000 ist 1 mm auf dem Plan genau 2 m in echt und 5 cm sind 100 m. Ein Werksgelände von 400 m Länge ist auf dem Plan 20 cm lang. Wenn du einen Plan in 1:2000 liest, such zuerst die Legende: Leitungen, Wege und Grünflächen haben eigene Farben und Zeichen, die auf jedem Plan gleich sind.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:2000 werden aus 7 cm auf dem Plan 14.000 cm, also 140 m, in echt.",
               "7 cm × 2.000 = 14.000 cm = 140 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Werksgelände, das 400 m lang ist, ist auf einem Plan im Maßstab 1:2000 dann 20 cm lang.",
               "40.000 cm ÷ 2.000 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 1 cm zu 20 m, das ist 1:2000.",
               "1 cm : 2.000 cm = 1 : 2.000"),
    ),
    (1, 2500): dict(
        one_cm="25 m", ten_cm="250 m",
        use_line="Für Flurkarten-Daten und Lagepläne.",
        use_short="Lagepläne",
        map_label="LAGEPLAN",
        meta_on="auf dem Plan",
        example="Ein Beispiel: Eine Strecke ist auf dem Plan 6 cm lang, in echt sind das 150 m (6 × 2.500 = 15.000 cm).",
        wofuer="1:2500 ist ein Vermessungsmaßstab: Flurkarte und Liegenschaftskarte als Geodaten, Lagepläne in Genehmigungsverfahren wie Planfeststellung und Bauleitplanung, Schulweg- und Gemeindepläne aus dem GIS und Wasserwirtschaft, zum Beispiel Hochwasserberechnungen. Die Bayerische Vermessungsverwaltung bietet die Flurkarte als Geodaten-Download in 1:1000, 1:2500 und 1:5000 an, der gedruckte Flurkartenauszug dagegen nur in 1:250, 1:500, 1:1000 und 1:2000. Wer einen Flurkartenauszug auf Papier braucht, fragt nach 1:1000 oder 1:2000. 1:2500 steht nicht in der Norm DIN ISO 5455.",
        tipp="Tipp: Bei 1:2500 sind 4 cm auf dem Plan genau 100 m in echt. Ein Feldweg von 500 m Länge ist auf dem Plan 20 cm lang. Wenn du einen Flurkartenauszug brauchst, frag nach 1:1000 oder 1:2000, den gibt es gedruckt. Die 1:2500 gibt es bei der Vermessung als Geodaten zum Herunterladen, nicht als Blatt zum Ausdrucken.",
        step1=("Nimm die Länge auf dem Plan mal die Maßstabszahl. Bei 1:2500 werden aus 6 cm auf dem Plan 15.000 cm, also 150 m, in echt.",
               "6 cm × 2.500 = 15.000 cm = 150 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Ein Feldweg, der 500 m lang ist, ist auf einem Plan im Maßstab 1:2500 dann 20 cm lang.",
               "50.000 cm ÷ 2.500 = 20 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf dem Plan durch die echte Länge. 4 cm zu 100 m, das ist 1:2500.",
               "4 cm : 10.000 cm = 1 : 2.500"),
    ),
    (1, 5000): dict(
        one_cm="50 m", ten_cm="500 m",
        use_line="Für Grundkarten, Liegenschaftskarten und Stadtpläne.",
        use_short="Grundkarten",
        map_label="GRUNDKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Ein Straßenabschnitt ist auf der Karte 8 cm lang, in echt sind das 400 m (8 × 5000 = 40.000 cm).",
        wofuer="1:5000 ist der klassische Kartenmaßstab für Grundkarten, Liegenschaftskarten und Stadtpläne. Früher war die Deutsche Grundkarte (DGK5) das amtliche topografische Basiskartenwerk in diesem Maßstab, heute ist es die Amtliche Basiskarte (ABK), ebenfalls 1:5000. Dazu kommen Liegenschafts- und Katasterkarten mit Flurstücken, Gebäuden und Grundstücksgrenzen, Stadtpläne und Übersichtspläne von Ortsteilen, Quartieren und Gewerbegebieten, Flächennutzungspläne der Gemeinden und Forst- und Landwirtschaft mit Übersichtskarten von Wald-, Acker- und Weideflächen. Ein Blatt der alten DGK5 war 40 cm × 40 cm groß, das sind 2 km × 2 km in echt.",
        tipp="Tipp: Bei 1:5000 sind 1 cm auf der Karte genau 50 m in echt, 2 cm sind 100 m und 20 cm sind 1 km. Eine Straße von 750 m ist auf der Karte 15 cm lang. Wenn du ein Grundstück suchst, hilft die Liegenschaftskarte 1:5000: Sie zeigt jedes Flurstück und jede Gebäudegrenze.",
        step1=("Nimm die Länge auf der Karte mal 5000. Bei 1:5000 werden aus 8 cm auf der Karte 40.000 cm, also 400 m, in echt.",
               "8 cm × 5000 = 40.000 cm = 400 m"),
        step2=("Teile die echte Länge durch 5000. Eine Straße, die 750 m lang ist, ist im Maßstab 1:5000 dann 15 cm lang auf der Karte.",
               "75.000 cm ÷ 5000 = 15 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 2 cm zu 100 m, das ist 1:5000.",
               "2 cm : 10.000 cm = 1 : 5000"),
    ),
    (1, 10000): dict(
        one_cm="100 m", ten_cm="1 km",
        use_line="Für topografische Übersichtskarten (DTK10).",
        use_short="Übersichtskarte",
        map_label="ÜBERSICHTSKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Ein Wanderweg ist auf der Karte 8 cm lang, in echt sind das 800 m (8 × 10.000 = 80.000 cm).",
        wofuer="1:10.000 ist der Maßstab der topografischen Übersichtskarten: Die Digitale Topographische Karte 1:10.000 (DTK10) ist das amtliche Kartenwerk in diesem Maßstab. Dazu kommen Regional- und Flächennutzungsplanung über mehrere Gemeinden, Wander- und Radkarten, wenn 1:25.000 zu grob ist und du mehr Details sehen willst, Forst- und Landwirtschaft mit Übersichtskarten großer Wald- und Bewirtschaftungsflächen und Hochwasser- und Gefahrenkarten auf regionaler Ebene. Die DTK10 zeigt einzelne Häuser und Wege genauer als die Wanderkarte 1:25.000, dafür passt weniger Land auf ein Blatt.",
        tipp="Tipp: Bei 1:10000 sind 10 cm auf der Karte genau 1 km in echt. Eine Strecke von 2,5 km ist auf der Karte 25 cm lang. Wenn du eine Wanderung planst und 1:25.000 zu grob ist, nimm die DTK10: Sie zeigt jeden Weg und jedes Haus, dafür brauchst du für eine lange Tour mehrere Blätter.",
        step1=("Nimm die Länge auf der Karte mal die Maßstabszahl. Bei 1:10000 werden aus 8 cm auf der Karte 80.000 cm, also 800 m, in echt.",
               "8 cm × 10.000 = 80.000 cm = 800 m"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Strecke, die 2,5 km lang ist, ist auf einer Karte im Maßstab 1:10000 dann 25 cm lang.",
               "250.000 cm ÷ 10.000 = 25 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 10 cm zu 1 km, das ist 1:10000.",
               "10 cm : 100.000 cm = 1 : 10.000"),
    ),
    (1, 200000): dict(
        one_cm="2 km", ten_cm="20 km",
        use_line="Für Autokarten und Straßenatlanten.",
        use_short="Autokarten",
        map_label="AUTOKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Zwei Orte liegen auf der Karte 7,5 cm auseinander, in echt sind das 15 km Luftlinie (7,5 × 200.000 = 1.500.000 cm).",
        wofuer="1:200.000 ist die klassische Autokarte: Generalkarten und Straßenatlanten, auf denen Landstraßen und kleinere Orte noch zu sehen sind. Eine amtliche DTK200 gibt es nicht: Die digitale Reihe des Bundesamts für Kartographie und Geodäsie springt von DTK100 auf DTK250. Die gedruckte Übersichtskarte 1:200.000 hieß früher TÜK200. Dazu kommen Motorrad- und Wohnmobiltouren mit langen Tagesetappen und Regional- und Landesplanung, zum Beispiel Übersichten über ein Bundesland, Verkehrsnetze und Zuständigkeitsgebiete. Zum Wandern und Radfahren ist 1:200.000 nicht geeignet, dafür ist sie zu grob, Feldwege und Pfade fehlen. Nimm dafür 1:25.000 oder 1:50.000.",
        tipp="Tipp: Bei 1:200000 sind Zentimeter auf der Karte mal 2 gleich Kilometer in echt: 7,5 cm sind 15 km. Eine Tagesetappe von 100 km ist auf der Karte 50 cm lang, darum passt eine lange Tour selten auf ein Blatt. Zum Wandern nimm lieber 1:25.000: Bei 1:200.000 fehlen Feldwege und Pfade ganz.",
        step1=("Nimm die Länge auf der Karte mal die Maßstabszahl. Bei 1:200000 werden aus 7,5 cm auf der Karte 1.500.000 cm, also 15 km, in echt.",
               "7,5 cm × 200.000 = 1.500.000 cm = 15 km"),
        step2=("Teile die echte Länge durch die Maßstabszahl. Eine Tagesetappe von 100 km ist auf einer Karte im Maßstab 1:200000 dann 50 cm lang.",
               "10.000.000 cm ÷ 200.000 = 50 cm"),
        step3=("Bring beide Längen erst in die gleiche Einheit. Dann teilst du die Länge auf der Karte durch die echte Länge. 1 cm zu 2 km, das ist 1:200000.",
               "1 cm : 200.000 cm = 1 : 200.000"),
    ),
}

# FAQ answers shared by all scale pages (from the template, unchanged).
# "Beispiel aus der Praxis" - ein echter Gegenstand im Maßstab, gezeichnet als
# reines CSS-Rechteck (kein Bild). diag_on: wo der Gegenstand liegt.
# diag_w: Breite des Rechtecks in % der Diagramm-Fläche; diag_ar: Seitenverhältnis.
DIAGRAM = {
    (1, 1): dict(name="Schablone", real="20 cm × 10 cm", draw="20 cm × 10 cm", on="auf der Zeichnung",
                w=55, ar="2 / 1",
                intro="Eine Schablone von 20 cm × 10 cm ist im Maßstab 1:1 genau 20 cm × 10 cm groß auf der Zeichnung."),
    (1, 2): dict(name="Schraubenschlüssel", real="24 cm × 6 cm", draw="12 cm × 3 cm", on="auf der Zeichnung",
                w=55, ar="4 / 1",
                intro="Ein Schraubenschlüssel von 24 cm × 6 cm ist im Maßstab 1:2 nur 12 cm × 3 cm groß auf der Zeichnung."),
    (1, 5): dict(name="Profil", real="1 m × 20 cm", draw="20 cm × 4 cm", on="auf dem Plan",
                w=80, ar="5 / 1",
                intro="Ein Profil von 1 m × 20 cm ist im Maßstab 1:5 nur 20 cm × 4 cm groß auf dem Plan."),
    (1, 10): dict(name="Stuhl", real="45 cm × 90 cm", draw="4,5 cm × 9 cm", on="auf dem Plan",
                w=30, ar="1 / 2",
                intro="Ein Stuhl von 45 cm × 90 cm ist im Maßstab 1:10 nur 4,5 cm × 9 cm groß auf dem Plan."),
    (1, 20): dict(name="Treppe", real="3 m × 1 m", draw="15 cm × 5 cm", on="auf dem Plan",
                w=70, ar="3 / 1",
                intro="Eine Treppe von 3 m × 1 m ist im Maßstab 1:20 nur 15 cm × 5 cm groß auf dem Plan."),
    (1, 24): dict(name="Auto", real="4,5 m × 1,8 m", draw="18,75 cm × 7,5 cm", on="im Modell",
                w=70, ar="5 / 2",
                intro="Ein Auto von 4,5 m × 1,8 m ist im Maßstab 1:24 nur 18,75 cm × 7,5 cm groß im Modell."),
    (1, 25): dict(name="Zimmer", real="4 m × 3 m", draw="16 cm × 12 cm", on="auf dem Plan",
                w=55, ar="4 / 3",
                intro="Ein Zimmer von 4 m × 3 m ist im Maßstab 1:25 nur 16 cm × 12 cm groß auf dem Plan."),
    (1, 35): dict(name="Panzer", real="7 m × 3,5 m", draw="20 cm × 10 cm", on="im Modell",
                w=65, ar="2 / 1",
                intro="Ein Panzer von 7 m × 3,5 m ist im Maßstab 1:35 nur 20 cm × 10 cm groß im Modell."),
    (1, 50): dict(name="Wohnzimmer", real="5 m × 4 m", draw="10 cm × 8 cm", on="auf dem Plan",
                w=55, ar="5 / 4",
                intro="Ein Wohnzimmer von 5 m × 4 m ist im Maßstab 1:50 nur 10 cm × 8 cm groß auf dem Plan."),
    (1, 72): dict(name="Flugzeug", real="36 m × 8 m", draw="50 cm × 11,1 cm", on="im Modell",
                w=80, ar="9 / 2",
                intro="Ein Flugzeug von 36 m × 8 m ist im Maßstab 1:72 nur 50 cm × 11,1 cm groß im Modell."),
    (1, 87): dict(name="Modellhaus", real="8,7 m × 4,35 m", draw="10 cm × 5 cm", on="im Modell",
                w=65, ar="2 / 1",
                intro="Ein Modellhaus von 8,7 m × 4,35 m ist im Maßstab 1:87 nur 10 cm × 5 cm groß im Modell."),
    (1, 160): dict(name="Modellhaus", real="16 m × 8 m", draw="10 cm × 5 cm", on="im Modell",
                w=65, ar="2 / 1",
                intro="Ein Modellhaus von 16 m × 8 m ist im Maßstab 1:160 nur 10 cm × 5 cm groß im Modell."),
    (1, 220): dict(name="Modellhaus", real="22 m × 11 m", draw="10 cm × 5 cm", on="im Modell",
                w=65, ar="2 / 1",
                intro="Ein Modellhaus von 22 m × 11 m ist im Maßstab 1:220 nur 10 cm × 5 cm groß im Modell."),
    (1, 100): dict(name="Haus", real="10 m × 8 m", draw="10 cm × 8 cm", on="auf dem Plan",
                w=55, ar="5 / 4",
                intro="Ein Haus von 10 m × 8 m ist im Maßstab 1:100 nur 10 cm × 8 cm groß auf dem Plan."),
    (1, 200): dict(name="Grundstück", real="20 m × 15 m", draw="10 cm × 7,5 cm", on="auf dem Plan",
                w=55, ar="4 / 3",
                intro="Ein Grundstück von 20 m × 15 m ist im Maßstab 1:200 nur 10 cm × 7,5 cm groß auf dem Plan."),
    (1, 250): dict(name="Grundstück", real="25 m × 20 m", draw="10 cm × 8 cm", on="auf dem Plan",
                w=55, ar="5 / 4",
                intro="Ein Grundstück von 25 m × 20 m ist im Maßstab 1:250 nur 10 cm × 8 cm groß auf dem Plan."),
    (1, 500): dict(name="Haus", real="20 m × 15 m", draw="4 cm × 3 cm", on="auf dem Plan",
                w=55, ar="4 / 3",
                intro="Ein Haus von 20 m × 15 m ist im Maßstab 1:500 nur 4 cm × 3 cm groß auf dem Plan."),
    (1, 1000): dict(name="Straße", real="100 m × 20 m", draw="10 cm × 2 cm", on="auf dem Plan",
                w=80, ar="5 / 1",
                intro="Eine Straße von 100 m × 20 m ist im Maßstab 1:1000 nur 10 cm × 2 cm groß auf dem Plan."),
    (1, 25000): dict(name="Kartenausschnitt", real="5 km × 4 km", draw="20 cm × 16 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Ein Kartenausschnitt von 5 km × 4 km ist im Maßstab 1:25.000 nur 20 cm × 16 cm groß auf der Karte."),
    (1, 50000): dict(name="Region", real="10 km × 8 km", draw="20 cm × 16 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Eine Region von 10 km × 8 km ist im Maßstab 1:50.000 nur 20 cm × 16 cm groß auf der Karte."),
    (1, 100000): dict(name="Landkreis", real="30 km × 24 km", draw="30 cm × 24 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Ein Landkreis von 30 km × 24 km ist im Maßstab 1:100.000 nur 30 cm × 24 cm groß auf der Karte."),
    (2, 1): dict(name="Schraube", real="2 cm × 1 cm", draw="4 cm × 2 cm", on="auf der Zeichnung",
                w=55, ar="2 / 1",
                intro="Eine Schraube von 2 cm × 1 cm ist im Maßstab 2:1 schon 4 cm × 2 cm groß auf der Zeichnung."),
    (3, 1): dict(name="Zahnrad", real="3 cm × 3 cm", draw="9 cm × 9 cm", on="auf der Zeichnung",
                w=55, ar="1 / 1",
                intro="Ein Zahnrad von 3 cm × 3 cm ist im Maßstab 3:1 schon 9 cm × 9 cm groß auf der Zeichnung."),
    (5, 1): dict(name="SMD-Widerstand", real="4 mm × 2 mm", draw="2 cm × 1 cm", on="auf der Zeichnung",
                w=55, ar="2 / 1",
                intro="Ein SMD-Widerstand von 4 mm × 2 mm ist im Maßstab 5:1 schon 2 cm × 1 cm groß auf der Zeichnung."),
    (10, 1): dict(name="Gewinde", real="6 mm × 2 mm", draw="6 cm × 2 cm", on="auf der Zeichnung",
                w=55, ar="3 / 1",
                intro="Ein Gewinde von 6 mm × 2 mm ist im Maßstab 10:1 schon 6 cm × 2 cm groß auf der Zeichnung."),
    (1, 12): dict(name="Motorrad", real="2,16 m × 1,2 m", draw="18 cm × 10 cm", on="im Modell",
                w=70, ar="9 / 5",
                intro="Ein Motorrad von 2,16 m × 1,2 m ist im Maßstab 1:12 nur 18 cm × 10 cm groß im Modell."),
    (1, 16): dict(name="Traktor", real="4 m × 2,4 m", draw="25 cm × 15 cm", on="im Modell",
                w=70, ar="5 / 3",
                intro="Ein Traktor von 4 m × 2,4 m ist im Maßstab 1:16 nur 25 cm × 15 cm groß im Modell."),
    (1, 75): dict(name="Zimmer", real="6 m × 4,5 m", draw="8 cm × 6 cm", on="auf dem Plan",
                w=55, ar="4 / 3",
                intro="Ein Zimmer von 6 m × 4,5 m ist im Maßstab 1:75 nur 8 cm × 6 cm groß auf dem Plan."),
    (1, 150): dict(name="Halle", real="60 m × 30 m", draw="40 cm × 20 cm", on="auf dem Plan",
                w=80, ar="2 / 1",
                intro="Eine Halle von 60 m × 30 m ist im Maßstab 1:150 nur 40 cm × 20 cm groß auf dem Plan."),
    (1, 300): dict(name="Gebäude", real="90 m × 30 m", draw="30 cm × 10 cm", on="auf dem Plan",
                w=80, ar="3 / 1",
                intro="Ein Gebäude von 90 m × 30 m ist im Maßstab 1:300 nur 30 cm × 10 cm groß auf dem Plan."),
    (1, 2000): dict(name="Werksgelände", real="400 m × 200 m", draw="20 cm × 10 cm", on="auf dem Plan",
                w=80, ar="2 / 1",
                intro="Ein Werksgelände von 400 m × 200 m ist im Maßstab 1:2000 nur 20 cm × 10 cm groß auf dem Plan."),
    (1, 2500): dict(name="Feldweg", real="500 m × 100 m", draw="20 cm × 4 cm", on="auf dem Plan",
                w=80, ar="5 / 1",
                intro="Ein Feldweg von 500 m × 100 m ist im Maßstab 1:2500 nur 20 cm × 4 cm groß auf dem Plan."),
    (1, 5000): dict(name="Stadtteil", real="2 km × 1,6 km", draw="40 cm × 32 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Ein Stadtteil von 2 km × 1,6 km ist im Maßstab 1:5000 nur 40 cm × 32 cm groß auf der Karte."),
    (1, 10000): dict(name="Kartenausschnitt", real="2,5 km × 2 km", draw="25 cm × 20 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Ein Kartenausschnitt von 2,5 km × 2 km ist im Maßstab 1:10.000 nur 25 cm × 20 cm groß auf der Karte."),
    (1, 200000): dict(name="Region", real="100 km × 80 km", draw="50 cm × 40 cm", on="auf der Karte",
                w=55, ar="5 / 4",
                intro="Eine Region von 100 km × 80 km ist im Maßstab 1:200.000 nur 50 cm × 40 cm groß auf der Karte."),
}

# Vergleichstabelle: Nachbar-Maßstäbe je Seite (kleinere, größere).
# Keys and values are (num, den) ratios; EXTRA_SCALES covers neighbours
# without an own page.
NEIGHBOURS = {
    (1, 1): ((1, 2), (2, 1)), (1, 2): ((1, 1), (1, 5)),
    (1, 5): ((1, 2), (1, 10)),
    (1, 10): ((1, 20), (1, 25)), (1, 12): ((1, 10), (1, 16)),
    (1, 16): ((1, 12), (1, 20)), (1, 20): ((1, 10), (1, 25)),
    (1, 24): ((1, 20), (1, 25)), (1, 25): ((1, 20), (1, 50)),
    (1, 35): ((1, 25), (1, 50)), (1, 50): ((1, 25), (1, 100)),
    (1, 72): ((1, 50), (1, 100)), (1, 75): ((1, 72), (1, 87)),
    (1, 87): ((1, 72), (1, 100)), (1, 100): ((1, 50), (1, 200)),
    (1, 150): ((1, 100), (1, 160)), (1, 160): ((1, 150), (1, 200)),
    (1, 200): ((1, 160), (1, 220)), (1, 220): ((1, 200), (1, 250)),
    (1, 250): ((1, 220), (1, 500)), (1, 300): ((1, 250), (1, 500)),
    (1, 500): ((1, 250), (1, 1000)), (1, 1000): ((1, 500), (1, 2000)),
    (1, 2000): ((1, 1000), (1, 2500)), (1, 2500): ((1, 2000), (1, 5000)),
    (1, 5000): ((1, 2500), (1, 10000)),
    (1, 10000): ((1, 5000), (1, 25000)), (1, 25000): ((1, 10000), (1, 50000)),
    (1, 50000): ((1, 25000), (1, 100000)),
    (1, 100000): ((1, 50000), (1, 200000)),
    (1, 200000): ((1, 100000), (1, 250000)),
    (2, 1): ((1, 1), (3, 1)), (3, 1): ((2, 1), (5, 1)),
    (5, 1): ((3, 1), (10, 1)), (10, 1): ((5, 1), (20, 1)),
}

# Maßstäbe ohne eigene Seite (nur für die Vergleichstabelle): 1 cm in echt + Wofür.
# Sie verlinken auf den Hauptrechner, nie auf eine tote Seite.
# 1:250.000 ist die amtliche Übersichtskarte (DTK250/ÜK250, BKG);
# 20:1 gehört zur DIN-ISO-5455-Vergrößerungsreihe.
EXTRA_SCALES = {
    (1, 250000): ("2,5 km", "Übersichtskarten"),
    (20, 1): ("0,5 mm", "Feinmechanik"),
}

# The template's 8 shared FAQ items (items 3-10 of the FAQ section),
# replaced per scale below. Extracted verbatim from massstabsrechner/index.html.
FAQ_SHARED_OLD = [
    '<details><summary>Was ist der Unterschied zwischen großem und kleinem Maßstab?</summary><p>Kleine Zahl hinter dem Doppelpunkt, zum Beispiel 1:10.000: Du siehst ein kleines Stück Land, aber ganz genau. Große Zahl, zum Beispiel 1:1.000.000: Du siehst ein riesiges Stück Land, aber nur grob.</p></details>',
    '<details><summary>Welcher Maßstab ist größer, 1:25.000 oder 1:50.000?</summary><p>1:25.000. Das klingt erst mal falsch, 50.000 ist doch die größere Zahl. Aber beim Maßstab gilt: <strong>Je kleiner die Zahl nach dem Doppelpunkt, desto größer der Maßstab</strong> und desto mehr Details siehst du auf der Karte. Auf der Karte mit 1:25.000 ist 1 cm genau 250 m, bei 1:50.000 sind es 500 m.</p></details>',
    '<details><summary>Was bedeutet TK25?</summary><p>TK25 ist eine topografische Karte im Maßstab 1:25.000. TK heißt Topografische Karte, die 25 steht für die Maßstabszahl in Tausend. Auf der TK25 sind 1 km genau 4 cm lang. Die TK50 ist die gleiche Karte im Maßstab 1:50.000.</p></details>',
    '<details><summary>Welcher Maßstab eignet sich zum Wandern?</summary><p>Für Wanderungen nimmst du am besten 1:25.000, da siehst du jeden Weg, jeden Bach und jede Hütte. Für längere Touren reicht auch 1:50.000: Da passt mehr Strecke auf ein Blatt, dafür siehst du weniger Details.</p></details>',
    '<details><summary>Wie rechne ich Flächen im Maßstab um?</summary><p>Eine Fläche wächst mit dem Quadrat der Maßstabszahl. Ein Zimmer ist auf dem Plan 12 cm² groß, bei 1:100 sind das in echt 12 m². Die Rechnung: 12 cm² × 100² = 120.000 cm² = 12 m². Der Flächen-Rechner weiter unten auf dieser Seite macht das für dich.</p></details>',
    '<details><summary>Warum stimmt der Maßstab auf dem Ausdruck nicht?</summary><p>Weil der Drucker das Blatt fast immer ein bisschen kleiner druckt, damit es auf die Seite passt. Stell im Druckfenster statt „An Seite anpassen“ lieber „Tatsächliche Größe“ oder 100 % ein, dann stimmt der Maßstab wieder.</p></details>',
    '<details><summary>Stimmt die Länge bei kurvigen Wegen?</summary><p>Ja, wenn du in kleinen Stücken misst: Leg das Lineal an jedes gerade Stück der Kurve und zähl die Stücke zusammen. Oder nimm einen Faden, leg ihn auf die Kurve und miss den Faden danach mit dem Lineal.</p></details>',
    '<details><summary>Kann ein Maßstab auch größer als 1 sein?</summary><p>Ja, dann wird vergrößert statt verkleinert. 2:1 heißt: Das Bild ist doppelt so groß wie das Original. Das brauchst du zum Beispiel, wenn du ein winziges Teil unter dem Mikroskop zeichnest. Im Rechner tippst du dafür eine Maßstabszahl kleiner als 1 ein, 0,5 für 2:1.</p></details>',
]

# Per-scale FAQs (Fix 1, 2026-12-08): 8 questions per scale, replacing the
# shared block above. Simple German, questions real users of that scale ask.
# Scales without an entry keep the shared block for now.
FAQ_PER_SCALE = {
    (1, 1): [
        ('Was bedeutet der Maßstab 1:1?', '1:1 heißt Originalgröße, die Zeichnung ist genauso groß wie das echte Teil. Nichts wird kleiner und nichts wird größer gerechnet. <strong>1 cm auf der Zeichnung sind genau 1 cm in echt</strong>, du kannst alles direkt mit dem Lineal messen.'),
        ('Wofür brauche ich ein Schnittmuster in 1:1?', 'Zum Nähen: Du legst das Schnittmuster in Originalgröße auf den Stoff und schneidest direkt daran entlang. Jede Naht und jede Markierung sitzt dann genau da, wo sie hingehört. Wäre das Muster kleiner gedruckt, würde das Kleidungsstück nicht passen.'),
        ('Wie drucke ich eine Schablone in Originalgröße aus?', 'Stell im Druckfenster 100 Prozent oder Tatsächliche Größe ein, damit der Drucker nichts verkleinert. Nimm das Papierformat, das zur Schablone passt, und druck erst eine Testseite. Miss danach eine bekannte Länge auf dem Ausdruck nach, sie muss exakt stimmen.'),
        ('Passt ein Teil in 1:1 immer auf ein Blatt Papier?', 'Nein, ein Werkstück von 1,20 m Länge passt nicht auf ein A4-Blatt, auch nicht in 1:1. Dann druckst du die Zeichnung auf mehrere Blätter und klebst sie zusammen. Oder du nimmst ein größeres Blatt, zum Beispiel A3 oder A2.'),
        ('Wie nutze ich eine Schablone aus Holz im Maßstab 1:1?', 'Du druckst die Schablone in Originalgröße aus und legst sie direkt auf das Werkstück. Dann zeichnest du die Linien mit dem Bleistift nach oder bohrst durch die markierten Löcher. So überträgst du die Form eins zu eins, ohne zu messen und ohne zu rechnen.'),
        ('Was ist ein Bohrbild in 1:1?', 'Ein Bohrbild ist eine Vorlage, auf der jedes Loch genau da sitzt, wo es später gebohrt werden soll. Du legst das Blatt auf das Werkstück und markierst die Löcher durch das Papier. So sitzen alle Schrauben später genau an der richtigen Stelle.'),
        ('Was passiert, wenn ich eine 1:1-Zeichnung auf 50 Prozent kopiere?', 'Dann wird aus 1:1 der Maßstab 1:2, alles wird halb so groß. Eine Strecke von 20 cm auf der Vorlage ist auf der Kopie nur noch 10 cm lang. Das Teil passt dann nicht mehr, darum kopiere Vorlagen in 1:1 immer mit 100 Prozent.'),
        ('Wofür baut man ein Modell in 1:1 aus Papier?', 'Um zu sehen, ob ein Gerät oder ein Möbelstück in echt gut in der Hand liegt und an seinen Platz passt. Ein Mockup aus Papier oder Pappe kostet fast nichts und zeigt Fehler, bevor du teures Material schneidest. So merkst du zum Beispiel, ob ein Knopf zu hoch sitzt oder eine Kante stört.'),
    ],
    (1, 2): [
        ('Wie klein wird ein Teil in 1:2?', 'Halb so groß wie in echt. Ein Bauteil von 15 cm ist auf der Zeichnung nur 7,5 cm lang. Du rechnest die echte Länge durch zwei, dann hast du die Länge auf dem Blatt.'),
        ('Wie groß ist ein Schraubenschlüssel von 24 cm auf der Zeichnung 1:2?', '12 cm lang. Bei 1:2 teilst du die echte Länge durch zwei, 24 cm durch zwei sind 12 cm. Auch die Breite wird halbiert: Ein Schlüssel von 6 cm Breite ist auf der Zeichnung nur 3 cm breit.'),
        ('Verwechsle ich 1:2 mit 2:1?', 'Leicht, denn die Zahlen sind gleich, nur die Reihenfolge ist anders. 1:2 macht kleiner, die Zeichnung ist halb so groß wie das Teil. 2:1 macht größer, die Zeichnung ist doppelt so groß wie das Teil. Schau immer zuerst, welche Zahl vorne steht.'),
        ('Wann zeichne ich ein Teil in 1:2 statt in 1:1?', 'Wenn das Teil in Originalgröße nicht mehr aufs Blatt passt. Ein Werkzeug von 40 cm Länge ist in 1:2 nur 20 cm lang und passt gut auf ein A4-Blatt. In 1:1 wäre es 40 cm lang und bräuchte ein viel größeres Blatt.'),
        ('Was hat der Maßstab 1:2 mit Modellautos zu tun?', 'Manche großen Modelle sind halb so groß wie das Original, also 1:2. So ein Modell zeigt jedes Detail und ist trotzdem noch zu tragen. Auch Anschauungsmodelle in der Schule oder im Museum sind oft halb so groß wie das echte Ding.'),
        ('Wie messe ich eine Länge auf einer Zeichnung in 1:2?', 'Nimm ein normales Lineal und verdopple den Wert, den du abliest. Liest du 7,5 cm ab, ist das Teil in echt 15 cm lang. Oder du rechnest gleich in Zentimetern: 1 cm auf der Zeichnung sind 2 cm in echt.'),
        ('Welche Teile zeichnet man typisch in 1:2?', 'Mittelgroße Bauteile wie Werkzeuge, Maschinenteile, Möbelbeschläge und Profile. Auch Konstruktionszeichnungen im Maschinenbau nutzen 1:2, wenn ein Teil zur Hälfte gezeichnet wird. Für ganz kleine Teile nimmt man dagegen eine Vergrößerung, zum Beispiel 2:1.'),
        ('Wie groß ist ein Scharnier von 10 cm auf der Zeichnung 1:2?', '5 cm. Bei 1:2 teilst du die echte Länge durch zwei, 10 cm durch zwei sind 5 cm. Auch die Schraubenlöcher sind dann halb so groß auf dem Blatt, aber ihre echten Maße stehen in der Zeichnung.'),
    ],
    (1, 5): [
        ('Was zeigt ein Werkdetail in 1:5?', 'Ein Werkdetail in 1:5 zeigt ein einzelnes Bauteil so genau, dass man jede Schicht und jede Verbindung sieht. Typisch ist der Anschluss eines Fensters an die Wand, mit Rahmen, Dichtung und Putz. Auf einem gröberen Plan wäre dieses Detail nur ein Strich.'),
        ('Wie breit ist ein Profil von 12 cm in echt auf dem Plan 1:5?', '2,4 cm. Bei 1:5 teilst du die echte Länge durch fünf, 12 cm durch fünf sind 2,4 cm. Umgekehrt rechnest du mal fünf: 2,4 cm auf dem Plan sind 12 cm in echt.'),
        ('Warum zeichnet man einen Fensteranschluss in 1:5 und nicht in 1:10?', 'Weil man in 1:10 die einzelnen Schichten kaum noch lesen kann, eine Dichtung von 1 cm wäre dort nur einen Millimeter dick. In 1:5 ist alles doppelt so groß auf dem Blatt und jede Schicht bleibt sichtbar. Darum ist 1:5 der feinste gängige Detailmaßstab am Bau.'),
        ('Wie hoch ist eine Tür von 2,10 m auf dem Plan 1:5?', '42 cm. Rechne die Tür erst in Zentimeter um, das sind 210 cm, und teile dann durch fünf. Eine Tür von 2,10 m ist auf dem Plan also fast so hoch wie ein A3-Blatt lang ist.'),
        ('Was zeichnet ein Tischler in 1:5?', 'Profile von Türen, Fenstern, Geländern und Einbauten, also alles, was der Schreiner später genau nachbauen muss. Auch Möbel- und Innenausbaudetails zeichnet er in 1:5, damit jede Kante und jede Verbindung stimmt. Der Plan ist dann die Anleitung für die Werkstatt.'),
        ('Passt ein Profil von 1,50 m in 1:5 auf ein A4-Blatt?', 'Nein, auf dem Plan ist es 30 cm lang, und A4 ist nur 29,7 cm lang. Ein Profil von 1 m passt dagegen gut, es ist auf dem Plan nur 20 cm lang. Für lange Profile nimm A3 oder zeichne in 1:10.'),
        ('Wie dick ist eine Dämmschicht von 2 cm auf dem Plan 1:5?', '4 mm. Teile 2 cm durch fünf, das sind 0,4 cm, also 4 mm. Auf dem Plan siehst du die Schicht noch als schmalen Streifen, in 1:10 wäre sie nur 2 mm dick. Darum lohnt sich 1:5, wenn Schichten gezählt werden müssen.'),
        ('Wofür nutzt man 1:5 im Modellbau?', 'Für größere Modelle mit detailgenauen Aufbauten, bei denen jedes Teil stimmen muss. Ein Modell in 1:5 zeigt noch jede Schraube und jede Kante, die man in kleineren Maßstäben nicht mehr sehen würde. Darum bauen Modellbauer große Einzelteile oft erst in 1:5 auf Papier.'),
    ],
    (1, 10): [
        ('Wie groß ist ein Stuhl von 90 cm Höhe auf dem Plan 1:10?', '9 cm. Bei 1:10 teilst du die echte Länge durch zehn, 90 cm durch zehn sind 9 cm. So groß ist der Stuhl auf dem Plan, mit Lehne und Beinen gut zu erkennen.'),
        ('Passt ein Fenster mit Rahmen in 1:10 auf ein A4-Blatt?', 'Ja, ein Ausschnitt von etwa 2 m mal 3 m ist auf dem Plan 20 cm mal 30 cm groß und passt fast genau auf A4. Darum zeichnen Architekten Fenster mit Rahmen und Laibung gerne in 1:10. Alles ist groß genug, um jede Linie zu sehen.'),
        ('Was ist ein Detailplan in 1:10?', 'Ein Detailplan zeigt einen kleinen Ausschnitt vom Haus ganz genau, zum Beispiel einen Türanschlag, einen Fensterrahmen oder den Anschluss einer Treppe an die Wand. Auf dem Grundriss wäre dieser Ausschnitt nur ein Strich. In 1:10 sieht man jede Schraube und jede Fuge.'),
        ('Warum arbeitet ein Schreiner mit dem Maßstab 1:10?', 'Weil er einen Schrank oder einen Tisch erst auf Papier durchdenken kann, bevor er Holz schneidet. In 1:10 ist ein Schrank von 2 m Höhe noch 20 cm groß auf dem Plan, groß genug für jede Schublade und jede Tür. Fehler auf dem Papier kosten nichts, Fehler im Holz schon.'),
        ('Wie lang ist ein Auto von 4,50 m als Modell in 1:10?', '45 cm. Rechne das Auto erst in Zentimeter um, das sind 450 cm, und teile dann durch zehn. Ein Modellauto in 1:10 ist also fast einen halben Meter lang und zeigt jedes Detail der Karosserie.'),
        ('Was ist ein Detailausschnitt auf einem Grundriss?', 'Ein Detailausschnitt ist ein Kreis oder ein Kasten auf dem Grundriss, der sagt: Dieses Stück gibt es noch einmal groß daneben, in 1:10. So bleibt der Grundriss übersichtlich, und das Detail bekommt trotzdem seinen eigenen Plan. Such auf dem Blatt nach der Markierung, sie zeigt dir, wo das Detail liegt.'),
        ('Wie rechne ich Zentimeter auf dem Plan 1:10 in echte Zentimeter um?', 'Nimm die Länge auf dem Plan mal zehn. 3 cm auf dem Plan sind 30 cm in echt, 12 cm auf dem Plan sind 1,20 m in echt. Bei 1:10 musst du nur eine Null anhängen, einfacher geht es kaum.'),
        ('Kann ich ein ganzes Zimmer in 1:10 zeichnen?', 'Auf A4 nicht: Ein Zimmer von 4 m Länge ist auf dem Plan 40 cm lang, und A4 ist nur 29,7 cm lang. Für ein ganzes Zimmer nimm 1:20 oder 1:25, dort passt es aufs Blatt. 1:10 ist der Maßstab für Ausschnitte, nicht für ganze Räume.'),
    ],
    (1, 12): [
        ('Was heißt One-Inch-Scale bei 1:12?', 'One-Inch-Scale heißt auf Deutsch Ein-Zoll-Maßstab. Ein Zoll am Modell ist genau ein Fuß in echt, also 2,54 cm für 30,48 cm. Darum ist 1:12 der klassische Maßstab für Puppenhäuser, weil man dort mit Zoll und Fuß rechnet.'),
        ('Wie groß ist eine Figur von 1,80 m in 1:12?', '15 cm. Stell dir vor, du stellst eine Person neben ein Puppenhaus, die Figur reicht dir etwa bis zum Handgelenk. Darum passen Figuren in 1:12 gut zu Möbeln und Geschirr im gleichen Maßstab.'),
        ('Wie groß ist ein Zimmer von 3 m × 4 m im Puppenhaus?', '25 cm × etwa 33 cm. Ein Zimmer von 3 m Breite wird 25 cm breit, die 4 m lange Seite wird etwa 33 cm lang. Miss vorher nach, ob das Zimmer in dein Puppenhaus passt, denn ein ganzes Haus wird schnell über einen halben Meter breit.'),
        ('Wie lang ist ein Motorradmodell in 1:12?', 'Ein Motorrad von 2,16 m Länge wird 18 cm lang. Das ist groß genug, dass man Speichen, Motor und Auspuff einzeln erkennen kann. Darum bauen Tamiya, Italeri und Hasegawa ihre Motorräder in diesem Maßstab.'),
        ('Passen Möbel in 1:16 oder 1:24 in mein Puppenhaus in 1:12?', 'Nein, sie sind viel zu klein. Ein Stuhl in 1:24 ist nur halb so groß wie ein Stuhl in 1:12, ein Stuhl in 1:16 ist ein Viertel kleiner. Kauf Möbel immer mit der Angabe 1:12, sonst sieht das Zimmer falsch aus.'),
        ('Wie groß ist der Boden eines Zimmers von 12 m² im Puppenhaus?', 'Etwa 833 cm². Längen teilst du einmal durch 12, Flächen aber zweimal, also durch 144. Ein Zimmer von 3 m × 4 m wird 25 cm × etwa 33 cm groß, und das sind zusammen etwa 833 cm².'),
        ('Wie breit wird ein ganzes Puppenhaus in 1:12?', 'Ein Haus von 8 m Breite wird etwa 67 cm breit. Dazu kommen noch Dach und Garten, darum braucht ein Puppenhaus in 1:12 ein eigenes Regal oder einen Tisch. Plane den Platz vorher, denn umbauen ist später schwer.'),
        ('Ist 1:12 oder 1:24 der größere Maßstab?', '1:12 ist größer, denn die Zahl nach dem Doppelpunkt ist kleiner als bei 1:24. Ein Auto von 4,5 m wird in 1:12 etwa 38 cm lang, in 1:24 nur etwa 19 cm. Darum zeigt 1:12 mehr Details, braucht aber auch mehr Platz.'),
    ],
    (1, 16): [
        ('Warum sind ferngesteuerte Panzer meistens in 1:16?', 'Weil in 1:16 noch Motor, Akku und Fernsteuerung in den Panzer passen. Ein Tiger I von 8,45 m wird fast 53 cm lang, da ist genug Platz für die Technik drin. Kleinere Panzer wären zu eng für Motor und Akku.'),
        ('Wie hoch ist eine Figur neben meinem RC-Panzer?', 'Etwa 11,3 cm. Das ist etwas mehr als doppelt so groß wie eine Figur in 1:35. Darum passen Figuren in 1:16 gut neben einen RC-Panzer oder einen Traktor im gleichen Maßstab.'),
        ('Wie lang ist ein Traktor in 1:16?', 'Ein Traktor von 4,48 m Länge wird 28 cm lang. Das ist groß genug, dass man Türen, Räder und sogar die Hydraulik einzeln bauen kann. Darum gibt es in 1:16 auch Bagger und Radlader mit Teilen, die sich wirklich bewegen.'),
        ('Was heißt Three-Quarter-Inch-Scale?', 'Das ist der alte englische Name für 1:16 im Puppenhausbau. Drei Viertel Zoll am Modell sind genau ein Fuß in echt. Der Maßstab kommt aus den 1930er- bis 1950er-Jahren, und Figuren aus dieser Zeit passen zu heutigen RC-Modellen in 1:16.'),
        ('Wie groß ist ein Garagenboden von 4 m × 3 m in 1:16?', '25 cm × 18,75 cm, also etwa 469 cm². Bei einer Fläche teilst du die echte Fläche durch 256, weil 16 × 16 genau 256 ist. So rechnest du aus, wie groß ein Diorama-Boden oder eine Stellfläche werden muss.'),
        ('Ist ein Modell in 1:16 viel größer als eines in 1:35?', 'Ja, mehr als doppelt so groß. Eine Figur von 1,80 m ist in 1:16 etwa 11,3 cm hoch, in 1:35 nur 5,1 cm. Darum stehen 1:16-Modelle oft allein in der Vitrine, während 1:35-Modelle gut in ein Diorama mit mehreren Fahrzeugen passen.'),
        ('Kann ich einen RC-Panzer in 1:16 draußen fahren?', 'Ja, auf festem Boden wie Terrasse, Weg oder kurzem Rasen. Auf weichem Sand oder hohem Gras bleibt er schnell stecken, weil die Ketten klein sind. Fahr zuerst drinnen oder auf glattem Boden, bis du weißt, wie er lenkt.'),
        ('Passen Figuren in 1:12 zu meinem Panzer in 1:16?', 'Nein, sie sind ein Drittel größer und sehen neben dem Panzer falsch aus. Eine Figur von 1,80 m ist in 1:12 schon 15 cm hoch, in 1:16 nur 11,3 cm. Nimm Figuren mit der Angabe 1:16, dann stimmen die Größen.'),
    ],
    (1, 20): [
        ('Warum zeichnet man eine Treppe in 1:20?', 'Eine Treppe ist zu lang für einen Grundriss in 1:50, aber zu kurz für eine eigene große Zeichnung, 1:20 liegt genau dazwischen. Eine Treppe von 3 m Länge ist auf dem Plan 15 cm lang, jede Stufe lässt sich noch einzeln zeichnen. Darum nutzen Architekten 1:20 auch für den Innenausbau, zum Beispiel für eine Küche mit allen Schränken oder ein Bad mit Wanne und Dusche.'),
        ('Wie viele Stufen braucht eine Treppe von 2,89 m Höhe?', 'Zähl die Stufen nach, statt nur die Gesamtlänge zu messen. Bei 17 cm Steigung pro Stufe braucht eine Treppe von 2,89 m Höhe genau 17 Stufen, denn 17 mal 17 cm sind 289 cm. Auf dem Plan ist die Treppe dann 14,45 cm hoch, wenn die Stufenzahl nicht zur Höhe passt, stimmt etwas mit dem Plan nicht.'),
        ('Wie groß ist eine einzelne Stufe auf dem Plan?', 'Eine Stufe von 29 cm Tiefe und 17 cm Höhe ist auf dem Plan etwa 1,5 cm tief und knapp 1 cm hoch. Das ist groß genug, um jede Stufe einzeln zu zeichnen und zu zählen. In 1:50 wäre die gleiche Stufe nur etwa 0,6 cm tief, da sieht man fast nichts mehr.'),
        ('Passt eine Küche in 1:20 auf ein Blatt?', 'Stell dir vor, du planst eine Küche mit einer Wand von 3 m Länge. Auf dem Plan ist die Wand 15 cm lang, ein Schrank von 60 cm Tiefe ist 3 cm tief. So siehst du auf einem A4-Blatt die ganze Küche mit allen Schränken, ohne dass es eng wird.'),
        ('Wie groß ist eine Badewanne in 1:20?', 'Eine Wanne von 170 cm Länge ist auf dem Plan 8,5 cm lang. Eine Dusche von 90 cm mal 90 cm ist 4,5 cm mal 4,5 cm groß. So prüfst du vor dem Kauf, ob Wanne und Dusche wirklich nebeneinander ins Bad passen.'),
        ('Darf ich ein Detail in 1:20 beim Bauamt abgeben?', 'Ja, für Details ist 1:20 üblich, zum Beispiel für eine Treppe oder einen Anschluss, der in 1:100 zu klein wäre. Die Bauzeichnungen selbst wollen die Länder in der Regel mindestens in 1:100. Das Bauamt kann im Einzelfall einen anderen Maßstab verlangen oder zulassen, frag also vorher nach.'),
        ('Wie groß ist ein Bad von 2 m mal 2,5 m auf dem Plan?', 'Das Bad ist in echt 5 m² groß, auf dem Plan ist es 10 cm mal 12,5 cm groß, also 125 cm². Bei 1:20 nimmst du die Planfläche mal 400, denn 20 mal 20 sind 400, und 125 mal 400 sind 50.000 cm², also 5 m².'),
        ('Passt eine Treppe von 4 m Länge auf A4?', 'Ja, eine Treppe von 4 m ist auf dem Plan 20 cm lang und passt auf die kurze Seite von A4, die 21 cm misst. Eine Treppe von 6 m wäre 30 cm lang, sie passt nicht mehr auf A4 und braucht A3. Darum zeichnet man lange Treppen lieber auf A3, dort ist mehr Platz.'),
    ],
    (1, 24): [
        ('Wie lang ist ein Modellauto in 1:24?', 'Ein Auto von 4,5 m Länge wird 18,75 cm lang. Das passt gut in die Hand und auf ein Regalbrett. Darum ist 1:24 der Standardmaßstab für Modellautos, fast alle Bausätze gibt es in dieser Größe.'),
        ('Was ist der Unterschied zwischen 1:24 und 1:25?', 'Fast nichts auf den ersten Blick, aber die Modelle sind nicht gleich lang. Ein Auto von 4,5 m ist in 1:24 genau 18,75 cm lang, in 1:25 nur 18 cm, der Unterschied ist ein Dreiviertel-Zentimeter. Wer beide Maßstäbe in einer Vitrine mischt, sieht den Unterschied sofort, darum kauf Zubehör immer im gleichen Maßstab.'),
        ('Was heißt Half Scale im Puppenhaus?', 'Half Scale heißt halber Maßstab und meint 1:24 im Puppenhaus. Ein halber Zoll am Modell ist genau ein Fuß in echt. Eine Figur von 1,80 m ist dort 7,5 cm groß, also halb so groß wie eine Figur in 1:12.'),
        ('Warum lassen sich bei Modellautos in 1:24 die Türen öffnen?', 'Weil das Modell groß genug ist für bewegliche Teile. Bei 18,75 cm Länge ist Platz für Türen mit Scharnieren, einen Motor unter der Haube und Sitze im Innenraum. In kleineren Maßstäben wie 1:72 wäre das kaum noch zu bauen.'),
        ('Wie groß ist die Stellfläche eines Modellautos in 1:24?', 'Ein Auto von 4,5 m × 1,8 m braucht im Modell 18,75 cm × 7,5 cm, das sind etwa 141 cm². Für eine Fläche teilst du durch 576, weil 24 × 24 genau 576 ist. So rechnest du aus, wie viel Platz eine Sammlung auf dem Regal braucht.'),
        ('Wie viele Modellautos in 1:24 passen auf ein Regalbrett von 60 cm?', 'Drei Autos nebeneinander. Drei Autos von je 18,75 cm sind zusammen 56,25 cm lang, da bleibt noch ein kleiner Rand. Stellst du sie schräg oder hintereinander, passen noch mehr auf das Brett.'),
        ('Passen Puppenhausfiguren in 1:24 ins Modellauto?', 'Ja, wenn beide in 1:24 gebaut sind. Eine Figur von 1,80 m ist 7,5 cm groß und passt auf den Fahrersitz eines Modellautos im gleichen Maßstab. Das geht, weil Puppenhäuser und Modellautos in 1:24 die gleiche Größe benutzen.'),
        ('Ist 1:24 oder 1:18 der größere Maßstab für Modellautos?', '1:18 ist größer. Ein Auto von 4,5 m wird in 1:18 genau 25 cm lang, in 1:24 nur 18,75 cm. Darum kosten 1:18-Modelle oft mehr und brauchen mehr Platz, zeigen aber auch mehr Details.'),
    ],
    (1, 25): [
        ('Warum zeichnet man ein einzelnes Zimmer in 1:25?', 'Ein Zimmer von 4 m mal 3 m ist auf dem Plan 16 cm mal 12 cm groß und passt locker auf ein A4-Blatt. Dabei ist es groß genug, um jedes Bett und jeden Schrank einzuzeichnen. Wer eine Wohnung einrichten will, zeichnet jedes Zimmer in 1:25 und schiebt die Möbel auf dem Papier hin und her, statt sie in echt zu rücken.'),
        ('Passt mein Bett in das Zimmer?', 'Stell dir vor, du planst dein Schlafzimmer und willst wissen, ob das Bett an die Wand passt. Ein Bett von 2 m Länge ist auf dem Plan 8 cm lang, ein Kleiderschrank von 60 cm Tiefe ist nur 2,4 cm tief. Zeichne beides ein und schieb es auf dem Papier hin und her, bis es passt.'),
        ('Wie komme ich bei einem Zimmerplan schnell auf die echten Meter?', 'Bei 1:25 ist 1 cm auf dem Plan genau 25 cm in echt, also ein Viertelmeter. Darum sind 4 cm ein Meter, 8 cm sind zwei Meter und 12 cm sind drei Meter. Willst du einen Raumplan schnell prüfen, zähl einfach die Zentimeter und teil sie durch vier, das Ergebnis ist die Länge in Metern.'),
        ('Wie groß ist ein Sofa von 2,20 m auf dem Plan?', 'Ein Sofa von 2,20 m Länge ist auf dem Plan 8,8 cm lang. Miss das Sofa zu Hause nach, bevor du es bestellst, und zeichne es in den Zimmerplan ein. So siehst du sofort, ob es an die Wand passt oder den Weg zur Tür versperrt.'),
        ('Wie viel Wohnfläche hat mein Schlafzimmer von 5 m mal 4 m?', 'Das Zimmer ist in echt 20 m² groß. Auf dem Plan ist es 20 cm mal 16 cm groß, also 320 cm². Bei 1:25 nimmst du die Planfläche mal 625, denn 25 mal 25 sind 625, und 320 mal 625 sind 200.000 cm², also 20 m².'),
        ('Warum gibt es Modellautos in 1:25?', 'Vor allem in den USA ist 1:25 ein beliebter Maßstab für Modellautos. Ein Auto von 4,5 m Länge wird dort 18 cm lang, groß genug für viele Details. Auf dem Regal sieht so ein Modell fast aus wie ein echtes Auto, nur kleiner.'),
        ('Was mache ich, wenn mein Zimmer nicht auf A4 passt?', 'Ein Zimmer von 8 m mal 5 m ist auf dem Plan 32 cm mal 20 cm groß und passt nicht mehr auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Nimm dann ein A3-Blatt, dort ist Platz für 42 cm in der Länge. Oder zeichne das Zimmer in 1:50, dort ist es nur noch 16 cm mal 10 cm groß.'),
        ('1:25 oder 1:50, womit plane ich meine Möbel besser?', 'Mit 1:25, denn dort ist alles doppelt so groß wie in 1:50. Ein Schrank von 60 cm Tiefe ist in 1:25 schon 2,4 cm tief, in 1:50 nur 1,2 cm. Dafür zeigt 1:50 die ganze Wohnung auf einmal, während 1:25 nur für ein einzelnes Zimmer reicht.'),
    ],
    (1, 35): [
        ('Wie lang ist ein Tiger I in 1:35?', '24,1 cm. Der echte Tiger I ist 8,45 m lang, geteilt durch 35 sind das 24,1 cm. Das Modell passt gut in die Hand und lässt noch Platz für einzelne Kettenglieder und Werkzeug.'),
        ('Wie groß ist eine Soldatenfigur in 1:35?', 'Eine Figur von 1,80 m ist 5,1 cm groß, etwa so hoch wie ein Daumen. Darum ist 1:35 der beliebteste Maßstab für Dioramen, weil Panzer und Figuren zusammen auf eine kleine Grundplatte passen. Stell die Figur neben den Panzer, dann siehst du sofort, ob die Größen stimmen.'),
        ('Warum ist 1:35 der Standard für Militärmodelle?', 'Weil Tamiya in den 1960er-Jahren seine ersten motorisierten Panzer in diesem Maßstab verkauft hat. Seitdem bauen fast alle Hersteller Panzer, Fahrzeuge und Figuren in 1:35, und das Zubehör passt untereinander. Wer heute einen Panzer kauft, findet dazu Figuren, Bäume und Häuser im gleichen Maßstab.'),
        ('Woran erkenne ich, ob eine Figur wirklich 1:35 ist?', 'Miss sie nach: Eine Figur von 1,80 m muss 5,1 cm groß sein. Ist sie nur 2,5 cm groß, gehört sie zu 1:72, und ist sie 7,5 cm groß, ist es 1:24. Ein Zentimeter Unterschied bei der Figur sind in echt schon 35 cm, darum lohnt sich das Nachmessen.'),
        ('Wie groß wird ein Diorama von 2 m × 1,5 m in 1:35?', 'Etwa 5,7 cm × 4,3 cm, also rund 24,5 cm². Bei einer Fläche musst du die Maßstabszahl zweimal nehmen, also durch 1.225 teilen, weil 35 × 35 genau 1.225 ist. So rechnest du aus, wie groß die Grundplatte für dein Diorama werden muss.'),
        ('Wie viel kleiner ist ein Tiger in 1:72 als in 1:35?', 'Etwa halb so groß. In 1:35 ist der Tiger 24,1 cm lang, in 1:72 nur 11,7 cm. Darum nehmen Sammler mit wenig Platz lieber 1:72, während Dioramen-Bauer in 1:35 mehr Details zeigen können.'),
        ('Wie lang ist ein M1 Abrams in 1:35?', '28,1 cm. Der echte Abrams ist 9,83 m lang, geteilt durch 35 sind das 28,1 cm. Das Modell ist fast 30 cm lang, darum braucht es ein eigenes Regalbrett oder einen Platz im Diorama.'),
        ('Passen Figuren und Zubehör von verschiedenen Herstellern in 1:35 zusammen?', 'Meistens ja, weil 1:35 der Standard für Militärmodelle ist. Figuren, Werkzeug, Tarnnetze und Gebäude von verschiedenen Herstellern haben die gleiche Größe. Miss trotzdem kurz nach, denn manche älteren Bausätze sind ein paar Millimeter größer oder kleiner.'),
    ],
    (1, 50): [
        ('Warum liegt fast jedem Mietvertrag ein Grundriss in 1:50 bei?', 'Eine Wohnung von 10 m mal 8 m ist auf dem Plan 20 cm mal 16 cm groß und passt damit genau auf ein A4-Blatt. Man sieht auf einen Blick, wo die Küche ist, wie groß das Bad ist und ob das Sofa an die Wand passt. Darum ist 1:50 der Standardmaßstab für Wohnungsgrundrisse in Deutschland und in fast ganz Europa.'),
        ('Was liest der Fliesenleger aus dem 1:50-Plan ab?', 'Der 1:50-Plan ist der Werkplan für die Handwerker, dort stehen alle Maße für den Bau. Der Fliesenleger sieht, wie groß das Bad ist und wie viele Fliesen er braucht, der Schreiner sieht, wo der Einbauschrank hinkommt. Für den Bauantrag selbst will das Bauamt in der Regel 1:100, der Werkplan kommt erst danach.'),
        ('Wie groß sind Sofa und Tür auf dem Plan?', 'Ein Sofa von 2,20 m ist auf dem Plan 4,4 cm lang, eine Tür von 90 cm Breite nur 1,8 cm. Wer Möbel kaufen will, misst sie zu Hause nach und zeichnet sie in den Grundriss ein, bevor er sie bestellt. So gibt es später keine Überraschung, wenn das Sofa nicht durch die Tür passt.'),
        ('Warum zeigt 1:50 mehr Details als 1:100?', 'Weil 1:50 größer abbildet als 1:100. Bei 1:50 ist 1 cm auf dem Plan 50 cm in echt, bei 1:100 ist es 1 m. Darum zeigt 1:50 mehr Details, aber weniger vom Haus auf einmal.'),
        ('Wie viel Quadratmeter hat ein Wohnzimmer von 5 m mal 4 m?', 'Das Wohnzimmer ist in echt 20 m² groß. Auf dem Plan ist es 10 cm mal 8 cm groß, also 80 cm². Bei 1:50 nimmst du die Planfläche mal 2.500, denn 50 mal 50 sind 2.500, und 80 mal 2.500 sind 200.000 cm², also 20 m².'),
        ('Warum ist die Tür auf dem alten 1:50-Plan nur 1,6 cm breit?', 'Der alte Plan wurde beim Kopieren verkleinert, dann stimmt der Maßstab nicht mehr. Eine Tür von 90 cm müsste auf dem Plan 1,8 cm breit sein, 1,6 cm sind zu wenig. Verlass dich in dem Fall auf die Maßangaben, die auf dem Plan stehen, nicht auf dein Lineal.'),
        ('Warum passt eine 15 m breite Wohnung nicht auf A4?', 'Nein, eine Wohnung von 15 m Breite ist auf dem Plan 30 cm breit und passt nicht auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Nimm ein A3-Blatt oder zeichne die Wohnung in 1:100, dort ist sie nur noch 15 cm breit. Auf A3 passt sie locker, denn A3 misst 29,7 cm mal 42 cm.'),
        ('Wie dick ist eine Wand auf dem 1:50-Plan?', 'Eine Außenwand von 36,5 cm ist auf dem Plan etwa 0,7 cm dick, also rund 7 mm. Eine Innenwand von 11,5 cm ist nur etwa 0,2 cm dick, also rund 2 mm. Darum zeichnet man Wände in 1:50 oft dicker als sie im Maßstab wären, sonst sieht man sie kaum.'),
    ],
    (1, 72): [
        ('Wie groß ist eine Spitfire in 1:72?', '12,7 cm lang und 15,6 cm Spannweite. Die echte Spitfire ist 9,12 m lang und hat 11,23 m Spannweite, geteilt durch 72 sind das 12,7 cm und 15,6 cm. Das Modell ist etwa eine Handbreit groß und passt in jede Vitrine.'),
        ('Wie groß ist ein Pilot in 1:72?', 'Nur 2,5 cm. Eine Person von 1,80 m wird in 1:72 gerade einmal 2,5 cm groß, kleiner als ein Daumennagel. Darum haben viele Flugzeugmodelle gar keine Figuren dabei, sie wären kaum zu sehen.'),
        ('Warum ist 1:72 der häufigste Maßstab für Flugzeugmodelle?', 'Weil auch große Flugzeuge noch handlich bleiben. Eine B-17 wird 31,7 cm lang und hat 44 cm Spannweite, das passt noch in eine Vitrine. Wer viele Flugzeuge sammelt, nimmt 1:72, weil Jäger und Bomber im gleichen Maßstab nebeneinander stehen können.'),
        ('Woran erkenne ich, ob ein Flugzeug wirklich 1:72 ist?', 'Miss die Spannweite, nicht die Länge. Eine Spitfire mit 15,6 cm Spannweite ist in 1:72 gebaut, misst du nur 7,8 cm, ist es 1:144, und misst du 23,4 cm, ist es 1:48. Die Spannweite steht selten auf der Packung, darum lohnt sich das Nachmessen.'),
        ('Wie groß ist eine B-17 Flying Fortress in 1:72?', '31,7 cm lang und 44 cm Spannweite. Die echte B-17 ist 22,8 m lang und hat 31,6 m Spannweite, geteilt durch 72 sind das 31,7 cm und 44 cm. Das Modell braucht ein breites Regalbrett, denn die Flügel sind fast einen halben Meter breit.'),
        ('Wie groß ist ein Hangar von 20 m × 10 m in 1:72?', 'Etwa 27,8 cm × 13,9 cm, also rund 386 cm². Bei einer Fläche teilst du durch 5.184, weil 72 × 72 genau 5.184 ist. So rechnest du aus, wie groß ein Diorama mit Hangar und Flugzeugen werden muss.'),
        ('Ist 1:72 oder 1:48 der größere Flugzeugmaßstab?', '1:48 ist größer. Eine Spitfire hat in 1:48 schon 23,4 cm Spannweite, in 1:72 nur 15,6 cm. Darum zeigen 1:48-Modelle mehr Details im Cockpit, brauchen aber auch mehr Platz in der Vitrine.'),
        ('Wie lang ist eine F-15 in 1:72?', 'Etwa 27 cm. Die echte F-15 ist rund 19,4 m lang, geteilt durch 72 sind das etwa 27 cm. Moderne Jets sind länger als die Spitfire aus dem Zweiten Weltkrieg, darum brauchen sie auch im Modell mehr Platz.'),
    ],
    (1, 75): [
        ('Für welche Wohnungen lohnt sich der Zwischenmaßstab 1:75?', '1:75 ist der Zwischenmaßstab zwischen 1:50 und 1:100. Man nimmt ihn, wenn ein Plan in 1:50 nicht mehr aufs Blatt passt und 1:100 zu wenig Details zeigt. Typisch ist er für Grundrisse und Innenausbaupläne größerer Wohnungen.'),
        ('Wie merke ich mir die Faustregel für 1:75?', 'Bei 1:75 sind 4 cm auf dem Plan genau 3 m in echt, das ist die Faustregel für diesen Maßstab. 8 cm sind 6 m, 12 cm sind 9 m und 20 cm sind 15 m. Willst du eine Länge schnell prüfen, zähl die Zentimeter und nimm drei Viertel davon als Meter.'),
        ('Was ist ein Dreikantmaßstab und wozu brauche ich ihn?', 'Ein Dreikantmaßstab ist das dreieckige Lineal der Architekten, auf jeder Kante steht ein anderer Maßstab. Viele Dreikantmaßstäbe haben eine eigene 1:75-Kante, dreh das Lineal einfach, bis du die 75 siehst. Dann liest du die echten Meter direkt ab und musst gar nicht rechnen.'),
        ('Steht 1:75 in einer Norm?', 'Nein, 1:75 steht nicht in der Norm DIN ISO 5455, es ist ein Maßstab aus der Praxis. Für Bauzeichnungen gilt in der Regel mindestens 1:100, frag beim Bauamt nach, wenn du einen Plan in 1:75 abgeben willst. Für deine eigene Planung oder eine Präsentation ist 1:75 trotzdem oft die beste Wahl.'),
        ('Was ist der Unterschied zwischen 1:75 und 1:76,2?', '1:76,2 ist die britische Nenngröße OO für Modelleisenbahnen, 1:75 ist ein Architekturmaßstab. Der Unterschied ist nur etwa 1,5 Prozent, Bauteile sehen daneben passend aus. Maßlich stimmen sie aber nicht, beim Modellbau zählt der kleine Unterschied.'),
        ('Wie groß ist ein großes Zimmer von 7,50 m mal 6 m auf dem Plan?', 'Das Zimmer ist auf dem Plan 10 cm mal 8 cm groß. In 1:50 wäre es 15 cm mal 12 cm groß und in 1:100 nur 7,5 cm mal 6 cm. Darum ist 1:75 der Kompromiss, wenn 1:50 zu groß und 1:100 zu klein ist.'),
        ('Wie viel Wohnfläche hat ein großes Wohnzimmer von 7,50 m mal 6 m?', 'Das Zimmer ist in echt 45 m² groß. Auf dem Plan ist es 10 cm mal 8 cm groß, also 80 cm². Bei 1:75 nimmst du die Planfläche mal 5.625, denn 75 mal 75 sind 5.625, und 80 mal 5.625 sind 450.000 cm², also 45 m².'),
        ('Warum braucht eine 24 m breite Wohnung ein A3-Blatt?', 'Nein, eine Wohnung von 24 m Breite ist auf dem Plan 32 cm breit und passt nicht auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Auf A3 passt sie, denn A3 misst 29,7 cm mal 42 cm. Darum zeichnet man große Wohnungen in 1:75 lieber gleich auf A3.'),
    ],
    (1, 87): [
        ('Wie weit stehen die Schienen bei H0 auseinander?', '16,5 mm. Die echte Eisenbahn fährt auf 1.435 mm Spurweite, und 1.435 geteilt durch 87 sind 16,5 mm. Darum passen H0-Gleise nicht zu N-Gleisen mit 9 mm oder Z-Gleisen mit 6,5 mm.'),
        ('Was heißt H0?', 'H0 heißt Halb-Null. Die Modelle sind halb so groß wie die alte Spur 0, darum hat man sie H0 genannt. H0 ist heute die beliebteste Modelleisenbahn der Welt, fast jeder Hersteller baut Fahrzeuge, Gleise und Häuser in diesem Maßstab.'),
        ('Wie lang ist eine BR 103 in H0?', 'Rund 23 cm. Die echte Lok ist etwa 20,2 m lang, geteilt durch 87 sind das rund 23 cm. Die Lok ist groß genug für Details wie Stromabnehmer und Lüfter, aber klein genug für eine Anlage im Wohnzimmer.'),
        ('Was ist der Unterschied zwischen H0 und britischer Spur 00?', 'Beide fahren auf 16,5-mm-Gleisen, aber die Modelle sind nicht gleich groß. Spur 00 ist 1:76 und damit etwas größer als H0 in 1:87. Ein Wagen von 12 m Länge ist in 00 etwa 15,7 cm lang, in H0 nur 13,8 cm, fast zwei Zentimeter Unterschied.'),
        ('Wie lang ist ein Reisezug mit fünf Wagen in H0?', 'Etwa 1,75 m. Ein Wagen von 26,4 m wird 30,3 cm lang, fünf Wagen sind zusammen etwa 1,52 m, dazu kommt die Lok mit rund 23 cm. Darum braucht ein ganzer Zug in H0 schon ein langes Regalbrett oder eine eigene Anlage.'),
        ('Wie groß ist ein Haus von 8,7 m in H0?', '10 cm hoch. Ein Haus von 8,7 m Höhe wird in H0 genau 10 cm hoch, das passt gut neben einen Zug. Darum gibt es in H0 ganze Dörfer mit Häusern, Bahnhof und Kirche für die Anlage.'),
        ('Wie groß ist ein Bahnhofsvorplatz von 10 m × 5 m in H0?', 'Etwa 11,5 cm × 5,7 cm, also rund 66 cm². Bei einer Fläche teilst du durch 7.569, weil 87 × 87 genau 7.569 ist. So rechnest du aus, wie viel Platz ein Bahnhof auf deiner Anlage braucht.'),
        ('Kann ich britische 00-Wagen auf meiner H0-Anlage fahren?', 'Ja, sie fahren auf den gleichen 16,5-mm-Gleisen. Die Wagen sind nur etwas größer, weil 00 in 1:76 gebaut ist und H0 in 1:87. Neben H0-Wagen sehen sie ein Stück größer aus, aber auf der Strecke fällt das kaum auf.'),
    ],
    (1, 100): [
        ('Warum will das Bauamt den Grundriss in 1:100?', 'Die Bauvorlagenverordnungen der Länder verlangen für Bauzeichnungen in der Regel mindestens 1:100 und für den Lageplan mindestens 1:500. In 1:100 passt ein ganzes Geschoss mit allen Räumen lesbar auf ein Blatt, und das Bauamt kann damit arbeiten, ohne dass der Plan riesig wird.'),
        ('Wie groß ist ein Zimmer von 4 m × 5 m auf dem Plan?', '4 cm × 5 cm. Bei 1:100 ist 1 cm auf dem Plan genau 1 m in echt, du musst nur die Einheit wechseln. Ein Zimmer von 20 m² ist auf dem Plan also 20 cm² groß.'),
        ('Was mache ich, wenn das Haus nicht auf ein A4-Blatt passt?', 'Ein Haus von 12 m × 10 m ist auf dem Plan 12 cm × 10 cm groß und passt locker auf A4. Wird das Haus breiter als 21 m, passt es nicht mehr auf die kurze Seite von A4, dann nimm A3 oder zeichne in 1:200.'),
        ('Darf ich den Grundriss auch in 1:50 abgeben?', 'Frag beim Bauamt nach, in der Regel will es 1:100. 1:50 ist der Werkplan für die Handwerker, dort stehen alle Maße für den Bau. Das Bauamt kann im Einzelfall einen anderen Maßstab verlangen oder zulassen, aber verlass dich nicht darauf.'),
        ('Wie rechne ich die Wohnfläche aus einem 1:100-Plan aus?', 'Bei 1:100 ist 1 cm² auf dem Plan genau 1 m² in echt. Miss das Zimmer auf dem Plan, zum Beispiel 4 cm × 5 cm, das sind 20 cm², also 20 m² in echt. Für die genaue Wohnfläche zählen aber die Maßzahlen auf dem Plan, nicht dein Lineal.'),
        ('Warum stimmt der Maßstab auf dem Ausdruck nicht?', 'Weil fast jeder Drucker das Blatt ein bisschen verkleinert, damit alles auf die Seite passt. Stell im Druckfenster statt „An Seite anpassen“ lieber „Tatsächliche Größe“ oder 100 % ein. Prüf danach: Eine Wand von 5 m muss auf dem Plan genau 5 cm lang sein.'),
        ('Was bedeutet die Maßkette auf dem Grundriss?', 'Die Maßkette ist die Reihe von Zahlen an den Wänden, sie sagt dir die echte Länge, ohne dass du messen musst. Sie gilt immer, auch wenn der Plan beim Kopieren etwas größer oder kleiner geworden ist. Wenn Maßkette und Lineal sich widersprechen, glaub der Maßkette.'),
        ('1:100 oder 1:50, welcher Maßstab ist größer?', '1:50 ist größer, denn <strong>je kleiner die Zahl nach dem Doppelpunkt, desto größer der Maßstab</strong>. Bei 1:50 ist 1 cm auf dem Plan 50 cm in echt, bei 1:100 ist es 1 m. Darum zeigt 1:50 mehr Details, aber weniger vom Haus auf einmal.'),
    ],
    (1, 150): [
        ('Für welche Gebäude lohnt sich der Zwischenmaßstab 1:150?', '1:150 ist der Zwischenmaßstab zwischen 1:100 und 1:200. Man nimmt ihn, wenn ein Plan in 1:100 nicht mehr aufs Blatt passt und 1:200 zu grob wäre. Typisch ist er für große Geschossgrundrisse, Hallen und Gewerbepläne.'),
        ('Wie lang ist eine Halle von 60 m auf dem Plan?', 'Eine Halle von 60 m Länge ist auf dem Plan 40 cm lang. Sie passt auf A3, denn die lange Seite von A3 misst 42 cm. Eine Halle von 30 m Breite ist auf dem Plan 20 cm breit und passt damit locker auf die kurze Seite von A3.'),
        ('Wie komme ich bei einer Halle schnell von Zentimetern auf Meter?', 'Bei 1:150 sind 2 cm auf dem Plan genau 3 m in echt. Nimm die Zentimeter auf dem Plan mal 1,5, das Ergebnis sind die echten Meter. Eine Halle, die auf dem Plan 40 cm lang ist, ist in echt 60 m lang.'),
        ('Warum ist der Fluchtplan oft in 1:150 gezeichnet?', 'Ein Fluchtplan muss das ganze Geschoss mit allen Wegen und Ausgängen auf einem Blatt zeigen. In 1:100 passt ein großes Geschoss oft nicht mehr aufs Blatt, in 1:200 sind die Türen und Pfeile zu klein. Je nach Gebäudegröße liegt der Maßstab bei Fluchtplänen zwischen 1:100 und 1:350, 1:150 ist ein guter Mittelwert.'),
        ('Warum steht 1:150 in keiner Norm und wird trotzdem benutzt?', '1:150 steht nicht in der Norm DIN ISO 5455, es ist ein Maßstab aus der Praxis. Man nimmt ihn, wenn 1:100 zu groß und 1:200 zu grob ist. Für den Bauantrag frag beim Bauamt nach, es kann im Einzelfall einen anderen Maßstab verlangen oder zulassen.'),
        ('Wie viel Quadratmeter hat eine Halle von 60 m mal 30 m?', 'Die Halle ist in echt 1.800 m² groß. Auf dem Plan ist sie 40 cm mal 20 cm groß, also 800 cm². Bei 1:150 nimmst du die Planfläche mal 22.500, denn 150 mal 150 sind 22.500, und 800 mal 22.500 sind 18.000.000 cm², also 1.800 m².'),
        ('Passt ein Schulgeschoss von 45 m mal 18 m auf A4?', 'Nein, das Geschoss ist auf dem Plan 30 cm mal 12 cm groß und passt nicht auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Es fehlen nur 3 mm, trotzdem brauchst du A3 oder einen kleineren Maßstab. Auf A3 ist noch viel Platz, denn A3 misst 29,7 cm mal 42 cm.'),
        ('1:150 oder 1:200, womit plane ich eine Halle besser?', 'Mit 1:150, denn dort ist alles größer und besser zu lesen. Eine Tür von 1 m Breite ist in 1:150 etwa 0,7 cm breit, in 1:200 nur 0,5 cm. Dafür passt in 1:200 mehr vom Gebäude auf ein Blatt, wenn die Halle sehr lang ist.'),
    ],
    (1, 160): [
        ('Welche Spurweite hat Spur N?', '9 mm. Das N steht für neun, so groß ist der Abstand zwischen den beiden Schienen. Eine Lok fährt also auf Gleisen, die nicht einmal einen Zentimeter auseinanderliegen.'),
        ('Wie lang ist ein Reisezug in Spur N?', 'Ein Reisezugwagen von 26,4 m ist im Modell 16,5 cm lang. Eine Lok dazu ist etwa 12,6 cm lang, fünf Wagen und eine Lok sind zusammen fast einen Meter lang. Darum passt in Spur N ein ganzer Zug auf ein Regalbrett.'),
        ('Passt eine Spur-N-Anlage auf ein Regal?', 'Ja. Ein Brett von 120 cm × 60 cm reicht für eine kleine Anlage mit einer ovalen Strecke. Die engsten Kurven brauchen etwa 19 cm Radius, darum bleibt in der Mitte noch Platz für einen Bahnhof oder ein paar Häuser.'),
        ('Was ist der Unterschied zwischen deutscher und britischer Spur N?', 'Beide fahren auf 9-mm-Gleisen, aber die Modelle sind nicht gleich groß. Die deutsche Spur N ist 1:160, die britische ist 1:148. Ein Wagen von 12 m Länge ist in 1:160 etwa 7,5 cm lang, in 1:148 aber etwa 8,1 cm, darum sehen britische Wagen neben deutschen immer ein Stück größer aus.'),
        ('Kann ich H0-Häuser auf meiner Spur-N-Anlage benutzen?', 'Lieber nicht. H0 ist 1:87, also fast doppelt so groß wie Spur N. Ein Haus von 8,7 m ist in H0 10 cm groß, in Spur N nur etwa 5,4 cm. Ein H0-Haus neben einem Spur-N-Zug sieht aus wie ein Riese neben einer Spielzeugeisenbahn.'),
        ('Wie groß ist eine Fläche in Spur N?', 'Bei einer Fläche musst du die Maßstabszahl zweimal nehmen. Ein Bahnhofsvorplatz von 10 m × 5 m, also 50 m², ist im Modell nur 6,25 cm × etwa 3,1 cm groß, das sind etwa 19,5 cm². Merk dir: Bei 1:160 teilst du die echte Fläche durch 25.600.'),
        ('Warum entgleisen leichte Wagen in Spur N so leicht?', 'Die Wagen sind klein und leicht, darum verzeiht Spur N keine schmutzigen Gleise und keine krummen Schienen. Wisch die Gleise sauber und prüf, ob alle Räder richtig auf den Schienen stehen. Ein Wagen, der immer an der gleichen Stelle entgleist, hat fast immer dort sein Problem.'),
        ('Spur N oder Spur Z, was passt besser auf wenig Platz?', 'Spur Z ist mit 1:220 noch einmal kleiner und braucht noch weniger Platz, aber die Auswahl ist kleiner und fast alles kommt von einem Hersteller. Spur N ist etwas größer, dafür gibt es viel mehr Züge, Gleise und Häuser. Wenn du wenig Platz hast und trotzdem lange Züge fahren willst, ist Spur N der bessere Kompromiss.'),
    ],
    (1, 200): [
        ('Warum zeichnet der Architekt den ersten Entwurf in 1:200?', 'Der Vorentwurf in 1:200 ist die erste grobe Zeichnung, wenn ein Haus noch nicht fest geplant ist. Man sieht das ganze Haus mit Garten und Zufahrt auf einmal, ohne sich in Details zu verlieren. Erst danach arbeitet man die Details in 1:100 oder 1:50 aus.'),
        ('Wie groß wirkt ein Einfamilienhausgrundstück auf dem Vorentwurf?', 'Nimm ein typisches Grundstück von 20 m mal 15 m. Auf dem Plan ist es 10 cm mal 7,5 cm groß und passt locker auf ein A4-Blatt. Man sieht das ganze Grundstück mit Haus, Garten und Zufahrt auf einmal. Ein Haus von 12 m Länge ist auf dem Plan 6 cm lang, ein Garten von 10 m Tiefe nur 5 cm.'),
        ('Wie breit zeichne ich die Zufahrt ein?', 'Stell dir vor, du planst die Einfahrt zu deinem Haus. Eine Zufahrt von 3 m Breite ist auf dem Plan 1,5 cm breit, eine Zufahrt von 6 m Länge ist 3 cm lang. So siehst du sofort, ob ein Auto bequem um die Kurve kommt oder ob die Einfahrt zu eng ist.'),
        ('Reicht ein Lageplan in 1:200 für den Bauantrag?', 'Nein, für den Lageplan gilt in der Regel mindestens 1:500, 1:200 ist zu groß dafür. Der Lageplan muss das Grundstück mit der Umgebung zeigen, nicht nur das Haus allein. Der Entwurf in 1:200 ist für die Planung da, der Lageplan für den Bauantrag kommt in 1:500 oder 1:1000.'),
        ('Wie groß ist das Baugrundstück für ein Einfamilienhaus in echt?', 'Das Grundstück ist in echt 300 m² groß. Auf dem Plan ist es 10 cm mal 7,5 cm groß, also 75 cm². Bei 1:200 nimmst du die Planfläche mal 40.000, denn 200 mal 200 sind 40.000, und 75 mal 40.000 sind 3.000.000 cm², also 300 m².'),
        ('Wie wird aus einem 1:100-Plan ein 1:200-Plan?', 'Druck den 1:100-Plan mit 50 Prozent, dann ist alles halb so groß und der Maßstab ist 1:200. Eine Wand von 5 m, die in 1:100 noch 5 cm lang war, ist dann nur noch 2,5 cm lang. Prüf nach dem Drucken mit dem Lineal, ob eine bekannte Länge wirklich stimmt.'),
        ('Was zeigt ein A3-Blatt vom Vorentwurf in echt?', 'Ein A3-Blatt misst 29,7 cm mal 42 cm, in 1:200 sind das 59,4 m mal 84 m in echt. Ein Grundstück von 60 m Länge passt also der Länge nach gerade nicht mehr auf A3, es fehlen 0,6 m. Nimm dann ein größeres Blatt oder zeichne in 1:250, dort ist das Grundstück nur noch 24 cm lang.'),
        ('Wie prüfe ich eine Länge auf dem Vorentwurf ohne Taschenrechner?', 'Bei 1:200 ist 1 cm auf dem Plan genau 2 m in echt. Darum sind 5 cm schon 10 m und 25 cm sind 50 m. Willst du eine Länge schnell prüfen, nimm die Zentimeter auf dem Plan mal zwei, das Ergebnis sind die echten Meter.'),
    ],
    (1, 220): [
        ('Wie breit ist das Gleis bei Spur Z?', '6,5 mm, nicht einmal einen Zentimeter. Nimm die echte Spurweite von 1.435 mm und teil sie durch 220, dann landest du bei etwa 6,5 mm. Darum sind Spur-Z-Gleise die schmalsten, die es als Serienmodell gibt.'),
        ('Was ist die kleinste Modelleisenbahn der Welt?', 'Die Spur Z in 1:220. Märklin hat sie im Jahr 1972 eingeführt, und sie ist bis heute die kleinste serienmäßige Modelleisenbahn. Eine Lok ist nur etwa 9 cm lang, da passt eine ganze Anlage in einen Koffer.'),
        ('Wie lang ist eine Lok in Spur Z?', 'Etwa 9,2 cm. Eine Lok von rund 20 m Länge wird in 1:220 etwa 9,2 cm lang. Die Lok ist kleiner als dein Zeigefinger, darum braucht man ruhige Hände und eine Lupe zum Arbeiten.'),
        ('Passt eine Spur-Z-Anlage in einen Koffer?', 'Ja, das ist der große Vorteil von Spur Z. Weil die Züge so klein sind, passt eine ovale Strecke mit Bahnhof in einen Koffer oder auf ein Tablett. Wer sehr wenig Platz hat, kann mit Spur Z trotzdem eine ganze Anlage bauen.'),
        ('Wie lang ist ein Zug mit fünf Wagen in Spur Z?', 'Etwa 69 cm. Ein Wagen von 26,4 m wird 12 cm lang, fünf Wagen sind zusammen 60 cm, dazu kommt die Lok mit etwa 9 cm. Darum passt in Spur Z ein langer Zug auf ein Regalbrett, das in H0 schon zu kurz wäre.'),
        ('Wie groß ist ein Haus von 22 m × 11 m in Spur Z?', '10 cm × 5 cm, also 50 cm². Bei einer Fläche teilst du durch 48.400, weil 220 × 220 genau 48.400 ist. Ein Haus von 22 m Länge wird im Modell nur 10 cm lang, das passt in eine Hand.'),
        ('Warum ist Spur Z kleiner als Spur N, obwohl Z der letzte Buchstabe ist?', 'Weil die Buchstaben bei der Modelleisenbahn keine Reihenfolge nach Größe haben. Spur N ist 1:160, Spur Z ist 1:220 und damit noch einmal kleiner. Merk dir einfach die Zahlen: N heißt 160, Z heißt 220, und 220 ist die kleinere Spur.'),
        ('Warum entgleisen Züge in Spur Z so leicht?', 'Weil die Züge winzig und leicht sind und die Kontaktfläche auf den Schienen sehr klein ist. Schmutzige Gleise stören hier viel mehr als bei größeren Spuren, darum wisch die Gleise oft sauber. Eine Lupe hilft beim Aufsetzen der Wagen und beim Suchen von Fehlern.'),
    ],
    (1, 250): [
        ('Für welche Grundstücke ist 1:250 der richtige Lageplanmaßstab?', '1:250 ist der Maßstab für Grundstücke, die etwas größer sind als der Durchschnitt. Man nimmt ihn, wenn 1:200 schon zu groß und 1:500 schon zu klein wäre. Darum nutzen Vermesser und Architekten 1:250 für Lagepläne von größeren Grundstücken.'),
        ('Wie groß wirkt ein Kaufgrundstück auf dem Lageplan?', 'Nimm ein Grundstück von 25 m mal 20 m. Auf dem Plan ist es 10 cm mal 8 cm groß. Ein Haus von 15 m Länge ist auf dem Plan 6 cm lang, ein Weg von 5 m Breite nur 2 cm. Der Maßstab steht immer unten auf dem Blatt, schau dort zuerst nach, bevor du misst.'),
        ('Warum verwechselt man 1:250 so leicht mit 1:200?', 'Die beiden Maßstäbe liegen nah beieinander und die Pläne sehen fast gleich aus. Doch 10 cm auf dem Plan sind bei 1:250 genau 25 m in echt, bei 1:200 nur 20 m. Wenn du zwei Pläne vergleichst, schau zuerst auf den Maßstab, ein Haus, das auf beiden Plänen gleich groß aussieht, ist in echt fünf Meter länger oder kürzer.'),
        ('Wie groß ist das Kaufgrundstück vom Lageplan in echt?', 'Das Grundstück ist in echt 500 m² groß. Auf dem Plan ist es 10 cm mal 8 cm groß, also 80 cm². Bei 1:250 nimmst du die Planfläche mal 62.500, denn 250 mal 250 sind 62.500, und 80 mal 62.500 sind 5.000.000 cm², also 500 m².'),
        ('Passt ein Grundstück von 75 m Länge auf A4?', 'Nein, ein Grundstück von 75 m Länge ist auf dem Plan 30 cm lang und passt nicht auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Ein Grundstück von 50 m mal 40 m ist dagegen nur 20 cm mal 16 cm groß und passt locker auf A4. Für lange Grundstücke nimm A3 oder zeichne in 1:500.'),
        ('Was mache ich, wenn auf dem Lageplan kein Maßstab steht?', 'Miss nie einfach los, wenn der Maßstab fehlt, du rechnest sonst mit der falschen Zahl. Frag den Vermesser oder den Architekten, der den Plan gezeichnet hat, nach dem Maßstab. Oder such eine Maßzahl auf dem Plan, eine bekannte Länge verrät dir den Maßstab, wenn du sie mit dem Lineal vergleichst.'),
        ('1:250 oder 1:500, womit kaufe ich ein Grundstück besser?', 'Mit 1:250, denn dort siehst du mehr Details vom Grundstück. Ein Haus von 15 m Länge ist in 1:250 schon 6 cm lang, in 1:500 nur 3 cm. Dafür zeigt 1:500 mehr von der Umgebung, zum Beispiel die Nachbargrundstücke und die Straße dahinter.'),
        ('Wie schätze ich eine Grundstückslänge auf dem Lageplan im Kopf ab?', 'Bei 1:250 ist 1 cm auf dem Plan genau 2,5 m in echt. Darum sind 4 cm schon 10 m und 20 cm sind 50 m. Willst du eine Länge schnell prüfen, nimm die Zentimeter auf dem Plan mal 2,5, das Ergebnis sind die echten Meter.'),
    ],
    (1, 300): [
        ('Warum spielt man Wargaming in 1:300?', '1:300 gilt als 6-mm-Maßstab und ist der beliebteste Micro-Maßstab für große Landschlachten auf dem Spieltisch. Eine Person von 1,80 m ist in 1:300 genau 6 mm hoch, daher der Name. So passen ganze Armeen mit vielen Figuren auf einen Tisch, ohne dass es eng wird.'),
        ('Wie groß ist ein Gebäudemodell in 1:300?', 'Ein Gebäude von 90 m Länge ist im Modell 30 cm lang. Eine Gebäudekante von 21 m ist auf dem Plan 7 cm lang. Darum nimmt man 1:300 für Gebäudemodelle und für Details in Stadtmodellen, wenn ein ganzes Viertel auf den Tisch soll.'),
        ('Wie viel echtes Gelände passt auf meinen Spieltisch?', 'Ein Tisch von 120 cm mal 80 cm zeigt in 1:300 ein Gelände von 360 m mal 240 m. Das reicht für eine ganze Schlacht mit Hügeln, Wäldern und einem Dorf. Miss deinen Tisch vorher aus, damit du weißt, wie groß dein Schlachtfeld in echt wäre.'),
        ('Passen Figuren aus einem anderen Maßstab zu 1:300?', 'Nein, Figuren in anderen Größen passen nicht dazu und sehen falsch aus. Eine Person von 1,80 m ist in 1:200 schon 9 mm hoch, in 1:300 nur 6 mm. Wenn du Figuren kaufst, achte auf die Angabe 6 mm oder 1:300, sonst stehen Riesen neben Zwergen auf deinem Tisch.'),
        ('Braucht Wargaming in 1:300 eine Norm?', 'Nein, 1:300 steht nicht in der Norm DIN ISO 5455, es ist ein Maßstab aus der Praxis. Auf dem Dreikantmaßstab, dem dreieckigen Lineal der Architekten, hat 1:300 trotzdem eine eigene Kante. Für Wargaming und Gebäudemodelle ist er der Standard, auch ohne Norm.'),
        ('Wie hoch ist ein Turm von 30 m als Modell?', 'Ein Turm von 30 m Höhe ist im Modell 10 cm hoch. Ein Kirchturm von 45 m wäre 15 cm hoch und überragt alle Häuser auf dem Tisch. So baust du Orientierungspunkte, die man von überall auf dem Schlachtfeld sieht.'),
        ('Wie groß ist eine Modellfläche von 30 cm mal 20 cm in echt?', 'Die Fläche ist in echt 90 m mal 60 m groß, also 5.400 m². Auf dem Modell ist sie 30 cm mal 20 cm groß, also 600 cm². Bei 1:300 nimmst du die Modellfläche mal 90.000, denn 300 mal 300 sind 90.000, und 600 mal 90.000 sind 54.000.000 cm², also 5.400 m².'),
        ('Wie rechne ich eine Gebäudelänge auf dem Spieltisch schnell um?', 'Bei 1:300 ist 1 cm auf dem Plan genau 3 m in echt. Nimm die Zentimeter auf dem Plan mal drei, das Ergebnis sind die echten Meter. Eine Gebäudekante von 7 cm ist also 21 m lang, ein Weg von 10 cm ist 30 m lang.'),
    ],
    (1, 500): [
        ('Warum will das Bauamt den Lageplan in 1:500?', 'Für den Lageplan gilt in der Regel mindestens 1:500, so steht es in den Bauvorlagenverordnungen der Länder. In 1:500 sieht das Bauamt das Grundstück mit Haus, Zufahrt und Nachbargrundstücken auf einem Blatt. Ein Lageplan in 1:1000 wäre oft zu klein, um die Grenzen genau zu sehen.'),
        ('Was ist ein Bebauungsplan und was steht darin?', 'Ein Bebauungsplan ist kein Lageplan, er ist ein Gesetz. Er legt fest, was auf einem Grundstück gebaut werden darf, wie hoch, wie groß und wo genau. Die Linien auf dem Plan sind verbindlich, und wer dagegen baut, riskiert den Abriss.'),
        ('Wo finde ich die Baugrenze auf dem Bebauungsplan?', 'Such zuerst die Baugrenze, sie ist die wichtigste Linie auf dem ganzen Plan. Alles, was du bauen willst, muss innerhalb dieser Linie liegen. Wenn du einen Bebauungsplan liest, schau zuerst auf die Baugrenze und dann auf die Zahlen daneben, sie sagen dir, wie hoch du bauen darfst.'),
        ('Wie groß ist ein Haus von 20 m auf dem Bebauungsplan?', 'Ein Haus von 20 m Länge ist auf dem Plan 4 cm lang, eine Straße von 10 m Breite nur 2 cm. Darum nimmt man 1:500 in dicht bebauten Gebieten, damit man die einzelnen Grundstücke noch erkennen kann. In 1:1000 wäre das gleiche Haus nur 2 cm lang und die Straße nur 1 cm breit.'),
        ('Wie groß ist das Baugrundstück aus dem Bebauungsplan in echt?', 'Das Grundstück ist in echt 2.000 m² groß. Auf dem Plan ist es 10 cm mal 8 cm groß, also 80 cm². Bei 1:500 nimmst du die Planfläche mal 250.000, denn 500 mal 500 sind 250.000, und 80 mal 250.000 sind 20.000.000 cm², also 2.000 m².'),
        ('Wie groß ist ein Baugebiet auf A3?', 'Auf einem A3-Blatt passt in 1:500 ein Gebiet von etwa 150 m mal 210 m. Das ist ein ganzes Baugebiet mit mehreren Straßen und Dutzenden Grundstücken. Ein A3-Blatt misst 29,7 cm mal 42 cm, in 1:500 sind das 148,5 m mal 210 m.'),
        ('Wo kann ich den Bebauungsplan für mein Grundstück ansehen?', 'Der Bebauungsplan liegt im Rathaus oder online aus, frag einfach im Bauamt deiner Gemeinde nach. Wer wissen will, was auf seinem Grundstück gebaut werden darf, schaut zuerst in den Bebauungsplan. Nimm die Flurnummer deines Grundstücks mit, damit das Bauamt den richtigen Plan findet.'),
        ('1:500 oder 1:1000, welcher Bebauungsplan ist besser zu lesen?', 'In 1:500 siehst du jedes einzelne Grundstück noch gut, in 1:1000 ist alles nur halb so groß. Darum zeichnet man Bebauungspläne in der Regel in 1:1000, nimmt aber in dicht bebauten Gebieten 1:500. Für dein eigenes Grundstück ist 1:500 fast immer die bessere Wahl.'),
    ],
    (1, 1000): [
        ('Warum wird ein Bebauungsplan in der Regel in 1:1000 gezeichnet?', 'Ein Bebauungsplan wird in der Regel in 1:1000 gezeichnet, so ist es in den Planunterlagen vorgesehen. Ein Viertel von 100 m mal 100 m ist auf dem Plan 10 cm mal 10 cm groß, ein ganzer Straßenzug passt auf ein Blatt. Man sieht noch einzelne Häuser, überblickt aber schon ein ganzes Viertel.'),
        ('Wie groß ist ein Stadtviertel auf dem Plan?', 'Ein Viertel von 100 m mal 100 m ist auf dem Plan 10 cm mal 10 cm groß. Eine Straße von 70 m Länge ist auf dem Plan 7 cm lang, ein Platz von 50 m mal 50 m nur 5 cm mal 5 cm. Darum ist 1:1000 der Maßstab für Stadtpläne und Übersichtskarten von Stadtteilen.'),
        ('Was ist ein Übersichtslageplan in 1:1000?', 'Der Übersichtslageplan zeigt ein großes Grundstück oder ein ganzes Areal mit seiner Umgebung. Für den Bauantrag wird er oft in 1:1000 gezeichnet, damit das Bauamt sieht, wo das Grundstück liegt. Er ersetzt nicht den Lageplan in 1:500, er zeigt nur den größeren Zusammenhang.'),
        ('Wie viel Quadratmeter hat ein Viertel von 100 m mal 100 m?', 'Das Viertel ist in echt 10.000 m² groß, das ist genau ein Hektar. Auf dem Plan ist es 10 cm mal 10 cm groß, also 100 cm². Bei 1:1000 nimmst du die Planfläche mal 1.000.000, denn 1.000 mal 1.000 sind 1.000.000, und 100 mal 1.000.000 sind 100.000.000 cm², also 10.000 m².'),
        ('Wie schätze ich Entfernungen auf dem Stadtplan ohne Lineal?', 'Bei 1:1000 ist 1 cm auf dem Plan genau 10 m in echt, ein Zentimeter ist etwa eine Hauslänge. Zwei Fingerbreit auf dem Plan sind etwa 20 m, eine Handbreit etwa 100 m. Willst du eine Strecke genau wissen, miss sie in Zentimetern und häng eine Null dran, 7 cm sind 70 m.'),
        ('Passt ein Stadtteil von 300 m mal 200 m auf A4?', 'Nein, der Stadtteil ist auf dem Plan 30 cm mal 20 cm groß und passt nicht auf A4, denn die lange Seite von A4 misst nur 29,7 cm. Es fehlen nur 3 mm, trotzdem brauchst du A3. Auf A3 ist noch viel Platz, denn A3 misst 29,7 cm mal 42 cm.'),
        ('1:1000 oder 1:500, womit lese ich einen Stadtplan besser?', 'Mit 1:1000 überblickst du ein ganzes Viertel auf einem Blatt, mit 1:500 siehst du einzelne Grundstücke genauer. Ein Haus von 20 m ist in 1:1000 nur 2 cm lang, in 1:500 schon 4 cm. Willst du wissen, was auf deinem Grundstück gebaut werden darf, nimm 1:500, willst du den Stadtteil verstehen, nimm 1:1000.'),
        ('Wie komme ich auf dem Stadtplan schnell von Zentimetern auf Meter?', 'Bei 1:1000 ist 1 cm auf dem Plan genau 10 m in echt. Darum sind 3 cm schon 30 m und 7 cm sind 70 m. Willst du eine Länge schnell prüfen, nimm die Zentimeter auf dem Plan mal zehn, das Ergebnis sind die echten Meter.'),
    ],
    (1, 2000): [
        ('Wofür nimmt man einen Übersichtsplan in 1:2000?', '1:2000 ist der Übersichtsmaßstab zwischen Bebauungsplan und Grundkarte. Man nimmt ihn für Stadt- und Übersichtspläne von Ortsteilen und Quartieren und für Übersichtslagepläne großer Areale wie Werksgelände, Kliniken und Hochschulcampus. Ein gedruckter Stadtplan zum Mitnehmen hat meist 1:10.000 oder 1:25.000, 1:2000 ist ein Planungsmaßstab.'),
        ('Wie groß ist ein Werksgelände von 400 m auf dem Plan?', 'Ein Werksgelände von 400 m Länge ist auf dem Plan 20 cm lang. Eine Straße von 140 m ist auf dem Plan 7 cm lang. So passt ein ganzes Werksgelände mit allen Hallen und Wegen auf ein Blatt.'),
        ('Was zeigt ein Erschließungsplan in 1:2000?', 'Stell dir vor, ein neues Baugebiet bekommt Straßen, Wasser und Strom. Der Erschließungsplan zeigt, wo die Straßen verlaufen und wo die Leitungen für Wasser, Abwasser, Gas und Strom liegen. Ohne diesen Plan wüsste niemand, wo gebuddelt werden darf und wo nicht.'),
        ('Wie lese ich die Leitungen auf einem 1:2000-Plan?', 'Such zuerst die Legende, sie steht meist unten auf dem Blatt. Leitungen, Wege und Grünflächen haben eigene Farben und Zeichen, die auf jedem Plan gleich sind. Bei 1:2000 ist 1 mm auf dem Plan genau 2 m in echt, eine Leitung von 5 cm Länge ist also 100 m lang.'),
        ('Wie viel Quadratmeter hat ein Werksgelände von 400 m mal 200 m?', 'Das Werksgelände ist in echt 80.000 m² groß. Auf dem Plan ist es 20 cm mal 10 cm groß, also 200 cm². Bei 1:2000 nimmst du die Planfläche mal 4.000.000, denn 2.000 mal 2.000 sind 4.000.000, und 200 mal 4.000.000 sind 800.000.000 cm², also 80.000 m².'),
        ('1:2000 oder 1:1000, womit plane ich ein Werksgelände besser?', 'Mit 1:2000 überblickst du das ganze Gelände mit allen Hallen und Wegen auf einem Blatt. Mit 1:1000 siehst du einzelne Gebäude genauer, aber das Gelände passt oft nicht mehr aufs Blatt. Ein Gebäude von 100 m ist in 1:2000 nur 5 cm lang, in 1:1000 schon 10 cm.'),
        ('Was zeigt ein A3-Blatt vom Werksgelände in echt?', 'Ein A3-Blatt misst 29,7 cm mal 42 cm, in 1:2000 sind das 594 m mal 840 m in echt. Ein Werksgelände von 600 m Länge passt also der Länge nach gerade nicht mehr auf A3, es fehlen 6 m. Nimm dann ein größeres Blatt oder zeichne in 1:2500, dort ist das Gelände nur noch 24 cm lang.'),
        ('Kann ich einen 1:2000-Plan zum Wandern mitnehmen?', 'Nein, 1:2000 ist ein Planungsmaßstab und kein Faltplan für die Jackentasche. Ein gedruckter Stadtplan zum Mitnehmen hat meist 1:10.000 oder 1:25.000, dort passt eine ganze Stadt auf ein Blatt. Auf einem Plan in 1:2000 siehst du nur ein kleines Stück davon, dafür aber jedes Haus und jede Leitung.'),
    ],
    (1, 2500): [
        ('Wofür nimmt man einen Plan in 1:2500?', '1:2500 ist ein Vermessungsmaßstab für die Flurkarte und die Liegenschaftskarte als Geodaten. Man nimmt ihn auch für Lagepläne in Genehmigungsverfahren und für Schulweg- und Gemeindepläne aus dem GIS. Wer einen Flurkartenauszug auf Papier braucht, fragt nach 1:1000 oder 1:2000, denn die 1:2500 gibt es nur als Geodaten.'),
        ('Wie lang ist ein Feldweg von 500 m auf dem Plan?', 'Ein Feldweg von 500 m Länge ist auf dem Plan 20 cm lang. Eine Strecke von 6 cm auf dem Plan ist in echt 150 m lang. So misst du Feldwege und Grenzen, ohne selbst über den Acker zu laufen.'),
        ('Wie schätze ich eine Feldweglänge im Kopf ab?', 'Bei 1:2500 sind 4 cm auf dem Plan genau 100 m in echt. Darum sind 8 cm schon 200 m und 20 cm sind 500 m. Willst du eine Länge schnell prüfen, nimm die Zentimeter auf dem Plan mal 25, das Ergebnis sind die echten Meter.'),
        ('Warum gibt es den Flurkartenauszug nicht in 1:2500 gedruckt?', 'Die Flurkarte gibt es als Geodaten zum Herunterladen in 1:1000, 1:2500 und 1:5000. Der gedruckte Flurkartenauszug dagegen kommt nur in 1:250, 1:500, 1:1000 und 1:2000. Wer den Auszug auf Papier braucht, fragt nach 1:1000 oder 1:2000, die 1:2500 bleibt am Bildschirm.'),
        ('Wie viel Quadratmeter hat ein Feld von 500 m mal 200 m?', 'Das Feld ist in echt 100.000 m² groß, das sind 10 Hektar. Auf dem Plan ist es 20 cm mal 8 cm groß, also 160 cm². Bei 1:2500 nimmst du die Planfläche mal 6.250.000, denn 2.500 mal 2.500 sind 6.250.000, und 160 mal 6.250.000 sind 1.000.000.000 cm², also 100.000 m².'),
        ('1:2500 oder 1:2000, womit lese ich eine Flurkarte besser?', 'Mit 1:2500 siehst du mehr Fläche auf einem Blatt, mit 1:2000 siehst du jedes Flurstück genauer. Ein Feldweg von 500 m ist in 1:2500 schon 20 cm lang, in 1:2000 sogar 25 cm. Für den Ausdruck nimm 1:2000, für die Übersicht am Bildschirm reicht 1:2500.'),
        ('Wie groß ist ein A4-Blatt in 1:2500 in echt?', 'Ein A4-Blatt misst 21 cm mal 29,7 cm, in 1:2500 sind das 525 m mal 742,5 m in echt. Ein ganzes Dorf mit Feldern und Wegen passt damit auf ein einziges Blatt. Darum eignet sich 1:2500 so gut für Gemeindepläne und Schulwegpläne.'),
        ('Wozu brauchen Wasserplaner einen Plan in 1:2500?', 'Stell dir vor, nach starkem Regen soll das Wasser vom Feld wegfließen, ohne ein Haus zu treffen. Wasserplaner nutzen 1:2500 für Hochwasserberechnungen, weil sie dort ein ganzes Tal mit allen Wegen und Gräben auf einem Blatt sehen. So finden sie heraus, wo das Wasser hinläuft und wo es gestaut werden muss.'),
    ],
    (1, 5000): [
        ('Was ist die Amtliche Basiskarte ABK?', 'Die ABK ist die amtliche topografische Basiskarte im Maßstab 1:5000. Sie zeigt Häuser, Straßen, Flurstücke und Grundstücksgrenzen so genau, dass man sie für Pläne und Anträge nutzen kann. Früher gab es dafür die Deutsche Grundkarte DGK5, in Nordrhein-Westfalen wurde sie im Februar 2016 von der ABK abgelöst.'),
        ('Wie finde ich mein Grundstück auf der Karte 1:5000?', 'Such auf der Liegenschaftskarte dein Flurstück, also dein Grundstück mit seiner Nummer. Die Karte zeigt jede Grenze und jedes Haus, ein Grundstück von 20 m Breite ist auf der Karte nur 4 mm breit. Miss lieber nichts mit dem Lineal ab, sondern nimm die Maße aus dem Kataster, die sind verbindlich.'),
        ('Wie lang ist eine Straße von 8 cm auf der Karte 1:5000 in echt?', '400 m. Bei 1:5000 ist 1 cm auf der Karte genau 50 m in echt, 8 cm sind also 8 mal 50 m. So rechnest du jede Straße schnell um, ohne den Taschenrechner.'),
        ('Wie viel Land passt auf ein Blatt der Karte 1:5000?', 'Ein Blatt von 40 cm mal 40 cm zeigt 2 km mal 2 km in echt, also 4 Quadratkilometer. Darauf passt ein ganzer Stadtteil mit allen Straßen und Häusern. Für eine ganze Stadt brauchst du viele Blätter nebeneinander.'),
        ('Sieht man auf der Karte 1:5000 einzelne Häuser?', 'Ja, jedes Haus ist einzeln zu sehen, mit seiner Form und seiner Lage auf dem Grundstück. Sogar kleine Anbauten und Garagen sind eingezeichnet. Darum ist 1:5000 die Karte für alles, was ein Grundstück betrifft.'),
        ('Wo bekomme ich die Karte 1:5000 für mein Grundstück?', 'Beim Katasteramt oder Vermessungsamt deiner Stadt oder deines Kreises, oft auch online im Geoportal des Bundeslandes. Dort kannst du dir den Ausschnitt mit deinem Flurstück ansehen und ausdrucken. Für einen Bauantrag brauchst du meist einen amtlichen Auszug, den stellst du dort.'),
        ('Was ist ein Flurstück?', 'Ein Flurstück ist ein Grundstück mit einer eigenen Nummer im Kataster, so wie ein Haus seine Hausnummer hat. Auf der Karte 1:5000 siehst du jedes Flurstück mit seiner Grenze. Wer ein Grundstück kaufen oder bebauen will, muss wissen, wo sein Flurstück anfängt und wo es aufhört.'),
        ('Wofür nutzt eine Gemeinde die Karte 1:5000?', 'Für den Flächennutzungsplan, in dem steht, wo gebaut werden darf und wo Wiese oder Wald bleibt. Die Gemeinde sieht auf der Karte jedes Grundstück und jede Straße und kann so neue Wohngebiete planen. Auch für Wege, Leitungen und Spielplätze ist 1:5000 die Arbeitskarte.'),
    ],
    (1, 10000): [
        ('Wer macht die DTK10?', 'Die Vermessungsämter der Länder machen die DTK10, die Digitale Topographische Karte im Maßstab 1:10000. Sie ist das amtliche Kartenwerk in diesem Maßstab und zeigt ein Gebiet genauer als die Wanderkarte 1:25000. Dafür passt weniger Land auf ein Blatt.'),
        ('Wie weit ist ein Weg von 8 cm auf der Karte 1:10000 in echt?', '800 m. Bei 1:10000 ist 1 cm auf der Karte genau 100 m in echt, 8 cm sind also 800 m. Zehn Zentimeter auf der Karte sind genau ein Kilometer.'),
        ('Warum zeigt die DTK10 mehr als die Wanderkarte 1:25000?', 'Weil ein Zentimeter auf der DTK10 nur 100 m in echt sind, auf der Wanderkarte sind es 250 m. Darum sind auf der DTK10 einzelne Häuser, kleine Wege und Feldgrenzen zu sehen, die auf der Wanderkarte fehlen. Wer ein Dorf oder ein Waldstück genau ansehen will, nimmt die DTK10.'),
        ('Wie plane ich eine Radtour von 20 km mit der Karte 1:10000?', 'Eine Tour von 20 km ist auf der Karte 2 m lang, denn 1 cm sind 100 m in echt. Auf ein einzelnes Blatt passt sie also nicht, du brauchst mehrere Blätter oder die digitale Karte. Für so eine lange Tour ist die Karte 1:50000 oft praktischer, weil dort mehr Strecke auf ein Blatt passt.'),
        ('Sieht man auf der DTK10 auch Feldwege und kleine Pfade?', 'Ja, die DTK10 zeigt Feldwege, Waldwege und Pfade viel genauer als gröbere Karten. Auch einzelne Häuser, Höfe und kleine Bäche sind eingezeichnet. Darum nutzen sie auch Förster und Landwirte für ihre Flächen.'),
        ('Was hat die Karte 1:10000 mit Hochwasser zu tun?', 'Hochwasser- und Gefahrenkarten werden oft auf der Grundlage von 1:10000 gemacht. Die Karte zeigt genau, welche Häuser und Straßen in der Nähe eines Flusses liegen. So sieht eine Gemeinde, welche Gebiete bei Hochwasser zuerst betroffen sind.'),
        ('Wie lese ich Höhenlinien auf der DTK10?', 'Höhenlinien verbinden Punkte, die gleich hoch liegen, je enger sie beieinander sind, desto steiler ist das Gelände. Steht an einer Linie eine Zahl, sagt sie dir die Höhe über dem Meer. So erkennst du vor einer Tour, ob es bergauf geht oder flach bleibt.'),
        ('Kann ich die DTK10 kostenlos im Internet ansehen?', 'Ja, die meisten Bundesländer zeigen ihre DTK10 kostenlos in ihrem Geoportal im Internet. Du kannst dort zoomen, messen und dir Ausschnitte ausdrucken. Such einfach nach dem Geoportal deines Bundeslandes.'),
    ],
    (1, 25000): [
        ('Was bedeutet TK25?', 'TK25 ist die Topografische Karte im Maßstab 1:25.000. Die Buchstaben TK stehen für Topografische Karte, und die 25 nennt den Maßstab in Tausend. Die digitale Version heißt DTK25 und kommt vom Bundesamt für Kartographie und Geodäsie. Ein Kilometer in der echten Welt misst auf der Karte genau 4 cm.'),
        ('Wie weit ist eine Strecke von 6 cm auf der Wanderkarte in echt?', '1,5 km. Bei 1:25.000 ist 1 cm auf der Karte 250 m in echt, 6 cm sind also 6 × 250 m. Für eine Wanderung rechnest du so jede Strecke schnell um, ohne den Rechner.'),
        ('Warum ist 1:25.000 besser zum Wandern als 1:50.000?', 'Weil du auf der TK25 jeden Weg, jeden Bach und jede Hütte siehst, 1 cm sind nur 250 m in echt. Auf der Karte 1:50.000 ist 1 cm schon 500 m, da fehlen kleine Wege und Pfade. Für eine lange Tour ist 1:50.000 trotzdem besser, weil mehr Strecke auf ein Blatt passt.'),
        ('Wie messe ich eine kurvige Wanderstrecke auf der Karte?', 'In kleinen geraden Stücken: Leg das Lineal an jedes gerade Stück der Kurve und zähl die Stücke zusammen. Oder nimm einen Faden, leg ihn auf den Weg und miss den Faden danach mit dem Lineal. Bei 1:25.000 sind 4 cm Faden genau 1 km Weg.'),
        ('Wie groß ist ein Quadratkilometer auf der TK25?', '16 cm², also ein Quadrat von 4 cm × 4 cm. Ein Kilometer in echt ist auf der Karte 4 cm lang, und eine Fläche wächst mit dem Quadrat: 4 cm × 4 cm sind 16 cm². So schätzt du auf der Karte, wie groß ein Wald oder ein See wirklich ist.'),
        ('Wo bekomme ich eine aktuelle TK25?', 'Als Papierkarte im Buchhandel, im Outdoor-Laden oder bei der Touristinfo vor Ort. Digital gibt es sie bei den Vermessungsämtern der Länder und beim Bundesamt für Kartographie und Geodäsie. Nimm eine aktuelle Ausgabe mit, Wege und Hütten ändern sich mit den Jahren.'),
        ('Stimmt der Maßstab, wenn ich die Karte auf dem Handy ansehe?', 'Nein, auf dem Bildschirm stimmt der Maßstab fast nie, weil du zoomen kannst. Verlass dich auf dem Handy auf den Maßstabsbalken unten auf der Karte, der bleibt auch beim Zoomen richtig. Nur eine Papierkarte in Originalgröße hat den echten Maßstab.'),
        ('1:25.000 oder 1:50.000, welche Karte nehme ich für eine Tagestour?', 'Für eine Tagestour von 15 km ist 1:50.000 oft praktischer: Die Strecke ist auf der Karte nur 30 cm lang und passt auf ein Blatt. Auf der TK25 ist die gleiche Tour 60 cm lang, sie passt selten auf ein Blatt. Willst du aber jeden Abzweig sehen, nimm trotzdem die TK25 und kleb zwei Blätter zusammen.'),
    ],
    (1, 50000): [
        ('Wie lang ist eine Radtour von 40 km auf der Karte 1:50000?', '80 cm. Bei 1:50000 ist 1 cm auf der Karte genau 500 m in echt, 2 cm sind also genau 1 km. Eine Tagestour von 60 km ist auf der Karte schon 1,20 m lang und passt nicht auf ein Blatt.'),
        ('Wie plane ich eine Tagestour mit dem Rad auf der TK50?', 'Stell dir vor, du fährst am Morgen los und willst am Abend 50 km geschafft haben. Auf der Karte ist deine Tour dann 1 m lang, also leg die Blätter nebeneinander oder nimm die digitale Karte. Such dir unterwegs Orte für Pausen und Wasser, die TK50 zeigt dir, wo sie liegen.'),
        ('Warum sehe ich auf der TK50 weniger Wege als auf der TK25?', 'Weil die TK50 ein viel größeres Gebiet auf ein Blatt packt und dafür kleine Wege weglässt. 1:25000 zeigt mehr Details als 1:50000, denn dort ist ein Zentimeter auf der Karte nur 250 m in echt. Auf der TK50 siehst du dafür deine ganze Tagestour auf einmal.'),
        ('Wie erkenne ich einen Radfernweg auf der TK50?', 'Radfernwege sind auf der Karte als eigene Routen eingezeichnet, oft mit Namen und Wegweisern am Rand. Sie laufen meist auf ruhigen Wegen und kleinen Straßen, nicht auf großen Bundesstraßen. Folge der Route von Ort zu Ort, die Karte zeigt dir jeden Abzweig.'),
        ('Wie erkenne ich Steigungen fürs Rad auf der TK50?', 'An den Höhenlinien: Liegen sie eng beieinander, wird es steil, liegen sie weit auseinander, bleibt es flach. Auch die Höhenzahlen an Bergen und Pässen helfen dir beim Planen. So weißt du vor der Tour, wo du schieben musst und wo es locker rollt.'),
        ('Wie viel Land deckt ein Blatt der TK50 ab?', 'Ein Blatt deckt etwa 22 km mal 22 km ab, in Niedersachsen ist das die Blattgröße. Auf der Karte ist das Blatt dann etwa 44 cm mal 44 cm groß. Darum passt eine Radtour von 40 km selten auf ein einziges Blatt.'),
        ('Was zeigt die DTK50?', 'Die DTK50 zeigt die Landschaft etwas vereinfacht, dafür siehst du ein viel größeres Gebiet auf einmal. Sie ist die Digitale Topographische Karte im Maßstab 1:50000 vom Bundesamt für Kartographie und Geodäsie. Ein Blatt deckt vier Blätter der TK25 ab, darum ist sie die Karte für lange Touren.'),
        ('Kann ich mit der TK50 auch wandern?', 'Ja, für längere Wanderungen ist die TK50 sogar besser als die TK25, weil mehr Strecke auf ein Blatt passt. Kleine Pfade fehlen aber, darum musst du an Abzweigungen genau auf die Wegweiser achten. Willst du jeden Pfad sehen, nimm die TK25 dazu.'),
    ],
    (1, 100000): [
        ('Was bedeutet ATK100 in Bayern?', 'ATK100 ist der bayerische Name für die gleiche Karte, die im Rest von Deutschland DTK100 heißt. Die DTK100 kommt vom Bundesamt für Kartographie und Geodäsie, die ATK100 von der bayerischen Vermessungsverwaltung. Sie ist die Übersichtskarte für ganze Landkreise und Regionen.'),
        ('Wie weit sind zwei Orte auf der Karte 1:100000 auseinander?', 'Liegen sie 6,5 cm auseinander, sind es 6,5 km in echt. Bei 1:100000 ist 1 cm auf der Karte genau 1 km, du musst nur die Einheit wechseln. So schätzt du schnell, wie weit der nächste Ort weg ist.'),
        ('Wie plane ich eine Autofahrt von 300 km mit der Karte 1:100000?', 'Deine Strecke ist auf der Karte 3 m lang, denn 1 cm sind genau 1 km in echt. Auf ein Blatt passt sie also nicht, nimm einen Straßenatlas mit vielen Blättern oder die digitale Karte. Die TK100 zeigt dir dafür das ganze Gebiet auf einmal, mit allen großen Straßen und Orten.'),
        ('Eignet sich die Karte 1:100000 für eine mehrtägige Radtour?', 'Ja, für Radfernwege über mehrere Tage ist sie gut, weil du ganze Etappen auf einmal siehst. Eine Tagesetappe von 42 km ist auf der Karte 42 cm lang. Kleine Wege fehlen aber, darum brauchst du für den letzten Kilometer zum Schlafplatz eine genauere Karte.'),
        ('Woran erkenne ich große und kleine Straßen auf der Karte 1:100000?', 'An der Dicke der Linien und an den Nummern: Autobahnen und Bundesstraßen sind dick gezeichnet und haben ihre Nummern dabei. Kleine Landstraßen sind dünner, Feldwege fehlen ganz. So findest du auf einen Blick die schnellste Strecke von einem Ort zum nächsten.'),
        ('Wie groß ist ein ganzer Landkreis auf der Karte 1:100000?', 'Ein Landkreis von 30 km Breite ist auf der Karte 30 cm breit und passt gut auf ein Blatt. Darum ist 1:100000 der Maßstab für Übersichten von Landkreisen und Regionen. Auch Planer in der Verwaltung arbeiten mit dieser Karte, wenn sie ein ganzes Gebiet auf einmal sehen wollen.'),
        ('Warum fehlen auf der TK100 die kleinen Wanderwege?', 'Weil die Karte ein so großes Gebiet zeigt, dass für jeden Pfad kein Platz mehr ist. Die Macher der Karte lassen kleine Wege weg, damit die Karte lesbar bleibt. Zum Wandern nimm lieber eine Karte 1:25000, dort ist jeder Pfad eingezeichnet.'),
        ('Was ist der Unterschied zwischen der TK100 und einer Autokarte aus dem Buchhandel?', 'Die TK100 ist eine amtliche Karte, sie zeigt das Gelände genau und nach festen Regeln. Eine Autokarte aus dem Buchhandel ist für Autofahrer gemacht und hebt Straßen, Tankstellen und Rastplätze stärker hervor. Für eine Autofahrt reicht die Autokarte, für die Planung eines ganzen Landkreises nimm die TK100.'),
    ],
    (1, 200000): [
        ('Wie lang ist eine Tagesfahrt von 100 km auf der Karte 1:200000?', '50 cm. Bei 1:200000 ist 1 cm auf der Karte genau 2 km in echt, du rechnest also die Kilometer durch zwei. Eine Fahrt von 60 km ist auf der Karte 30 cm lang.'),
        ('Wie weit ist die nächste Stadt auf der Karte 1:200000 weg?', 'Liegen zwei Orte 7,5 cm auseinander, sind es 15 km Luftlinie in echt. Bei 1:200000 ist 1 cm genau 2 km, 7,5 cm sind also 15 km. Denk dran, dass die Straße oft länger ist als die Luftlinie.'),
        ('Wie plane ich eine Motorradtour von 250 km mit der Karte 1:200000?', 'Deine Etappe ist auf der Karte 1,25 m lang, denn 250 km geteilt durch 2 km pro Zentimeter sind 125 cm. Leg mehrere Blätter nebeneinander oder nimm einen Straßenatlas. Die Karte zeigt dir alle Landstraßen, auf denen eine Motorradtour Spaß macht.'),
        ('Was zeigt ein Straßenatlas, was mein Navi nicht zeigt?', 'Den Überblick über ein ganzes Bundesland auf einmal, mit allen Straßen und Orten nebeneinander. So siehst du sofort, welche Strecke schöner ist und wo es eine Alternative gibt. Das Navi zeigt dir dagegen immer nur einen kleinen Ausschnitt und eine einzige Route.'),
        ('Sieht man auf der Karte 1:200000 noch kleine Dörfer?', 'Ja, kleine Orte und Dörfer sind noch eingezeichnet, oft mit ihrem Namen dabei. Auch Landstraßen sind zu sehen, nur Feldwege und Pfade fehlen. Darum ist 1:200000 die Karte fürs Autofahren, nicht fürs Wandern.'),
        ('Wie groß ist ein ganzes Bundesland auf der Karte 1:200000?', 'Ein Bundesland von 200 km Breite ist auf der Karte 1 m breit. Darum passt ein Bundesland gut in einen Straßenatlas, aber selten auf ein einzelnes Blatt. Für die Planung von Verkehrsnetzen ist 1:200000 genau der richtige Überblick.'),
        ('Wie plane ich eine Umleitung um einen Stau mit der Karte 1:200000?', 'Such auf der Karte eine Landstraße, die um den Stau herumführt, und miss ihre Länge. Eine Umleitung von 30 km ist auf der Karte 15 cm lang. So weißt du vor der Abfahrt, ob die Umleitung sich lohnt oder ob Warten schneller ist.'),
        ('Warum nehme ich auf einer Autotour noch eine Papierkarte mit?', 'Weil das Handy im Funkloch keine Karte nachladen kann und der Akku irgendwann leer ist. Eine Papierkarte braucht keinen Strom und keinen Empfang. Sie liegt im Handschuhfach bereit, wenn das Navi einmal ausfällt.'),
    ],
    (2, 1): [
        ('Wie groß ist eine Unterlegscheibe von 12 mm auf der Zeichnung 2:1?', '24 mm. Bei 2:1 nimmst du die echte Länge mal zwei, 12 mm mal zwei sind 24 mm. Die Scheibe ist auf der Zeichnung also doppelt so breit wie in echt.'),
        ('Warum zeichnet ein Uhrmacher Zahnräder in 2:1?', 'Weil ein Zahnrad in einer Uhr oft nur wenige Millimeter groß ist und man seine Zähne in Originalgröße kaum sehen kann. In 2:1 ist jedes Zahnrad doppelt so groß auf dem Blatt und jeder Zahn lässt sich einzeln zeichnen. So kann der Uhrmacher das Getriebe planen, ohne eine Lupe zu brauchen.'),
        ('Wie groß ist eine Schraube M6 auf der Zeichnung 2:1?', '12 mm im Durchmesser. M6 heißt, dass die Schraube 6 mm dick ist, und bei 2:1 wird sie doppelt so groß gezeichnet. Auch das Gewinde ist dann groß genug, um es auf der Zeichnung zu sehen.'),
        ('Wie lese ich eine Zeichnung in 2:1 mit dem Lineal ab?', 'Miss die Länge auf der Zeichnung und teile sie durch zwei. Ist eine Strecke auf dem Blatt 4 cm lang, ist das Teil in echt 2 cm lang. Oder merk dir: 1 cm auf der Zeichnung sind genau 5 mm in echt.'),
        ('Reicht 2:1 für eine Mikroschraube von 3 mm?', 'Kaum, denn auf der Zeichnung ist sie nur 6 mm lang und immer noch winzig. Für so kleine Teile nimm lieber 5:1, dort ist die gleiche Schraube schon 15 mm lang. 2:1 reicht für Teile, die man mit bloßem Auge noch gut sehen kann.'),
        ('Wofür braucht man 2:1 bei einer Leiterplatte?', 'Um die Leiterbahnen und die kleinen Bauteile darauf gut zu sehen. Auf der echten Platine liegen die Bauteile dicht an dicht, in 2:1 hat jedes Teil doppelt so viel Platz auf dem Blatt. So kann man die Schaltung prüfen, bevor sie gebaut wird.'),
        ('Warum zeichnet ein Goldschmied einen Ring in 2:1?', 'Weil eine Fassung oder ein Verschluss in echt nur wenige Millimeter groß ist. In 2:1 sieht der Goldschmied jeden Stein und jede Öse doppelt so groß und kann die Form genau planen. Der Kunde sieht auf der Zeichnung auch besser, wie der Ring später aussieht.'),
        ('Wie groß ist ein Kugellager von 20 mm auf der Zeichnung 2:1?', '40 mm. Bei 2:1 nimmst du die echte Länge mal zwei, 20 mm mal zwei sind 40 mm. Das Lager ist auf der Zeichnung also 4 cm breit und jeder Ring lässt sich gut sehen.'),
    ],
    (3, 1): [
        ('Wie hoch ist ein Zahnrad-Zahn von 6 mm auf der Zeichnung 3:1?', '18 mm. Bei 3:1 nimmst du die echte Länge mal drei, 6 mm mal drei sind 18 mm. Der Zahn ist auf der Zeichnung also gut zu sehen, in echt ist er kaum größer als ein Reiskorn.'),
        ('Wann nehme ich 3:1 statt 2:1 oder 5:1?', 'Wenn 2:1 zu klein ist und 5:1 zu groß fürs Blatt wäre. 3:1 ist die Zwischenstufe für Teile, die bei doppelter Größe noch zu klein aussehen, bei fünffacher Größe aber nicht mehr aufs Blatt passen. So nutzt du das Blatt gut aus und siehst trotzdem jedes Detail.'),
        ('Ist 3:1 ein Normmaßstab?', 'Nein, <strong>3:1 steht nicht in der Norm DIN ISO 5455</strong>. Dort stehen als Vergrößerungen 2:1, 5:1, 10:1, 20:1 und 50:1. Trotzdem ist 3:1 zulässig und wird in der Praxis oft benutzt, wenn es genau zwischen zwei Normmaßstäbe passt.'),
        ('Wie groß ist ein Stecker in echt, wenn er auf der Zeichnung 3:1 12 cm misst?', '4 cm. Teile die Länge auf dem Blatt durch drei, 12 cm durch drei sind 4 cm. So rechnest du jede Länge auf einer 3:1-Zeichnung zurück aufs echte Teil.'),
        ('Wofür zeichnet ein Zahntechniker eine Krone in 3:1?', 'Weil eine Zahnkrone in echt nur etwa einen Zentimeter groß ist und ihre Form in Originalgröße kaum zu sehen wäre. In 3:1 ist sie auf der Zeichnung 3 cm groß und jede Kante lässt sich genau planen. So passt die Krone später genau auf den Zahn.'),
        ('Wie groß ist ein Knopf von 15 mm auf der Zeichnung 3:1?', '45 mm. Bei 3:1 nimmst du die echte Länge mal drei, 15 mm mal drei sind 45 mm. Der Knopf ist auf der Zeichnung also 4,5 cm breit und lässt sich gut vermessen.'),
        ('Welche kleinen Werkzeuge zeichnet man in 3:1?', 'Zum Beispiel eine Pinzette, wenn man ihre feine Spitze genau zeigen will. Eine Spitze von 2 mm ist auf der Zeichnung 6 mm breit und gut zu messen. Auch kleine Schraubendreher und Zangen zeichnet man in 3:1, wenn 2:1 noch zu klein wäre.'),
        ('Wie groß ist ein Schraubenkopf von 9 mm auf der Zeichnung 3:1?', '27 mm. Bei 3:1 nimmst du die echte Länge mal drei, 9 mm mal drei sind 27 mm. Der Schraubenkopf ist auf der Zeichnung also fast 3 cm breit und gut zu messen.'),
    ],
    (5, 1): [
        ('Wie lang ist ein SMD-Widerstand von 4 mm auf der Zeichnung 5:1?', '20 mm. Bei 5:1 nimmst du die echte Länge mal fünf, 4 mm mal fünf sind 20 mm. Der Widerstand ist auf der Zeichnung also 2 cm lang und gut zu sehen, in echt ist er kaum größer als ein Reiskorn.'),
        ('Warum sind SMD-Bauteile in 5:1 gut zu sehen?', 'Weil ein SMD-Bauteil in echt nur wenige Millimeter groß ist und in 5:1 fünfmal so viel Platz auf dem Blatt hat. So sieht man jeden Anschluss und kann prüfen, ob jedes Bauteil an der richtigen Stelle sitzt. Auf der echten Platine liegen die Bauteile dicht an dicht, auf der Zeichnung hat jedes Teil Luft.'),
        ('Wie genau muss ich bei einer Zeichnung in 5:1 messen?', 'Sehr genau, denn ein Millimeter daneben auf dem Blatt sind in echt schon 0,2 mm. Nimm ein Lineal mit Millimeter-Teilung und miss lieber zweimal nach. Bei so kleinen Teilen zählt jeder halbe Millimeter.'),
        ('Wie groß ist eine Mikroschraube von 2 mm auf der Zeichnung 5:1?', '10 mm. Bei 5:1 nimmst du die echte Länge mal fünf, 2 mm mal fünf sind 10 mm. Die Schraube ist auf der Zeichnung also einen Zentimeter lang, in echt passt sie auf eine Fingerspitze.'),
        ('Warum reicht 2:1 für einen SMD-Widerstand nicht?', 'Weil der Widerstand bei doppelter Größe nur 8 mm lang wäre und seine Anschlüsse immer noch winzig sind. In 5:1 ist er 20 mm lang und jeder Anschluss lässt sich einzeln zeichnen. Darum nimmt man 5:1, wenn das Teil so klein ist, dass man es bei 2:1 kaum noch erkennen würde.'),
        ('Wie groß ist ein Lager in echt, wenn es auf der Zeichnung 5:1 15 cm misst?', '3 cm. Teile die Länge auf dem Blatt durch fünf, 15 cm durch fünf sind 3 cm. Merk dir: 1 cm auf der Zeichnung sind genau 2 mm in echt.'),
        ('Wie groß ist eine Feder von 6 mm in der Feinmechanik auf der Zeichnung 5:1?', '30 mm. Bei 5:1 nimmst du die echte Länge mal fünf, 6 mm mal fünf sind 30 mm. Die Feder ist auf der Zeichnung also 3 cm lang und jede Windung lässt sich einzeln zeichnen.'),
        ('Brauche ich eine Lupe für eine Zeichnung in 5:1?', 'Für die Zeichnung nicht, denn sie ist fünfmal so groß wie das echte Teil und gut zu lesen. Die Lupe brauchst du für das echte Teil, wenn du es in die Hand nimmst. Genau darum zeichnet man so kleine Teile in 5:1: Auf dem Blatt sieht man sie ohne Lupe.'),
    ],
    (10, 1): [
        ('Wie groß ist ein Gewinde M2 mit 0,4 mm Steigung auf der Zeichnung 10:1?', '4 mm. Bei 10:1 nimmst du die echte Länge mal zehn, 0,4 mm mal zehn sind 4 mm. Die Steigung ist auf der Zeichnung also gut zu sehen, in echt ist sie kaum zu erkennen.'),
        ('Warum ist 10:1 so leicht umzurechnen?', 'Weil sich nur die Einheit ändert: 1 mm in echt wird auf der Zeichnung zu 1 cm. Die Zahl bleibt gleich, du musst fast nichts rechnen. Darum ist 10:1 so beliebt für winzige Details.'),
        ('Was ist ein Einzeldetail in 10:1?', 'Ein Einzeldetail ist ein kleines Stück aus der Gesamtansicht, das man herauslöst und daneben zehnfach vergrößert zeichnet. Typisch sind ein Freistich, eine Fase oder eine Dichtungsnut. So sieht man das Detail genau, ohne dass die ganze Zeichnung riesig wird.'),
        ('Warum zeichnet man Insekten in der Schule in 10:1?', 'Weil ein Käferbein oder ein Flügel in echt nur wenige Millimeter groß ist. In 10:1 ist es auf dem Blatt zehnmal so groß und man kann jede Einzelheit sehen und beschriften. Auch Samen und Blattdetails zeichnet man so, um sie im Unterricht zu zeigen.'),
        ('Wie klein muss ein Teil für den Maßstab 10:1 sein?', 'Kleiner als etwa 3 cm, denn ein Teil von 3 cm ist auf der Zeichnung schon 30 cm lang und passt nicht mehr auf ein A4-Blatt. Ein Teil von 5 mm ist dagegen ideal, es ist auf der Zeichnung 5 cm groß. 10:1 ist der Maßstab für einzelne Details, nicht für ganze Bauteile.'),
        ('Wofür nutzt ein Uhrmacher den Maßstab 10:1?', 'Um die kleinsten Teile einer Uhr zu zeichnen, zum Beispiel die Zähne eines winzigen Zahnrads oder die Spitze einer Unruh. In 10:1 ist jedes Teil zehnmal so groß auf dem Blatt und lässt sich genau planen. So kann der Uhrmacher auch Teile bauen, die man mit bloßem Auge kaum sieht.'),
        ('Wie dick ist ein Draht in echt, wenn er auf der Zeichnung 10:1 6 cm misst?', '6 mm. Teile die Länge auf dem Blatt durch zehn, 6 cm durch zehn sind 6 mm. Bei 10:1 wird aus Zentimetern auf dem Blatt einfach Millimeter in echt.'),
        ('Wie groß ist eine Verzahnung in 10:1 zu sehen?', 'Zehnmal so groß wie in echt, jeder Zahn ist einzeln zu erkennen. Ein Zahn von 2 mm Höhe ist auf der Zeichnung 2 cm hoch und lässt sich genau vermessen. Darum zeichnet man Zahnräder und Gewinde oft als Einzeldetail in 10:1.'),
    ],
}


# More-tools grid for the generated scale pages: every tool that is live NOW
# as a live link (hrefs relative to a scale page, one level deeper than the
# template). Tools still "Bald da" are NOT listed here - when one goes live,
# add its card here and re-run; the grid below replaces the template's grid
# wholesale, so the template's own card set never leaks stale "Bald da"
# entries into the scale pages.

def fmt_area(real_cm2):
    """Real area in the unit a reader expects: cm², m² or km²."""
    if real_cm2 >= 1e10:
        return f"{fmt_de(real_cm2 / 1e10)} km²"
    if real_cm2 >= 10000:
        return f"{fmt_de(real_cm2 / 10000)} m²"
    return f"{fmt_de(real_cm2)} cm²"


def fmt_volume(real_cm3):
    """Real volume in cm³, Liter, m³ or km³, whichever reads best."""
    if real_cm3 >= 1e15:
        return f"{fmt_de(real_cm3 / 1e15)} km³"
    if real_cm3 >= 1e6:
        return f"{fmt_de(real_cm3 / 1e6)} m³"
    if real_cm3 >= 1000:
        return f"{fmt_de(real_cm3 / 1000)} Liter"
    return f"{fmt_de(real_cm3)} cm³"


def short_noun(noun):
    """'Ein Güterwagen' -> 'Güterwagen'; 'Zwei Hütten' -> 'Hütten'."""
    return noun.split(" ", 1)[1]


def practice_tasks(key, factor, label, on):
    """Fix 2: four practice tasks in this scale's own world.

    Types rotate by scale position so neighbouring pages do not even
    share the task order; objects and numbers are per-scale (WORLD),
    answers computed here. Returns (intro, [details-html, ...]).
    """
    w = WORLD[key]
    idx = SCALES.index(key)
    enlargement = key[0] > 1
    f = fmt_de(factor)

    def fwd():
        noun, cm = w["fwd"]
        real_cm = cm * factor
        real = fmt_real(real_cm)
        variants = [
            (f"Wie lang ist {short_noun(noun)} in echt?",
             f"{noun} ist {on} {fmt_de(cm)} cm lang. Der Maßstab ist {label}. Wie lang ist das in echt?",
             f"{fmt_de(cm)} cm × {f} = {fmt_de(real_cm)} cm = {real}. In echt sind es {real}."),
            (f"{short_noun(noun)}: Plan oder Wirklichkeit?",
             f"{noun} misst {on} {fmt_de(cm)} cm, Maßstab {label}. Was misst du in echt?",
             f"Mal die Maßstabszahl: {fmt_de(cm)} cm × {f} = {fmt_de(real_cm)} cm, also {real} in echt."),
            (f"Von {on.split()[-1]} in die Wirklichkeit",
             f"{noun} misst {on} genau {fmt_de(cm)} cm, gezeichnet im Maßstab {label}. Wie groß ist es wirklich?",
             f"{fmt_de(cm)} × {f} = {fmt_de(real_cm)}, in Zentimetern gerechnet. Das sind {real} in echt."),
            (f"Miss nach: {short_noun(noun)}",
             f"Leg dein Lineal an: {noun} ist {on} {fmt_de(cm)} cm lang, Maßstab {label}. Rechne die echte Länge aus.",
             f"Die echte Länge ist {fmt_de(cm)} cm × {f} = {real}."),
        ]
        return variants[idx % 4]

    def rev():
        noun, real_cm = w["rev"]
        draw_cm = real_cm / factor
        real = fmt_real(real_cm)
        plural = noun.startswith("Zwei ")
        ist = "sind" if plural else "ist"
        conv = "" if real == f"{fmt_de(real_cm)} cm" else f"{real} sind {fmt_de(real_cm)} cm. "
        variants = [
            (f"Wie lang wird {short_noun(noun)} {on}?",
             f"{noun} {ist} in echt {real} lang. Wie lang wird es {on}, wenn der Maßstab {label} ist?",
             f"{conv}{fmt_de(real_cm)} cm ÷ {f} = {fmt_de(draw_cm)} cm {on}."),
            (f"{short_noun(noun)} zeichnen",
             f"Du zeichnest im Maßstab {label}: {noun} {ist} in echt {real} lang. Wie lang wird deine Zeichnung?",
             f"Teile durch die Maßstabszahl: {fmt_de(real_cm)} cm ÷ {f} = {fmt_de(draw_cm)} cm."),
            (f"Von der Wirklichkeit {on}",
             f"In echt misst es {real}, der Maßstab ist {label}. Wie viele Zentimeter brauchst du {on} dafür?",
             f"Erst in Zentimeter: {real} = {fmt_de(real_cm)} cm. Dann {fmt_de(real_cm)} ÷ {f} = {fmt_de(draw_cm)} cm {on}."),
            (f"Platzfrage: {short_noun(noun)}",
             f"{noun} {ist} {real} lang und soll im Maßstab {label} {on}. Passt es auf ein Blatt mit 30 cm Breite?",
             f"{fmt_de(real_cm)} cm ÷ {f} = {fmt_de(draw_cm)} cm {on}. "
             + ("Ja, das passt." if draw_cm <= 30 else "Nein, dafür brauchst du ein größeres Blatt.")),
        ]
        return variants[(idx + 1) % 4]

    def ratio():
        noun, cm = w["ratio"]
        real_cm = cm * factor
        real = fmt_real(real_cm)
        variants = [
            ("Welcher Maßstab ist das?",
             f"{noun} ist {on} {fmt_de(cm)} cm lang und in echt {real}. Welcher Maßstab steckt dahinter?",
             f"{real} sind {fmt_de(real_cm)} cm. {fmt_de(real_cm)} cm ÷ {fmt_de(cm)} cm = {f}. Der Maßstab ist {label}."),
            ("Maßstab gesucht",
             f"Auf einem alten Blatt steht kein Maßstab. {noun} misst {on} {fmt_de(cm)} cm, in echt {real}. Finde den Maßstab.",
             f"Echte Länge durch Plan-Länge: {fmt_de(real_cm)} ÷ {fmt_de(cm)} = {f}, also {label}."),
            ("Detektivarbeit am Blatt",
             f"{fmt_de(cm)} cm {on} stehen für {real} in echt. Welcher Maßstab wurde hier benutzt?",
             f"Rechne beides in Zentimetern: {fmt_de(real_cm)} cm ÷ {fmt_de(cm)} cm = {f}. Antwort: {label}."),
            ("Ohne Angabe, nur mit Lineal",
             f"Du weißt nur: {noun} ist {on} {fmt_de(cm)} cm lang, in echt {real}. Welcher Maßstab ist das?",
             f"{fmt_de(real_cm)} cm ÷ {fmt_de(cm)} cm = {f}. Der Maßstab ist {label}."),
        ]
        return variants[(idx + 2) % 4]

    def area_task():
        noun, a, b = w["area"]
        plan = a * b
        real_cm2 = plan * factor * factor
        real = fmt_area(real_cm2)
        variants = [
            (f"Fläche: {short_noun(noun)}",
             f"{noun} ist {on} {fmt_de(a)} cm lang und {fmt_de(b)} cm breit, Maßstab {label}. Wie groß ist die Fläche in echt?",
             f"{"Im" if on == "im Modell" else on.capitalize()} sind es {fmt_de(a)} × {fmt_de(b)} = {fmt_de(plan)} cm². "
             f"Fläche rechnet zum Quadrat: {fmt_de(plan)} cm² × {f}² = {fmt_de(real_cm2)} cm² = {real}."),
            ("Fläche ist nicht Länge",
             f"Ein Rechteck {on}: {fmt_de(a)} cm mal {fmt_de(b)} cm, Maßstab {label}. Wie groß ist es in echt?",
             f"Erst die Plan-Fläche: {fmt_de(plan)} cm². Dann mal {f}², nicht nur mal {f}: "
             f"{fmt_de(real_cm2)} cm², also {real}."),
            (f"{short_noun(noun)}: Fläche ausrechnen",
             f"{noun} misst {on} {fmt_de(a)} cm × {fmt_de(b)} cm. Der Maßstab ist {label}. Wie groß ist die Fläche in echt?",
             f"{fmt_de(plan)} cm² × {f}² = {real} in echt."),
            ("Zum Quadrat, nicht einfach mal",
             f"Bei {label} ist eine Fläche {on} {fmt_de(a)} cm lang und {fmt_de(b)} cm breit. Wie groß ist sie wirklich?",
             f"Plan-Fläche {fmt_de(plan)} cm², mal die Maßstabszahl zum Quadrat: "
             f"{fmt_de(plan)} × {f}² = {fmt_de(real_cm2)} cm² = {real}."),
        ]
        return variants[(idx + 3) % 4]

    makers = [fwd, rev, ratio, area_task]
    order = makers[idx % 4:] + makers[:idx % 4]
    tasks = []
    for n, make in enumerate(order, 1):
        title, question, solution = make()
        tasks.append(
            f'<details><summary>Aufgabe {n}: {title}</summary>'
            f'<p>{question}</p>'
            f'<p><strong>Lösung:</strong> {solution}</p></details>')
    intros = [
        f"Vier Aufgaben nur für den Maßstab {label}, mit Zahlen aus seiner Welt. Tipp auf die Aufgabe, dann siehst du die Lösung.",
        f"Üben mit {label}: vier Aufgaben, von leicht nach knifflig. Die Lösung steht unter jeder Aufgabe.",
        f"Jetzt du: vier Rechnungen im Maßstab {label}. Erst selbst denken, dann auf die Aufgabe tippen.",
        f"Vier kleine Aufgaben rund um {label}. Wer sie alle schafft, kann den Maßstab.",
    ]
    return intros[idx % 4], tasks


MORE_TOOLS = [
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 4 3 6v14l6-2 6 2 6-2V4l-6 2-6-2z"/><path d="M9 4v14M15 6v14"/></svg>', "Maßstabsrechner", "Vom Plan in die echte Welt und zurück. Eine Zahl eintippen, um beide Längen zu sehen.", "../"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 21h16"/><path d="M5 12h14v7a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-7z"/><path d="M9 9V6M12 9V5M15 9V6"/></svg>', "Altersrechner", "Wie alt bist du, auf den Tag genau? In Jahren, Monaten und Tagen, plus Countdown bis zum nächsten Geburtstag.", "../../altersrechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="3" width="12" height="13" rx="2"/><path d="M6 9h12"/><path d="M9 12.5h.01M15 12.5h.01"/><circle cx="9" cy="19" r="1.6"/><circle cx="15" cy="19" r="1.6"/></svg>', "Modellbau-Maßstab", "H0, Spur N oder 1:72: Aus der echten Länge wird hier die Länge für dein Modell. Zum Beispiel: 12 Meter in echt sind bei 1:87 nur 13,8 cm.", "../modellbau/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M19 5 5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/></svg>', "Prozentrechner", "Rabatt, Erhöhung, Anteil, drei Zahlen, ein Ergebnis. Dauert ein paar Sekunden.", "../../prozentrechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v16M8 20h8M4 7h16"/><path d="M6 7l-2 4h4l-2-4zM18 7l-2 4h4l-2-4z"/></svg>', "BMI-Rechner", "Größe und Gewicht eintippen, Body-Mass-Index sehen und gleich dazu, wo du damit stehst.", "../../bmi-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/><path d="M7 14h2M11 14h2M15 14h2M7 17h2M11 17h2"/></svg>', "Tage-Rechner", "Wie viele Tage sind es noch bis zum Urlaub? Zwei Daten wählen, fertig, mit Wochen, Arbeitstagen und Wochentag.", "../../tage-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/></svg>', "Stunden-Rechner", "Von 8:00 bis 16:30, minus eine halbe Stunde Pause: Der Rechner zählt deine Arbeitszeit zusammen, auch nachts.", "../../stunden-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11l8-7 8 7"/><path d="M6 10v10h12V10"/><path d="M10 20v-5h4v5"/></svg>', "Indexmiete-Rechner", "Deine Miete steigt mit dem Preisindex. Hier rechnest du die neue Nettokaltmiete aus, mit Rechenweg und den Fristen, die gelten.", "../../indexmiete-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="1"/><path d="M4 12h16M12 4v16"/></svg>', "Quadratmeter-Rechner", "Fläche von Zimmern und Grundstücken, mit Verschnitt und Kosten.", "../../quadratmeter-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>', "Schlafzyklus-Rechner", "Besser aufwachen: Schlafenszeit in 90-Minuten-Schritten planen.", "../../schlafzyklus-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12v18l-2-1.5L14 21l-2-1.5L10 21l-2-1.5L6 21V3z"/><path d="M9 8h6M9 12h6"/></svg>', "Grundsicherungsgeld-Rechner", "Regelbedarf, Miete und Einkommen, schätze deinen Anspruch.", "../../buergergeld-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9l9-6 9 6"/><path d="M5 9v10M10 9v10M14 9v10M19 9v10"/><path d="M3 19h18M3 21h18"/></svg>', "Grundsteuer-Rechner", "Grundsteuer im Jahr aus Grundsteuerwert, Messzahl und Hebesatz, mit Rechenweg.", "../../grundsteuer-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18"/><path d="M7 15h4"/></svg>', "Kreditrechner", "Monatsrate, Zinsen und Gesamtkosten, mit Tilgungsplan.", "../../kreditrechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="11" rx="1.5"/><circle cx="12" cy="12.5" r="3"/><path d="M6.5 10v.01M17.5 15v.01"/></svg>', "Brutto-Netto-Rechner", "3.500 € brutto im Monat, was bleibt netto übrig? Der Rechner zieht Steuern und Abgaben ab.", "../../brutto-netto-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="8" r="3"/><path d="M3.5 20c.8-3.2 2.9-5 5.5-5s4.7 1.8 5.5 5"/><circle cx="17" cy="9" r="2.4"/><path d="M15.5 15.4c2.3.3 4.2 1.9 5 4.6"/></svg>', "Steuerklassenrechner", "III/V, IV/IV oder IV/IV mit Faktor, was bringt euch beiden mehr Netto im Monat?", "../../steuerklassenrechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3h12"/><path d="M6 21h12"/><path d="M8 3v3.5L12 11l4-4.5V3"/><path d="M8 21v-3.5L12 13l4 4.5V21"/></svg>', "Stundenlohn-Rechner", "Monatsgehalt in Stundenlohn umrechnen, brutto und netto pro Stunde, mit Mindestlohn-Check.", "../../stundenlohn-rechner/"),
    ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/><path d="M5 20h14"/></svg>', "Minijob-Rechner", "603 € Grenze 2026, 633 € ab 2027: Verdienst, Höchststunden, Rentenbeitrag und Arbeitgeberkosten.", "../../minijob-rechner/"),
]

# Link-density trim (2026-12-16): scale pages carried 101-103 links.
# More-tools grid keeps only the 6 most relevant cards (Minijob kept so its
# inbound count from scale pages survives); full list lives on the homepage.
_MORE_KEEP = {"../", "../modellbau/", "../../quadratmeter-rechner/",
              "../../prozentrechner/", "../../tage-rechner/", "../../minijob-rechner/"}
MORE_TOOLS = [e for e in MORE_TOOLS if e[3] in _MORE_KEEP]
assert len(MORE_TOOLS) == 6, MORE_TOOLS


def fmt_de(n):
    """Mimic Intl.NumberFormat('de-DE', {maximumSignificantDigits: 8})."""
    if n == 0:
        return "0"
    s = format(float(n), ".8g")
    if "e" in s or "E" in s:
        s = format(Decimal(s), "f")
    if "." in s:
        ip, dp = s.split(".")
    else:
        ip, dp = s, ""
    ip = f"{int(ip):,}".replace(",", ".")
    return ip + ("," + dp if dp else "")


def fmt_real(real_cm):
    """Same logic as app.js formatRealLength: >=100000 cm -> km, >=100 cm -> m.
    Below 1 cm -> mm (only reachable on enlargement pages)."""
    if real_cm < 1:
        return f"{fmt_de(real_cm * 10)} mm"
    if real_cm >= 100000:
        return f"{fmt_de(real_cm / 100000)} km"
    if real_cm >= 100:
        return f"{fmt_de(real_cm / 100)} m"
    return f"{fmt_de(real_cm)} cm"


def cm_raw(cm):
    return "%g" % cm


def rep(text, old, new, count=1):
    """Replace `old` with `new`, asserting it occurs exactly `count` times."""
    found = text.count(old)
    assert found == count, f"expected {count}x {old[:70]!r}, found {found}x"
    return text.replace(old, new, count)


def esc(s):
    return htmlmod.escape(s, quote=True)


def label_of(key):
    """Plain scale form, e.g. 1:1000 or 2:1 (no dot)."""
    num, den = key
    return f"{num}:{den}"


def label_de_of(key):
    """de-DE scale form, e.g. 1:1.000 or 2:1 (what the JS renders)."""
    num, den = key
    return f"{fmt_de(num)}:{fmt_de(den)}"


def slug_of(key):
    num, den = key
    return f"{num}-zu-{den}"


def build_page(key):
    num, den = key
    d = DATA[key]
    enlargement = num > 1
    # Drawing -> real multiplier: 50 for 1:50, 0.5 for 2:1. The calculator's
    # scale-denominator preset is this same factor.
    factor = den / num
    denom_str = str(int(factor)) if float(factor).is_integer() else repr(factor)
    label = label_of(key)          # scale form, e.g. 1:1000 or 2:1
    label_de = label_de_of(key)    # de-DE form, e.g. 1:1.000 (what the JS renders)
    slug = slug_of(key)
    canon = f"https://massklar-rechner.de/massstabsrechner/{slug}/"

    # Fix 4 (2026-12-12): every scale page gets its own title angle and
    # its own meta second half, so no two pages share a title template.
    w = WORLD[key]
    if enlargement:
        title = f"Maßstab {label} {w['suffix']} berechnen | maßklar"
    else:
        title = f"Maßstab {label} {w['suffix']} berechnen | maßklar"
    meta = (f"Maßstab {label} berechnen: 1 cm {d.get('meta_on', 'auf dem Plan')} sind "
            f"{d['one_cm']} in echt. {w['hook']}")
    assert len(title) <= 60, f"title length {len(title)} for {label}: {title!r}"
    assert 130 <= len(meta) <= 160, f"meta length {len(meta)} for {label}: {meta!r}"
    four_real = fmt_real(4 * factor)   # what 4 cm on the plan are in real life
    bar_real = fmt_real(2 * factor)    # what the 2 cm scale bar stands for
    # GEO: the paragraph under the title gives the direct, fact-checked answer.
    on = d.get("meta_on", "auf dem Plan")
    hero = (f"Bei {label} ist 1 cm {on} {d['one_cm']} in echt. "
            f"4 cm {on} sind {four_real} in echt.")

    # Static result defaults - must equal what app.js computes on load
    # (drawing 4 cm, scale factor, target "real"). Human default unit:
    # km from 1:25.000, m from 1:100, cm below, mm on enlargements.
    # Human default unit, same threshold as app.js
    # defaultRealUnitForScale: km from 1:25.000, m from 1:100, else cm.
    if enlargement:
        value = f"{fmt_de(40 * factor)} mm"
        real_unit = "mm"
    elif factor >= 25000:
        value = f"{fmt_de(0.04 * factor / 1000)} km"
        real_unit = "km"
    elif factor >= 100:
        value = f"{fmt_de(0.04 * factor)} m"
        real_unit = "m"
    else:
        value = f"{fmt_de(4 * factor)} cm"
        real_unit = "cm"
    context = f"4 cm {on} sind bei {label_de} in echt {value} lang."
    # The "also" line lists the metric units EXCEPT the selected one
    # (app.js alsoInOtherUnits).
    _units = {"mm": 40 * factor, "cm": 4 * factor,
              "m": 0.04 * factor, "km": 0.00004 * factor}
    also = "Das sind auch: " + " · ".join(
        f"{fmt_de(v)} {u}" for u, v in _units.items() if u != real_unit)
    formula = f"4 cm × {fmt_de(factor)} = {fmt_de(4 * factor)} cm"

    # FAQ 1 & 2 rewritten for this scale.
    faq1_q = f"Was bedeutet ein Maßstab von {label}?"
    if key == (1, 1):
        # 1:1 ist Originalgröße: weder verkleinert noch vergrößert -
        # die generische "x-mal kleiner"-Formulierung wäre hier Unsinn.
        faq1_a = ("1 cm auf der Zeichnung sind 1 cm in echt. "
                  "Stell dir vor: Die Zeichnung ist genauso groß wie das echte Teil, "
                  "hier wird nichts verkleinert und nichts vergrößert.")
        faq2_q = f"Muss ich bei {label} überhaupt umrechnen?"
        faq2_a = ("Nein. 4 cm auf der Zeichnung sind 4 cm in echt, "
                  "mal 1 und geteilt durch 1 bleibt jede Zahl gleich. "
                  "Der Rechner zeigt dir das gleiche Ergebnis, falls du es prüfen willst.")
    elif enlargement:
        faq1_a = (f"1 cm auf der Zeichnung sind {d['one_cm']} in echt. "
                  f"Stell dir vor: Alles auf dem Papier ist {fmt_de(num)}-mal größer als in echt.")
        faq2_q = f"Wie rechne ich {label} auf einer Zeichnung um?"
        faq2_a = (f"Teil die Strecke auf der Zeichnung durch {fmt_de(num)}. "
                  f"4 cm auf der Zeichnung sind {fmt_real(4 * factor)} in echt. "
                  f"Der Rechner macht das für dich.")
    else:
        faq1_a = (f"1 cm auf dem Plan sind {fmt_de(factor)} cm in echt"
                  + (f", also {d['one_cm']}." if factor >= 100 else ".")
                  + f" Stell dir vor: Alles auf dem Papier ist {fmt_de(factor)}-mal kleiner als in echt.")
        faq2_q = f"Wie rechne ich {label} auf einer Karte um?"
        if 4 * factor >= 100:
            verb = "ist" if four_real in ("1 m", "1 km") else "sind"
            faq2_a = (f"Nimm die Strecke auf der Karte mal {fmt_de(factor)}. "
                      f"4 cm auf der Karte sind {fmt_de(4 * factor)} cm, das {verb} {four_real} in echt. "
                      f"Der Rechner macht das für dich.")
        else:
            faq2_a = (f"Nimm die Strecke auf der Karte mal {fmt_de(factor)}. "
                      f"4 cm auf der Karte sind {fmt_de(4 * factor)} cm in echt. "
                      f"Der Rechner macht das für dich.")

    html = TEMPLATE_HTML.read_text(encoding="utf-8")
    # JSON-LD: the template's injected blocks (FAQPage 14, HowTo, BreadcrumbList)
    # describe the MAIN tool page, not this scale page - strip them all; the
    # per-scale blocks are rebuilt fresh at the end of build_page.
    html = re.sub(r'    <script type="application/ld\+json">.*?</script>\n', '', html, flags=re.DOTALL)
    assert 'application/ld+json' not in html, "JSON-LD strip failed"
    # Hub-only sections (2026-12-01): the Baupläne + Modellbau reference
    # blocks live only on the hub page - strip them from scale pages so the
    # same generic content doesn't repeat on all 33 scale pages.
    html, n = re.subn(r'    <!-- HUB-ONLY-START -->.*?    <!-- HUB-ONLY-END -->\n', '', html, count=1, flags=re.DOTALL)
    # hub cut 2026-12-18 removed HUB-ONLY markers; strip is optional now
    css_version = re.search(r'href="\.\./styles\.min\.css\?v=(\d+)"', html).group(1)

    # --- head: title / meta / canonical / og / JSON-LD ---
    html = rep(html, "<title>Maßstabsrechner: Maßstab berechnen und umrechnen | maßklar</title>",
               f"<title>{esc(title)}</title>")
    html = rep(html, '<meta name="description" content="Maßstabsrechner: Aus 4 cm auf dem Plan werden 1 km in echt. Maßstab berechnen und umrechnen für Karten, Grundrisse und Baupläne, kostenlos.">',
               f'<meta name="description" content="{esc(meta)}">')
    html = rep(html, '<link rel="canonical" href="https://massklar-rechner.de/massstabsrechner/">',
               f'<link rel="canonical" href="{canon}">')
    html = rep(html, '<meta property="og:title" content="Maßstabsrechner: Maßstab berechnen und umrechnen | maßklar">',
               f'<meta property="og:title" content="{esc(title)}">')
    html = rep(html, '<meta property="og:description" content="Maßstabsrechner: Aus 4 cm auf dem Plan werden 1 km in echt. Maßstab berechnen und umrechnen für Karten, Grundrisse und Baupläne, kostenlos.">',
               f'<meta property="og:description" content="{esc(meta)}">')
    html = rep(html, '<meta property="og:url" content="https://massklar-rechner.de/massstabsrechner/">',
               f'<meta property="og:url" content="{canon}">')
    html = rep(html, '<meta name="twitter:title" content="Maßstabsrechner: Maßstab berechnen und umrechnen | maßklar">',
               f'<meta name="twitter:title" content="{esc(title)}">')
    html = rep(html, '<meta name="twitter:description" content="Maßstabsrechner: Aus 4 cm auf dem Plan werden 1 km in echt. Maßstab berechnen und umrechnen für Karten, Grundrisse und Baupläne, kostenlos.">',
               f'<meta name="twitter:description" content="{esc(meta)}">')
    # og:image, og:site_name, twitter:card and twitter:image are identical on
    # every scale page (absolute URL / site name / summary_large_image), so
    # they ride along from the template unchanged - no rep needed.
    html = rep(html, f'<link rel="stylesheet" href="../styles.min.css?v={css_version}">',
               f'<link rel="stylesheet" href="../../styles.min.css?v={css_version}">')
    # Cookie-Banner (2026-11-27): Skript und Datenschutz-Link im Banner
    # eine Ebene tiefer - wie der Stylesheet-Link oben.
    html = rep(html, '<script src="../assets/cookie-consent.min.js?v=4" defer></script>',
               '<script src="../../assets/cookie-consent.min.js?v=4" defer></script>')
    # Consent-gated time.js (2026-12-20): inert placeholder in the hub
    # template uses ../assets/time.js, scale pages sit one level deeper.
    html = rep(html, '<script type="text/plain" data-consent-tracker data-src="../assets/time.js"></script>',
               '<script type="text/plain" data-consent-tracker data-src="../../assets/time.js"></script>')
    # Nav-Overflow (2026-12-12): Mehr-Dropdown, gleiches Muster.
    html = rep(html, '<script src="../assets/nav-overflow.min.js?v=1" defer></script>',
               '<script src="../../assets/nav-overflow.min.js?v=1" defer></script>')
    # Maßstab-Figuren (Chart + Tabelle, 2026-11-30): ohne diese Reps zeigen
    # die Bilder auf massstabsrechner/assets/ - das gibt es nicht (404 auf
    # allen Skalen-Seiten, gefunden im QA 2026-11-30).
    html = rep(html, '<img src="../assets/massstab-1-cm-auf-dem-plan.svg"',
               '<img src="../../assets/massstab-1-cm-auf-dem-plan.svg"')
    html = rep(html, '<img src="../assets/massstab-tabelle-1-cm.svg"',
               '<img src="../../assets/massstab-tabelle-1-cm.svg"')
    # WebMCP-Tool (2026-11-27): gleiches Muster wie der Cookie-Skript.
    html = rep(html, '<script src="../assets/webmcp.min.js?v=4" defer></script>',
               '<script src="../../assets/webmcp.min.js?v=4" defer></script>')
    html = rep(html, '<a class="cookie-banner-link" href="../datenschutz.html">',
               '<a class="cookie-banner-link" href="../../datenschutz.html">')
    # Font preloads are one level deeper on scale pages (template uses ../fonts/).
    # system fonts since 2026-12-18: no font preloads in template
    # Logo + favicon assets are one level deeper on scale pages too.
    # Header logo only (width=30 - the footer logo is width=26 and is
    # handled by the footer-block rewrite below; replacing both here
    # would double-prefix the footer one).
    html = rep(html, '<img class="brand-img" src="../assets/logo-mark.svg" width="30" height="30" alt="">',
               '<img class="brand-img" src="../../assets/logo-mark.svg" width="30" height="30" alt="">')
    html = rep(html, '<link rel="icon" type="image/svg+xml" href="../assets/favicon.svg">',
               '<link rel="icon" type="image/svg+xml" href="../../assets/favicon.svg">')
    # (FAQPage + BreadcrumbList + HowTo are rebuilt fresh per scale at the
    # end of build_page - the template's blocks were stripped above.)

    # --- nav / footer links: one level deeper ---
    html = rep(html, '<a class="brand" href="../" aria-label="Maßklar Startseite">',
               '<a class="brand" href="../../" aria-label="Maßklar Startseite">')
    # --- footer: the whole block goes one level deeper (every href/src
    # prefix ../ -> ../../). This replaces the old single-link footer rep:
    # the footer now has many links, so the block is rewritten at once.
    # It runs AFTER the logo rep above (count=1: header logo only),
    # so the footer logo's ../ is still untouched when this runs.
    _fm = re.search(r'    <footer class="site-footer">.*?</footer>', html, flags=re.DOTALL)
    assert _fm, "footer block not found"
    _block = _fm.group(0).replace('href="../', 'href="../../').replace('src="../', 'src="../../')
    html = html[:_fm.start()] + _block + html[_fm.end():]
    # Header nav: Ratgeber + Kontakt links, one level deeper too.
    html = rep(html, '<a href="../ratgeber/">Ratgeber</a>',
               '<a href="../../ratgeber/">Ratgeber</a>')
    html = rep(html, '<a href="../ueber-massklar.html">Was ist maßklar?</a>',
               '<a href="../../ueber-massklar.html">Was ist maßklar?</a>')
    # Header CTA (Kontakt button): one level deeper too.
    html = html.replace('<a href="#beispiele">Beispiele</a>', '<a href="#rechenbeispiele">Beispiele</a>')
    html = html.replace('<a href="#tabelle">Tabelle</a>', '<a href="#laengen">Tabelle</a>')
    html = rep(html, '<a class="header-cta" href="../kontakt.html">Kontakt</a>',
               '<a class="header-cta" href="../../kontakt.html">Kontakt</a>')
    html = rep(html, '<a href="../">Alle Rechner</a>', '<a href="../../">Alle Rechner</a>')
    # --- more-tools grid: rebuild it from MORE_TOOLS (all live tools as live
    # links). The template's own grid is stale for scale pages - it once listed
    # Prozent/BMI as "Bald da" and lacks Tage/Stunden - so it is replaced
    # wholesale instead of patching individual hrefs.
    grid = ('        <div class="tool-grid">\n' + "\n".join(
        f'          <a class="tool-card" href="{href}"><span class="tool-icon" aria-hidden="true">{icon}</span><span class="tool-text"><span class="tool-title">{esc(title)}</span><span class="tool-desc">{esc(desc)}</span></span><span class="tool-arrow" aria-hidden="true">↗</span></a>'
        for icon, title, desc, href in MORE_TOOLS) + '\n        </div>')
    html, n = re.subn(r'        <div class="tool-grid">.*?</div>',
                      grid.replace("\\", "\\\\"), html, count=1, flags=re.DOTALL)
    assert n == 1, "more-tools grid not replaced"
    assert "tool-card--soon" not in html and "Bald da" not in html, "stale Bald da survived grid replacement"
    for _, _, _, href in MORE_TOOLS:
        assert f'href="{href}"' in html, f"more-tools link missing: {href}"
    html = rep(html, '<p class="more-tools-link"><a href="../">Alle Rechner ansehen',
               '<p class="more-tools-link"><a href="../../">Alle Rechner ansehen')
    # Ratgeber text-links in more-tools: one level deeper on scale pages.
    html = rep(html, '<a href="../ratgeber/was-ist-ein-massstab/">',
               '<a href="../../ratgeber/was-ist-ein-massstab/">')
    html = rep(html, '<a href="../ratgeber/massstab-berechnen/">',
               '<a href="../../ratgeber/massstab-berechnen/">')
    # Quadratmeter link in the visible "Fläche" guide step: deepen its href.
    html = rep(html, '<a href="../quadratmeter-rechner/">',
               '<a href="../../quadratmeter-rechner/">')

    # --- enlargement pages: "Plan"/"Karte" -> "Zeichnung" in the calculator
    # and table wordings (the live JS gets the same treatment in build_js,
    # so the static defaults still match what app.js computes on load).
    if enlargement:
        html = rep(html, '<button type="button" aria-pressed="false" data-target="drawing" id="seg-drawing">Länge auf dem Plan</button>',
                   '<button type="button" aria-pressed="false" data-target="drawing" id="seg-drawing">Länge auf der Zeichnung</button>')
        # Default real unit mm, not km (see the static-defaults comment above).
        html = rep(html, '<option value="mm">mm</option><option value="cm">cm</option><option value="m">m</option><option value="km" selected>km</option>',
                   '<option value="mm" selected>mm</option><option value="cm">cm</option><option value="m">m</option><option value="km">km</option>')
        html = rep(html, '<label for="drawing-length">Länge auf dem Plan</label>',
                   '<label for="drawing-length">Länge auf der Zeichnung</label>')
        html = rep(html, '<select id="drawing-unit" name="drawingUnit" aria-label="Einheit der Länge auf Plan oder Karte">',
                   '<select id="drawing-unit" name="drawingUnit" aria-label="Einheit der Länge auf der Zeichnung">')
        html = rep(html, '<tr><th scope="col">Maßstab</th><th scope="col">1 cm auf dem Plan</th><th scope="col">10 cm auf dem Plan</th><th scope="col">Wofür?</th></tr>',
                   '<tr><th scope="col">Maßstab</th><th scope="col">1 cm auf der Zeichnung</th><th scope="col">10 cm auf der Zeichnung</th><th scope="col">Wofür?</th></tr>')
        html = rep(html, '<p class="table-intro">Die gängigen Längen auf der Karte und was sie in echt bedeuten. Die Tabelle rechnet mit, sobald du oben einen anderen Maßstab eintippst. Tipp eine Zeile an, und der Rechner nimmt genau diese Länge.</p>',
                   '<p class="table-intro">Die gängigen Längen auf der Zeichnung und was sie in echt bedeuten. Die Tabelle rechnet mit, sobald du oben einen anderen Maßstab eintippst. Tipp eine Zeile an, und der Rechner nimmt genau diese Länge.</p>')
        html = rep(html, '<p class="table-intro">Eine Fläche auf dem Plan ist viel kleiner als in echt, sie wächst mit dem Quadrat der Maßstabszahl. Tipp die Plan-Fläche und den Maßstab ein.</p>',
                   '<p class="table-intro">Eine Fläche auf der Zeichnung ist viel größer als in echt, sie wächst mit dem Quadrat der Vergrößerung. Tipp die Zeichnungs-Fläche und den Maßstab ein.</p>')
        html = rep(html, '<label for="area-plan">Fläche auf dem Plan</label>',
                   '<label for="area-plan">Fläche auf der Zeichnung</label>')
        html = rep(html, '<select id="area-plan-unit" aria-label="Einheit der Plan-Fläche">',
                   '<select id="area-plan-unit" aria-label="Einheit der Zeichnungs-Fläche">')
        html = rep(html, '<p class="result-context" id="area-result-context">12 cm² auf dem Plan sind bei 1:100 in echt 12 m² groß.</p>',
                   '<p class="result-context" id="area-result-context">12 cm² auf der Zeichnung sind bei 1:100 in echt 12 m² groß.</p>')
        # Length-table column headers (3 tables).
        assert html.count('<th scope="col">Auf der Karte</th>') == 3, "length-table headers"
        html = html.replace('<th scope="col">Auf der Karte</th>', '<th scope="col">Auf der Zeichnung</th>')

    # --- hero ---
    html = rep(html, "<h1>Maßstabsrechner.<br><span>Für Karten, Grundrisse und Modelle.</span></h1>",
               f"<h1>Maßstab {label}.<br><span>{d['use_line']}</span></h1>")
    html = rep(html, '<p class="hero-description">Ein Maßstab beschreibt, <strong>wie viel kleiner etwas gezeichnet ist als in echt</strong>. Bei 1:25.000 ist 1 cm auf der Karte 250 m in echt. Echte Länge = Plan-Länge × Maßstabszahl.</p>',
               f'<p class="hero-description">{hero}</p>')

    # --- calculator defaults + static result ---
    html = rep(html, 'id="scale-denominator" name="scale" type="number" min="0" step="any" value="25000"',
               f'id="scale-denominator" name="scale" type="number" min="0" step="any" value="{denom_str}"')
    html = rep(html, '<div class="result-value" id="result-value">1 km</div>',
               f'<div class="result-value" id="result-value">{value}</div>')
    html = rep(html, '<p class="result-context" id="result-context">4 cm auf der Karte sind bei 1:25.000 in echt 1 km lang.</p>',
               f'<p class="result-context" id="result-context">{context}</p>')
    html = rep(html, '<p class="result-also" id="result-also">Das sind auch: 1.000.000 mm · 100.000 cm · 1.000 m</p>',
               f'<p class="result-also" id="result-also">{also}</p>')
    html = rep(html, '<span id="result-formula">4 cm × 25.000 = 100.000 cm</span>',
               f'<span id="result-formula">{formula}</span>')
    # --- worked example (#rechenweg): per-scale, same shape, own numbers ---
    # The template carries the hub's own 1:25.000 example; each scale page
    # gets the same block with its own scale (label), its own location word
    # (on), the tool's own formula line, and the tool's own result
    # (four_real). Enlargements use factor < 1, so 2:1 reads
    # "4 cm × 0,5 = 2 cm", matching the tool's result-formula line.
    html = rep(html, '<p class="worked-example-title">Ein Beispiel: Du misst 4 cm auf der Karte, der Maßstab ist 1:25.000.</p>',
               f'<p class="worked-example-title">Ein Beispiel: Du misst 4 cm {on}, der Maßstab ist {label}.</p>')
    html = rep(html, '<li>Du misst 4 cm auf der Karte.</li>',
               f'<li>Du misst 4 cm {on}.</li>')
    html = rep(html, '<li>Mal die Maßstabszahl: 4 cm × 25.000 = 100.000 cm.</li>',
               f'<li>Mal die Maßstabszahl: {formula}.</li>')
    html = rep(html, '<li>100.000 cm sind <strong>1 km</strong>. So lang ist es in echt.</li>',
               f'<li>{fmt_de(4 * factor)} cm sind <strong>{four_real}</strong>. So lang ist es in echt.</li>')
    if enlargement:
        html = rep(html, '<noscript><p class="form-error">Diese Seite braucht JavaScript zum Rechnen. Ein Beispiel: 4 cm auf der Karte sind bei 1:25.000 in echt 1 km.</p></noscript>',
                   f'<noscript><p class="form-error">Diese Seite braucht JavaScript zum Rechnen. Ein Beispiel: 4 cm auf der Zeichnung sind bei {label} in echt {four_real}.</p></noscript>')
    else:
        html = rep(html, '<noscript><p class="form-error">Diese Seite braucht JavaScript zum Rechnen. Ein Beispiel: 4 cm auf der Karte sind bei 1:25.000 in echt 1 km.</p></noscript>',
                   f'<noscript><p class="form-error">Diese Seite braucht JavaScript zum Rechnen. Ein Beispiel: 4 cm auf der Karte sind bei {label} in echt {four_real}.</p></noscript>')

    # --- "Wofür nutzt man" section (new, after the calculator) ---
    wofuer = (f'      <section class="table-section" id="wofuer">\n'
              f'        <div class="quick-title"><span class="eyebrow">Im Alltag</span><h2>Wofür nutzt man den Maßstab {label}?</h2></div>\n'
              f'        <p class="table-intro">{d["wofuer"]}</p>\n'
              f'        <p class="table-intro">{d["tipp"]}</p>\n'
              f'      </section>\n')
    # --- "Beispiel aus der Praxis" - reines CSS-Diagramm (nach dem Rechner) ---
    dg = DIAGRAM[key]
    diagram = (f'      <section class="table-section" id="beispiel">\n'
               f'        <div class="quick-title"><span class="eyebrow">Ein Beispiel aus der Praxis</span><h2>So sieht {label} aus.</h2></div>\n'
               f'        <p class="table-intro">{dg["intro"]}</p>\n'
               f'        <div class="diagram">\n'
               f'          <p class="diagram-size">{dg["draw"]} {dg["on"]}</p>\n'
               f'          <div class="diagram-box" style="width: {dg["w"]}%; aspect-ratio: {dg["ar"]};">'
               f'<span>{dg["name"]}</span></div>\n'
               f'          <p class="diagram-real">in echt: {dg["real"]}</p>\n'
               f'        </div>\n'
               f'      </section>\n')
    # --- Überblick section removed sitewide 2026-12-18 (user: no
    # overview under the hero; the Übersicht pill covers it). Strip
    # it if the template ever carries one again. ---
    html = re.sub(r'[ \t]*<section class="overview-section"[^>]*>.*?</section>\n',
                  '', html, flags=re.DOTALL)
    html = rep(html, '      </section>\n\n      <section class="quick-examples" id="beispiele">',
               '      </section>\n\n' + wofuer + diagram + '      <section class="quick-examples" id="beispiele">')

    # --- "Alle Maßstäbe" section -> "Andere Maßstäbe" (same list, siblings) ---
    # Link-density trim (2026-12-16): only the 12 nearest scales as chips
    # (was all 34 siblings); the hub linked in the intro lists every scale.
    _kf = key[1] / key[0]
    _near = sorted((s for s in SCALES if s != key),
                   key=lambda s: max((s[1] / s[0]) / _kf, _kf / (s[1] / s[0])))[:12]
    _show = [s for s in SCALES if s == key or s in _near]
    links = []
    for s in _show:
        text = f"Maßstab {label_de_of(s)}"
        if s == key:
            links.append(f'<span class="scale-chip" aria-current="page">{text}</span>')
        else:
            links.append(f'<a class="scale-chip" href="../{slug_of(s)}/">{text}</a>')
    # Related text-links (no cards): the guides for every scale, plus the
    # Modellbau tool + guide for the model scales (12, 16, 24, 35, 72, 87).
    # Blog guides (Grundriss/Luftlinie/Übungen) included so they are not
    # starved at 1 inbound link; anchors rotate by scale to stay natural.
    _rot = SCALES.index(key) % 3
    _grundriss = ('Grundriss-Maßstab lesen', 'Maßstab im Grundriss', 'Zimmer am Grundriss messen')[_rot]
    _luftlinie = ('Luftlinie auf der Karte', 'Kartenmaßstab und Luftlinie', 'Entfernung auf der Karte messen')[_rot]
    _uebungen = ('Maßstab-Übungen mit Lösungen', 'Übungsaufgaben zum Maßstab', 'Maßstab üben wie in der Schule')[_rot]
    related = ('Weiterlesen: <a href="../../ratgeber/was-ist-ein-massstab/">Was ist ein Maßstab?</a> · '
               '<a href="../../ratgeber/massstab-berechnen/">Maßstabsformel und Beispiele</a> · '
               '<a href="../../ratgeber/massstab-technische-zeichnung/">Maßstab in der technischen Zeichnung</a> · '
               f'<a href="../../ratgeber/grundriss-massstab-berechnen/">{_grundriss}</a> · '
               f'<a href="../../ratgeber/kartenmassstab-luftlinie-berechnen/">{_luftlinie}</a> · '
               f'<a href="../../ratgeber/massstab-uebungen-mit-loesungen/">{_uebungen}</a>')
    if key in ((1, 12), (1, 16), (1, 24), (1, 35), (1, 72), (1, 87), (1, 160), (1, 220)):
        related += (' · <a href="../modellbau/">Modellbau-Maßstab</a> · '
                    '<a href="../../ratgeber/modellgroesse-berechnen/">Modellgröße berechnen</a>')
    other = (f'      <section class="scale-links-section" id="massstaebe">\n'
             f'        <div class="section-heading"><p class="eyebrow">Nahe Maßstäbe</p><h2>Andere Maßstäbe.</h2></div>\n'
             f'        <p class="table-intro">Jeder Maßstab hat seine eigene Seite, mit Rechner, Längentabelle und einem Beispiel aus der Praxis. Zurück zum <a href="../">Maßstabsrechner</a>, oder schau dir die <a href="#anleitung">Formeln und Beispiele</a> an.</p>\n'
             f'        <div class="scale-carousel">\n'
             f'          <button class="scale-carousel-btn scale-carousel-prev" type="button" aria-label="Vorherige Maßstäbe">‹</button>\n'
             f'          <div class="scale-carousel-track">{"".join(links)}</div>\n'
             f'          <button class="scale-carousel-btn scale-carousel-next" type="button" aria-label="Weitere Maßstäbe">›</button>\n'
             f'        </div>\n'
             f'        <p class="scale-links">{related}</p>\n'
             f'      </section>')
    html = re.sub(r'      <section class="scale-links-section" id="massstaebe">.*?</section>',
                  other.replace("\\", "\\\\"), html, count=1, flags=re.DOTALL)
    assert 'id="massstaebe"' in html and other.split("\n")[0] in html

    # --- length table: title span + regenerate the 36 static rows ---
    html = rep(html, '<span id="length-table-scale">1:25.000</span>',
               f'<span id="length-table-scale">{label_de}</span>')
    chunks = [LENGTH_CM[i * 12:(i + 1) * 12] for i in range(3)]
    counter = {"i": 0}

    def _tbody(m):
        rows = chunks[counter["i"]]
        counter["i"] += 1
        body = "\n" + "\n".join(
            f'              <tr class="length-row" data-cm="{cm_raw(cm)}"><th scope="row">{fmt_de(cm)} cm</th><td>{fmt_real(cm * factor)}</td></tr>'
            for cm in rows) + "\n            "
        return m.group(1) + body + m.group(3)

    html, n = re.subn(r'(<table class="length-table">.*?<tbody>)(.*?)(</tbody>)',
                      _tbody, html, count=3, flags=re.DOTALL)
    assert n == 3, f"expected 3 length-table tbodys, got {n}"

    # --- guide: intro (+ worked example), steps 1-3 ---
    if key == (1, 1):
        # 1:1 ist Originalgröße: "verkleinert" wäre hier falsch.
        html = rep(html, '<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie stark die Wirklichkeit auf dem Papier verkleinert ist, bei 1:25.000 ist 1 cm auf der Karte 250 m in echt.</p>',
                   f"<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie groß etwas auf dem Papier ist im Vergleich zur Wirklichkeit, bei {label} ist 1 cm auf der Zeichnung {d['one_cm']} in echt. {d['example']}</p>")
    elif enlargement:
        html = rep(html, '<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie stark die Wirklichkeit auf dem Papier verkleinert ist, bei 1:25.000 ist 1 cm auf der Karte 250 m in echt.</p>',
                   f"<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie stark die Wirklichkeit auf dem Papier vergrößert ist, bei {label} ist 1 cm auf der Zeichnung {d['one_cm']} in echt. {d['example']}</p>")
    else:
        html = rep(html, '<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie stark die Wirklichkeit auf dem Papier verkleinert ist, bei 1:25.000 ist 1 cm auf der Karte 250 m in echt.</p>',
                   f"<p>Ein Maßstab ist ein Verhältnis: Er sagt dir, wie stark die Wirklichkeit auf dem Papier verkleinert ist, bei {label} ist 1 cm auf der Karte {d['one_cm']} in echt. {d['example']}</p>")
    # (search heading, display heading, step text): step 02's display title
    # is "auf der Zeichnung" on enlargement pages; the template's search
    # heading stays "auf dem Plan" for all pages.
    step_articles = [
        ("01", "Wie lang ist es in echt?", "Wie lang ist es in echt?", d["step1"]),
        ("02", "Wie lang wird es auf dem Plan?",
         "Wie lang wird es auf der Zeichnung?" if enlargement else "Wie lang wird es auf dem Plan?", d["step2"]),
        ("03", "Welcher Maßstab ist das?", "Welcher Maßstab ist das?", d["step3"]),
    ]
    for num, search_heading, heading, (text, eq) in step_articles:
        pat = re.compile(rf'<article class="guide-step"><span class="step-number">{num}</span><div><h3>{re.escape(search_heading)}</h3><p>.*?</p><span class="step-equation">.*?</span></div></article>')
        new = (f'<article class="guide-step"><span class="step-number">{num}</span><div><h3>{heading}</h3>'
               f'<p>{text}</p><span class="step-equation">{eq}</span></div></article>')
        html, n = pat.subn(new.replace("\\", "\\\\"), html, count=1)
        assert n == 1, f"guide step {num} not found once (found {n})"

    # --- Fix 3: guide steps 04/05 (Fläche/Volumen) in this scale's world ---
    area_noun, area_a, area_b = w["area"]
    plan_area = area_a * area_b
    real_area_cm2 = plan_area * factor * factor
    real_area = fmt_area(real_area_cm2)
    vol_noun, vol_edge = w["vol"]
    plan_vol = vol_edge ** 3
    real_vol_cm3 = plan_vol * factor ** 3
    real_vol = fmt_volume(real_vol_cm3)
    idx = SCALES.index(key)
    area_texts = [
        f"Bei einer Fläche nimmst du die Maßstabszahl <strong>mal sich selbst</strong>. {area_noun} ist {on} {fmt_de(area_a)} cm lang und {fmt_de(area_b)} cm breit, also {fmt_de(plan_area)} cm². Bei {label} sind das in echt {real_area}.",
        f"Flächen wachsen schneller als Längen: mal die Maßstabszahl <strong>zum Quadrat</strong>. {area_noun} misst {on} {fmt_de(area_a)} × {fmt_de(area_b)} cm, das sind {fmt_de(plan_area)} cm². In echt, bei {label}: {real_area}.",
        f"Vorsicht, Fläche ist nicht Länge: Die Maßstabszahl kommt <strong>zweimal</strong> in die Rechnung. {area_noun} hat {on} {fmt_de(area_a)} cm × {fmt_de(area_b)} cm = {fmt_de(plan_area)} cm². Bei {label} sind es in echt {real_area}.",
        f"Bei Flächen zählt die Maßstabszahl <strong>quadriert</strong>. {area_noun}: {fmt_de(area_a)} cm mal {fmt_de(area_b)} cm {on} sind {fmt_de(plan_area)} cm². Mit {label} werden daraus {real_area} in echt.",
    ]
    vol_texts = [
        f"Bei einem Volumen nimmst du die Maßstabszahl gleich dreimal: mal sich selbst, mal sich selbst. Stell dir {vol_noun} als Würfel vor, Kante {fmt_de(vol_edge)} cm {on}, also {fmt_de(plan_vol)} cm³. Bei {label} sind das in echt {real_vol}.",
        f"Volumen rechnet <strong>hoch drei</strong>. Ein Würfel wie {vol_noun} hat {on} eine Kante von {fmt_de(vol_edge)} cm, also {fmt_de(plan_vol)} cm³. In echt, bei {label}: {real_vol}.",
        f"Beim Volumen kommt die Maßstabszahl <strong>dreimal</strong> vor. {vol_noun} als Würfel gedacht: Kante {fmt_de(vol_edge)} cm {on} macht {fmt_de(plan_vol)} cm³. Mit {label} sind es in echt {real_vol}.",
        f"Ein Würfel zeigt es am besten: {vol_noun}, Kante {fmt_de(vol_edge)} cm {on}, Volumen {fmt_de(plan_vol)} cm³. Die Maßstabszahl hoch drei, und bei {label} hast du in echt {real_vol}.",
    ]
    step45 = [
        ("04", "Wie groß ist eine Fläche?", area_texts[idx % 4],
         f"{fmt_de(plan_area)} cm² × {fmt_de(factor)}² = {fmt_de(real_area_cm2)} cm² = {real_area}"),
        ("05", "Wie groß ist ein Volumen?", vol_texts[idx % 4],
         f"{fmt_de(plan_vol)} cm³ × {fmt_de(factor)}³ = {fmt_de(real_vol_cm3)} cm³ = {real_vol}"),
    ]
    for num45, heading45, text45, eq45 in step45:
        pat45 = re.compile(rf'<article class="guide-step"><span class="step-number">{num45}</span><div><h3>{re.escape(heading45)}</h3><p>.*?</p><span class="step-equation">.*?</span></div></article>')
        new45 = (f'<article class="guide-step"><span class="step-number">{num45}</span><div><h3>{heading45}</h3>'
                 f'<p>{text45}</p><span class="step-equation">{eq45}</span></div></article>')
        html, n45 = pat45.subn(new45.replace("\\", "\\\\"), html, count=1)
        assert n45 == 1, f"guide step {num45} not found once (found {n45})"

    # --- Fix 3b: area calculator defaults = this scale's area example ---
    # Static texts must equal what app.js calculateArea() renders on load.
    if real_area_cm2 >= 1e10:
        area_unit, area_unit_label, area_val = "km2", "km²", real_area_cm2 / 1e10
    elif real_area_cm2 >= 10000:
        area_unit, area_unit_label, area_val = "m2", "m²", real_area_cm2 / 10000
    else:
        area_unit, area_unit_label, area_val = "cm2", "cm²", real_area_cm2
    area_value_text = f"{fmt_de(area_val)} {area_unit_label}"
    html = rep(html, '<input id="area-plan" type="number" min="0" step="any" value="12" inputmode="decimal">',
               f'<input id="area-plan" type="number" min="0" step="any" value="{plan_area}" inputmode="decimal">')
    html = rep(html, '<input id="area-scale" type="number" min="0" step="any" value="100" inputmode="decimal" aria-label="Maßstabszahl">',
               f'<input id="area-scale" type="number" min="0" step="any" value="{denom_str}" inputmode="decimal" aria-label="Maßstabszahl">')
    if area_unit != "m2":
        html = rep(html, '<option value="cm2">cm²</option><option value="m2" selected>m²</option><option value="km2">km²</option>',
                   '<option value="cm2"' + (" selected" if area_unit == "cm2" else "") + '>cm²</option>'
                   '<option value="m2">m²</option>'
                   '<option value="km2"' + (" selected" if area_unit == "km2" else "") + '>km²</option>')
    html = rep(html, '<div class="result-value" id="area-result-value">12 m²</div>',
               f'<div class="result-value" id="area-result-value">{area_value_text}</div>')
    area_context_old = ('<p class="result-context" id="area-result-context">12 cm² auf der Zeichnung sind bei 1:100 in echt 12 m² groß.</p>'
                        if enlargement else
                        '<p class="result-context" id="area-result-context">12 cm² auf dem Plan sind bei 1:100 in echt 12 m² groß.</p>')
    html = rep(html, area_context_old,
               f'<p class="result-context" id="area-result-context">{fmt_de(plan_area)} cm² {on} sind bei {label_de} in echt {area_value_text} groß.</p>')
    html = rep(html, '<span id="area-result-formula">12 cm² × 100² = 120.000 cm² = 12 m²</span>',
               f'<span id="area-result-formula">{fmt_de(plan_area)} cm² × {fmt_de(factor)}² = {fmt_de(real_area_cm2)} cm² = {area_value_text}</span>')

    # --- FAQ 1 & 2 rewritten ---
    faq1_old = ('<details><summary>Was bedeutet ein Maßstab von 1:100?</summary>'
                '<p>1 cm auf dem Plan sind 100 cm in echt, also 1 m. Stell dir vor: Alles auf dem Papier ist 100-mal kleiner als in echt.</p></details>')
    faq1_new = (f'<details><summary>{faq1_q}</summary>'
                f'<p>{faq1_a}</p></details>')
    html = rep(html, faq1_old, faq1_new)
    faq2_old = ('<details><summary>Wie rechne ich 1:25.000 auf einer Karte um?</summary>'
                '<p>Nimm die Strecke auf der Karte mal 25.000. 4 cm auf der Karte sind 100.000 cm, das sind 1.000 m, also 1 km. Der Rechner macht das für dich.</p></details>')
    faq2_new = (f'<details><summary>{faq2_q}</summary>'
                f'<p>{faq2_a}</p></details>')
    html = rep(html, faq2_old, faq2_new)

    # --- FAQ 3-10: per-scale (Fix 1, 2026-12-08) ---
    # The template's 8 shared FAQs are replaced with this scale's own
    # questions. Scales without an entry yet keep the shared block.
    assert key in FAQ_PER_SCALE, f"no per-scale FAQs for {key}"
    for old, (q, a) in zip(FAQ_SHARED_OLD, FAQ_PER_SCALE[key]):
        html = rep(html, old,
                   f'<details><summary>{q}</summary><p>{a}</p></details>')
    html = rep(html, '<h2>Fragst du dich<br>das auch?</h2>',
               f'<h2>Fragen zum Maßstab {label}.</h2>')

    # --- "Rechenbeispiele" + "Vergleich" (neu, nach der Anleitung) ---
    on = d.get("meta_on", "auf dem Plan")
    dir_from = {"auf dem Plan": "Vom Plan", "im Modell": "Vom Modell",
                "auf der Karte": "Von der Karte",
                "auf der Zeichnung": "Von der Zeichnung"}[on]
    dir_from_low = {"auf dem Plan": "vom Plan", "im Modell": "vom Modell",
                    "auf der Karte": "von der Karte",
                    "auf der Zeichnung": "von der Zeichnung"}[on]
    dir_to = {"auf dem Plan": "auf den Plan", "im Modell": "ins Modell",
              "auf der Karte": "auf die Karte",
              "auf der Zeichnung": "auf die Zeichnung"}[on]
    fwd_eq = f"8 cm × {fmt_de(factor)} = {fmt_de(8 * factor)} cm"
    fwd_res = fmt_real(8 * factor)
    rev_eq = f"{fmt_de(8 * factor)} cm ÷ {fmt_de(factor)} = 8 cm"
    beispiele = (f'      <section class="table-section" id="rechenbeispiele">\n'
                 f'        <div class="quick-title"><span class="eyebrow">Zwei Rechnungen</span><h2>Rechenbeispiele für {label}.</h2></div>\n'
                 f'        <p class="table-intro">Einmal {dir_from_low} in die Wirklichkeit und einmal zurück. Die Rechnung ist immer die gleiche: mal die Maßstabszahl, oder geteilt durch sie.</p>\n'
                 f'        <div class="table-wrap">\n'
                 f'          <table class="scale-table scale-table--static">\n'
                 f'            <thead><tr><th scope="col">Richtung</th><th scope="col">Rechnung</th><th scope="col">Ergebnis</th></tr></thead>\n'
                 f'            <tbody>\n'
                 f'              <tr><th scope="row">{dir_from} in die Wirklichkeit</th><td>{fwd_eq}</td><td>{fwd_res}</td></tr>\n'
                 f'              <tr><th scope="row">Von der Wirklichkeit {dir_to}</th><td>{rev_eq}</td><td>8 cm</td></tr>\n'
                 f'            </tbody>\n'
                 f'          </table>\n'
                 f'        </div>\n'
                 f'      </section>\n')

    def _cmp_row(s):
        if s in DATA:
            one_cm, use = DATA[s]["one_cm"], DATA[s]["use_short"]
        else:
            one_cm, use = EXTRA_SCALES[s]
        if s == key:
            return (f'              <tr><th scope="row">{label_de_of(s)}</th><td>{one_cm}</td>'
                    f'<td>{use}</td></tr>')
        href = f"../{slug_of(s)}/" if s in SCALES else "../"
        return (f'              <tr><th scope="row"><a href="{href}">{label_de_of(s)}</a></th><td>{one_cm}</td>'
                f'<td>{use}</td></tr>')

    lo, hi = NEIGHBOURS[key]
    cmp_rows = "\n".join(_cmp_row(s) for s in sorted((lo, key, hi)))
    if enlargement:
        cmp_intro = (f"Je größer die Zahl vor dem Doppelpunkt ist, desto größer ist die Zeichnung, "
                     f"und desto kleiner ist das Teil, das du zeichnest. So liegt {label} zwischen seinen Nachbarn.")
    else:
        cmp_intro = (f"Je kleiner die Zahl hinter dem Doppelpunkt ist, desto größer ist der Plan, "
                     f"und desto mehr Details siehst du. So liegt {label} zwischen seinen Nachbarn.")
    vergleich = (f'      <section class="table-section" id="vergleich">\n'
                 f'        <div class="quick-title"><span class="eyebrow">Im Vergleich</span><h2>{label} oder doch ein anderer Maßstab?</h2></div>\n'
                 f'        <p class="table-intro">{cmp_intro}</p>\n'
                 f'        <div class="table-wrap">\n'
                 f'          <table class="scale-table scale-table--static">\n'
                 f'            <thead><tr><th scope="col">Maßstab</th><th scope="col">1 cm {on}</th><th scope="col">Wofür?</th></tr></thead>\n'
                 f'            <tbody>\n'
                 f'{cmp_rows}\n'
                 f'            </tbody>\n'
                 f'          </table>\n'
                 f'        </div>\n'
                 f'      </section>\n')
    html = rep(html, '      </section>\n\n      <section class="practice-section" id="ueben">',
               '      </section>\n\n' + beispiele + vergleich + '      <section class="practice-section" id="ueben">')

    # --- Fix 2: practice tasks in this scale's own world ---
    practice_intro, practice_list = practice_tasks(key, factor, label, on)
    html = rep(html, '<p class="table-intro">Vier Aufgaben zum Üben. Tipp auf die Aufgabe, dann siehst du die Lösung. Mehr Stoff gibt es bei den <a href="../ratgeber/massstab-uebungen-mit-loesungen/">Maßstab-Übungen mit Lösungen zum Ausdrucken</a>.</p>',
               f'<p class="table-intro">{practice_intro}</p>')
    practice_old = re.search(
        r'(<section class="practice-section" id="ueben">.*?<div class="faq-list">\n)(.*?)(\n        </div>\n      </section>)',
        html, flags=re.DOTALL)
    assert practice_old, "practice section not found"
    practice_new = ("\n".join("          " + task for task in practice_list))
    html = (html[:practice_old.start(2)] + practice_new + html[practice_old.end(2):])

    # --- Fix 3c: compare tool defaults = this scale vs its neighbour ---
    # Neighbour in the same family: next larger reduction, or for
    # enlargements the next larger enlargement (EXTRA_SCALES at the ends).
    pos = SCALES.index(key)
    if pos + 1 < len(SCALES) and (SCALES[pos + 1][0] > 1) == enlargement:
        cmp_key = SCALES[pos + 1]
    elif enlargement:
        cmp_key = (20, 1)
    elif key == (1, 200000):
        cmp_key = (1, 250000)
    else:
        cmp_key = SCALES[pos - 1]
    cmp_factor = cmp_key[1] / cmp_key[0]
    cmp_label_de = label_de_of(cmp_key)
    cmp_denom_str = str(int(cmp_factor)) if float(cmp_factor).is_integer() else repr(cmp_factor)
    cmp_result = 10 * factor / cmp_factor
    cmp_result_text = f"{fmt_de(cmp_result)} cm"
    html = rep(html, '<p class="table-intro">Du hast eine Route auf einer Karte gemessen und willst wissen, wie lang sie auf einer anderen Karte ist? Gib die Länge und die beiden Maßstäbe ein, der Rest geht von allein.</p>',
               f'<p class="table-intro">Gleiche Strecke, zwei Maßstäbe: 10 cm bei {label} sind bei {cmp_label_de} {"nur noch" if cmp_result < 10 else "sogar"} {cmp_result_text} lang. Trag deine eigenen Zahlen ein, der Rest geht von allein.</p>')
    html = rep(html, '<input id="compare-length" name="compareLength" type="number" min="0" step="any" value="3" inputmode="decimal">',
               '<input id="compare-length" name="compareLength" type="number" min="0" step="any" value="10" inputmode="decimal">')
    html = rep(html, '<input id="compare-scale-a" name="compareScaleA" type="number" min="0" step="any" value="25000" inputmode="decimal" aria-label="Maßstabszahl von Karte A">',
               f'<input id="compare-scale-a" name="compareScaleA" type="number" min="0" step="any" value="{denom_str}" inputmode="decimal" aria-label="Maßstabszahl von Karte A">')
    html = rep(html, '<input id="compare-scale-b" name="compareScaleB" type="number" min="0" step="any" value="50000" inputmode="decimal" aria-label="Maßstabszahl von Karte B">',
               f'<input id="compare-scale-b" name="compareScaleB" type="number" min="0" step="any" value="{cmp_denom_str}" inputmode="decimal" aria-label="Maßstabszahl von Karte B">')
    html = rep(html, '<div class="result-value" id="compare-result-value">1,5 cm</div>',
               f'<div class="result-value" id="compare-result-value">{cmp_result_text}</div>')
    html = rep(html, '<p class="result-context" id="compare-result-context">3 cm auf der Karte mit 1:25.000 sind auf der Karte mit 1:50.000 1,5 cm lang.</p>',
               f'<p class="result-context" id="compare-result-context">10 cm auf der Karte mit {label_de} sind auf der Karte mit {cmp_label_de} {cmp_result_text} lang.</p>')
    html = rep(html, '<span id="compare-result-formula">3 cm × (25.000 ÷ 50.000) = 1,5 cm</span>',
               f'<span id="compare-result-formula">10 cm × ({fmt_de(factor)} ÷ {fmt_de(cmp_factor)}) = {cmp_result_text}</span>')

    # --- per-scale section intros (uniqueness, 2026-12-12) ---
    suffix = w["suffix"]
    html = rep(html, '<p class="eyebrow"><span class="eyebrow-dot"></span> Der einfache Maßstabsrechner</p>',
               f'<p class="eyebrow"><span class="eyebrow-dot"></span> Maßstab {label} · {suffix}</p>')
    scale_table_intros = [
        f"Wo {label} in der Reihe steht, siehst du hier: alle gängigen Maßstäbe von klein nach groß, mit {d['one_cm']} für 1 cm {on} bei {label}. Tipp eine Zeile an, und der Rechner nimmt diesen Maßstab.",
        f"Die ganze Reihe auf einen Blick, von der Vergrößerung bis zur Weltkarte. {label} steht für {suffix}: 1 cm {on} sind {d['one_cm']} in echt. Eine Zeile antippen, und der Rechner stellt sich um.",
        f"Zum Vergleichen und Ausdrucken: die häufigsten Maßstäbe mit ihrem Wert für 1 cm. Bei {label} ({suffix}) sind das {d['one_cm']}. Tipp eine Zeile an, dann rechnet der Rechner damit weiter.",
        f"Hier ordnet sich {label} ein: links die Vergrößerungen, rechts die Karten. Für {suffix} gilt: 1 cm {on} gleich {d['one_cm']} in echt. Zeile antippen genügt, der Rechner übernimmt den Maßstab.",
    ]
    html = rep(html, '<p class="table-intro">Hier siehst du es auf einen Blick, von klein nach groß sortiert, für Karten, Grundrisse und technische Zeichnungen. Tipp eine Zeile an, und der Rechner rechnet mit genau diesem Maßstab weiter.</p>',
               f'<p class="table-intro">{scale_table_intros[idx % 4]}</p>')
    length_intros = [
        f"Die gängigen Längen {on} bei {label} und was sie in echt bedeuten, von 1 mm bis 1 m auf dem Blatt. Tipp eine Zeile an, und der Rechner nimmt genau diese Länge.",
        f"Nachschlagen statt Rechnen: links die Länge {on}, rechts die echte Länge bei {label}. Änderst du oben den Maßstab, rechnet die Tabelle mit. Eine Zeile antippen füllt den Rechner.",
        f"Für {suffix} die wichtigsten Werte: So viel ist jede Länge {on} bei {label} in echt. Die Tabelle folgt dem Rechner, sobald du einen anderen Maßstab eintippst.",
        f"Von kurz bis lang: Alle üblichen Längen {on} stehen hier mit ihrem echten Wert bei {label}. Tipp eine Zeile an, und oben im Rechner steht dieselbe Länge.",
    ]
    length_old = ('<p class="table-intro">Die gängigen Längen auf der Zeichnung und was sie in echt bedeuten. Die Tabelle rechnet mit, sobald du oben einen anderen Maßstab eintippst. Tipp eine Zeile an, und der Rechner nimmt genau diese Länge.</p>'
                  if enlargement else
                  '<p class="table-intro">Die gängigen Längen auf der Karte und was sie in echt bedeuten. Die Tabelle rechnet mit, sobald du oben einen anderen Maßstab eintippst. Tipp eine Zeile an, und der Rechner nimmt genau diese Länge.</p>')
    html = rep(html, length_old, f'<p class="table-intro">{length_intros[idx % 4]}</p>')
    area_intros = [
        f"Flächen bei {label}: Die Fläche {on} wächst mit dem Quadrat der Maßstabszahl. Das Beispiel unten ist schon auf {label} eingestellt, trag deine eigenen Zahlen ein.",
        f"Für {suffix} gilt bei Flächen: mal die Maßstabszahl zum Quadrat. Unten steht das Beispiel von dieser Seite, {fmt_de(plan_area)} cm² {on} bei {label}.",
        f"Eine Fläche ist bei {label} in echt viel größer als {on}, sie wächst zum Quadrat. Tipp Fläche und Maßstab ein, das Beispiel rechnet schon mit {label}.",
        f"Quadrat statt einfach mal: So wird aus einer Fläche {on} die echte Fläche bei {label}. Das Beispiel unten kannst du direkt überschreiben.",
    ]
    area_old = ('<p class="table-intro">Eine Fläche auf der Zeichnung ist viel größer als in echt, sie wächst mit dem Quadrat der Vergrößerung. Tipp die Zeichnungs-Fläche und den Maßstab ein.</p>'
                if enlargement else
                '<p class="table-intro">Eine Fläche auf dem Plan ist viel kleiner als in echt, sie wächst mit dem Quadrat der Maßstabszahl. Tipp die Plan-Fläche und den Maßstab ein.</p>')
    html = rep(html, area_old, f'<p class="table-intro">{area_intros[idx % 4]}</p>')
    ruler_intros = [
        f"Damit du {on} richtig messen kannst: Leg ein echtes Lineal an den Bildschirm und stell den Schieberegler so ein, dass die Linie unten genau 10 cm lang ist. Bei {label} sind 10 cm {on} dann {d['ten_cm']} in echt.",
        f"Erst kalibrieren, dann messen: Die Linie unten muss mit einem echten Lineal genau 10 cm ergeben. Danach misst du {on} echte Zentimeter, bei {label} also {d['ten_cm']} für 10 cm.",
        f"Dein Bildschirm zeigt Zentimeter nur ungefähr. Stell die Linie unten mit einem echten Lineal auf genau 10 cm ein, dann stimmt das Messen {on} für {label} und jeden anderen Maßstab.",
        f"Für genaue Messungen {on}: Schieberegler so einstellen, dass die Linie unten 10 cm lang ist, nachgemessen mit einem echten Lineal. 10 cm {on} sind bei {label} {d['ten_cm']} in echt.",
    ]
    html = rep(html, '<p class="table-intro">Leg ein echtes Lineal an den Bildschirm und stell den Schieberegler so ein, dass die Linie unten genau 10 cm lang ist. Danach zeigt dir das Lineal Zentimeter so, wie sie wirklich sind.</p>',
               f'<p class="table-intro">{ruler_intros[idx % 4]}</p>')
    html = rep(html, '<div class="quick-title"><span class="eyebrow">Zwei Karten, eine Strecke</span><h2>Gleiche Strecke, andere Karte.</h2></div>',
               f'<div class="quick-title"><span class="eyebrow">Zwei Maßstäbe, eine Strecke</span><h2>{label} oder {cmp_label_de}?</h2></div>')
    hints = [
        f"Tipp eins an, der Rechner füllt sich von allein aus. Eingestellt ist gerade {label}.",
        f"Drei bekannte Maßstäbe zum Ausprobieren, dein Rechner steht auf {label}.",
        f"Ein Tipp genügt, und der Rechner zeigt das Beispiel. Diese Seite startet mit {label}.",
        f"Zum Warmwerden: Beispiel antippen, Ergebnis sehen. Voreingestellt ist {label} für {suffix}.",
    ]
    html = rep(html, '<p class="examples-hint">Tipp eins an, der Rechner füllt sich von allein aus.</p>',
               f'<p class="examples-hint">{hints[idx % 4]}</p>')

    # --- sanity: no grade mention, no leftover template scale in key spots ---
    assert "Klasse" not in html and "klasse 5" not in html.lower(), "grade mention!"
    if key != (1, 25000):  # 1:25.000 legitimately has the template's default context
        assert "1:25.000 in echt 1 km" not in html, "leftover template text"
    assert "Maßstabsrechner.</h1>" not in html, "leftover template H1"
    # Compare defaults are per-scale now (Fix 3): Karte A carries this
    # page's factor, Karte B the neighbour's. No generic 25000/50000 left
    # except where the page's own scale legitimately is one of those.
    assert f'id="compare-scale-a" name="compareScaleA" type="number" min="0" step="any" value="{denom_str}"' in html
    assert f'id="compare-scale-b" name="compareScaleB" type="number" min="0" step="any" value="{cmp_denom_str}"' in html
    # --- JSON-LD: rebuild fresh per scale page (FAQPage + BreadcrumbList +
    # HowTo), inserted before the app.js script tag. HowTo steps are
    # extracted from the built page, so they match the rewritten
    # scale-specific steps 1-3 plus the kept Fläche/Volumen steps 4-5.
    # NOTE (2026-11-28, Semrush audit): NO WebApplication node - Google's
    # SoftwareApplication rich result requires a real review/aggregateRating,
    # which this free tool site does not have, so Semrush flagged all 116
    # WebApplication items as invalid. The pages keep FAQPage, BreadcrumbList
    # and HowTo, which need no reviews.
    # FAQPage must match the VISIBLE FAQ section (Google requires schema ==
    # visible content): extract all 10 questions/answers from the built page.
    faq_section = re.search(r'<section class="faq-section">(.*?)</section>', html, re.DOTALL).group(1)
    faq_re = re.compile(r'<details><summary>(.*?)</summary><p>(.*?)</p></details>', re.DOTALL)
    visible_faqs = [(re.sub(r"<[^>]+>", "", m.group(1)).strip(),
                     re.sub(r"<[^>]+>", "", m.group(2)).strip())
                    for m in faq_re.finditer(faq_section)]
    assert len(visible_faqs) == 10, f"expected 10 visible FAQs, got {len(visible_faqs)}"
    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q,
             "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in visible_faqs
        ],
    }
    breadcrumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Startseite",
             "item": "https://massklar-rechner.de/"},
            {"@type": "ListItem", "position": 2, "name": "Maßstabsrechner",
             "item": "https://massklar-rechner.de/massstabsrechner/"},
            {"@type": "ListItem", "position": 3, "name": f"Maßstab {label}",
             "item": canon},
        ],
    }
    step_re = re.compile(
        r'<article class="guide-step"><span class="step-number">(\d+)</span>'
        r'<div><h3>(.*?)</h3><p>(.*?)</p><span class="step-equation">(.*?)</span></div></article>')
    howto_steps = [
        {"@type": "HowToStep", "position": int(m.group(1)), "name": m.group(2),
         "text": re.sub(r"<[^>]+>", "", m.group(3)) + " " + m.group(4)}
        for m in step_re.finditer(html)
    ]
    assert len(howto_steps) == 5, f"expected 5 guide steps for HowTo, got {len(howto_steps)}"
    howto = {
        "@context": "https://schema.org",
        "@type": "HowTo",
        "name": f"So rechnest du im Maßstab {label}",
        "description": (f"Maßstab {label} berechnen: echte Länge, "
                        f"{'Zeichnungs-Länge' if enlargement else 'Plan-Länge'}, "
                        f"Maßstab, Fläche und Volumen, Schritt für Schritt."),
        "step": howto_steps,
    }
    # WebPage node with dateModified matching the visible scale-page date
    # ("Aktualisiert: 10. Dezember 2026" on every scale page). Keep both in
    # sync when the visible date changes. No WebApplication (see NOTE above).
    webpage = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": canon + "#webpage",
        "url": canon,
        "name": f"Maßstab {label} berechnen",
        "inLanguage": "de",
        "author": {"@type": "Person", "name": "Hastle",
                   "alternateName": "Hastle", "description": "BSCS-Student",
                   "url": "https://massklar-rechner.de/ueber-massklar.html"},
        "publisher": {"@type": "Organization",
                      "@id": "https://massklar-rechner.de/#organization",
                      "name": "maßklar", "url": "https://massklar-rechner.de/",
                      "logo": {"@type": "ImageObject",
                               "url": "https://massklar-rechner.de/assets/logo-mark.svg"}},
        "dateModified": "2026-12-10",
    }
    ld_blocks = ""
    for block in (webpage, faq_ld, breadcrumb, howto):
        ld_blocks += ("    <script type=\"application/ld+json\">\n"
                      + "\n".join("      " + line for line in json.dumps(block, ensure_ascii=False, indent=2).split("\n"))
                      + "\n    </script>\n")
    html = rep(html, '    <script src="app.js" defer></script>',
               ld_blocks + '    <script src="app.js" defer></script>')
    assert html.count('application/ld+json') == 4, "expected 4 JSON-LD blocks"
    assert "massklar_v1" not in html  # storage key lives in app.js only
    return html, len(meta)


def build_js(key, denom_str):
    js = TEMPLATE_JS.read_text(encoding="utf-8")
    num, den = key
    # Storage key: keep the old `massklar_v1_<den>` for reductions so saved
    # inputs survive; enlargements use the slug (no old key exists).
    suffix = str(den) if num == 1 else slug_of(key)
    js = rep(js, 'const STORAGE_KEY = "massklar_v1";',
             f'const STORAGE_KEY = "massklar_v1_{suffix}";')
    assert js.count('"25000"') == 2, f"expected 2x \"25000\" in app.js, got {js.count(chr(34)+'25000'+chr(34))}"
    js = js.replace('"25000"', f'"{denom_str}"')
    # Area context wording follows the page's location word (im Modell /
    # auf der Karte / auf der Zeichnung), matching the static HTML.
    on = DATA[key].get("meta_on", "auf dem Plan")
    if on != "auf dem Plan":
        js = rep(js, "]} auf dem Plan sind bei ${", f"]}} {on} sind bei ${{")
    # Enlargement pages: the calculator's "Plan"/"Karte" wordings become
    # "Zeichnung" (mirrors the HTML reps in build_page).
    if num > 1:
        js = rep(js, 'drawing: "Die Länge auf dem Plan",',
                 'drawing: "Die Länge auf der Zeichnung",')
        js = rep(js, 'next === "drawing" ? "Länge auf dem Plan"',
                 'next === "drawing" ? "Länge auf der Zeichnung"')
        js = rep(js, ' auf der Karte sind bei ',
                 ' auf der Zeichnung sind bei ')
        js = rep(js, ' auf dem Plan ${value} lang.',
                 ' auf der Zeichnung ${value} lang.')
        js = rep(js, ' auf dem Plan sind in echt ',
                 ' auf der Zeichnung sind in echt ')
        # (area context wording handled above via meta_on)
        # (Area context wording is covered by the 'auf dem Plan sind bei' rep above.)
        # Length-table heading: "2:1", not "1:0,5" (formatScaleLabel already
        # knows the N:1 form; renderLengthTable just didn't use it).
        js = rep(js, '  lengthTableScale.textContent = `1:${format(scale)}`;',
                 '  lengthTableScale.textContent = formatScaleLabel(scale);')
        # Length-table values below 1 cm render as mm, matching the static
        # HTML (generator fmt_real) - otherwise live shows "0,05 cm" where
        # the page says "0,5 mm".
        js = rep(js, 'function formatRealLength(realCm) {\n  if (realCm >= 100000) return `${format(realCm / 100000)} km`;',
                 'function formatRealLength(realCm) {\n  if (realCm < 1) return `${format(realCm * 10)} mm`;\n  if (realCm >= 100000) return `${format(realCm / 100000)} km`;')
    assert "Klasse" not in js
    return js


SKIP_CLASSES = {"hero-description", "sources-line"}
def split_long_paragraphs(html_text, threshold=55):
    """Hasnan paragraph rule (2026-12-12): break <p> over ~55 words into two
    at the sentence boundary nearest the middle. Words unchanged; skip if
    inline tags would not balance in a half, or layout classes."""
    def repl(m):
        attrs, inner = m.group(1), m.group(2)
        cm = re.search(r'class="([^"]*)"', attrs)
        if cm and SKIP_CLASSES & set(cm.group(1).split()):
            return m.group(0)
        txt = re.sub(r"<[^>]+>", "", inner).strip()
        if len(txt.split()) <= threshold:
            return m.group(0)
        parts = re.split(r"(?<=[.!?])\s+(?=(?:<[^>]+>)*[A-ZÄÖÜ0-9„])", inner)
        if len(parts) < 2:
            return m.group(0)
        total = len(txt.split()); acc = 0; idx = 1
        for i, part in enumerate(parts[:-1]):
            acc += len(re.sub(r"<[^>]+>", "", part).split())
            if acc >= total / 2:
                idx = i + 1; break
        first = " ".join(parts[:idx]).strip()
        second = " ".join(parts[idx:]).strip()
        for half in (first, second):
            if len(re.findall(r"<(a|strong|em|b|i|span)\b", half)) != len(re.findall(r"</(a|strong|em|b|i|span)>", half)):
                return m.group(0)
        return f"<p{attrs}>{first}</p>\n<p{attrs}>{second}</p>"
    # two passes: halves of very long paragraphs can still exceed threshold
    for _ in range(3):
        html_text = re.sub(r"<p(?=[\s>])([^>]*)>(.*?)</p>", repl, html_text, flags=re.S)
    return html_text

def main():
    for key in SCALES:
        out = BASE / slug_of(key)
        out.mkdir(parents=True, exist_ok=True)
        page, meta_len = build_page(key)
        page = split_long_paragraphs(page)
        (out / "index.html").write_text(page, encoding="utf-8")
        num, den = key
        factor = den / num
        denom_str = str(int(factor)) if float(factor).is_integer() else repr(factor)
        (out / "app.js").write_text(build_js(key, denom_str), encoding="utf-8")
        print(f"{label_of(key)} -> {out.relative_to(BASE.parent)} (meta {meta_len} chars)")


if __name__ == "__main__":
    main()
