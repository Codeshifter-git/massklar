// maßklar - Maßstabsrechner.
// live auto-calc, friendly field states, example autofill, saved inputs.
// Vanilla JS only. No framework, no tracking.
const unitInMeters = { mm: 0.001, cm: 0.01, m: 1, km: 1000, in: 0.0254, ft: 0.3048, yd: 0.9144, mi: 1609.344, nmi: 1852 };
const STORAGE_KEY = "massklar_v1_3-zu-1";

const form = document.querySelector("#scale-form");
const segmented = document.querySelector("#target-segmented");
const segButtons = [...document.querySelectorAll("#target-segmented button")];
const drawingInput = document.querySelector("#drawing-length");
const drawingUnit = document.querySelector("#drawing-unit");
const realInput = document.querySelector("#real-length");
const realUnit = document.querySelector("#real-unit");
const scaleInput = document.querySelector("#scale-denominator");
const errorMessage = document.querySelector("#form-error");
const resultValue = document.querySelector("#result-value");
const resultContext = document.querySelector("#result-context");
const resultAlso = document.querySelector("#result-also");
const resultFormula = document.querySelector("#result-formula");
const resultPanel = document.querySelector("#result-panel");
const calculateButton = document.querySelector(".calculate-button");
const copyButton = document.querySelector("#copy-button");
// Display rounding only (2026-12-21): 6,67 cm, not 6,6666667 cm.
// Math underneath keeps full precision; only the shown text is rounded.
const formatSmall = new Intl.NumberFormat("de-DE", { maximumSignificantDigits: 3 });
const formatByDigits = {
  0: new Intl.NumberFormat("de-DE", { maximumFractionDigits: 0 }),
  1: new Intl.NumberFormat("de-DE", { maximumFractionDigits: 1 }),
  2: new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 }),
  3: new Intl.NumberFormat("de-DE", { maximumFractionDigits: 3 }),
  5: new Intl.NumberFormat("de-DE", { maximumFractionDigits: 5 }),
};
const LENGTH_DIGITS = { mm: 1, cm: 2, m: 2, km: 3, in: 2, ft: 2, yd: 2, mi: 3, nmi: 3 };
const AREA_DIGITS = { "cm2": 2, "m2": 2, "km2": 5, "in2": 2, "ft2": 2 };
// Deutsche Zahl: "25.000" = 25000 (Tausenderpunkt), "2,5" = 2.5.
function parseGermanNumber(text) {
  const raw = String(text == null ? "" : text).trim().replace(/\s/g, "").replace(/\u2212/g, "-");
  if (raw === "") return NaN;
  if (raw.indexOf(",") !== -1) return Number(raw.replace(/\./g, "").replace(",", "."));
  if (/^-?\d{1,3}(\.\d{3})+$/.test(raw)) return Number(raw.replace(/\./g, ""));
  return Number(raw);
}


let target = "real";
let lastSubmitAt = 0;
let lastValue = "";

function format(value, digits) {
  const d = digits == null ? 2 : digits;
  // Tiny values must not round to "0": below 0,01 keep 3 significant digits.
  if (value !== 0 && Math.abs(value) < 0.01) return formatSmall.format(value);
  return formatByDigits[d].format(value);
}
// Field write-back keeps 8 significant digits for precision, but in German
// notation: "1,234" must not come back as "1.234" (= 1234 when re-parsed).
function fieldValue(x) { return String(Number(x.toPrecision(8))).replace(".", ","); }
// Default result unit by scale: small scales (1:1) read best in cm,
// model scales in m, map scales in km. Only the fresh-load default;
// a saved state, a URL param or the user's own pick always wins.
function defaultRealUnitForScale(scale) {
  if (Number.isFinite(scale) && scale >= 25000) return "km";
  if (Number.isFinite(scale) && scale >= 100) return "m";
  return "cm";
}
function formatLength(meters, preferredUnit) {
  return `${format(meters / unitInMeters[preferredUnit], LENGTH_DIGITS[preferredUnit])} ${preferredUnit}`;
}
function formatScale(drawingMeters, realMeters) {
  const ratio = drawingMeters / realMeters;
  return ratio <= 1 ? `1 : ${format(1 / ratio)}` : `${format(ratio)} : 1`;
}
// Enlargement (N:1) display: a denominator below 1 is shown as "2 : 1",
// not as "1 : 0,5".
function formatScaleLabel(denominator) {
  return denominator >= 1 ? `1:${format(denominator)}` : `${format(1 / denominator)}:1`;
}
// Result in every unit at once:
// "Das sind auch: 1.000.000 mm · 100.000 cm · 1.000 m".
// Same-system units only: metric results list metric units, imperial
// results list imperial units - otherwise the line gets too long.
const METRIC_UNITS = ["mm", "cm", "m", "km"];
const IMPERIAL_UNITS = ["in", "ft", "yd", "mi", "nmi"];
function alsoInOtherUnits(meters, shownUnit) {
  const system = IMPERIAL_UNITS.includes(shownUnit) ? IMPERIAL_UNITS : METRIC_UNITS;
  return system
    .filter((unit) => unit !== shownUnit)
    .map((unit) => formatLength(meters, unit))
    .join(" · ");
}

// Friendly errors (no raw error text) + per-field state.
const FIELD_LABELS = {
  drawing: "Die Länge auf der Zeichnung",
  real: "Die Länge in echt",
  scale: "Der Maßstab",
};
function friendlyError(key) {
  return `${FIELD_LABELS[key]}: Bitte eine Zahl größer als 0 eintippen.`;
}
function markField(fieldId, state) {
  const field = document.querySelector(`#${fieldId}`);
  if (!field) return;
  field.classList.toggle("is-valid", state === "valid");
  field.classList.toggle("is-invalid", state === "invalid");
}
function clearFieldStates() {
  for (const id of ["drawing-field", "real-field", "scale-field"]) markField(id, "");
}
function fail(message, badKey) {
  if (errorMessage) {
    errorMessage.textContent = message;
    errorMessage.hidden = false;
  }
  if (resultPanel) resultPanel.hidden = true;
  clearFieldStates();
  if (badKey === "drawing") markField("drawing-field", "invalid");
  if (badKey === "real") markField("real-field", "invalid");
  if (badKey === "scale") markField("scale-field", "invalid");
}
function readPositive(input, key) {
  const value = parseGermanNumber(input.value);
  if (!input.value.trim() || !Number.isFinite(value) || value <= 0) {
    const err = new Error(friendlyError(key));
    err.fieldKey = key;
    throw err;
  }
  return value;
}

function setTarget(next, { save = true } = {}) {
  target = next;
  const index = ["real", "drawing", "scale"].indexOf(next);
  if (segmented) segmented.dataset.active = String(index);
  segButtons.forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.target === next)));
  const disabledField = next === "real" ? "real-field" : next === "drawing" ? "drawing-field" : "scale-field";
  for (const id of ["drawing-field", "real-field", "scale-field"]) {
    const field = document.querySelector(`#${id}`);
    const disabled = id === disabledField;
    field?.querySelectorAll("input").forEach((input) => {
      input.disabled = disabled;
      input.required = !disabled;
    });
  }
  if (calculateButton) calculateButton.textContent = ` ${next === "scale" ? "Maßstab" : next === "drawing" ? "Länge auf der Zeichnung" : "Echte Länge"} berechnen `;
  const arrow = document.createElement("span");
  arrow.setAttribute("aria-hidden", "true");
  arrow.innerHTML = '<svg class="ui-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 L17 7 M9 7 H17 V15"/></svg>';
  calculateButton?.append(arrow);
  if (errorMessage) errorMessage.hidden = true;
  if (save) saveState();
}

function saveState() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      target,
      drawing: drawingInput.value, drawingUnit: drawingUnit.value,
      real: realInput.value, realUnit: realUnit.value,
      scale: scaleInput.value,
    }));
  } catch { /* private mode - the calculator still works, it just forgets */ }
}
function updateShareURL() {
  try {
    const params = new URLSearchParams({
      t: target,
      z: drawingInput.value, e: drawingUnit.value,
      r: realInput.value, u: realUnit.value,
      m: scaleInput.value,
    });
    // Keep ?lang= : this runs before lang.js init reads it, so dropping
    // it here would silently cancel an English link (?lang=en&t=...).
    const lang = new URLSearchParams(location.search).get("lang");
    if (lang === "en" || lang === "de") params.set("lang", lang);
    history.replaceState(null, "", `${location.pathname}?${params}`);
  } catch { /* ignore */ }
}
function loadFromURL() {
  try {
    const p = new URLSearchParams(location.search);
    if (!p.has("m") && !p.has("z") && !p.has("r")) return false;
    if (p.get("t") && ["real", "drawing", "scale"].includes(p.get("t"))) target = p.get("t");
    if (p.get("z") !== null) drawingInput.value = p.get("z");
    if (p.get("e") && unitInMeters[p.get("e")] !== undefined) drawingUnit.value = p.get("e");
    if (p.get("r") !== null) realInput.value = p.get("r");
    if (p.get("u") && unitInMeters[p.get("u")] !== undefined) realUnit.value = p.get("u");
    if (p.get("m") !== null) scaleInput.value = p.get("m");
    setTarget(target, { save: false });
    return true;
  } catch { return false; }
}
function loadState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return false;
    const s = JSON.parse(raw);
    if (!s || !["real", "drawing", "scale"].includes(s.target)) return false;
    drawingInput.value = s.drawing ?? "4";
    drawingUnit.value = s.drawingUnit ?? "cm";
    realInput.value = s.real ?? "";
    realUnit.value = s.realUnit ?? defaultRealUnitForScale(parseGermanNumber(s.scale ?? "25000"));
    scaleInput.value = s.scale ?? "0.3333333333333333";
    setTarget(s.target, { save: false });
    return true;
  } catch { return false; }
}

function calculate(event, silent = false) {
  if (event) event.preventDefault();
  if (errorMessage) errorMessage.hidden = true;
  try {
    const drawingMeters = target === "drawing" ? null : readPositive(drawingInput, "drawing");
    const realMeters = target === "real" ? null : readPositive(realInput, "real");
    const scaleDenominator = target === "scale" ? null : readPositive(scaleInput, "scale");
    let value, context, formula, alsoMeters, alsoUnit;

    if (target === "real") {
      const drawing = drawingMeters * unitInMeters[drawingUnit.value];
      const real = drawing * scaleDenominator;
      if (!Number.isFinite(real)) throw new Error("Das Ergebnis ist zu groß. Schau dir deine Zahlen noch einmal an.");
      value = formatLength(real, realUnit.value);
      context = `${format(drawingMeters)} ${drawingUnit.value} auf der Zeichnung sind bei ${formatScaleLabel(scaleDenominator)} in echt ${value} lang.`;
      // v1 app-2.js fix: formula result in the drawing unit, not metres.
      formula = `${format(drawingMeters)} ${drawingUnit.value} × ${format(scaleDenominator)} = ${formatLength(real, drawingUnit.value)}`;
      alsoMeters = real; alsoUnit = realUnit.value;
      // Auf 8 signifikante Stellen runden: sonst zeigen die Felder
      // Fließkomma-Artefakte wie 13.333333333333332 (3:1, 4 cm Zeichnung).
      realInput.value = fieldValue((real / unitInMeters[realUnit.value]));
    } else if (target === "drawing") {
      const real = realMeters * unitInMeters[realUnit.value];
      const drawing = real / scaleDenominator;
      if (!Number.isFinite(drawing)) throw new Error("Das Ergebnis ist zu groß. Schau dir deine Zahlen noch einmal an.");
      value = formatLength(drawing, drawingUnit.value);
      context = `${format(realMeters)} ${realUnit.value} in echt sind bei ${formatScaleLabel(scaleDenominator)} auf der Zeichnung ${value} lang.`;
      formula = `${format(realMeters)} ${realUnit.value} ÷ ${format(scaleDenominator)} = ${formatLength(drawing, drawingUnit.value)}`;
      alsoMeters = drawing; alsoUnit = drawingUnit.value;
      drawingInput.value = fieldValue((drawing / unitInMeters[drawingUnit.value]));
    } else {
      const drawing = drawingMeters * unitInMeters[drawingUnit.value];
      const real = realMeters * unitInMeters[realUnit.value];
      if (!Number.isFinite(real / drawing)) throw new Error("Das Ergebnis ist zu groß. Schau dir deine Zahlen noch einmal an.");
      const ratio = formatScale(drawing, real);
      value = ratio;
      context = `${format(drawingMeters)} ${drawingUnit.value} auf der Zeichnung sind in echt ${format(realMeters)} ${realUnit.value} lang.`;
      formula = `${formatLength(drawing, "m")} : ${formatLength(real, "m")} = ${ratio}`;
      scaleInput.value = fieldValue((real / drawing));
    }

    if (resultValue) resultValue.textContent = value;
    if (resultContext) resultContext.textContent = context;
    if (resultFormula) resultFormula.textContent = formula;
    if (alsoMeters !== undefined) {
      if (resultAlso) resultAlso.textContent = `Das sind auch: ${alsoInOtherUnits(alsoMeters, alsoUnit)}`;
      if (resultAlso) resultAlso.hidden = false;
    } else {
      if (resultAlso) resultAlso.hidden = true;
    }
    if (resultPanel) resultPanel.hidden = false;
    if (copyButton) copyButton.disabled = false;
    clearFieldStates();
    if (target !== "real") markField("real-field", "valid");
    if (target !== "drawing") markField("drawing-field", "valid");
    if (target !== "scale") markField("scale-field", "valid");
    // Subtle flash on change so a live update is visible, not silent.
    if (value !== lastValue) {
      resultPanel?.classList.remove("flash");
      void resultPanel?.offsetWidth;
      resultPanel?.classList.add("flash");
      lastValue = value;
    }
    saveState();
    updateShareURL();
    renderLengthTable();
  } catch (error) {
    // Silent while typing: clearing a field mid-typing (e.g. "4" -> "12")
    // must not flash the error or hide the last good result. The error
    // only shows on submit (button / Enter).
    if (silent) {
      if (errorMessage) errorMessage.hidden = true;
      if (copyButton) copyButton.disabled = true;
      return;
    }
    fail(error.message, error.fieldKey);
  }
}

function resetCalculator() {
  try { localStorage.removeItem(STORAGE_KEY); } catch { /* ignore */ }
  drawingInput.value = "4";
  drawingUnit.value = "cm";
  realInput.value = "";
  realUnit.value = "km";
  scaleInput.value = "0.3333333333333333";
  setTarget("real", { save: false });
  calculate();
}

// Live auto-calc. The button stays
// as an explicit confirmation for keyboard / screen-reader users.
form?.addEventListener("submit", (event) => {
  // A double tap must not submit twice.
  const now = Date.now();
  if (now - lastSubmitAt < 250) { event.preventDefault(); return; }
  lastSubmitAt = now;
  calculate(event);
});
for (const el of [drawingInput, drawingUnit, realInput, realUnit, scaleInput].filter(Boolean)) {
  el.addEventListener("input", () => calculate(null, true));
  el.addEventListener("change", () => calculate(null, true));
}
// Keep the focused field visible above the mobile keyboard.
for (const el of [drawingInput, realInput, scaleInput].filter(Boolean)) {
  el.addEventListener("focus", () => el.scrollIntoView({ block: "nearest", behavior: "smooth" }));
}
segButtons.forEach((button) => {
  button.addEventListener("click", () => {
    setTarget(button.dataset.target);
    calculate();
  });
});
// Example cards autofill the calculator and jump to it.
document.querySelectorAll(".example-card").forEach((card) => {
  card.addEventListener("click", () => {
    setTarget("real", { save: false });
    drawingInput.value = card.dataset.drawing;
    drawingUnit.value = card.dataset.drawingUnit;
    scaleInput.value = card.dataset.scale;
    realUnit.value = card.dataset.realUnit;
    realInput.value = "";
    calculate();
    document.querySelector("#rechner")?.scrollIntoView({ behavior: "smooth" });
  });
});
// Table rows fill the calculator with that scale (1 cm, real unit per row).
document.querySelectorAll(".scale-row").forEach((row) => {
  row.addEventListener("click", () => {
    setTarget("real", { save: false });
    drawingInput.value = "1";
    drawingUnit.value = "cm";
    scaleInput.value = row.dataset.scale;
    realUnit.value = row.dataset.realUnit;
    realInput.value = "";
    calculate();
    document.querySelector("#rechner")?.scrollIntoView({ behavior: "smooth" });
  });
});
// Preset chips above the form: one tap sets a common scale.
document.querySelectorAll(".preset-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    setTarget("real", { save: false });
    scaleInput.value = chip.dataset.scale;
    realInput.value = "";
    calculate();
  });
});
// Length table: for the current scale, the common map lengths in real life.
// Re-renders whenever the scale changes (live, like the calculator itself).
const LENGTH_CM = [0.1, 0.2, 0.3, 0.4, 0.5, 0.7, 1, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10, 12, 14, 15, 16, 18, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, 100];
const lengthTableScale = document.querySelector("#length-table-scale");
const lengthBodies = [...document.querySelectorAll(".length-table tbody")];
function formatRealLength(realCm) {
  if (realCm < 1) return `${format(realCm * 10)} mm`;
  if (realCm >= 100000) return `${format(realCm / 100000)} km`;
  if (realCm >= 100) return `${format(realCm / 100)} m`;
  return `${format(realCm)} cm`;
}
function renderLengthTable() {
  if (!lengthTableScale) return;
  const scale = parseGermanNumber(scaleInput.value);
  if (!Number.isFinite(scale) || scale <= 0) return; // keep the last good table
  lengthTableScale.textContent = formatScaleLabel(scale);
  lengthBodies.forEach((tbody, i) => {
    const rows = LENGTH_CM.slice(i * 12, i * 12 + 12);
    tbody.innerHTML = rows.map((cm) =>
      `<tr class="length-row" data-cm="${cm}"><th scope="row">${format(cm)} cm</th><td>${formatRealLength(cm * scale)}</td></tr>`
    ).join("");
  });
  // Click a row: that map length, in reality, at the current scale.
  document.querySelectorAll(".length-row").forEach((row) => {
    row.addEventListener("click", () => {
      setTarget("real", { save: false });
      drawingInput.value = row.dataset.cm;
      drawingUnit.value = "cm";
      realInput.value = "";
      calculate();
      document.querySelector("#rechner")?.scrollIntoView({ behavior: "smooth" });
    });
  });
}
// Two-scale compare: same real length, different map.
// Length B = Length A × (scale A ÷ scale B).
const compareLength = document.querySelector("#compare-length");
const compareUnit = document.querySelector("#compare-unit");
const compareScaleA = document.querySelector("#compare-scale-a");
const compareScaleB = document.querySelector("#compare-scale-b");
const compareError = document.querySelector("#compare-error");
const comparePanel = document.querySelector("#compare-result-panel");
const compareValue = document.querySelector("#compare-result-value");
const compareContext = document.querySelector("#compare-result-context");
const compareFormula = document.querySelector("#compare-result-formula");
function compareScales(silent = false) {
  if (!compareLength || !compareError || !comparePanel) return;
  compareError.hidden = true;
  const length = parseGermanNumber(compareLength.value);
  const scaleA = parseGermanNumber(compareScaleA.value);
  const scaleB = parseGermanNumber(compareScaleB.value);
  if (!compareLength.value.trim() || !Number.isFinite(length) || length <= 0
    || !compareScaleA.value.trim() || !Number.isFinite(scaleA) || scaleA <= 0
    || !compareScaleB.value.trim() || !Number.isFinite(scaleB) || scaleB <= 0) {
    // Same as the main calculator: no error flash while typing.
    if (silent) { compareError.hidden = true; comparePanel.hidden = true; return; }
    compareError.textContent = "Bitte überall eine Zahl größer als 0 eintippen.";
    compareError.hidden = false;
    comparePanel.hidden = true;
    return;
  }
  const result = length * (scaleA / scaleB);
  const unit = compareUnit.value;
  const resultText = `${format(result)} ${unit}`;
  compareValue.textContent = resultText;
  compareContext.textContent = `${format(length)} ${unit} auf der Karte mit ${formatScaleLabel(scaleA)} sind auf der Karte mit ${formatScaleLabel(scaleB)} ${resultText} lang.`;
  compareFormula.textContent = `${format(length)} ${unit} × (${format(scaleA)} ÷ ${format(scaleB)}) = ${resultText}`;
  comparePanel.hidden = false;
}
for (const el of [compareLength, compareUnit, compareScaleA, compareScaleB].filter(Boolean)) {
  el.addEventListener("input", () => compareScales(true));
  el.addEventListener("change", () => compareScales(true));
}
document.querySelector("#compare-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  compareScales();
});
compareScales();
document.querySelector("#reset-button")?.addEventListener("click", resetCalculator);
copyButton?.addEventListener("click", async (event) => {
  try {
    await navigator.clipboard.writeText(`${resultValue.textContent} - ${resultContext.textContent}`);
    // Fill-then-confirm: button fills green, then restores.
    copyButton.classList.add("copied");
    copyButton.innerHTML = 'Kopiert <svg class="ui-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12.5 L9.5 18 L20 6"/></svg>';
    window.setTimeout(() => {
      copyButton.classList.remove("copied");
      copyButton.innerHTML = 'Ergebnis kopieren <svg class="ui-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 9 H20 V20 H9 Z M5 15 H4 V4 H15 V5"/></svg>';
    }, 1600);
  } catch {
    if (errorMessage) {
      errorMessage.textContent = "Kopieren geht in diesem Browser leider nicht. Markiere das Ergebnis und kopiere es selbst.";
      errorMessage.hidden = false;
    }
  }
});
// Flächen-Rechner: Plan-Fläche × Maßstabszahl² = echte Fläche.
const areaInM2 = { cm2: 0.0001, m2: 1, km2: 1000000, in2: 0.00064516, ft2: 0.09290304 };
const areaLabels = { cm2: "cm²", m2: "m²", km2: "km²", in2: "in²", ft2: "ft²" };
const areaPlan = document.querySelector("#area-plan");
const areaPlanUnit = document.querySelector("#area-plan-unit");
const areaScale = document.querySelector("#area-scale");
const areaReal = document.querySelector("#area-real");
const areaRealUnit = document.querySelector("#area-real-unit");
const areaError = document.querySelector("#area-error");
const areaPanel = document.querySelector("#area-result-panel");
const areaValue = document.querySelector("#area-result-value");
const areaContext = document.querySelector("#area-result-context");
const areaFormula = document.querySelector("#area-result-formula");
function formatArea(m2, unit) {
  return `${format(m2 / areaInM2[unit], AREA_DIGITS[unit])} ${areaLabels[unit]}`;
}
function calculateArea(silent = false) {
  if (!areaPlan || !areaScale || !areaError || !areaPanel) return;
  areaError.hidden = true;
  const plan = parseGermanNumber(areaPlan.value);
  const scale = parseGermanNumber(areaScale.value);
  if (!areaPlan.value.trim() || !Number.isFinite(plan) || plan <= 0
    || !areaScale.value.trim() || !Number.isFinite(scale) || scale <= 0) {
    if (silent) { areaError.hidden = true; areaPanel.hidden = true; return; }
    areaError.textContent = "Bitte überall eine Zahl größer als 0 eintippen.";
    areaError.hidden = false;
    areaPanel.hidden = true;
    return;
  }
  const planM2 = plan * areaInM2[areaPlanUnit.value];
  const realM2 = planM2 * scale * scale;
  if (!Number.isFinite(realM2)) {
    areaError.textContent = "Das Ergebnis ist zu groß. Schau dir deine Zahlen noch einmal an.";
    areaError.hidden = false;
    areaPanel.hidden = true;
    return;
  }
  areaValue.textContent = formatArea(realM2, areaRealUnit.value);
  areaContext.textContent = `${format(plan)} ${areaLabels[areaPlanUnit.value]} auf der Zeichnung sind bei ${formatScaleLabel(scale)} in echt ${formatArea(realM2, areaRealUnit.value)} groß.`;
  areaFormula.textContent = `${format(plan)} ${areaLabels[areaPlanUnit.value]} × ${format(scale)}² = ${formatArea(realM2, areaPlanUnit.value)} = ${formatArea(realM2, areaRealUnit.value)}`;
  // Auf 8 signifikante Stellen runden: sonst zeigt das Feld
  // Fließkomma-Artefakte wie 12.000000000000002 (12 cm² bei 1:100).
  areaReal.value = fieldValue((realM2 / areaInM2[areaRealUnit.value]));
  areaPanel.hidden = false;
}
for (const el of [areaPlan, areaPlanUnit, areaScale, areaRealUnit].filter(Boolean)) {
  el.addEventListener("input", () => calculateArea(true));
  el.addEventListener("change", () => calculateArea(true));
}
document.querySelector("#area-form")?.addEventListener("submit", (event) => {
  event.preventDefault();
  calculateArea();
});
calculateArea();

// Bildschirm-Lineal: kalibrieren, dann zeigt das Lineal echte Zentimeter.
const RULER_KEY = "massklar_ruler_v1";
const RULER_DEFAULT = 378; // 37,8 px pro cm = 96 dpi
const rulerSlider = document.querySelector("#ruler-slider");
const rulerCalLine = document.querySelector("#ruler-cal-line");
const rulerTicks = document.querySelector("#ruler-ticks");
const rulerNote = document.querySelector("#ruler-note");
const rulerReset = document.querySelector("#ruler-reset");
function renderRuler(pxPer10cm) {
  if (!rulerCalLine || !rulerNote || !rulerTicks) return;
  const pxPerCm = pxPer10cm / 10;
  rulerCalLine.style.width = `${pxPer10cm}px`;
  rulerNote.textContent = `Kalibriert: 1 cm sind ${format(pxPerCm)} Pixel auf deinem Bildschirm.`;
  rulerTicks.style.width = `${15 * pxPerCm}px`;
  rulerTicks.innerHTML = "";
  for (let i = 0; i <= 15; i++) {
    const tick = document.createElement("span");
    tick.className = "ruler-tick";
    tick.style.left = `${i * pxPerCm}px`;
    tick.innerHTML = `<span${i === 0 ? ' style="left:0"' : ''}>${i}</span>`;
    rulerTicks.appendChild(tick);
  }
  try { localStorage.setItem(RULER_KEY, String(pxPer10cm)); } catch { /* ignore */ }
}
function loadRuler() {
  let value = RULER_DEFAULT;
  try {
    const raw = localStorage.getItem(RULER_KEY);
    if (raw !== null) {
      const n = Number(raw);
      if (Number.isFinite(n) && n >= 200 && n <= 600) value = n;
    }
  } catch { /* ignore */ }
  rulerSlider.value = String(value);
  renderRuler(value);
}
rulerSlider?.addEventListener("input", () => renderRuler(Number(rulerSlider.value)));
rulerReset?.addEventListener("click", () => {
  rulerSlider.value = String(RULER_DEFAULT);
  renderRuler(RULER_DEFAULT);
});
if (rulerSlider) loadRuler();

// Link teilen: kopiert die Adresse mit den eingetippten Werten.
const shareButton = document.querySelector("#share-button");
shareButton?.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(location.href);
    shareButton.classList.add("copied");
    shareButton.innerHTML = 'Link kopiert <svg class="ui-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12.5 L9.5 18 L20 6"/></svg>';
    window.setTimeout(() => {
      shareButton.classList.remove("copied");
      shareButton.innerHTML = 'Link teilen <svg class="ui-icon" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 L17 7 M9 7 H17 V15"/></svg>';
    }, 1600);
  } catch {
    if (errorMessage) {
      errorMessage.textContent = "Kopieren geht in diesem Browser leider nicht. Kopiere die Adresse oben aus der Adressleiste.";
      errorMessage.hidden = false;
    }
  }
});
document.querySelector("#print-button")?.addEventListener("click", () => window.print());
const currentYear = document.querySelector("#current-year");
if (currentYear) currentYear.textContent = new Date().getFullYear();
if (!loadFromURL() && !loadState()) {
  setTarget("real", { save: false });
  // Fresh visitor: default the result unit to the scale, so 1:1 shows cm
  // (not 0,00004 km) and 1:25000 still shows km.
  realUnit.value = defaultRealUnitForScale(parseGermanNumber(scaleInput.value));
}
calculate();

// Scale-links carousel: prev/next buttons scroll the chip track by one page.
// No library, no autoplay. Buttons disable themselves at each end.
document.querySelectorAll(".scale-carousel").forEach((carousel) => {
  const track = carousel.querySelector(".scale-carousel-track");
  const prev = carousel.querySelector(".scale-carousel-prev");
  const next = carousel.querySelector(".scale-carousel-next");
  if (!track || !prev || !next) return;
  const step = () => Math.max(track.clientWidth * 0.8, 200);
  const update = () => {
    prev.disabled = track.scrollLeft <= 0;
    next.disabled = track.scrollLeft + track.clientWidth >= track.scrollWidth - 1;
  };
  prev.addEventListener("click", () => track.scrollBy({ left: -step(), behavior: "smooth" }));
  next.addEventListener("click", () => track.scrollBy({ left: step(), behavior: "smooth" }));
  track.addEventListener("scroll", update, { passive: true });
  update();
});
