// Stundenlohn-Rechner - Stundenlohn aus Monats- oder Jahresgehalt,
// Monatsgehalt aus dem Stundenlohn. Netto pro Stunde nach dem amtlichen
// Programmablaufplan 2026 des Bundesfinanzministeriums (BMF PAP 2026).
// Die Engine unten ist wortgleich mit brutto-netto-rechner/app.js
// (PAP 2026, Stand: November 2026). PAP 2027 ist noch nicht veröffentlicht -
// das Netto gilt deshalb nur für 2026. Der Mindestlohn 2027 (14,60 €) ist
// dagegen schon beschlossen (Fünfte Mindestlohnanpassungsverordnung).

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
/* Ein Fall komplett durchrechnen (Monatswerte, auf Cent gerundet).
   Die Aufschlüsselung geht immer exakt auf: Netto = Brutto − alle Abzüge. */
function berechnen(state) {
  const sachsen = state.bundesland === "Sachsen";
  const kvz = state.kvz / 100;
  const monat = state.zeitraum === "jahr" ? state.brutto / 12 : state.brutto;
  const jahresbrutto = state.zeitraum === "jahr" ? state.brutto : state.brutto * 12;
  if (monat <= P.MIDI_G) {
    return {
      monat: round2(monat), jahresbrutto: round2(jahresbrutto),
      lst: 0, soli: 0, ki: 0, sv: { kv: 0, pv: 0, rv: 0, av: 0 },
      svNormal: null, netto: round2(monat), isMinijob: true, isMidijob: false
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

/* ---- Stundenlohn-Mathe (reine Funktionen, kein DOM) ---- */
const MINDESTLOHN_2026 = 13.90;
const MINDESTLOHN_2027 = 14.60;
const MINIJOB_GRENZE_2026 = 603;
const MINIJOB_GRENZE_2027 = 633;

/* Ein Monat hat im Schnitt 13 ÷ 3 = 4,33 Wochen (52 Wochen ÷ 12 Monate). */
function monatsstunden(wochenstunden) { return wochenstunden * 13 / 3; }
function jahresstunden(wochenstunden) { return wochenstunden * 52; }

/* Eingabe -> alle Werte. modus: "monat" | "stunde" | "jahr".
   betrag: Monatsbrutto | Stundenlohn | Jahresbrutto (je nach Modus).
   nettoState: { stkl, kinder, kvz, kirche, rvPflichtig, bundesland }.
   Das Netto kommt aus berechnen() (PAP 2026, wortgleich mit dem
   Brutto-Netto-Rechner); das Netto pro Stunde ist das Monatsnetto
   geteilt durch die Monatsstunden. */
function stundenlohnBerechnen(modus, betrag, wochenstunden, nettoState) {
  const ms = monatsstunden(wochenstunden);
  let monatsbrutto, stundenlohnBrutto;
  if (modus === "stunde") {
    stundenlohnBrutto = betrag;
    monatsbrutto = betrag * ms;
  } else if (modus === "jahr") {
    monatsbrutto = betrag / 12;
    stundenlohnBrutto = monatsbrutto * 3 / 13 / wochenstunden;
  } else {
    monatsbrutto = betrag;
    stundenlohnBrutto = betrag * 3 / 13 / wochenstunden;
  }
  const r = berechnen(Object.assign({}, nettoState, { zeitraum: "monat", brutto: monatsbrutto }));
  const slBrutto = round2(stundenlohnBrutto);
  return {
    monatsstunden: round2(ms),
    jahresstunden: jahresstunden(wochenstunden),
    monatsbrutto: round2(monatsbrutto),
    jahresbrutto: round2(monatsbrutto * 12),
    stundenlohnBrutto: slBrutto,
    monatsnetto: r.netto,
    jahresnetto: round2(r.netto * 12),
    nettoStunde: round2(r.netto / ms),
    isMinijob: r.isMinijob,
    isMidijob: r.isMidijob,
    ml2026: slBrutto >= MINDESTLOHN_2026 ? (slBrutto === MINDESTLOHN_2026 ? "genau" : "drueber") : "drunter",
    ml2027: slBrutto >= MINDESTLOHN_2027 ? (slBrutto === MINDESTLOHN_2027 ? "genau" : "drueber") : "drunter"
  };
}
/* ---- Ende Stundenlohn-Mathe ---- */

const STORAGE_KEY = "massklar_stundenlohn_v1";

const form = document.getElementById("sl-form");
const modusGrid = document.getElementById("sl-modus");
const modusButtons = Array.prototype.slice.call(modusGrid.querySelectorAll("[data-modus]"));
const betragInput = document.getElementById("sl-betrag");
const betragLabel = document.getElementById("sl-betrag-label");
const betragHint = document.getElementById("sl-betrag-hint");
const stundenInput = document.getElementById("sl-stunden");
const stklSelect = document.getElementById("sl-stkl");
const bundeslandSelect = document.getElementById("sl-bundesland");
const kinderSelect = document.getElementById("sl-kinder");
const kvzInput = document.getElementById("sl-kvz");
const kircheSelect = document.getElementById("sl-kirche");
const rvGrid = document.getElementById("sl-rv");
const rvButtons = Array.prototype.slice.call(rvGrid.querySelectorAll("[data-rv]"));
const errorEl = document.getElementById("sl-error");
const resultPanel = document.getElementById("sl-result");
const resultLabel = document.getElementById("result-label");
const resultValue = document.getElementById("result-value");
const resultContext = document.getElementById("result-context");
const resultAlso = document.getElementById("result-also");
const resultExtra = document.getElementById("result-extra");
const resultFormula = document.getElementById("result-formula");
const minijobNote = document.getElementById("sl-minijob-note");
const midijobNote = document.getElementById("sl-midijob-note");
const copyButton = document.getElementById("sl-copy");
const resetButton = document.getElementById("sl-reset");
const tabelleTbody = document.getElementById("sl-tabelle-tbody");
const mindestlohnTbody = document.getElementById("sl-mindestlohn-tbody");

const DEFAULTS = {
  modus: "monat",
  betrag: "3.000",
  stunden: "40",
  stkl: "I",
  bundesland: "Nordrhein-Westfalen",
  kinder: "0",
  kvz: "2,9",
  kirche: "nein",
  rv: "ja"
};

/* Drei Beispiele aus dem Leben (alle Zahlen von Hand nachgerechnet). */
const EXAMPLES = {
  standard: { modus: "monat", betrag: "3.000", stunden: "40", stkl: "I", kinder: "0", kvz: "2,9", kirche: "nein", rv: "ja" },
  mindestlohn: { modus: "stunde", betrag: "13,90", stunden: "40", stkl: "I", kinder: "0", kvz: "2,9", kirche: "nein", rv: "ja" },
  vergleich: { modus: "monat", betrag: "5.000", stunden: "35", stkl: "I", kinder: "0", kvz: "2,9", kirche: "nein", rv: "ja" }
};

const MODUS_LABELS = {
  monat: { label: "Monatsgehalt brutto", hint: "Dein Brutto im Monat - so wie es auf deinem Arbeitsvertrag oder deiner Lohnabrechnung steht." },
  stunde: { label: "Stundenlohn brutto", hint: "Dein Brutto pro Stunde - so wie es im Arbeitsvertrag oder in der Stellenanzeige steht." },
  jahr: { label: "Jahresgehalt brutto", hint: "Dein Brutto im Jahr - ohne Weihnachts- und Urlaubsgeld. Der Rechner teilt es durch 12." }
};

const fmtGeld = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });
const fmtGeld2 = new Intl.NumberFormat("de-DE", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const fmtStd = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });

function euro(n, cents) {
  return (cents ? fmtGeld2 : fmtGeld).format(n) + " €";
}

function fmtStunden(h) { return fmtStd.format(h); }

/* Deutsche Zahl lesen: "3.000", "3000" und "3.000,50" sind alle
   der gleiche Wert. Punkte sind Tausendertrennzeichen, Komma ist das
   Dezimalzeichen. */
function parseDeutsch(text) {
  const raw = (text || "").trim().replace(/[\s\u00A0]/g, "").replace(/\./g, "").replace(",", ".");
  if (raw === "") return null;
  const n = Number(raw);
  if (!Number.isFinite(n)) return null;
  return n;
}

function readState() {
  // find() kann undefined liefern, wenn (z. B. nach einem alten Fehler)
  // kein Button gedrückt ist - dann auf die Standards fallen, statt zu
  // werfen und den ganzen Rechner lahmzulegen.
  const modusBtn = modusButtons.find(b => b.getAttribute("aria-pressed") === "true");
  const modus = modusBtn ? modusBtn.dataset.modus : "monat";
  const betrag = parseDeutsch(betragInput.value);
  const stunden = parseDeutsch(stundenInput.value);
  const stkl = stklSelect.value;
  const bundesland = bundeslandSelect.value;
  const kinder = parseInt(kinderSelect.value, 10);
  const kvz = parseDeutsch(kvzInput.value);
  const kirche = kircheSelect.value === "ja";
  const rvBtn = rvButtons.find(b => b.getAttribute("aria-pressed") === "true");
  const rvPflichtig = rvBtn ? rvBtn.dataset.rv === "ja" : true;
  return { modus, betrag, stunden, stkl, bundesland, kinder, kvz, kirche, rvPflichtig };
}

function setMode(grid, buttons, attr, value) {
  buttons.forEach(b => b.setAttribute("aria-pressed", b.dataset[attr] === value ? "true" : "false"));
}

function applyModusLabels(modus) {
  betragLabel.textContent = MODUS_LABELS[modus].label;
  betragHint.textContent = MODUS_LABELS[modus].hint;
}

function applyState(s) {
  setMode(modusGrid, modusButtons, "modus", s.modus);
  applyModusLabels(s.modus);
  betragInput.value = s.betrag;
  stundenInput.value = s.stunden;
  stklSelect.value = s.stkl;
  if (s.bundesland !== undefined) bundeslandSelect.value = s.bundesland;
  kinderSelect.value = String(s.kinder);
  kvzInput.value = s.kvz;
  kircheSelect.value = s.kirche;
  setMode(rvGrid, rvButtons, "rv", s.rv);
}

function showError(msg) {
  if (msg) { errorEl.textContent = msg; errorEl.hidden = false; }
  else { errorEl.textContent = ""; errorEl.hidden = true; }
}

function extraRow(label, value) {
  return "<div><span>" + label + "</span><span>" + value + "</span></div>";
}

function render() {
  const s = readState();
  if (s.betrag === null || s.betrag <= 0) { showError("Bitte einen Betrag über 0 € eingeben."); return; }
  if (s.modus === "monat" && s.betrag > 100000) { showError("Bitte ein Monatsgehalt bis 100.000 € eingeben."); return; }
  if (s.modus === "jahr" && s.betrag > 1200000) { showError("Bitte ein Jahresgehalt bis 1.200.000 € eingeben."); return; }
  if (s.modus === "stunde" && s.betrag > 500) { showError("Bitte einen Stundenlohn bis 500 € eingeben."); return; }
  if (s.stunden === null || s.stunden <= 0 || s.stunden > 60) { showError("Bitte Wochenstunden zwischen 1 und 60 eingeben."); return; }
  if (s.kvz === null || s.kvz < 0 || s.kvz > 5) { showError("Der Zusatzbeitrag liegt zwischen 0 % und 5 %."); return; }
  showError(null);

  const r = stundenlohnBerechnen(s.modus, s.betrag, s.stunden, {
    stkl: s.stkl, kinder: s.kinder, kvz: s.kvz, kirche: s.kirche,
    rvPflichtig: s.rvPflichtig, bundesland: s.bundesland
  });
  const kinderText = s.kinder === 0 ? "keine Kinder" : (s.kinder === 1 ? "1 Kind" : s.kinder + " Kinder");
  const kircheText = s.kirche ? "mit Kirchensteuer" : "ohne Kirchensteuer";

  // Die Schlagzeile zeigt immer die ANTWORT, nicht die Eingabe: Im Modus
  // "Stunde" ist das das Monatsgehalt, sonst der Stundenlohn.
  if (s.modus === "stunde") {
    resultLabel.textContent = "MONATSGEHALT BRUTTO";
    resultValue.textContent = euro(r.monatsbrutto, true);
  } else {
    resultLabel.textContent = "STUNDENLOHN BRUTTO";
    resultValue.textContent = euro(r.stundenlohnBrutto, true);
  }
  let mlText;
  if (r.ml2026 === "drunter") {
    mlText = "Das liegt unter dem Mindestlohn 2026 von 13,90 € pro Stunde - und damit auch unter den 14,60 € ab 2027.";
  } else if (r.ml2026 === "genau") {
    mlText = "Das ist genau der Mindestlohn 2026 von 13,90 € pro Stunde - ab 1. Januar 2027 sind es 14,60 €.";
  } else if (r.ml2027 === "drunter") {
    mlText = "Das liegt über dem Mindestlohn 2026 von 13,90 €, aber unter dem Mindestlohn ab 2027 von 14,60 € pro Stunde.";
  } else if (r.ml2027 === "genau") {
    mlText = "Das ist genau der Mindestlohn ab 2027 von 14,60 € pro Stunde.";
  } else {
    mlText = "Das liegt über dem Mindestlohn - 13,90 € im Jahr 2026 und 14,60 € ab 2027.";
  }
  if (r.isMinijob) {
    resultContext.textContent = euro(r.monatsbrutto) + " brutto im Monat: Minijob - keine Abgaben für dich, dein Brutto ist dein Netto. " + mlText;
  } else if (r.isMidijob) {
    resultContext.textContent = euro(r.monatsbrutto) + " brutto, Steuerklasse " + s.stkl + ", " + kinderText + ", " + kircheText + ": Midijob - weniger Sozialabgaben. " + mlText;
  } else {
    resultContext.textContent = euro(r.monatsbrutto) + " brutto, Steuerklasse " + s.stkl + ", " + kinderText + ", " + kircheText + ": " + euro(r.nettoStunde, true) + " netto pro Stunde. " + mlText;
  }
  if (s.modus === "stunde") {
    resultAlso.textContent = "Das sind " + euro(r.stundenlohnBrutto, true) + " brutto pro Stunde und " + euro(r.jahresbrutto) + " im Jahr - bei " + fmtStunden(r.monatsstunden) + " Arbeitsstunden im Monat.";
  } else {
    resultAlso.textContent = "Das sind " + euro(r.monatsbrutto) + " brutto im Monat und " + euro(r.jahresbrutto) + " im Jahr - bei " + fmtStunden(r.monatsstunden) + " Arbeitsstunden im Monat.";
  }
  let extra = "";
  extra += extraRow("Stundenlohn brutto", euro(r.stundenlohnBrutto, true));
  extra += extraRow("Stundenlohn netto", euro(r.nettoStunde, true));
  extra += extraRow("Arbeitsstunden im Monat", fmtStunden(r.monatsstunden) + " Std.");
  extra += extraRow("Arbeitsstunden in der Woche", fmtStunden(s.stunden) + " Std.");
  extra += extraRow("Monatsgehalt brutto", euro(r.monatsbrutto, true));
  extra += extraRow("Monatsgehalt netto", euro(r.monatsnetto, true));
  extra += extraRow("Jahresgehalt brutto", euro(r.jahresbrutto, true));
  extra += extraRow("Jahresgehalt netto", euro(r.jahresnetto, true));
  resultExtra.innerHTML = extra;
  if (s.modus === "stunde") {
    resultFormula.textContent = euro(s.betrag, true) + " × " + fmtStunden(s.stunden) + " Std. × 13 ÷ 3 = " + euro(r.monatsbrutto, true) + " im Monat";
  } else if (s.modus === "jahr") {
    resultFormula.textContent = euro(s.betrag) + " ÷ 12 = " + euro(r.monatsbrutto, true) + " im Monat → × 3 ÷ 13 ÷ " + fmtStunden(s.stunden) + " Std. = " + euro(r.stundenlohnBrutto, true) + " pro Stunde";
  } else {
    resultFormula.textContent = euro(s.betrag) + " × 3 ÷ 13 ÷ " + fmtStunden(s.stunden) + " Std. = " + euro(r.stundenlohnBrutto, true) + " pro Stunde";
  }
  minijobNote.hidden = !r.isMinijob;
  midijobNote.hidden = !r.isMidijob;
  resultPanel.classList.remove("flash");
  void resultPanel.offsetWidth;
  resultPanel.classList.add("flash");
  save();
}

function save() {
  const s = readState();
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      modus: s.modus, betrag: betragInput.value, stunden: stundenInput.value,
      stkl: s.stkl, bundesland: s.bundesland, kinder: String(s.kinder),
      kvz: kvzInput.value, kirche: s.kirche ? "ja" : "nein", rv: s.rvPflichtig ? "ja" : "nein"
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
      modus: s.modus === "stunde" || s.modus === "jahr" ? s.modus : "monat",
      betrag: s.betrag || DEFAULTS.betrag,
      stunden: s.stunden || DEFAULTS.stunden,
      stkl: s.stkl || DEFAULTS.stkl,
      bundesland: s.bundesland || DEFAULTS.bundesland,
      kinder: s.kinder || DEFAULTS.kinder,
      kvz: s.kvz || DEFAULTS.kvz,
      kirche: s.kirche === "ja" ? "ja" : "nein",
      rv: s.rv === "nein" ? "nein" : "ja"
    });
    return true;
  } catch (e) { return false; }
}

function loadExample(key) {
  const ex = EXAMPLES[key];
  if (!ex) return;
  applyState(ex);
  render();
  document.getElementById("rechner").scrollIntoView({ behavior: "smooth" });
}

function setModus(neu) {
  const alt = readState().modus;
  if (neu === alt) return;
  const betrag = parseDeutsch(betragInput.value);
  const stunden = parseDeutsch(stundenInput.value);
  if (betrag !== null && betrag > 0 && stunden !== null && stunden > 0 && stunden <= 60) {
    const r = stundenlohnBerechnen(alt, betrag, stunden, {
      stkl: stklSelect.value, kinder: parseInt(kinderSelect.value, 10),
      kvz: parseDeutsch(kvzInput.value) || 2.9, kirche: kircheSelect.value === "ja",
      rvPflichtig: true, bundesland: bundeslandSelect.value
    });
    betragInput.value = neu === "monat" ? fmtGeld.format(r.monatsbrutto)
      : neu === "stunde" ? fmtGeld.format(r.stundenlohnBrutto)
      : fmtGeld.format(r.jahresbrutto);
  }
  setMode(modusGrid, modusButtons, "modus", neu);
  applyModusLabels(neu);
  render();
}

/* Stundenlohn-Tabelle: Monatsbrutto × Wochenstunden - die Zellen rechnet
   der Rechner selbst, damit Tabelle und Rechner immer übereinstimmen. */
function buildStundenlohnTabelle() {
  const bruttoRows = [2000, 2500, 3000, 3500, 4000, 5000];
  const stundenCols = [40, 35, 30, 20];
  tabelleTbody.innerHTML = bruttoRows.map(monat => {
    const cells = stundenCols.map(h => {
      const sl = round2(monat * 3 / 13 / h);
      const low = sl < 13.90 ? " (unter Mindestlohn)" : "";
      return "<td class=\"sl-cell\" data-brutto=\"" + monat + "\" data-stunden=\"" + h + "\">" + euro(sl, true) + low + "</td>";
    }).join("");
    return "<tr><th scope=\"row\">" + euro(monat) + "</th>" + cells + "</tr>";
  }).join("");
  tabelleTbody.querySelectorAll(".sl-cell").forEach(td => {
    td.addEventListener("click", () => {
      // readState() liefert kirche/rv als booleans, applyState() will
      // "ja"/"nein" - hier sauber umwandeln, sonst geht kein RV-Button
      // mehr auf "gedrückt" und readState() wirft danach.
      const s = readState();
      applyState({
        modus: "monat",
        betrag: fmtGeld.format(parseFloat(td.dataset.brutto)),
        stunden: td.dataset.stunden,
        stkl: s.stkl, bundesland: s.bundesland, kinder: String(s.kinder),
        kvz: kvzInput.value, kirche: s.kirche ? "ja" : "nein",
        rv: s.rvPflichtig ? "ja" : "nein"
      });
      render();
      document.getElementById("rechner").scrollIntoView({ behavior: "smooth" });
    });
  });
}

/* Mindestlohn-Tabelle: Was bei den üblichen Wochenstunden mindestens im
   Monat ankommen muss - 2026 und 2027. Auch diese Werte rechnet der
   Rechner selbst (Stundenlohn × Wochenstunden × 13 ÷ 3). */
function buildMindestlohnTabelle() {
  const rows = [10, 15, 20, 25, 30, 35, 38.5, 40];
  mindestlohnTbody.innerHTML = rows.map(h => {
    const m26 = round2(13.90 * h * 13 / 3);
    const m27 = round2(14.60 * h * 13 / 3);
    return "<tr><th scope=\"row\">" + fmtStunden(h) + " Std./Woche</th><td>" + euro(m26, true) + "</td><td>" + euro(m27, true) + "</td></tr>";
  }).join("");
}

modusButtons.forEach(btn => {
  btn.addEventListener("click", () => setModus(btn.dataset.modus));
});

rvButtons.forEach(btn => {
  btn.addEventListener("click", () => {
    setMode(rvGrid, rvButtons, "rv", btn.dataset.rv);
    render();
  });
});

[betragInput, stundenInput, kvzInput].forEach(input => {
  input.addEventListener("input", render);
});
[stklSelect, bundeslandSelect, kinderSelect, kircheSelect].forEach(sel => {
  sel.addEventListener("change", render);
});

form.addEventListener("submit", e => {
  e.preventDefault();
  render();
});

document.querySelectorAll("[data-example]").forEach(btn => {
  btn.addEventListener("click", () => loadExample(btn.dataset.example));
});

copyButton.addEventListener("click", () => {
  const s = readState();
  const r = stundenlohnBerechnen(s.modus, s.betrag, s.stunden, {
    stkl: s.stkl, kinder: s.kinder, kvz: s.kvz, kirche: s.kirche,
    rvPflichtig: s.rvPflichtig, bundesland: s.bundesland
  });
  const ml = r.ml2026 === "drunter" ? "unter dem Mindestlohn 2026 (13,90 €)" : "über dem Mindestlohn 2026 (13,90 €)";
  const text = "Stundenlohn: " + euro(r.stundenlohnBrutto, true) + " brutto (" + euro(r.nettoStunde, true) + " netto) pro Stunde. Monatsgehalt " + euro(r.monatsbrutto) + " brutto (" + euro(r.monatsnetto, true) + " netto), " + fmtStunden(s.stunden) + " Stunden in der Woche, " + fmtStunden(r.monatsstunden) + " Stunden im Monat. Steuerklasse " + s.stkl + ", " + (s.kinder === 0 ? "keine Kinder" : s.kinder + (s.kinder === 1 ? " Kind" : " Kinder")) + ", " + (s.kirche ? "mit" : "ohne") + " Kirchensteuer. " + ml + ". Richtwert, Stand Dezember 2026.";
  const done = () => {
    copyButton.textContent = "Kopiert ✓";
    copyButton.classList.add("copied");
    setTimeout(() => { copyButton.textContent = "Ergebnis kopieren"; copyButton.classList.remove("copied"); }, 2000);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done, () => fallbackCopy(text, done));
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

resetButton.addEventListener("click", () => {
  applyState(DEFAULTS);
  render(); // speichert die Standardwerte - erst danach löschen
  try { localStorage.removeItem(STORAGE_KEY); } catch (e) { /* egal */ }
});

buildStundenlohnTabelle();
buildMindestlohnTabelle();
if (!load()) applyState(DEFAULTS);
render();
