// Test harness: extracts the PAP-2026 engine VERBATIM from
// brutto-netto-rechner/app.js (same markers as steuerklassenrechner/test-math.mjs),
// extracts the Stundenlohn-Mathe block from stundenlohn-rechner/app.js,
// and checks both against published competitor numbers (see research note
// workspace/research_notes/massklar-stundenlohn-rechner-2026-12-01.md).
// Also verifies the engine inside stundenlohn-rechner/app.js is byte-identical
// to the Brutto-Netto engine.
import fs from "fs";

const BN = "/home/hatch/workspace/github-demos/massklar/brutto-netto-rechner/app.js";
const SL = "/home/hatch/workspace/github-demos/massklar/stundenlohn-rechner/app.js";

const bnSrc = fs.readFileSync(BN, "utf8");
const slSrc = fs.readFileSync(SL, "utf8");

function engineSlice(src) {
  const start = src.indexOf("function round2(n)");
  const endMarker = "function svSum(sv) { return round2(sv.kv + sv.pv + sv.rv + sv.av); }";
  const end = src.indexOf(endMarker) + endMarker.length;
  const bStart = src.indexOf("/* Ein Fall komplett durchrechnen");
  const bEndMarker = "  return {\n    monat: round2(monat), jahresbrutto: round2(jahresbrutto),\n    lst, soli, ki, sv, svNormal, netto, isMinijob: false, isMidijob\n  };\n}";
  const bEnd = src.indexOf(bEndMarker) + bEndMarker.length;
  return src.slice(start, end) + "\n" + src.slice(bStart, bEnd);
}

const engine = engineSlice(bnSrc);
const slEngine = engineSlice(slSrc);

const mathStart = slSrc.indexOf("/* ---- Stundenlohn-Mathe (reine Funktionen, kein DOM) ---- */");
const mathEndMarker = "/* ---- Ende Stundenlohn-Mathe ---- */";
const mathEnd = slSrc.indexOf(mathEndMarker) + mathEndMarker.length;
const mathBlock = slSrc.slice(mathStart, mathEnd);

eval(engine + "\n" + mathBlock +
  "\nglobalThis.__sl = { berechnen, stundenlohnBerechnen, monatsstunden, jahresstunden, round2, P, MINDESTLOHN_2026, MINDESTLOHN_2027 };");
const { berechnen, stundenlohnBerechnen, monatsstunden, jahresstunden, round2, P } = globalThis.__sl;

let fails = 0;
function check(name, got, want, tol) {
  const ok = Math.abs(got - want) <= tol;
  if (!ok) fails++;
  console.log((ok ? "PASS" : "FAIL") + " " + name + ": got " + got + ", want " + want + " (±" + tol + ")");
}
function checkStr(name, got, want) {
  const ok = got === want;
  if (!ok) fails++;
  console.log((ok ? "PASS" : "FAIL") + " " + name + ": got " + JSON.stringify(got) + ", want " + JSON.stringify(want));
}

// 0. Engine-Treue: die Engine in stundenlohn-rechner/app.js ist wortgleich
// mit der im Brutto-Netto-Rechner (und damit mit der im Steuerklassenrechner).
if (slEngine !== engine) { fails++; console.log("FAIL Engine in app.js == BN-Engine: " + slEngine.length + " vs " + engine.length + " bytes"); }
else console.log("PASS Engine in app.js == BN-Engine (" + engine.length + " bytes, wortgleich)");

// 1. Engine-Fidelity: bekannte Zahlen des Brutto-Netto-Rechners selbst
const bn1 = berechnen({ zeitraum: "monat", brutto: 3500, stkl: "I", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3500 I netto", bn1.netto, 2333.25, 0.01);
const bn3 = berechnen({ zeitraum: "monat", brutto: 3000, stkl: "I", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3000 I netto", bn3.netto, 2054.42, 0.01);

const NET = { stkl: "I", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" };
const sl = (modus, betrag, stunden, netto) => stundenlohnBerechnen(modus, betrag, stunden, netto || NET);

// 2. Monatsstunden (Wochenstunden × 13 ÷ 3)
check("Monatsstunden 40 h", monatsstunden(40), 173.33, 0.01);
check("Monatsstunden 38,5 h", monatsstunden(38.5), 166.83, 0.01);
check("Monatsstunden 20 h", monatsstunden(20), 86.67, 0.01);
check("Jahresstunden 40 h", jahresstunden(40), 2080, 0);

// 3. Monatsgehalt -> Stundenlohn (lohnhelden / arbeitszeitkompass / kununu)
check("3000/40 h", sl("monat", 3000, 40).stundenlohnBrutto, 17.31, 0.01);
check("3200/40 h", sl("monat", 3200, 40).stundenlohnBrutto, 18.46, 0.01);
check("2400/40 h", sl("monat", 2400, 40).stundenlohnBrutto, 13.85, 0.01);
check("5000/35 h", sl("monat", 5000, 35).stundenlohnBrutto, 32.97, 0.01);
check("5500/40 h", sl("monat", 5500, 40).stundenlohnBrutto, 31.73, 0.01);
check("4500/38,5 h", sl("monat", 4500, 38.5).stundenlohnBrutto, 26.97, 0.01);
check("4800/40 h", sl("monat", 4800, 40).stundenlohnBrutto, 27.69, 0.01);
check("3000/40 h Monatsbrutto", sl("monat", 3000, 40).monatsbrutto, 3000, 0.01);
check("3000/40 h Jahresbrutto", sl("monat", 3000, 40).jahresbrutto, 36000, 0.01);

// 4. Stundenlohn -> Monatsgehalt (arbeitszeitkompass / lohnhelden)
check("15 Euro/40 h", sl("stunde", 15, 40).monatsbrutto, 2600, 0.01);
check("13,90 Euro/40 h", sl("stunde", 13.90, 40).monatsbrutto, 2409.33, 0.01);
check("14,60 Euro/40 h", sl("stunde", 14.60, 40).monatsbrutto, 2530.67, 0.01);
check("13,90 Euro/20 h", sl("stunde", 13.90, 20).monatsbrutto, 1204.67, 0.01);
check("15 Euro/40 h Jahresbrutto", sl("stunde", 15, 40).jahresbrutto, 31200, 0.01);

// 5. Jahresgehalt -> Stundenlohn (lohnhelden / business-on)
check("40000/Jahr/40 h", sl("jahr", 40000, 40).stundenlohnBrutto, 19.23, 0.01);
check("36000/Jahr/40 h", sl("jahr", 36000, 40).stundenlohnBrutto, 17.31, 0.01);
check("41600/Jahr/40 h (3200 + Weihnachtsgeld)", sl("jahr", 41600, 40).stundenlohnBrutto, 20.00, 0.01);

// 6. Netto pro Stunde (lohnhelden: 3200 StKl I = 12,50; Mindestlohn StKl I = 9,90,
// Mindestlohn StKl III = 10,88; 3000 StKl I = 11,85 aus eigener Engine)
check("Netto/Stunde 3200 I", sl("monat", 3200, 40).nettoStunde, 12.50, 0.01);
check("Netto/Stunde 3000 I", sl("monat", 3000, 40).nettoStunde, 11.85, 0.01);
check("Netto/Stunde 2409,33 I", sl("monat", 2409.33, 40).nettoStunde, 9.90, 0.01);
check("Netto/Stunde 2409,33 III", sl("monat", 2409.33, 40, Object.assign({}, NET, { stkl: "III" })).nettoStunde, 10.88, 0.01);
check("Netto/Stunde 5000 I", sl("monat", 5000, 40).nettoStunde, 18.06, 0.01);
check("Netto/Monat 3000 I", sl("monat", 3000, 40).monatsnetto, 2054.42, 0.01);

// 7. Mindestlohn-Status (13,90 € 2026 / 14,60 € 2027)
checkStr("13,90 ml2026", sl("stunde", 13.90, 40).ml2026, "genau");
checkStr("13,90 ml2027", sl("stunde", 13.90, 40).ml2027, "drunter");
checkStr("13,85 ml2026", sl("monat", 2400, 40).ml2026, "drunter");
checkStr("13,85 ml2027", sl("monat", 2400, 40).ml2027, "drunter");
checkStr("14,60 ml2026", sl("stunde", 14.60, 40).ml2026, "drueber");
checkStr("14,60 ml2027", sl("stunde", 14.60, 40).ml2027, "genau");
checkStr("15,00 ml2026", sl("stunde", 15, 40).ml2026, "drueber");
checkStr("15,00 ml2027", sl("stunde", 15, 40).ml2027, "drueber");
checkStr("17,31 ml2026", sl("monat", 3000, 40).ml2026, "drueber");

// 8. Minijob / Midijob (Grenze 603 €; Gleitzone bis 2.000 €, bei genau 2.000 € normal)
const mj = sl("monat", 600, 40);
checkStr("600 Euro Minijob", mj.isMinijob, true);
check("600 Euro Netto = Brutto", mj.monatsnetto, 600, 0.01);
check("600 Euro Netto/Stunde", mj.nettoStunde, 3.46, 0.01);
checkStr("1000 Euro Midijob", sl("monat", 1000, 40).isMidijob, true);
checkStr("2000 Euro kein Midijob", sl("monat", 2000, 40).isMidijob, false);
check("602,33 Euro (13,90 x 10 h) Monatsbrutto", sl("stunde", 13.90, 10).monatsbrutto, 602.33, 0.01);

// 9. Rundweg: Stundenlohn -> Monat -> Stunde. 17,31 Euro ist der GERUNDETE
// Stundenlohn (exakt 17,3077 Euro), darum liefert der Rueckweg 3.000,40 Euro
// statt 3.000 Euro: 17,31 x 173,3333 = 3.000,40. Das ist kein Fehler, sondern
// die Cent-Rundung des Stundenlohns.
check("Rundweg 17,31 Euro/40 h", sl("stunde", 17.31, 40).monatsbrutto, 3000.40, 0.01);

console.log(fails === 0 ? "\nALL CHECKS PASSED" : "\n" + fails + " CHECK(S) FAILED");
process.exit(fails === 0 ? 0 : 1);
