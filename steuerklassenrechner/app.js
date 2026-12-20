// Steuerklassenrechner - III/V, IV/IV oder IV/IV mit Faktor für Ehepaare
// und eingetragene Lebenspartner. Vergleicht das gemeinsame Netto im Monat,
// den Faktor nach § 39f EStG und die geschätzte Nachzahlung oder Erstattung
// mit der Steuererklärung.
// Rechnet nach dem amtlichen Programmablaufplan 2026 des
// Bundesfinanzministeriums (BMF PAP 2026) - die Engine unten ist wortgleich
// aus brutto-netto-rechner/app.js übernommen, damit ein Netto hier EXAKT
// dem Brutto-Netto-Rechner entspricht. Geprüft: test-math.mjs (43 Checks).
// Steuerjahr 2026, Stand: November 2026.
/* Deutsche Zahl lesen: "3.500", "3500" und "3.500,50" sind alle
   der gleiche Wert. Punkte sind Tausendertrennzeichen, Komma ist das
   Dezimalzeichen. */
function parseDeutsch(text) {
  const raw = (text || "").trim().replace(/[\s\u00A0]/g, "").replace(/\./g, "").replace(",", ".");
  if (raw === "") return null;
  const n = Number(raw);
  if (!Number.isFinite(n)) return null;
  return n;
}

function round2(n) { return Math.round(n * 100) / 100; }

/* ---- Alle Zahlen für 2026 an EINER Stelle (BMF PAP 2026) ---- */
const P = {
  GFB: 12348, // Grundfreibetrag
  AN_PAUSCH: 1230, // Arbeitnehmer-Pauschbetrag
  SONDER_PAUSCH: 36, // Sonderausgaben-Pauschbetrag
  ENTLASTUNG: 4260, ENTLASTUNG_WEITER: 240, // Alleinerziehende
  KFB_KIND: 4878, KFB_KIND_III: 9756, // Kinderfreibetrag je Kind
  SOLI_FREI_EINZEL: 20350, SOLI_FREI_SPLIT: 40700, // Soli-Freigrenzen
  BBG_RV_JAHR: 101400, BBG_KV_JAHR: 69750,
  BBG_RV_MONAT: 8450, BBG_KV_MONAT: 5812.50,
  RV_AN: 0.093, AV_AN: 0.013,
  KV_BASIS: 0.146, KV_ERM: 0.14, // 14,6 % gesamt, 14,0 % ermässigt (Vorsorgepauschale)
  PV_BASIS: 0.018, PV_KINDERLOS: 0.006, PV_PRO_KIND_AB2: 0.0025, PV_MIN: 0.008,
  W1: 14071, W2: 34939, W3: 222260, // BMF PAP 2026 MPARA (MST5-6)
  MIDI_G: 603, MIDI_MAX: 2000, MIDI_F: 0.6619
};

/* §32a EStG 2026 - Tarif, auf ganze Euro abgerundet. */
function tarif(x) {
  x = Math.floor(x);
  if (x <= P.GFB) return 0;
  if (x <= 17799) {
    const y = (x - 12348) / 10000;
    return Math.floor((914.51 * y + 1400) * y);
  }
  if (x <= 69878) {
    const z = (x - 17799) / 10000;
    return Math.floor((173.10 * z + 2397) * z + 1034.87);
  }
  if (x <= 277825) return Math.floor(0.42 * x - 11135.63);
  return Math.floor(0.45 * x - 19470.38);
}

/* UP5-6: Differenzverfahren für Steuerklasse V/VI. */
function up56(z) {
  const st1 = tarif(Math.floor(1.25 * z));
  const st2 = tarif(Math.floor(0.75 * z));
  const diff = 2 * (st1 - st2);
  const mist = Math.floor(0.14 * z);
  return Math.max(diff, mist);
}
const UP56_W1 = up56(P.W1); // 1.969
const UP56_W2 = up56(P.W2); // 10.448

/* MST5-6: Lohnsteuer für Steuerklassen V und VI (§ 39b Abs. 2 Satz 7).
   Ohne die Kappung bei W1/W2 wäre die Steuer zu hoch (so rechnet
   rechnerprofis.de - falsch). */
function mst56(z) {
  if (z <= P.W1) return up56(z);
  if (z <= P.W2) return Math.min(up56(z), UP56_W1 + 0.42 * (z - P.W1));
  if (z <= P.W3) return UP56_W2 + 0.42 * (z - P.W2);
  return UP56_W2 + 0.42 * (P.W3 - P.W2) + 0.45 * (z - P.W3);
}

/* Pflege-Anteil des Arbeitnehmers 2026: 1,8 % Basis, kinderlos (23+)
   +0,6 pp, ab dem 2. Kind −0,25 pp je weiterem Kind (mindestens 0,8 %),
   Sachsen +0,5 pp. */
function pvAnteil(kinder, sachsen) {
  let satz = P.PV_BASIS;
  if (kinder === 0) satz += P.PV_KINDERLOS;
  else satz -= P.PV_PRO_KIND_AB2 * Math.max(0, kinder - 1);
  if (satz < P.PV_MIN) satz = P.PV_MIN;
  if (sachsen) satz += 0.005;
  return satz;
}

/* Vorsorgepauschale (Jahr), PAP MVSPKPV + MVSPHB. Die Krankenversicherung
   rechnet mit dem ERMÄSSIGTEN Satz 14,0 %, nicht mit 14,6 %. Der
   AV-Teilbetrag fällt in Steuerklasse VI weg (BMF Prüftabelle). */
function vorsorge(jahresbrutto, kvz, kinder, sachsen, rvPflichtig, stkl) {
  const baseRV = Math.min(jahresbrutto, P.BBG_RV_JAHR);
  const baseKV = Math.min(jahresbrutto, P.BBG_KV_JAHR);
  const vspr = rvPflichtig ? P.RV_AN * baseRV : 0;
  const kvAn = (P.KV_ERM + kvz) / 2;
  const pvAn = pvAnteil(kinder, sachsen);
  const vspkpv = (kvAn + pvAn) * baseKV;
  const vspalv = stkl === "VI" ? 0 : P.AV_AN * baseRV;
  const vsphb = Math.min(vspalv + vspkpv, 1900);
  const vsp = vspr + vspkpv;
  const vspn = vspr + vsphb;
  return Math.max(vsp, vspn);
}

function zve(jahresbrutto, stkl, kinder, kvz, sachsen, rvPflichtig) {
  const vp = vorsorge(jahresbrutto, kvz, kinder, sachsen, rvPflichtig, stkl);
  let z = jahresbrutto - vp - P.AN_PAUSCH - P.SONDER_PAUSCH;
  if (stkl === "II" && kinder >= 1) z -= P.ENTLASTUNG + P.ENTLASTUNG_WEITER * (kinder - 1);
  if (stkl === "VI") z = jahresbrutto - vp; // keine Pauschbeträge in VI
  return Math.max(0, Math.floor(z));
}

/* Lohnsteuer (Jahr) aus dem zu versteuernden Einkommen. */
function lohnsteuerVonZve(z, stkl) {
  if (stkl === "III") return 2 * tarif(Math.floor(z / 2)); // Splitting
  if (stkl === "V" || stkl === "VI") return mst56(z);
  return tarif(z);
}

function lohnsteuerJahr(jahresbrutto, stkl, kinder, kvz, sachsen, rvPflichtig) {
  return lohnsteuerVonZve(zve(jahresbrutto, stkl, kinder, kvz, sachsen, rvPflichtig), stkl);
}

/* Fiktive Lohnsteuer (mit Kinderfreibetrag) - nur die Grundlage für
   Soli und Kirchensteuer. Die Lohnsteuer selbst senkt der
   Kinderfreibetrag nicht. */
function lohnsteuerFiktivJahr(jahresbrutto, stkl, kinder, kvz, sachsen, rvPflichtig) {
  const z = zve(jahresbrutto, stkl, kinder, kvz, sachsen, rvPflichtig);
  const kfb = kinder * (stkl === "III" ? P.KFB_KIND_III : (stkl === "I" || stkl === "II" || stkl === "IV" ? P.KFB_KIND : 0));
  return lohnsteuerVonZve(Math.max(0, z - kfb), stkl);
}

function soliJahr(lstFiktiv, stkl) {
  const frei = stkl === "III" ? P.SOLI_FREI_SPLIT : P.SOLI_FREI_EINZEL;
  if (lstFiktiv <= frei) return 0;
  return Math.min(0.055 * lstFiktiv, 0.119 * (lstFiktiv - frei));
}

function kirchensteuerJahr(lstFiktiv, bundesland) {
  const satz = bundesland === "Bayern" || bundesland === "Baden-Württemberg" ? 0.08 : 0.09;
  return satz * lstFiktiv;
}

/* Sozialabgaben (Monat), Arbeitnehmer-Anteile. */
function svMonat(monat, kinder, kvz, sachsen, rvPflichtig) {
  const kv = (0.073 + kvz / 2) * Math.min(monat, P.BBG_KV_MONAT);
  const pv = pvAnteil(kinder, sachsen) * Math.min(monat, P.BBG_KV_MONAT);
  const rv = rvPflichtig ? P.RV_AN * Math.min(monat, P.BBG_RV_MONAT) : 0;
  const av = P.AV_AN * Math.min(monat, P.BBG_RV_MONAT);
  return { kv: round2(kv), pv: round2(pv), rv: round2(rv), av: round2(av) };
}

/* Midijob (Gleitzone 603,01–2.000 €): Gesamtbeitrag aus der
   beitragspflichtigen Einnahme BE, Arbeitgeber-Anteil nach der
   Gleitzonen-Formel, Rest zahlt der Arbeitnehmer. Näherung (± ein paar €). */
function midijobAN(ae, kinder, kvz, sachsen, rvPflichtig) {
  const kvTot = 0.146 + kvz, pvTot = 0.018 + pvAnteil(kinder, sachsen), rvTot = rvPflichtig ? 0.186 : 0, avTot = 0.026;
  const gesamt = kvTot + pvTot + rvTot + avTot;
  const G = P.MIDI_G, F = P.MIDI_F, D = 2000 - G;
  const be = F * G + ((2000 / D) - (G / D) * F) * (ae - G);
  const gesamtbeitrag = be * gesamt;
  const ag = 0.28 * G + ((0.5 * gesamt * 2000 - 0.28 * G) / D) * (ae - G);
  const an = gesamtbeitrag - ag;
  const kvAn = 0.073 + kvz / 2, pvAn = pvAnteil(kinder, sachsen), rvAn = rvPflichtig ? 0.093 : 0, avAn = 0.013;
  const sumAn = kvAn + pvAn + rvAn + avAn;
  return {
    kv: round2(an * kvAn / sumAn), pv: round2(an * pvAn / sumAn),
    rv: round2(an * rvAn / sumAn), av: round2(an * avAn / sumAn)
  };
}

function svSum(sv) { return round2(sv.kv + sv.pv + sv.rv + sv.av); }

/* Minijob (bis 603 €): keine Lohnsteuer/SV für den Arbeitnehmer, aber
   Rentenbeitrag, wenn nicht befreit: 18,6 % von max(Brutto, 175 €)
   Mindestbasis minus 15 % Arbeitgeberanteil - nie mehr als das Brutto,
   die Auszahlung wird nie negativ. */
function minijobRv(monat, rvPflichtig) {
  if (!rvPflichtig || monat <= 0) return 0;
  const raw = 0.186 * Math.max(monat, 175) - 0.15 * monat;
  return round2(Math.min(monat, Math.max(0, raw)));
}


/* Ein Fall komplett durchrechnen (Monatswerte, auf Cent gerundet).
   Die Aufschlüsselung geht immer exakt auf: Netto = Brutto − alle Abzüge. */
function berechnen(state) {
  const sachsen = state.bundesland === "Sachsen";
  const kvz = state.kvz / 100;
  const monat = state.zeitraum === "jahr" ? state.brutto / 12 : state.brutto;
  const jahresbrutto = state.zeitraum === "jahr" ? state.brutto : state.brutto * 12;
  if (monat <= P.MIDI_G) {
    const rv = minijobRv(monat, state.rvPflichtig);
    return {
      monat: round2(monat), jahresbrutto: round2(jahresbrutto),
      lst: 0, soli: 0, ki: 0, sv: { kv: 0, pv: 0, rv: rv, av: 0 },
      svNormal: null, netto: round2(monat - rv), isMinijob: true, isMidijob: false
    };
  }
  const lst = round2(lohnsteuerJahr(jahresbrutto, state.stkl, state.kinder, kvz, sachsen, state.rvPflichtig) / 12);
  const fiktiv = lohnsteuerFiktivJahr(jahresbrutto, state.stkl, state.kinder, kvz, sachsen, state.rvPflichtig);
  const soli = round2(soliJahr(fiktiv, state.stkl) / 12);
  const ki = state.kirche ? round2(kirchensteuerJahr(fiktiv, state.bundesland) / 12) : 0;
  const isMidijob = monat < P.MIDI_MAX; // Gleitzone bis 2.000 € - bei
  // genau 2.000 € gilt schon der normale Beitrag (so rechnen die
  // Vergleichsrechner: 2.000 € StKl I = 1.476,83 € netto, nicht 1.482,83 €).
  const sv = isMidijob
    ? midijobAN(monat, state.kinder, kvz, sachsen, state.rvPflichtig)
    : svMonat(monat, state.kinder, kvz, sachsen, state.rvPflichtig);
  const svNormal = isMidijob ? svMonat(monat, state.kinder, kvz, sachsen, state.rvPflichtig) : null;
  const netto = round2(monat - lst - soli - ki - svSum(sv));
  return {
    monat: round2(monat), jahresbrutto: round2(jahresbrutto),
    lst, soli, ki, sv, svNormal, netto, isMinijob: false, isMidijob
  };
}

/* ---- Steuerklassenvergleich (neu) ----
   Gleiche PAP-2026-Engine wie der Brutto-Netto-Rechner (oben, wortgleich
   kopiert): Jede Kombination rechnet jeden Partner mit berechnen() - dem
   gleichen Code-Pfad wie der Brutto-Netto-Rechner. Für eine Steuerklasse
   muss das Netto hier EXAKT dem Brutto-Netto-Rechner entsprechen.
   Geprüft: test-math.mjs (43 Checks, alle gegen Konkurrenz-Seiten und
   von Hand nachgerechnet). */

const fmtGeld = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });
const fmtGeld2 = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmtPct1 = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

function euro(n, cents) {
  return (cents ? fmtGeld2 : fmtGeld).format(n) + " €";
}
function faktorText(f) {
  return f.toFixed(3).replace(".", ",");
}

/* Jahressteuer nach Splittingtarif (§ 32a Abs. 5 EStG): 2 × Tarif auf das
   halbe gemeinsame zu versteuernde Einkommen. Mit Kindern prüft das
   Finanzamt, was besser ist - Kinderfreibetrag oder Kindergeld
   (Günstigerprüfung, § 31 EStG): Ist die Steuerersparnis durch den
   Freibetrag größer als das Kindergeld (259 € je Kind und Monat), gilt der
   Freibetrag - und das schon erhaltene Kindergeld wird der Steuer
   hinzugerechnet. Sonst bleibt es beim Kindergeld. */
function jahressteuer(zveA, zveB, kinder) {
  const sum = zveA + zveB;
  const T0 = 2 * tarif(Math.floor(sum / 2));
  if (kinder === 0) return { est: T0, kfbBesser: false };
  const kfb = 9756 * kinder;
  const T1 = 2 * tarif(Math.floor(Math.max(0, sum - kfb) / 2));
  const kg = 3108 * kinder; // 259 € x 12 Monate
  if (T0 - T1 > kg) return { est: T1 + kg, kfbBesser: true };
  return { est: T0, kfbBesser: false };
}

/* Faktor nach § 39f EStG: Y : X, mit drei Nachkommastellen OHNE Rundung
   (abgeschnitten). Y = voraussichtliche Einkommensteuer (Splitting),
   X = Summe der Lohnsteuer in IV/IV. Nur wenn der Faktor kleiner als 1
   ist - sonst bleibt es bei IV/IV. Und nur, wenn beide arbeiten: Das
   Faktorverfahren gibt es nur bei zwei Gehältern (Alleinverdiener-Ehen
   sind erst Teil der geplanten Reform). */
function faktorBerechnen(y, x, beideVerdienen) {
  if (!beideVerdienen) return 1;
  if (x <= 0) return 1;
  if (y >= x) return 1;
  return Math.floor((y / x) * 1000) / 1000;
}

/* Wie berechnen(), aber mit Faktor auf die Lohnsteuer. Soli und
   Kirchensteuer folgen der gekürzten Lohnsteuer. Mit Faktor 1 muss das
   Ergebnis EXAKT dem IV-Ergebnis entsprechen (Test 8 in test-math.mjs). */
function berechnenFaktor(state, faktor) {
  const sachsen = state.bundesland === "Sachsen";
  const kvz = state.kvz / 100;
  const monat = state.brutto;
  const jahresbrutto = state.brutto * 12;
  if (monat <= P.MIDI_G) {
    const rv = minijobRv(monat, state.rvPflichtig);
    return {
      monat: round2(monat), jahresbrutto: round2(jahresbrutto),
      lst: 0, soli: 0, ki: 0, sv: { kv: 0, pv: 0, rv: rv, av: 0 },
      svNormal: null, netto: round2(monat - rv), isMinijob: true, isMidijob: false
    };
  }
  const lst = round2((lohnsteuerJahr(jahresbrutto, "IV", state.kinder, kvz, sachsen, state.rvPflichtig) * faktor) / 12);
  const fiktiv = lohnsteuerFiktivJahr(jahresbrutto, "IV", state.kinder, kvz, sachsen, state.rvPflichtig) * faktor;
  const soli = round2(soliJahr(fiktiv, "IV") / 12);
  const ki = state.kirche ? round2(kirchensteuerJahr(fiktiv, state.bundesland) / 12) : 0;
  const isMidijob = monat < P.MIDI_MAX;
  const sv = isMidijob
    ? midijobAN(monat, state.kinder, kvz, sachsen, state.rvPflichtig)
    : svMonat(monat, state.kinder, kvz, sachsen, state.rvPflichtig);
  const svNormal = isMidijob ? svMonat(monat, state.kinder, kvz, sachsen, state.rvPflichtig) : null;
  const netto = round2(monat - lst - soli - ki - svSum(sv));
  return {
    monat: round2(monat), jahresbrutto: round2(jahresbrutto),
    lst, soli, ki, sv, svNormal, netto, isMinijob: false, isMidijob
  };
}

/* Beide Partner durch alle Kombinationen rechnen. Die Steuererklärung ist
   die Differenz aus Jahressteuer und einbehaltener Lohnsteuer: + heißt
   Nachzahlung, − heißt Erstattung. Das ist eine Schätzung: Sie rechnet nur
   mit Arbeitslohn und Pauschbeträgen - Werbungskosten über 1.230 €,
   Sonderausgaben oder andere Einkünfte ändern sie. Soli und Kirchensteuer
   sind in der Schätzung nicht drin. */
function vergleich(aBrutto, bBrutto, kinder, kircheA, kircheB, bundesland, kvz, rvPflichtig) {
  const base = { zeitraum: "monat", bundesland: bundesland, kinder: kinder, kvz: kvz, rvPflichtig: rvPflichtig };
  const sA = Object.assign({}, base, { brutto: aBrutto, kirche: kircheA });
  const sB = Object.assign({}, base, { brutto: bBrutto, kirche: kircheB });
  const iiiv = { a: berechnen(Object.assign({}, sA, { stkl: "III" })), b: berechnen(Object.assign({}, sB, { stkl: "V" })) };
  const iviv = { a: berechnen(Object.assign({}, sA, { stkl: "IV" })), b: berechnen(Object.assign({}, sB, { stkl: "IV" })) };
  const viii = { a: berechnen(Object.assign({}, sA, { stkl: "V" })), b: berechnen(Object.assign({}, sB, { stkl: "III" })) };
  const sachsen = bundesland === "Sachsen";
  const kv = kvz / 100;
  const zveA = zve(aBrutto * 12, "IV", kinder, kv, sachsen, rvPflichtig);
  const zveB = zve(bBrutto * 12, "IV", kinder, kv, sachsen, rvPflichtig);
  const js = jahressteuer(zveA, zveB, kinder);
  const lstIVJahr = lohnsteuerJahr(aBrutto * 12, "IV", kinder, kv, sachsen, rvPflichtig)
    + lohnsteuerJahr(bBrutto * 12, "IV", kinder, kv, sachsen, rvPflichtig);
  const beideVerdienen = aBrutto > 0 && bBrutto > 0;
  const f = faktorBerechnen(js.est, lstIVJahr, beideVerdienen);
  const fak = { a: berechnenFaktor(Object.assign({}, sA, { stkl: "IV" }), f), b: berechnenFaktor(Object.assign({}, sB, { stkl: "IV" }), f) };
  const sum = function (r) { return round2(r.a.netto + r.b.netto); };
  const lstJahr = function (r) { return round2((r.a.lst + r.b.lst) * 12); };
  const erk = function (r) { return round2(js.est - lstJahr(r)); };
  const kombis = {
    iiiv: { a: iiiv.a, b: iiiv.b, sum: sum(iiiv), erk: erk(iiiv) },
    iviv: { a: iviv.a, b: iviv.b, sum: sum(iviv), erk: erk(iviv) },
    faktor: { a: fak.a, b: fak.b, sum: sum(fak), erk: erk(fak), faktor: f },
    viii: { a: viii.a, b: viii.b, sum: sum(viii), erk: erk(viii) }
  };
  // V/III gehört dazu: Verdient B mehr, ist V/III die beste Kombination,
  // nicht III/V. Bei Gleichstand bleibt die frühere (ruhigere) Wahl.
  let best = "iviv";
  if (kombis.iiiv.sum > kombis[best].sum) best = "iiiv";
  if (kombis.viii.sum > kombis[best].sum) best = "viii";
  if (kombis.faktor.sum > kombis[best].sum) best = "faktor";
  return {
    kombis: kombis, jahressteuer: js.est, kfbBesser: js.kfbBesser, faktor: f,
    best: best, beideVerdienen: beideVerdienen,
    einMinijob: iiiv.a.isMinijob || iiiv.b.isMinijob || iiiv.a.isMidijob || iiiv.b.isMidijob
  };
}

/* ---- Oberfläche ---- */

const STORAGE_KEY = "massklar_steuerklassen_v1";

const form = document.getElementById("sk-form");
const aInput = document.getElementById("sk-a");
const bInput = document.getElementById("sk-b");
const kinderSelect = document.getElementById("sk-kinder");
const kircheASelect = document.getElementById("sk-kirche-a");
const kircheBSelect = document.getElementById("sk-kirche-b");
const bundeslandSelect = document.getElementById("sk-bundesland");
const kvzInput = document.getElementById("sk-kvz");
const rvGrid = document.getElementById("sk-rv");
const rvButtons = Array.prototype.slice.call(rvGrid.querySelectorAll("[data-rv]"));
const errorEl = document.getElementById("sk-error");
const resultPanel = document.getElementById("sk-result");
const resultLabel = document.getElementById("result-label");
const resultValue = document.getElementById("result-value");
const resultContext = document.getElementById("result-context");
const resultAlso = document.getElementById("result-also");
const resultExtra = document.getElementById("result-extra");
const resultFormula = document.getElementById("result-formula");
const einverdienerNote = document.getElementById("sk-einverdiener-note");
const minijobNote = document.getElementById("sk-minijob-note");
const copyButton = document.getElementById("sk-copy");
const resetButton = document.getElementById("sk-reset");
const vergleichTbody = document.getElementById("sk-vergleich-tbody");
const tabelleTbody = document.getElementById("sk-tabelle-tbody");

const DEFAULTS = {
  a: "4.000", b: "2.000", kinder: "0", kircheA: "nein", kircheB: "nein",
  bundesland: "Nordrhein-Westfalen", kvz: "2,9", rv: "ja"
};

/* Drei Beispiele aus dem Leben (alle Zahlen vom Rechner selbst). */
const EXAMPLES = {
  standard: { a: "4.000", b: "2.000", kinder: "0", kircheA: "nein", kircheB: "nein" },
  gleich: { a: "3.000", b: "3.000", kinder: "0", kircheA: "nein", kircheB: "nein" },
  ungleich: { a: "5.000", b: "1.500", kinder: "0", kircheA: "nein", kircheB: "nein" }
};

function readState() {
  return {
    a: parseDeutsch(aInput.value),
    b: parseDeutsch(bInput.value),
    kinder: parseInt(kinderSelect.value, 10),
    kircheA: kircheASelect.value === "ja",
    kircheB: kircheBSelect.value === "ja",
    bundesland: bundeslandSelect.value,
    kvz: parseDeutsch(kvzInput.value),
    rvPflichtig: rvButtons.find(function (btn) { return btn.getAttribute("aria-pressed") === "true"; }).dataset.rv === "ja"
  };
}

function setMode(grid, buttons, attr, value) {
  buttons.forEach(function (btn) { btn.setAttribute("aria-pressed", btn.dataset[attr] === value ? "true" : "false"); });
}

function applyState(s) {
  aInput.value = s.a;
  bInput.value = s.b;
  kinderSelect.value = s.kinder;
  kircheASelect.value = s.kircheA;
  kircheBSelect.value = s.kircheB;
  bundeslandSelect.value = s.bundesland || DEFAULTS.bundesland;
  kvzInput.value = s.kvz || DEFAULTS.kvz;
  setMode(rvGrid, rvButtons, "rv", s.rv || DEFAULTS.rv);
}

function showError(msg) {
  if (msg) { errorEl.textContent = msg; errorEl.hidden = false; resultPanel.hidden = true; copyButton.disabled = true; }
  else { errorEl.textContent = ""; errorEl.hidden = true; resultPanel.hidden = false; copyButton.disabled = false; }
}

function extraRow(label, value, total) {
  return "<div" + (total ? ' class="bn-total"' : "") + "><span>" + label + "</span><span>" + value + "</span></div>";
}

function erkText(wert) {
  if (wert > 0.5) return "+" + euro(Math.round(wert)) + " Nachzahlung";
  if (wert < -0.5) return "−" + euro(Math.round(-wert)) + " Erstattung";
  return "fast ausgeglichen (±0 €)";
}

function diffText(diff) {
  if (diff > 0.5) return "+" + euro(diff, true);
  if (diff < -0.5) return "−" + euro(-diff, true);
  return "±0 €";
}

function render() {
  const s = readState();
  if (s.a === null || s.b === null || s.a < 0 || s.b < 0) { showError("Bitte beide Bruttogehälter eingeben (0 € geht auch - dann verdient der Partner nichts)."); return; }
  if (s.a === 0 && s.b === 0) { showError("Bitte mindestens ein Bruttogehalt über 0 € eingeben."); return; }
  if (s.a > 100000 || s.b > 100000) { showError("Bitte ein Brutto bis 100.000 € im Monat eingeben."); return; }
  if (s.kvz === null || s.kvz < 0 || s.kvz > 5) { showError("Der Zusatzbeitrag liegt zwischen 0 % und 5 %."); return; }
  showError(null);

  const v = vergleich(s.a, s.b, s.kinder, s.kircheA, s.kircheB, s.bundesland, s.kvz, s.rvPflichtig);
  const k = v.kombis;
  const bestName = { iiiv: "III/V", viii: "V/III", iviv: "IV/IV", faktor: "IV/IV mit Faktor" }[v.best];
  // III gehört zum höheren Gehalt: verdient B mehr, heißt die Kombi V/III.
  const hochKey = s.b > s.a ? "viii" : "iiiv";
  const hochName = hochKey === "viii" ? "V/III" : "III/V";
  const hochWer = hochKey === "viii" ? "Partner B in III, Partner A in V" : "Partner A in III, Partner B in V";
  const diffIIIV = round2(k[hochKey].sum - k.iviv.sum);
  const diffFaktor = round2(k.faktor.sum - k.iviv.sum);
  const kinderText = s.kinder === 0 ? "keine Kinder" : (s.kinder === 1 ? "1 Kind" : s.kinder + " Kinder");

  resultLabel.textContent = "GEMEINSAMES NETTO IM MONAT - " + bestName.toUpperCase() + " (RICHTWERT)";
  resultValue.textContent = euro(k[v.best].sum, true);
  let empfehlung;
  if (!v.beideVerdienen) {
    empfehlung = "Mit nur einem Gehalt ist " + hochName + " die richtige Wahl (" + hochWer + "): " + euro(k[hochKey].sum, true) + " gemeinsam statt " + euro(k.iviv.sum, true) + " mit IV/IV - und mit der Steuererklärung kommt nichts nach, die einbehaltene Steuer entspricht schon der Jahressteuer. Das Faktorverfahren gibt es nur, wenn beide arbeiten.";
  } else if (diffIIIV <= 0) {
    empfehlung = "Eure Gehälter sind fast gleich - IV/IV passt zu euch. " + hochName + " würde euch " + euro(-diffIIIV, true) + " weniger Netto im Monat bringen, und der Faktor wäre 1,000, also wirkungslos. Mit IV/IV kommt mit der Steuererklärung voraussichtlich " + erkText(k.iviv.erk).toLowerCase() + ".";
  } else {
    empfehlung = hochName + " bringt das meiste Netto im Monat (" + hochWer + "): " + euro(diffIIIV, true) + " mehr als IV/IV - aber rechnet mit einer Nachzahlung von ca. " + euro(Math.round(k[hochKey].erk)) + " mit der Steuererklärung. Wenn ihr keine Nachzahlung wollt, nehmt IV/IV mit Faktor (" + faktorText(v.faktor) + "): " + euro(diffFaktor, true) + " mehr als IV/IV im Monat und die Steuererklärung ist " + erkText(k.faktor.erk).toLowerCase() + ".";
  }
  resultContext.textContent = euro(s.a) + " und " + euro(s.b) + " brutto, " + kinderText + ": " + empfehlung;
  resultAlso.textContent = "Das sind " + euro(round2(k[v.best].sum * 12)) + " im Jahr. Die Jahressteuer ist in allen Kombinationen gleich: " + euro(v.jahressteuer) + ".";
  let extra = "";
  extra += extraRow("Netto gemeinsam (III/V)", euro(k.iiiv.sum, true));
  extra += extraRow("Netto gemeinsam (V/III)", euro(k.viii.sum, true));
  extra += extraRow("Netto gemeinsam (IV/IV)", euro(k.iviv.sum, true));
  extra += extraRow("Netto gemeinsam (IV/IV mit Faktor " + faktorText(v.faktor) + ")", euro(k.faktor.sum, true));
  extra += extraRow("Jahressteuer (Splitting, alle gleich)", euro(v.jahressteuer));
  extra += extraRow("Steuererklärung III/V (geschätzt)", erkText(k.iiiv.erk));
  extra += extraRow("Steuererklärung V/III (geschätzt)", erkText(k.viii.erk));
  extra += extraRow("Steuererklärung IV/IV (geschätzt)", erkText(k.iviv.erk));
  extra += extraRow("Steuererklärung Faktor (geschätzt)", erkText(k.faktor.erk));
  extra += extraRow("Mehr Netto im Monat (" + hochName + " statt IV/IV)", diffText(diffIIIV), true);
  resultExtra.innerHTML = extra;
  resultFormula.textContent = bestName + ": " + euro(k[v.best].a.netto, true) + " (Partner A) + " + euro(k[v.best].b.netto, true) + " (Partner B) = " + euro(k[v.best].sum, true) + " gemeinsam";
  einverdienerNote.hidden = v.beideVerdienen;
  minijobNote.hidden = !v.einMinijob;
  resultPanel.classList.remove("flash");
  void resultPanel.offsetWidth;
  resultPanel.classList.add("flash");

  const zeilen = [
    { key: "iiiv", name: "III/V", hinweis: "A in III, B in V" },
    { key: "iviv", name: "IV/IV", hinweis: "Beide in IV" },
    { key: "faktor", name: "IV/IV mit Faktor " + faktorText(v.faktor), hinweis: "Beide in IV, Steuer × Faktor" },
    { key: "viii", name: "V/III", hinweis: s.b > s.a ? "A in V, B in III - B verdient mehr" : "A in V, B in III" }
  ];
  vergleichTbody.innerHTML = zeilen.map(function (z) {
    const r = k[z.key];
    const diff = round2(r.sum - k.iviv.sum);
    const bestMark = z.key === v.best ? " (meiste Netto im Monat)" : "";
    return "<tr><th scope=\"row\">" + z.name + bestMark + "<br><span class=\"grenze-sub\">" + z.hinweis + "</span></th><td>" + euro(r.a.netto, true) + "</td><td>" + euro(r.b.netto, true) + "</td><td>" + euro(r.sum, true) + "</td><td>" + diffText(diff) + "</td><td>" + erkText(r.erk) + "</td></tr>";
  }).join("");
  save();
}

function save() {
  const s = readState();
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      a: aInput.value, b: bInput.value, kinder: String(s.kinder),
      kircheA: s.kircheA ? "ja" : "nein", kircheB: s.kircheB ? "ja" : "nein",
      bundesland: s.bundesland, kvz: kvzInput.value,
      rv: s.rvPflichtig ? "ja" : "nein"
    }));
  } catch (e) { /* Speicher voll oder blockiert - der Rechner läuft trotzdem. */ }
}

function load() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return false;
    const s = JSON.parse(raw);
    if (!s || typeof s !== "object") return false;
    applyState({
      a: s.a || DEFAULTS.a, b: s.b || DEFAULTS.b,
      kinder: s.kinder || DEFAULTS.kinder,
      kircheA: s.kircheA === "ja" ? "ja" : "nein",
      kircheB: s.kircheB === "ja" ? "ja" : "nein",
      bundesland: s.bundesland || DEFAULTS.bundesland,
      kvz: s.kvz || DEFAULTS.kvz,
      rv: s.rv === "nein" ? "nein" : "ja"
    });
    return true;
  } catch (e) { return false; }
}

function loadExample(key) {
  const ex = EXAMPLES[key];
  if (!ex) return;
  applyState({
    a: ex.a, b: ex.b, kinder: ex.kinder, kircheA: ex.kircheA, kircheB: ex.kircheB,
    bundesland: bundeslandSelect.value, kvz: kvzInput.value,
    rv: rvButtons.find(function (btn) { return btn.getAttribute("aria-pressed") === "true"; }).dataset.rv
  });
  render();
  document.getElementById("rechner").scrollIntoView({ behavior: "smooth" });
}

/* Tabelle „Ab welchem Gehaltsunterschied lohnt sich III/V?“ - Haushalt
   6.000 € brutto, kinderlos, ohne Kirchensteuer. Die Zeilen rechnet der
   Rechner selbst, damit Tabelle und Rechner immer übereinstimmen. */
function buildSplitTabelle() {
  const splits = [[3000, 3000], [3600, 2400], [4200, 1800], [4800, 1200], [6000, 0]];
  tabelleTbody.innerHTML = splits.map(function (pair) {
    const v = vergleich(pair[0], pair[1], 0, false, false, "Nordrhein-Westfalen", 2.9, true);
    const k = v.kombis;
    const anteil = Math.round((pair[0] / 6000) * 100);
    return "<tr class=\"bn-row\" data-a=\"" + pair[0] + "\" data-b=\"" + pair[1] + "\"><th scope=\"row\">" + euro(pair[0]) + " / " + euro(pair[1]) + " (" + anteil + " / " + (100 - anteil) + " %)</th><td>" + euro(k.iviv.sum, true) + "</td><td>" + euro(k.iiiv.sum, true) + "</td><td>" + euro(k.faktor.sum, true) + "</td><td>" + erkText(k.iiiv.erk) + "</td></tr>";
  }).join("");
  tabelleTbody.querySelectorAll(".bn-row").forEach(function (tr) {
    tr.addEventListener("click", function () {
      aInput.value = fmtGeld.format(parseFloat(tr.dataset.a));
      bInput.value = fmtGeld.format(parseFloat(tr.dataset.b));
      render();
      document.getElementById("rechner").scrollIntoView({ behavior: "smooth" });
    });
  });
}

[aInput, bInput, kvzInput].forEach(function (input) {
  input.addEventListener("input", render);
});
[kinderSelect, kircheASelect, kircheBSelect, bundeslandSelect].forEach(function (sel) {
  sel.addEventListener("change", render);
});
rvButtons.forEach(function (btn) {
  btn.addEventListener("click", function () {
    setMode(rvGrid, rvButtons, "rv", btn.dataset.rv);
    render();
  });
});

form.addEventListener("submit", function (e) {
  e.preventDefault();
  render();
});

document.querySelectorAll("[data-example]").forEach(function (btn) {
  btn.addEventListener("click", function () { loadExample(btn.dataset.example); });
});

copyButton.addEventListener("click", function () {
  const s = readState();
  const v = vergleich(s.a, s.b, s.kinder, s.kircheA, s.kircheB, s.bundesland, s.kvz, s.rvPflichtig);
  const k = v.kombis;
  const hochKey = s.b > s.a ? "viii" : "iiiv";
  const hochName = hochKey === "viii" ? "V/III" : "III/V";
  const text = "Gemeinsames Netto: " + euro(k[v.best].sum, true) + " im Monat (" + { iiiv: "III/V", viii: "V/III", iviv: "IV/IV", faktor: "IV/IV mit Faktor" }[v.best] + "). IV/IV: " + euro(k.iviv.sum, true) + ", III/V: " + euro(k.iiiv.sum, true) + ", V/III: " + euro(k.viii.sum, true) + ", mit Faktor " + faktorText(v.faktor) + ": " + euro(k.faktor.sum, true) + ". Jahressteuer " + euro(v.jahressteuer) + " (Splitting, alle gleich). Geschätzte Steuererklärung " + hochName + ": " + erkText(k[hochKey].erk) + ". Richtwert, Stand November 2026.";
  const done = function () {
    copyButton.textContent = "Kopiert ✓";
    copyButton.classList.add("copied");
    setTimeout(function () { copyButton.textContent = "Ergebnis kopieren"; copyButton.classList.remove("copied"); }, 2000);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done, function () { fallbackCopy(text, done); });
  } else {
    fallbackCopy(text, done);
  }
});

function fallbackCopy(text, done) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); done(); } catch (e) { /* Kopieren blockiert. */ }
  document.body.removeChild(ta);
}

resetButton.addEventListener("click", function () {
  applyState(DEFAULTS);
  render(); // speichert die Standardwerte - erst danach löschen
  try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* egal */ }
});

buildSplitTabelle();
if (!load()) applyState(DEFAULTS);
render();
