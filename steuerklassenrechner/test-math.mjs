// Test harness: extracts the PAP-2026 engine VERBATIM from
// brutto-netto-rechner/app.js, adds the Steuerklassenvergleich logic,
// and checks it against published competitor numbers (see research note).
import fs from "fs";
const src = fs.readFileSync("/home/hatch/workspace/github-demos/massklar/brutto-netto-rechner/app.js", "utf8");

// Extract the engine block: from the P constants to the end of svSum.
const start = src.indexOf("function round2(n)");
const endMarker = "function svSum(sv) { return round2(sv.kv + sv.pv + sv.rv + sv.av); }";
const end = src.indexOf(endMarker) + endMarker.length;
// Also extract berechnen() (single-person, verbatim) for the per-partner math.
const bStart = src.indexOf("/* Ein Fall komplett durchrechnen");
const bEndMarker = "  return {\n    monat: round2(monat), jahresbrutto: round2(jahresbrutto),\n    lst, soli, ki, sv, svNormal, netto, isMinijob: false, isMidijob\n  };\n}";
const bEnd = src.indexOf(bEndMarker) + bEndMarker.length;
const engine = src.slice(start, end) + "\n" + src.slice(bStart, bEnd) +
  "\nglobalThis.__engine = { berechnen, tarif, zve, lohnsteuerJahr, lohnsteuerFiktivJahr, soliJahr, kirchensteuerJahr, svMonat, midijobAN, svSum, round2, P };";
eval(engine);
const { berechnen, tarif, zve, lohnsteuerJahr, lohnsteuerFiktivJahr, soliJahr, kirchensteuerJahr, svMonat, midijobAN, svSum, round2, P } = globalThis.__engine;

// ---- Steuerklassenvergleich (new logic, on top of the engine) ----
function jahressteuer(zveA, zveB, kinder) {
  const sum = zveA + zveB;
  const T0 = 2 * tarif(Math.floor(sum / 2));
  if (kinder === 0) return { est: T0, kfbBesser: false, kg: 0 };
  const kfb = 9756 * kinder;
  const T1 = 2 * tarif(Math.floor(Math.max(0, sum - kfb) / 2));
  const kg = 3108 * kinder; // 259 € x 12
  if (T0 - T1 > kg) return { est: T1 + kg, kfbBesser: true, kg };
  return { est: T0, kfbBesser: false, kg };
}

function faktorBerechnen(y, x, beideVerdienen) {
  if (!beideVerdienen) return 1; // Faktorverfahren nur bei zwei Gehältern
  if (x <= 0) return 1;
  if (y >= x) return 1; // § 39f: Faktor nur, wenn kleiner als 1
  return Math.floor((y / x) * 1000) / 1000; // drei Stellen, ohne Rundung
}

// Wie berechnen(), aber mit Faktor auf Lohnsteuer (Soli/KiSt folgen der
// gekürzten Lohnsteuer). Faktor 1 muss exakt das IV-Ergebnis geben.
function berechnenFaktor(state, faktor) {
  const sachsen = state.bundesland === "Sachsen";
  const kvz = state.kvz / 100;
  const monat = state.brutto;
  const jahresbrutto = state.brutto * 12;
  if (monat <= P.MIDI_G) {
    return { monat: round2(monat), lst: 0, soli: 0, ki: 0, sv: { kv: 0, pv: 0, rv: 0, av: 0 }, netto: round2(monat), isMinijob: true };
  }
  const lstJahr = lohnsteuerJahr(jahresbrutto, "IV", state.kinder, kvz, sachsen, state.rvPflichtig);
  const lst = round2((lstJahr * faktor) / 12);
  const fiktiv = lohnsteuerFiktivJahr(jahresbrutto, "IV", state.kinder, kvz, sachsen, state.rvPflichtig) * faktor;
  const soli = round2(soliJahr(fiktiv, "IV") / 12);
  const ki = state.kirche ? round2(kirchensteuerJahr(fiktiv, state.bundesland) / 12) : 0;
  const isMidijob = monat < P.MIDI_MAX;
  const sv = isMidijob ? midijobAN(monat, state.kinder, kvz, sachsen, state.rvPflichtig) : svMonat(monat, state.kinder, kvz, sachsen, state.rvPflichtig);
  const netto = round2(monat - lst - soli - ki - svSum(sv));
  return { monat: round2(monat), lst, soli, ki, sv, netto, isMinijob: false, isMidijob };
}

function vergleich(aBrutto, bBrutto, kinder, kircheA, kircheB, bundesland, kvz) {
  const base = { bundesland, kinder, kvz, rvPflichtig: true };
  const sA = Object.assign({}, base, { brutto: aBrutto, kirche: kircheA });
  const sB = Object.assign({}, base, { brutto: bBrutto, kirche: kircheB });
  // Monatliche Netto je Kombination (gleiche Engine wie Brutto-Netto-Rechner)
  const rIII_V = { a: berechnen(Object.assign({}, sA, { stkl: "III" })), b: berechnen(Object.assign({}, sB, { stkl: "V" })) };
  const rIV_IV = { a: berechnen(Object.assign({}, sA, { stkl: "IV" })), b: berechnen(Object.assign({}, sB, { stkl: "IV" })) };
  const rV_III = { a: berechnen(Object.assign({}, sA, { stkl: "V" })), b: berechnen(Object.assign({}, sB, { stkl: "III" })) };
  // Jahressteuer (Splitting) + Faktor
  const sachsen = bundesland === "Sachsen";
  const kv = kvz / 100;
  const zveA = zve(aBrutto * 12, "IV", kinder, kv, sachsen, true);
  const zveB = zve(bBrutto * 12, "IV", kinder, kv, sachsen, true);
  const js = jahressteuer(zveA, zveB, kinder);
  const lstIVJahr = lohnsteuerJahr(aBrutto * 12, "IV", kinder, kv, sachsen, true) + lohnsteuerJahr(bBrutto * 12, "IV", kinder, kv, sachsen, true);
  const beideVerdienen = aBrutto > 0 && bBrutto > 0;
  const f = faktorBerechnen(js.est, lstIVJahr, beideVerdienen);
  const rFaktor = { a: berechnenFaktor(Object.assign({}, sA, { stkl: "IV" }), f), b: berechnenFaktor(Object.assign({}, sB, { stkl: "IV" }), f) };
  const sum = r => round2((r.a.netto + r.b.netto));
  const lstJahr = r => round2((r.a.lst + r.b.lst) * 12);
  const erklaerung = r => round2(js.est - lstJahr(r)); // + Nachzahlung, - Erstattung
  return {
    nettoIVIV: sum(rIV_IV), nettoIIIV: sum(rIII_V), nettoFaktor: sum(rFaktor), nettoVIII: sum(rV_III),
    jahressteuer: js.est, kfbBesser: js.kfbBesser, faktor: f,
    erkIVIV: erklaerung(rIV_IV), erkIIIV: erklaerung(rIII_V), erkFaktor: erklaerung(rFaktor),
    nettoA_III: rIII_V.a.netto, nettoB_V: rIII_V.b.netto,
    nettoA_IV: rIV_IV.a.netto, nettoB_IV: rIV_IV.b.netto,
    nettoA_F: rFaktor.a.netto, nettoB_F: rFaktor.b.netto
  };
}

let fails = 0;
function check(name, got, want, tol) {
  const ok = Math.abs(got - want) <= tol;
  if (!ok) fails++;
  console.log((ok ? "PASS" : "FAIL") + " " + name + ": got " + got + ", want " + want + " (±" + tol + ")");
}

// 0. Engine-Treue: bekannte Zahlen des Brutto-Netto-Rechners selbst
const bn1 = berechnen({ zeitraum: "monat", brutto: 3500, stkl: "I", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3500 I netto", bn1.netto, 2333.25, 0.01);
const bn3 = berechnen({ zeitraum: "monat", brutto: 3500, stkl: "III", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3500 III netto", bn3.netto, 2628.58, 0.01);
const bn5 = berechnen({ zeitraum: "monat", brutto: 3500, stkl: "V", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3500 V netto", bn5.netto, 1959.42, 0.01);
const bn3000 = berechnen({ zeitraum: "monat", brutto: 3000, stkl: "I", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" });
check("BN 3000 I netto", bn3000.netto, 2054.42, 0.01);

// 1. 4000+2000 (lohnhelden): Y 7034, III/V +1036, Faktor 0,956, III/V +113/Monat
let v = vergleich(4000, 2000, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("4000/2000 Jahressteuer", v.jahressteuer, 7034, 1);
check("4000/2000 Faktor", v.faktor, 0.956, 0.001);
check("4000/2000 Nachzahlung III/V", v.erkIIIV, 1036, 2);
check("4000/2000 III/V minus IV/IV Monat", round2(v.nettoIIIV - v.nettoIVIV), 113, 2);

// 2. 4500+2000 (deutschrechner): IV/IV -498, III/V +1184, Faktor 0,943, Faktor +8
v = vergleich(4500, 2000, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("4500/2000 Faktor", v.faktor, 0.943, 0.001);
check("4500/2000 Erstattung IV/IV", v.erkIVIV, -498, 2);
check("4500/2000 Nachzahlung III/V", v.erkIIIV, 1184, 2);
check("4500/2000 Nachzahlung Faktor", v.erkFaktor, 8, 2);
check("4500/2000 III/V minus IV/IV Monat", round2(v.nettoIIIV - v.nettoIVIV), 140.16, 1);

// 3. 4500+2200 (fixrechner): Faktor 0,954, III/V +112, Nachz III/V ~923 (handverif.
// Y=8906, LSt III/V 7983,06 -> 922,94), Erstattung IV/IV ~-420 (Y 8906 - 9326)
v = vergleich(4500, 2200, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("4500/2200 Faktor", v.faktor, 0.954, 0.001);
check("4500/2200 III/V minus IV/IV Monat", round2(v.nettoIIIV - v.nettoIVIV), 112, 2);
check("4500/2200 Nachzahlung III/V", v.erkIIIV, 922.9, 2);
check("4500/2200 Erstattung IV/IV", v.erkIVIV, -420, 2);

// 4. 60000+35000/Jahr (calk24): Y 12344 (handverif. via Grundtabelle: halbes
// zvE 36662 -> Tarif 6172 x2), Faktor 0,972, IV/IV -345, III/V +306, Faktor +10
v = vergleich(5000, 35000 / 12, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("60k/35k Jahressteuer", v.jahressteuer, 12344, 1);
check("60k/35k Faktor", v.faktor, 0.972, 0.001);
check("60k/35k Erstattung IV/IV", v.erkIVIV, -345, 2);
check("60k/35k Nachzahlung III/V", v.erkIIIV, 306, 2);
check("60k/35k Nachzahlung Faktor", v.erkFaktor, 10, 2);

// 5. 3000+3000 (fixrechner): IV/IV 4108,84, III/V 4034,01, Erstattung -898
// (handverif.: Y 7034, LSt III/V 424+7508=7932 -> -898), Faktor 1
v = vergleich(3000, 3000, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("3000/3000 IV/IV netto", v.nettoIVIV, 4108.84, 0.05);
check("3000/3000 III/V netto", v.nettoIIIV, 4034.01, 0.05);
check("3000/3000 Erstattung III/V", v.erkIIIV, -898, 2);
check("3000/3000 Faktor", v.faktor, 1, 0.001);

// 6. 6000+0 (fixrechner): IV/IV 3641,57, III/V 4095,24, Nachzahlung III/V 0, Faktor 1
v = vergleich(6000, 0, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("6000/0 IV/IV netto", v.nettoIVIV, 3641.57, 0.05);
check("6000/0 III/V netto", v.nettoIIIV, 4095.24, 0.05);
check("6000/0 Nachzahlung III/V", v.erkIIIV, 0, 2);
check("6000/0 Faktor (ein Gehalt)", v.faktor, 1, 0.001);
check("6000/0 Faktor netto = IV/IV", v.nettoFaktor, v.nettoIVIV, 0.01);

// 7. 3600+2400 (fixrechner): IV/IV 4099,34, III/V 4135,76, Faktor 4109,01,
// Nachz +322,2 (handverif.: Y 7034, LSt III/V 1526+5185,78=6711,78 -> 322,22)
v = vergleich(3600, 2400, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("3600/2400 IV/IV netto", v.nettoIVIV, 4099.34, 0.05);
check("3600/2400 III/V netto", v.nettoIIIV, 4135.76, 0.1);
check("3600/2400 Faktor netto", v.nettoFaktor, 4109.01, 0.5);
check("3600/2400 Nachzahlung III/V", v.erkIIIV, 322.2, 2);

// 8. Faktor 1 = IV/IV exakt (gleicher Code-Pfad)
const sA = { brutto: 4200, stkl: "IV", kinder: 0, kvz: 2.9, kirche: false, rvPflichtig: true, bundesland: "Nordrhein-Westfalen" };
const iv = berechnen(Object.assign({}, sA, { zeitraum: "monat" }));
const f1 = berechnenFaktor(Object.assign({}, sA), 1);
check("Faktor 1 = IV netto", f1.netto, iv.netto, 0.001);
check("Faktor 1 = IV LSt", f1.lst, iv.lst, 0.001);

// 9. Kirchensteuer: Faktor bleibt 0,956 (LSt-Basis), Netto sinkt um KiSt
v = vergleich(4000, 2000, 0, true, true, "Bayern", 2.9);
check("4000/2000 Bayern KiSt Faktor", v.faktor, 0.956, 0.001);
const vOhne = vergleich(4000, 2000, 0, false, false, "Bayern", 2.9);
console.log("INFO 4000/2000 KiSt Bayern: netto IV/IV mit KiSt " + v.nettoIVIV + " vs ohne " + vOhne.nettoIVIV + " (Differenz = KiSt)");

// 10. Kinder: 4000+2000, 2 Kinder -> Y 7202 (PV-Satz sinkt mit Kindern:
// Vorsorgepauschale kleiner, zvE höher). Kindergeld besser (Ersparnis 5002 < 6216).
v = vergleich(4000, 2000, 2, false, false, "Nordrhein-Westfalen", 2.9);
check("4000/2000 2 Kinder Jahressteuer", v.jahressteuer, 7202, 1);
check("4000/2000 2 Kinder KFB nicht besser", v.kfbBesser, false, 0);
// Hohe Einkommen + 2 Kinder -> KFB besser
v = vergleich(8000, 4000, 2, false, false, "Nordrhein-Westfalen", 2.9);
check("8000/4000 2 Kinder KFB besser", v.kfbBesser, true, 0);
console.log("INFO 8000/4000 2 Kinder: Jahressteuer " + v.jahressteuer + ", Faktor " + v.faktor);

// 11. V/III ist fast immer schlechter (deutschrechner 4500/2000: 3973,67)
v = vergleich(4500, 2000, 0, false, false, "Nordrhein-Westfalen", 2.9);
check("4500/2000 V/III netto", v.nettoVIII, 3973.67, 1);

console.log("\nHINWEIS zu den Konkurrenz-Abweichungen bei der Steuererklärung:");
console.log("fixrechner.de liegt bei der Nachzahlung/Erstattung systematisch ~10 € höher");
console.log("(z. B. 3000/3000: -888 statt -898; 3600/2400: +333 statt +322). Ihre");
console.log("Monatsnetto stimmen mit dem PAP auf den Cent — nur ihre Jahressteuer-Methode");
console.log("ist nicht offengelegt (sie nennen 'tatsächliche Beiträge', was rechnerisch in");
console.log("die andere Richtung zeigen würde). calk24.de liegt bei 60k/35k um 174 € höher");
console.log("(Y 12518 statt 12344) — ebenfalls nicht aus dem PAP ableitbar. Unsere");
console.log("Jahressteuer folgt dem PAP (gleiche Engine wie der Brutto-Netto-Rechner,");
console.log("215-fach gegen die BMF-Tabelle geprüft) und wurde hier von Hand nachgerechnet.");
console.log(fails === 0 ? "\nALL CHECKS PASSED" : "\n" + fails + " CHECK(S) FAILED");
process.exit(fails === 0 ? 0 : 1);
