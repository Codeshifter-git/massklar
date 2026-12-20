"""Per-scale world data for uniqueness Fixes 2-4 (2026-12-12).

Each scale gets its own objects and numbers for the practice tasks
(Fix 2), the area/volume guide steps and compare defaults (Fix 3),
and its own title suffix + meta hook (Fix 4). The generator computes
every answer from these inputs, so the math cannot drift.

Fields per scale:
  suffix   - use-case word for the page title
  hook     - page-specific second half of the meta description
  fwd      - (noun, drawing cm)   task: drawing -> real
  rev      - (noun, real cm)      task: real -> drawing
  ratio    - (noun, drawing cm)   task: find the scale
  area     - (noun, a cm, b cm)   area step + area calculator default
  vol      - (noun, edge cm)      volume step (cube with that edge)

Nouns carry their article in nominative ("Ein Güterwagen", "Eine Tür",
"Zwei Hütten") so the generator templates can drop them in directly.
"""

WORLD = {
    (1, 1): dict(
        suffix="Originalgröße",
        hook="Schablonen, Schnittmuster und Werkstattzeichnungen in echter Größe, ganz ohne Umrechnen.",
        fwd=("Eine Bohrschablone", 14), rev=("Ein Schnittmusterteil", 62),
        ratio=("Eine Gravurvorlage", 9), area=("Ein Aufkleber", 6, 4),
        vol=("Ein Holzklotz", 5)),
    (1, 2): dict(
        suffix="Technische Zeichnung",
        hook="Mittelgroße Bauteile halb so groß gezeichnet: Werkzeuge, Profile und Maschinenelemente.",
        fwd=("Ein Maschinenteil", 18), rev=("Ein Möbelbeschlag", 30),
        ratio=("Ein Profilstück", 11), area=("Eine Montageplatte", 10, 6),
        vol=("Ein Lagerbock", 4)),
    (1, 5): dict(
        suffix="Werkdetail",
        hook="Fensteranschlüsse, Profile und Knotenpunkte extrem genau: der feinste Werkdetailmaßstab.",
        fwd=("Ein Fensterprofil", 3), rev=("Ein Geländerpfosten", 100),
        ratio=("Ein Sockelanschluss", 2), area=("Ein Rahmenausschnitt", 8, 5),
        vol=("Ein Knotenpunkt", 2)),
    (1, 10): dict(
        suffix="Detailplan",
        hook="Türanschläge, Fensterrahmen und Möbelpläne: Details, die auf dem Grundriss fehlen.",
        fwd=("Ein Tisch", 12), rev=("Ein Schrank", 180),
        ratio=("Ein Fensterrahmen", 15), area=("Ein Möbelgrundriss", 20, 10),
        vol=("Ein Beistelltisch", 5)),
    (1, 12): dict(
        suffix="Puppenhaus",
        hook="Puppenhäuser und Motorradmodelle: 1 cm im Modell sind 12 cm im echten Zimmer.",
        fwd=("Ein Puppenhaus-Sofa", 15), rev=("Eine Puppenhaus-Tür", 180),
        ratio=("Ein Motorradmodell", 18), area=("Ein Puppenhaus-Zimmer", 25, 20),
        vol=("Ein Miniatur-Kühlschrank", 10)),
    (1, 16): dict(
        suffix="RC-Modellbau",
        hook="RC-Fahrzeuge, Panzer und große Puppenhäuser: So groß wird dein Modell in echt.",
        fwd=("Ein RC-Lastwagen", 40), rev=("Ein RC-Panzer", 560),
        ratio=("Ein Puppenhaus", 60), area=("Eine RC-Rennstrecke", 50, 30),
        vol=("Ein Modell-Container", 15)),
    (1, 20): dict(
        suffix="Treppe und Ausbau",
        hook="Treppen, Bäder und Innenausbau: der Maßstab für den genauen Ausbauplan.",
        fwd=("Ein Treppenlauf", 25), rev=("Eine Badewanne", 170),
        ratio=("Ein Waschtisch", 6), area=("Ein Badezimmer", 15, 12),
        vol=("Eine Dusche", 10)),
    (1, 24): dict(
        suffix="Modellauto",
        hook="Modellautos und Puppenhäuser: Aus 18 cm Modell werden über 4 m echtes Auto.",
        fwd=("Ein Modellauto", 18), rev=("Ein Sportwagen", 456),
        ratio=("Ein Puppenhaus-Bett", 8), area=("Eine Modell-Garage", 25, 15),
        vol=("Ein Modell-Wohnwagen", 10)),
    (1, 25): dict(
        suffix="Zimmerplan",
        hook="Zimmer und kleine Wohnungen auf einem Blatt: 4 cm auf dem Plan sind 1 m in echt.",
        fwd=("Ein Bett", 8), rev=("Ein Sofa", 225),
        ratio=("Ein Schreibtisch", 6), area=("Ein Kinderzimmer", 16, 12),
        vol=("Ein Kleiderschrank", 8)),
    (1, 35): dict(
        suffix="Militärmodell",
        hook="Panzer, Figuren und Dioramen: der Klassiker im Militärmodellbau, einfach umgerechnet.",
        fwd=("Ein Panzermodell", 20), rev=("Eine Soldatenfigur", 175),
        ratio=("Ein Lastwagenmodell", 18), area=("Ein Diorama", 30, 20),
        vol=("Ein Bunker", 10)),
    (1, 50): dict(
        suffix="Grundriss",
        hook="Wohnungsgrundrisse lesen: 2 cm auf dem Plan sind 1 m in deiner Wohnung.",
        fwd=("Eine Küchenzeile", 6), rev=("Ein Doppelbett", 200),
        ratio=("Ein Flur", 10), area=("Ein Wohnzimmer", 10, 8),
        vol=("Ein Zimmer", 6)),
    (1, 72): dict(
        suffix="Flugzeugmodell",
        hook="Flugzeugmodelle in 1:72: Spannweite, Länge und Platz im Regal ausrechnen.",
        fwd=("Ein Flugzeugmodell", 50), rev=("Ein Segelflugzeug", 1440),
        ratio=("Ein Hubschraubermodell", 15), area=("Ein Modell-Flugfeld", 40, 25),
        vol=("Ein Hangar", 10)),
    (1, 75): dict(
        suffix="Großer Grundriss",
        hook="Große Grundrisse auf kleinem Blatt: wenn 1:50 zu groß für das Papier ist.",
        fwd=("Eine Wohnungsbreite", 12), rev=("Ein Reihenhaus", 600),
        ratio=("Ein Treppenhaus", 4), area=("Eine Wohnung", 12, 10),
        vol=("Ein Haus", 8)),
    (1, 87): dict(
        suffix="Spur H0",
        hook="Modelleisenbahn Spur H0: Wagenlängen, Bahnsteige und Anlagenmaße umrechnen.",
        fwd=("Ein Güterwagen", 14), rev=("Eine Lokomotive", 1740),
        ratio=("Ein Bahnsteig", 60), area=("Eine Modellbahnanlage", 100, 50),
        vol=("Ein Bahnhof", 20)),
    (1, 100): dict(
        suffix="Grundriss & Bauplan",
        hook="Grundrisse und Baupläne: 1 cm auf dem Plan ist genau 1 m auf der Baustelle.",
        fwd=("Eine Hauswand", 9), rev=("Ein Einfamilienhaus", 1200),
        ratio=("Ein Gartenweg", 15), area=("Ein Grundstück", 20, 15),
        vol=("Ein Haus", 10)),
    (1, 150): dict(
        suffix="Hallenplan",
        hook="Hallen, Schulen und große Grundrisse: viel Gebäude auf einem einzigen Blatt.",
        fwd=("Eine Sporthalle", 30), rev=("Ein Schulgebäude", 6000),
        ratio=("Ein Parkplatz", 10), area=("Eine Turnhalle", 30, 18),
        vol=("Eine Lagerhalle", 10)),
    (1, 160): dict(
        suffix="Spur N",
        hook="Modelleisenbahn Spur N: lange Züge und große Anlagen auf wenig Platz zu Hause.",
        fwd=("Ein Schnellzugwagen", 16), rev=("Eine Diesellok", 1600),
        ratio=("Ein Güterzug", 100), area=("Eine N-Anlage", 120, 60),
        vol=("Ein Stellwerk", 5)),
    (1, 200): dict(
        suffix="Lageplan",
        hook="Lagepläne und Baugrundstücke: Haus, Garten und Straße auf einem Blatt.",
        fwd=("Ein Baugrundstück", 15), rev=("Ein Mehrfamilienhaus", 2400),
        ratio=("Eine Straße", 4), area=("Ein Grundstück", 15, 12),
        vol=("Ein Wohnhaus", 6)),
    (1, 220): dict(
        suffix="Spur Z",
        hook="Modelleisenbahn Spur Z: die kleinste Spur der Welt, Züge fast in Handgröße.",
        fwd=("Eine Z-Lokomotive", 8), rev=("Ein Personenwagen", 2640),
        ratio=("Ein Bahnhof", 30), area=("Eine Z-Anlage", 60, 40),
        vol=("Ein Bahnwärterhaus", 4)),
    (1, 250): dict(
        suffix="Grundstück",
        hook="Grundstücke und Lagepläne: Grenzen, Zufahrten und Bauflächen genau messen.",
        fwd=("Eine Grundstücksgrenze", 12), rev=("Ein Doppelhaus", 1500),
        ratio=("Eine Zufahrt", 2), area=("Ein Baugrundstück", 12, 10),
        vol=("Ein Einfamilienhaus", 5)),
    (1, 300): dict(
        suffix="Wargaming",
        hook="Wargaming-Figuren und Gebäudemodelle: Spielfeld und Gebäude maßstabsgetreu.",
        fwd=("Ein Gebäudemodell", 10), rev=("Eine Burg", 6000),
        ratio=("Eine Stadtmauer", 25), area=("Ein Spielfeld", 60, 40),
        vol=("Ein Turm", 5)),
    (1, 500): dict(
        suffix="Lageplan & Bebauungsplan",
        hook="Lageplan und Bebauungsplan lesen: Straßen, Plätze und Baufelder in deiner Gemeinde.",
        fwd=("Eine Wohnstraße", 20), rev=("Ein Stadtplatz", 5000),
        ratio=("Ein Baublock", 16), area=("Ein Neubaugebiet", 20, 14),
        vol=("Ein Hochhaus", 4)),
    (1, 1000): dict(
        suffix="Stadtplan",
        hook="Stadtpläne und Karten: 1 cm auf dem Plan sind 10 m in deiner Stadt.",
        fwd=("Eine Hauptstraße", 25), rev=("Ein Fluss", 3000),
        ratio=("Ein Park", 18), area=("Ein Stadtviertel", 10, 8),
        vol=("Ein Wasserturm", 2)),
    (1, 2000): dict(
        suffix="Übersichtsplan",
        hook="Übersichtspläne und Erschließung: ganze Quartiere auf einem Blatt Papier.",
        fwd=("Eine Ringstraße", 15), rev=("Ein See", 40000),
        ratio=("Ein Waldstück", 12), area=("Ein Quartier", 10, 10),
        vol=("Ein Hügel", 3)),
    (1, 2500): dict(
        suffix="Flurkarte",
        hook="Flurkarten und Lagepläne: Flurstücke, Feldwege und Äcker genau messen.",
        fwd=("Ein Feldweg", 16), rev=("Ein Acker", 25000),
        ratio=("Eine Baumreihe", 8), area=("Ein Flurstück", 12, 8),
        vol=("Eine Scheune", 2)),
    (1, 5000): dict(
        suffix="Grundkarte",
        hook="Grundkarten und Liegenschaftskarten: 1 cm auf der Karte sind 50 m in echt.",
        fwd=("Ein Wanderweg", 12), rev=("Ein Dorf", 100000),
        ratio=("Ein Bach", 14), area=("Ein Wald", 10, 6),
        vol=("Ein Berg", 2)),
    (1, 10000): dict(
        suffix="Übersichtskarte",
        hook="Topografische Übersichtskarten: Wege, Orte und Höhen im großen Überblick.",
        fwd=("Eine Landstraße", 9), rev=("Eine Kleinstadt", 200000),
        ratio=("Ein Flussabschnitt", 15), area=("Ein Naturschutzgebiet", 8, 5),
        vol=("Ein Gebirgszug", 2)),
    (1, 25000): dict(
        suffix="Wanderkarte TK25",
        hook="Wanderkarten TK25: 4 cm auf der Karte sind 1 km auf deinem Wanderweg.",
        fwd=("Ein Wanderweg", 6), rev=("Zwei Hütten", 300000),
        ratio=("Ein Tal", 8), area=("Ein Waldgebiet", 6, 4),
        vol=("Ein Bergmassiv", 2)),
    (1, 50000): dict(
        suffix="Radkarte TK50",
        hook="Radkarten TK50: Touren planen, 2 cm auf der Karte sind 1 km Fahrt.",
        fwd=("Eine Radtour", 14), rev=("Zwei Städte", 1000000),
        ratio=("Ein Kanal", 10), area=("Ein Landkreis", 8, 6),
        vol=("Ein Höhenzug", 2)),
    (1, 100000): dict(
        suffix="Autokarte",
        hook="Autokarten und Übersichtskarten: 1 cm auf der Karte ist 1 km Fahrt.",
        fwd=("Eine Autobahnstrecke", 18), rev=("Zwei Großstädte", 5000000),
        ratio=("Ein Flusslauf", 25), area=("Eine Region", 10, 7),
        vol=("Ein Gebirge", 2)),
    (1, 200000): dict(
        suffix="Straßenatlas",
        hook="Straßenatlanten und Autokarten: lange Strecken auf wenigen Seiten.",
        fwd=("Eine Fernstraße", 15), rev=("Zwei Landeshauptstädte", 10000000),
        ratio=("Eine Küstenlinie", 20), area=("Ein Bundesland", 8, 5),
        vol=("Ein Mittelgebirge", 2)),
    (2, 1): dict(
        suffix="Feinmechanik",
        hook="Kleine Teile doppelt so groß gezeichnet: Schrauben, Federn und Zahnräder.",
        fwd=("Eine Schraube", 6), rev=("Ein Zahnrad", 2),
        ratio=("Eine Feder", 8), area=("Eine Platine", 10, 6),
        vol=("Ein Lager", 4)),
    (3, 1): dict(
        suffix="Bauteil",
        hook="Sehr kleine Bauteile dreimal so groß gezeichnet, damit man jede Kante sieht.",
        fwd=("Ein Kontaktstift", 9), rev=("Eine Düse", 2),
        ratio=("Ein Dichtring", 12), area=("Ein Sensor", 9, 6),
        vol=("Ein Ventil", 6)),
    (5, 1): dict(
        suffix="Mikroelektronik",
        hook="Winzige Bauteile fünfmal so groß gezeichnet: Chips, Pins und Leiterbahnen.",
        fwd=("Ein Chip", 10), rev=("Ein Widerstand", 1),
        ratio=("Eine Leiterbahn", 15), area=("Eine Platine", 20, 10),
        vol=("Ein Kondensator", 5)),
    (10, 1): dict(
        suffix="Uhrmacherei",
        hook="Uhrwerke und kleinste Details: zehnmal so groß wie in echt gezeichnet.",
        fwd=("Ein Zahnrad", 20), rev=("Eine Unruh", 1),
        ratio=("Eine Schraube", 5), area=("Ein Uhrwerk", 30, 20),
        vol=("Ein Lagerstein", 10)),
}
