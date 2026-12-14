/* WebMCP tools for maßklar (2026-11-27, extended 2026-12-13).
 *
 * Registers three read-only in-browser tools for AI agents that run
 * inside the browser (WebMCP / navigator.modelContext):
 *   list-calculators    - all 17 free calculators with URLs
 *   search-calculators  - find a calculator by keyword
 *   calculate-scale     - Maßstab conversion (plan <-> real length)
 *
 * Feature-detected and wrapped in try/catch: if the browser has no
 * navigator.modelContext, this file does nothing and never throws.
 * Execute callbacks are pure and local - no network, no personal
 * data. There is no remote MCP server behind this.
 * See also /.well-known/mcp/server-card.json, which describes the
 * same tools honestly as in-browser capabilities.
 */
(function () {
  'use strict';

  if (typeof navigator === 'undefined' ||
      !navigator.modelContext ||
      typeof navigator.modelContext.registerTool !== 'function') {
    return;
  }

  var CALCULATORS = [
    { name: 'Maßstabsrechner', url: 'https://massklar-rechner.de/massstabsrechner/', description: 'Für Karten, Grundrisse und Modellbau: Hier rechnest du echte Länge und Plan-Länge um - in beide Richtungen.' },
    { name: 'Altersrechner', url: 'https://massklar-rechner.de/altersrechner/', description: 'Wie alt bist du genau - in Jahren, Monaten und Tagen? Dazu gibt es noch einen Countdown bis zum nächsten Geburtstag.' },
    { name: 'Modellbau-Maßstab', url: 'https://massklar-rechner.de/massstabsrechner/modellbau/', description: 'Ob H0, Spur N oder 1:72: Hier wird aus der echten Länge die Länge für dein Modell.' },
    { name: 'Prozentrechner', url: 'https://massklar-rechner.de/prozentrechner/', description: 'Prozentwert, Rabatt oder Erhöhung ausrechnen - das dauert hier nur ein paar Sekunden.' },
    { name: 'BMI-Rechner', url: 'https://massklar-rechner.de/bmi-rechner/', description: 'Rechne deinen Body-Mass-Index aus und sieh gleich, wo du damit stehst.' },
    { name: 'Tage-Rechner', url: 'https://massklar-rechner.de/tage-rechner/', description: 'Zählt die Tage zwischen zwei Daten - und zeigt dir dazu auch Wochen, Arbeitstage und den Wochentag.' },
    { name: 'Stunden-Rechner', url: 'https://massklar-rechner.de/stunden-rechner/', description: 'Arbeitszeit und Stunden zwischen zwei Uhrzeiten, mit Pause und Nachtschicht - so behältst du deine Zeiten im Blick.' },
    { name: 'Indexmiete-Rechner', url: 'https://massklar-rechner.de/indexmiete-rechner/', description: 'Rechnet aus dem Verbraucherpreisindex deine neue Nettokaltmiete aus - mit Rechenweg und den Fristen dazu.' },
    { name: 'Brutto-Netto-Rechner', url: 'https://massklar-rechner.de/brutto-netto-rechner/', description: 'Was bleibt von deinem Gehalt wirklich übrig? Der Rechner zieht Steuern und Abgaben ab und zeigt dir das Ergebnis grob an.' },
    { name: 'Kreditrechner', url: 'https://massklar-rechner.de/kreditrechner/', description: 'Monatsrate, Zinsen und Gesamtkosten für deinen Kredit berechnen - mit Tilgungsplan und Rechenweg.' },
    { name: 'Grundsteuer-Rechner', url: 'https://massklar-rechner.de/grundsteuer-rechner/', description: 'Jahressteuer aus Grundsteuerwert, Messzahl und Hebesatz berechnen - mit Rechenweg und Beispiel.' },
    { name: 'Grundsicherungsgeld-Rechner', url: 'https://massklar-rechner.de/buergergeld-rechner/', description: 'Schätze deinen Anspruch aus Regelbedarf, Miete und Einkommen. Nur ein Richtwert - der Bescheid kommt vom Jobcenter.' },
    { name: 'Schlafzyklus-Rechner', url: 'https://massklar-rechner.de/schlafzyklus-rechner/', description: 'Finde deine Schlafenszeit in 90-Minuten-Schritten - 5 oder 6 Zyklen für 7,5 oder 9 Stunden Schlaf.' },
    { name: 'Quadratmeter-Rechner', url: 'https://massklar-rechner.de/quadratmeter-rechner/', description: 'Länge mal Breite für Zimmer und Grundstücke - mit Verschnitt und Kosten je m².' },
    { name: 'Steuerklassenrechner', url: 'https://massklar-rechner.de/steuerklassenrechner/', description: 'III/V, IV/IV oder IV/IV mit Faktor - vergleiche das Netto für euch beide, mit Faktor und Nachzahlung.' },
    { name: 'Stundenlohnrechner', url: 'https://massklar-rechner.de/stundenlohn-rechner/', description: 'Monatsgehalt in Stundenlohn umrechnen - und umgekehrt. Brutto und netto pro Stunde, mit Mindestlohn-Check.' },
    { name: 'Minijob-Rechner', url: 'https://massklar-rechner.de/minijob-rechner/', description: 'Minijob-Verdienst und Höchststunden für 2026 und 2027, mit Rentenbeitrag, Arbeitgeberkosten und Mindestlohn-Warnung.' }
  ];

  function textResult(text) {
    return { content: [{ type: 'text', text: text }] };
  }

  function register(tool) {
    try {
      navigator.modelContext.registerTool(tool);
    } catch (e) {
      /* Unsupported or duplicate registration: stay silent. */
    }
  }

  register({
    name: 'list-calculators',
    description: 'List all free calculators on maßklar with their URLs and what they calculate.',
    inputSchema: { type: 'object', properties: {} },
    annotations: { readOnlyHint: true },
    execute: async function () {
      return textResult(JSON.stringify(CALCULATORS, null, 2));
    }
  });

  register({
    name: 'search-calculators',
    description: 'Search the maßklar calculators by keyword (German or English) and return matching calculators with URLs.',
    inputSchema: {
      type: 'object',
      properties: {
        query: { type: 'string', description: 'Keyword, e.g. "miete", "prozent", "gehalt" or "scale".' }
      },
      required: ['query']
    },
    annotations: { readOnlyHint: true },
    execute: async function (input) {
      var q = String((input && input.query) || '').toLowerCase().trim();
      if (!q) {
        return textResult('Please provide a search query.');
      }
      var hits = CALCULATORS.filter(function (c) {
        return (c.name + ' ' + c.description + ' ' + c.url).toLowerCase().indexOf(q) !== -1;
      });
      if (!hits.length) {
        return textResult('No calculator matches "' + q + '". Use list-calculators to see all 16 calculators.');
      }
      return textResult(JSON.stringify(hits, null, 2));
    }
  });

  register({
    name: 'calculate-scale',
    description: 'Convert a length between plan and reality for a map or drawing scale. Example: scale 50 means 1:50. Direction "plan-to-real" multiplies by the scale, "real-to-plan" divides by it. The unit (cm, m or km) stays the same.',
    inputSchema: {
      type: 'object',
      properties: {
        scale: { type: 'number', description: 'Scale denominator, e.g. 50 for 1:50, 25000 for 1:25000.' },
        value: { type: 'number', description: 'The length to convert.' },
        unit: { type: 'string', enum: ['cm', 'm', 'km'], description: 'Unit of the length. Default cm.' },
        direction: {
          type: 'string',
          enum: ['plan-to-real', 'real-to-plan'],
          description: 'plan-to-real: length on the plan to real length. real-to-plan: real length to length on the plan.'
        }
      },
      required: ['scale', 'value', 'direction']
    },
    annotations: { readOnlyHint: true },
    execute: async function (input) {
      var scale = Number(input && input.scale);
      var value = Number(input && input.value);
      var unit = (input && input.unit) || 'cm';
      var direction = input && input.direction;
      if (!(scale > 0) || !(value >= 0) ||
          (direction !== 'plan-to-real' && direction !== 'real-to-plan')) {
        return textResult('Invalid input: scale must be > 0, value >= 0, direction "plan-to-real" or "real-to-plan".');
      }
      var result = direction === 'plan-to-real' ? value * scale : value / scale;
      var rounded = Math.round(result * 10000) / 10000;
      return textResult(JSON.stringify({
        scale: '1:' + scale,
        direction: direction,
        input: value + ' ' + unit,
        result: rounded + ' ' + unit,
        calculator: 'https://massklar-rechner.de/massstabsrechner/'
      }, null, 2));
    }
  });
})();
