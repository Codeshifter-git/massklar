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
"""
import html as htmlmod
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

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
        use_line="Für Autokarten und Straßenatlanten (DTK200).",
        use_short="Autokarten",
        map_label="AUTOKARTE",
        meta_on="auf der Karte",
        example="Ein Beispiel: Zwei Orte liegen auf der Karte 7,5 cm auseinander, in echt sind das 15 km Luftlinie (7,5 × 200.000 = 1.500.000 cm).",
        wofuer="1:200.000 ist die klassische Autokarte: Generalkarten und Straßenatlanten, auf denen Landstraßen und kleinere Orte noch zu sehen sind. Das Bundesamt für Kartographie und Geodäsie gibt die Digitale Topographische Karte 1:200.000 (DTK200) heraus, früher als gedruckte TÜK200. Dazu kommen Motorrad- und Wohnmobiltouren mit langen Tagesetappen und Regional- und Landesplanung, zum Beispiel Übersichten über ein Bundesland, Verkehrsnetze und Zuständigkeitsgebiete. Zum Wandern und Radfahren ist 1:200.000 nicht geeignet, dafür ist sie zu grob, Feldwege und Pfade fehlen. Nimm dafür 1:25.000 oder 1:50.000.",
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

FAQ_KEEP = [
    ("Was ist der Unterschied zwischen großem und kleinem Maßstab?",
     "Kleine Zahl hinter dem Doppelpunkt, zum Beispiel 1:10.000: Du siehst ein kleines Stück Land, aber ganz genau. Große Zahl, zum Beispiel 1:1.000.000: Du siehst ein riesiges Stück Land, aber nur grob."),
    ("Kann ich verschiedene Einheiten verwenden?",
     "Ja, klar. Schreib die Länge auf dem Plan in cm und die echte Länge in m, oder andersrum. Der Rechner rechnet es passend um."),
    ("Ist der Maßstabsrechner kostenlos?",
     "Ja. Der Rechner ist kostenlos und du brauchst keine Anmeldung, rechne so oft du willst, auf dem Handy genauso wie am Computer."),
    ("Funktioniert der Rechner auch auf dem Handy?",
     "Ja. Die Seite passt sich deinem Bildschirm an, Handy, Tablet oder Computer, alles geht. Du musst nichts installieren."),
]


# More-tools grid for the generated scale pages: every tool that is live NOW
# as a live link (hrefs relative to a scale page, one level deeper than the
# template). Tools still "Bald da" are NOT listed here - when one goes live,
# add its card here and re-run; the grid below replaces the template's grid
# wholesale, so the template's own card set never leaks stale "Bald da"
# entries into the scale pages.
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
]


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

    if enlargement:
        title = f"Maßstab {label} – Vergrößerung berechnen | maßklar"
    else:
        title = f"Maßstab {label} (1 zu {den}) berechnen | maßklar"
    meta = (f"Maßstab {label} berechnen und umrechnen: 1 cm {d.get('meta_on', 'auf dem Plan')} sind "
            f"{d['one_cm']} in echt. Kostenloser Maßstabsrechner für {d['use_short']} "
            f"- zwei Zahlen eintippen, fertig.")
    assert len(title) <= 60, f"title length {len(title)} for {label}: {title!r}"
    assert 130 <= len(meta) <= 160, f"meta length {len(meta)} for {label}: {meta!r}"
    four_real = fmt_real(4 * factor)   # what 4 cm on the plan are in real life
    bar_real = fmt_real(2 * factor)    # what the 2 cm scale bar stands for
    # GEO: the paragraph under the title gives the direct, fact-checked answer.
    on = d.get("meta_on", "auf dem Plan")
    hero = (f"Bei {label} ist 1 cm {on} {d['one_cm']} in echt. "
            f"4 cm {on} sind {four_real} in echt.")

    # Static result defaults - must equal what app.js computes on load
    # (drawing 4 cm, scale factor, target "real"). Real unit is km, except
    # on enlargement pages: there km would render as a clipped
    # "0,000004 km" in the input, so the default is mm ("20 mm" for 2:1).
    if enlargement:
        value = f"{fmt_de(40 * factor)} mm"
    else:
        value = f"{fmt_de(0.04 * factor / 1000)} km"
    if enlargement:
        context = f"4 cm {on} sind bei {label_de} in echt {value} lang."
    else:
        context = f"4 cm auf der Karte sind bei {label_de} in echt {value} lang."
    # The "also" line lists the metric units EXCEPT the selected one
    # (app.js alsoInOtherUnits): mm·cm·m for km pages, cm·m·km for mm pages.
    if enlargement:
        also = (f"Das sind auch: {fmt_de(4 * factor)} cm · {fmt_de(0.04 * factor)} m · "
                f"{fmt_de(0.00004 * factor)} km")
    else:
        also = (f"Das sind auch: {fmt_de(40 * factor)} mm · {fmt_de(4 * factor)} cm · "
                f"{fmt_de(0.04 * factor)} m")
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
    faqs = [(faq1_q, faq1_a), (faq2_q, faq2_a)] + FAQ_KEEP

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
    assert n == 1, "hub-only block not stripped"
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
    html = rep(html, '<script src="../assets/cookie-consent.min.js?v=3" defer></script>',
               '<script src="../../assets/cookie-consent.min.js?v=3" defer></script>')
    # Maßstab-Figuren (Chart + Tabelle, 2026-11-30): ohne diese Reps zeigen
    # die Bilder auf massstabsrechner/assets/ - das gibt es nicht (404 auf
    # allen Skalen-Seiten, gefunden im QA 2026-11-30).
    html = rep(html, '<img src="../assets/massstab-1-cm-auf-dem-plan.png"',
               '<img src="../../assets/massstab-1-cm-auf-dem-plan.png"')
    html = rep(html, '<img src="../assets/massstab-tabelle-1-cm.png"',
               '<img src="../../assets/massstab-tabelle-1-cm.png"')
    # WebMCP-Tool (2026-11-27): gleiches Muster wie der Cookie-Skript.
    html = rep(html, '<script src="../assets/webmcp.min.js?v=2" defer></script>',
               '<script src="../../assets/webmcp.min.js?v=2" defer></script>')
    html = rep(html, '<a class="cookie-banner-link" href="../datenschutz.html">',
               '<a class="cookie-banner-link" href="../../datenschutz.html">')
    # Font preloads are one level deeper on scale pages (template uses ../fonts/).
    html = rep(html, '<link rel="preload" href="../fonts/bitter-latin.woff2" as="font" type="font/woff2" crossorigin>',
               '<link rel="preload" href="../../fonts/bitter-latin.woff2" as="font" type="font/woff2" crossorigin>')
    html = rep(html, '<link rel="preload" href="../fonts/dm-sans-latin.woff2" as="font" type="font/woff2" crossorigin>',
               '<link rel="preload" href="../../fonts/dm-sans-latin.woff2" as="font" type="font/woff2" crossorigin>')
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
    # --- Überblick: hub summary (between the markers) -> scale summary ---
    overview_summary = (
        f'                <p>Im Maßstab {label} ist 1 cm auf dem Plan {d["one_cm"]} in echt. {d["use_line"]}</p>\n'
        f'                <ul>\n'
        f'                  <li>{d["example"]}</li>\n'
        f'                  <li><strong>Merke:</strong> Erst die Einheiten angleichen, dann rechnen, sonst wird das Zehnfache herauskommen.</li>\n'
        f'                </ul>\n'
    )
    html = re.sub(r'<!-- OVERVIEW-SUMMARY-START -->.*?<!-- OVERVIEW-SUMMARY-END -->',
                  f'<!-- OVERVIEW-SUMMARY-START -->\n{overview_summary}                <!-- OVERVIEW-SUMMARY-END -->',
                  html, flags=re.DOTALL)
    html = rep(html, '      </section>\n\n      <section class="quick-examples" id="beispiele">',
               '      </section>\n\n' + wofuer + diagram + '      <section class="quick-examples" id="beispiele">')

    # --- "Alle Maßstäbe" section -> "Andere Maßstäbe" (same list, siblings) ---
    links = []
    for s in SCALES:
        text = f"Maßstab {label_de_of(s)}"
        if s == key:
            links.append(f'<span class="scale-chip" aria-current="page">{text}</span>')
        else:
            links.append(f'<a class="scale-chip" href="../{slug_of(s)}/">{text}</a>')
    # Related text-links (no cards): the guides for every scale, plus the
    # Modellbau tool + guide for the model scales (12, 16, 24, 35, 72, 87).
    related = ('Weiterlesen: <a href="../../ratgeber/was-ist-ein-massstab/">Was ist ein Maßstab?</a> · '
               '<a href="../../ratgeber/massstab-berechnen/">Maßstab berechnen</a>')
    if key in ((1, 12), (1, 16), (1, 24), (1, 35), (1, 72), (1, 87), (1, 160), (1, 220)):
        related += (' · <a href="../modellbau/">Modellbau-Maßstab</a> · '
                    '<a href="../../ratgeber/modellgroesse-berechnen/">Modellgröße berechnen</a>')
    other = (f'      <section class="scale-links-section" id="massstaebe">\n'
             f'        <div class="section-heading"><p class="eyebrow">Alle Maßstäbe</p><h2>Andere Maßstäbe.</h2></div>\n'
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

    # --- sanity: no grade mention, no leftover template scale in key spots ---
    assert "Klasse" not in html and "klasse 5" not in html.lower(), "grade mention!"
    if key != (1, 25000):  # 1:25.000 legitimately has the template's default context
        assert "1:25.000 in echt 1 km" not in html, "leftover template text"
    assert "Maßstabsrechner.</h1>" not in html, "leftover template H1"
    # The only "25000" left must be the compare tool's generic example (Karte A);
    # on the 1:25.000 page the main input legitimately reads 25000 too.
    assert html.count('value="25000"') == (2 if key == (1, 25000) else 1) and 'id="compare-scale-a"' in html, "unexpected 25000 leftovers"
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
    ld_blocks = ""
    for block in (faq_ld, breadcrumb, howto):
        ld_blocks += ("    <script type=\"application/ld+json\">\n"
                      + "\n".join("      " + line for line in json.dumps(block, ensure_ascii=False, indent=2).split("\n"))
                      + "\n    </script>\n")
    html = rep(html, '    <script src="app.js" defer></script>',
               ld_blocks + '    <script src="app.js" defer></script>')
    assert html.count('application/ld+json') == 3, "expected 3 JSON-LD blocks"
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
        js = rep(js, ' auf dem Plan sind bei ',
                 ' auf der Zeichnung sind bei ')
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


def main():
    for key in SCALES:
        out = BASE / slug_of(key)
        out.mkdir(parents=True, exist_ok=True)
        page, meta_len = build_page(key)
        (out / "index.html").write_text(page, encoding="utf-8")
        num, den = key
        factor = den / num
        denom_str = str(int(factor)) if float(factor).is_integer() else repr(factor)
        (out / "app.js").write_text(build_js(key, denom_str), encoding="utf-8")
        print(f"{label_of(key)} -> {out.relative_to(BASE.parent)} (meta {meta_len} chars)")


if __name__ == "__main__":
    main()
