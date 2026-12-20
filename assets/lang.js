/* maßklar language toggle: En | De.
   German is the source language of every page. English uses a full
   exact-match dictionary (assets/lang-en.json, lazy-loaded only when
   English is chosen) covering every text string on every page:
   body text, attributes, title, meta description and JSON-LD.
   Calculator result sentences with numbers are handled by patterns.
   Choice persists in localStorage; ?lang=en / ?lang=de also works. */
(function () {
  "use strict";
  var KEY = "massklar-lang";
  var DICT = null;
  var dictPromise = null;
  var originals = new WeakMap();
  var current = "de";
  var observer = null;

  var MONTHS = { Januar: "January", Februar: "February", "März": "March", April: "April", Mai: "May", Juni: "June", Juli: "July", August: "August", September: "September", Oktober: "October", November: "November", Dezember: "December" };
  var WEEKDAYS = { Montag: "Monday", Dienstag: "Tuesday", Mittwoch: "Wednesday", Donnerstag: "Thursday", Freitag: "Friday", Samstag: "Saturday", Sonntag: "Sunday" };

  /* Dynamic calculator sentences (numbers/units vary). */
  var PATTERNS = [
    [/^(.+?) auf der Karte sind bei (.+?) in echt (.+?) lang\.$/, "$1 on the map is $3 for real at $2."],
    [/^(.+?) auf dem Plan sind bei (.+?) in echt (.+?) lang\.$/, "$1 on the plan is $3 for real at $2."],
    [/^(.+?) auf der Zeichnung sind bei (.+?) in echt (.+?) lang\.$/, "$1 on the drawing is $3 for real at $2."],
    [/^(.+?) im Modell sind bei (.+?) in echt (.+?) lang\.$/, "$1 in the model is $3 for real at $2."],
    [/^(.+?) in echt sind bei (.+?) auf dem Plan (.+?) lang\.$/, "$1 for real is $3 on the plan at $2."],
    [/^(.+?) in echt sind bei (.+?) auf der Zeichnung (.+?) lang\.$/, "$1 for real is $3 on the drawing at $2."],
    [/^(.+?) in echt sind bei (.+?) im Modell (.+?) lang\.$/, "$1 for real is $3 in the model at $2."],
    [/^(.+?) auf dem Plan sind in echt (.+?) lang\.$/, "$1 on the plan is $2 for real."],
    [/^(.+?) auf der Karte sind in echt (.+?) lang\.$/, "$1 on the map is $2 for real."],
    [/^(.+?) auf der Zeichnung sind in echt (.+?) lang\.$/, "$1 on the drawing is $2 for real."],
    [/^(.+?) im Modell sind in echt (.+?) lang\.$/, "$1 in the model is $2 for real."],
    [/^(.+?) auf der Karte mit (.+?) sind auf der Karte mit (.+?) (.+?) lang\.$/, "$1 on the map at $2 is $4 on the map at $3."],
    [/^(.+?) auf dem Plan mit (.+?) sind im Maßstab (.+?) (.+?) lang\.$/, "$1 on the plan at $2 is $4 at scale $3."],
    [/^(.+?) auf dem Plan sind bei (.+?) in echt (.+?) groß\.$/, "$1 on the plan is $3 for real at $2."],
    [/^(.+?) auf der Karte sind bei (.+?) in echt (.+?) groß\.$/, "$1 on the map is $3 for real at $2."],
    [/^(.+?) auf der Zeichnung sind bei (.+?) in echt (.+?) groß\.$/, "$1 on the drawing is $3 for real at $2."],
    [/^(.+?) im Modell sind bei (.+?) in echt (.+?) groß\.$/, "$1 in the model is $3 for real at $2."],
    [/^Das sind auch: (.+)$/, "That is also: $1"],
    [/^Kalibriert: 1 cm sind (.+?) Pixel auf deinem Bildschirm\.$/, "Calibrated: 1 cm is $1 pixels on your screen."],
    [/^(.+?): Bitte eine Zahl größer als 0 eintippen\.$/, "$1: please type a number greater than 0."],
    [/^Bei (.+?): Flächen ×(.+?)², Volumen und Gewicht ×(.+?)³\.$/, "At $1: areas ×$2², volume and weight ×$3³."],
    [/^(.+?) Knoten in echt sind bei 1:(.+?) im Modell (.+?)\.$/, "$1 knots for real is $3 in the model at 1:$2."],
    [/^Du bist am (.+?) geboren und bist am (.+?) (\d+) (Jahr|Jahre) alt\.$/, function (m, a, b, n) { return "You were born on " + dateEn(a) + " and on " + dateEn(b) + " you are " + n + (n === "1" ? " year" : " years") + " old."; }],
    [/^Nächster Geburtstag in (\d+) (Tag|Tagen), am (.+)$/, function (m, n, u, d) { return "Next birthday in " + n + (n === "1" ? " day" : " days") + ", on " + dateEn(d); }],
    [/^Insgesamt: (.+?) Tage · (.+?) Wochen$/, "Total: $1 days · $2 weeks"],
    [/^(\d+) (Jahr|Jahre), (\d+) (Monat|Monate), (\d+) (Tag|Tage)$/, function (m, y, yu, mo, mou, d) { return y + (y === "1" ? " year, " : " years, ") + mo + (mo === "1" ? " month, " : " months, ") + d + (d === "1" ? " day" : " days"); }],
    [/^(.*) · Sternzeichen: (.+)$/, "$1 · Star sign: $2"],
    [/^Aktualisiert: (\d+)\. (\S+) (\d+)$/, function (m, d, mon, y) { return "Updated: " + d + " " + (MONTHS[mon] || mon) + " " + y; }],
    [/^Veröffentlicht am (\d+)\. (\S+) (\d+)$/, function (m, d, mon, y) { return "Published on " + d + " " + (MONTHS[mon] || mon) + " " + y; }],
    [/^Aktualisiert am (\d+)\. (\S+) (\d+)$/, function (m, d, mon, y) { return "Updated on " + d + " " + (MONTHS[mon] || mon) + " " + y; }],
    [/^Maßstab (\S+)$/, "Scale $1"],
    [/^Stand: (.+)$/, function (m, d) { return "As of: " + dateEn(d); }],
    /* Tool result sentences */
    [/^Bei (.+?) cm und (.+?) kg ist dein BMI (.+?) - (.+)\.$/, function (m, h, w, bmi, cat) {
      var cats = { "Untergewicht": "underweight", "Normalgewicht": "normal weight", "Übergewicht": "overweight", "Adipositas": "obesity", "Starkes Untergewicht": "severe underweight" };
      return "At " + h + " cm and " + w + " kg, your BMI is " + bmi + " - " + (cats[cat] || cat) + ".";
    }],
    [/^Normalgewicht: (.+?) kg · Idealgewicht: (.+?) kg$/, "Normal weight: $1 kg · Ideal weight: $2 kg"],
    [/^(.+?) kg unter dem Normalgewicht\.$/, "$1 kg below normal weight."],
    [/^(.+?) kg über dem Normalgewicht\.$/, "$1 kg above normal weight."],
    [/^Wohngrundstück, (.+?) Grundsteuerwert, (.+?) Hebesatz: (.+?) Messbetrag mal (.+?) - das sind (.+?) Grundsteuer im Jahr\.$/,
     "Residential plot, $1 property tax value, $2 multiplier: $3 assessed amount times $4 - that is $5 property tax per year."],
    [/^Von (.+?) auf (.+?): Die Miete steigt um (.+?) im Monat - das sind (.+?) im Jahr\.$/,
     "From $1 to $2: the rent rises by $3 per month - that is $4 per year."],
    [/^Das sind (.+?) Zinsen - (.+?) vom Kreditbetrag\.$/, "That is $1 interest - $2 of the loan amount."],
    [/^Gesamt \((\d+) Monate\)$/, "Total ($1 months)"],
    [/^Grenze (\d+): (.+?) im Monat, (.+?) im Jahr\. Zusammen liegst du (.+?) über der Grenze\. So ist es kein Minijob mehr\.$/,
     "Limit $1: $2 per month, $3 per year. Together you are $4 over the limit. That is no longer a mini-job."],
    [/^Grenze (\d+): (.+?) im Monat, (.+?) im Jahr\.(.*)$/, "Limit $1: $2 per month, $3 per year.$4"],
    [/^Höchstens (.+?) Stunden im Monat \((.+?) pro Woche\) gehen bei (.+?), ohne die Grenze zu reißen\.$/,
     "At most $1 hours per month ($2 per week) work at $3 without breaking the limit."],
    [/^Rentenbeitrag: −(.+?) · Auszahlung danach: (.+?) \(Annahme: Pauschsteuer zahlt der Arbeitgeber, keine weiteren Abzüge(.*)\)\.$/,
     "Pension contribution: -$1 · Payout after that: $2 (assumption: employer pays the flat-rate tax, no further deductions$3)."],
    [/^Von der Rentenversicherung befreit: kein Abzug, Auszahlung (.+?) \(Annahme: Pauschsteuer zahlt der Arbeitgeber\)\.$/,
     "Exempt from pension insurance: no deduction, payout $1 (assumption: employer pays the flat-rate tax)."],
    [/^(Arbeitgeber|Privathaushalt) zahlt obendrauf (.+?) = (.+?), insgesamt (.+?)\. Darin: Krankenversicherung (.+?), Rente (.+?), Pauschsteuer (.+?), Umlagen (.+?)(,.*)?\.$/,
     function (m, who, a, b, c, kv, rv, st, um, rest) {
       var r = (rest || "").replace("Insolvenzgeld", "insolvency benefit").replace("ohne Unfallversicherung", "without accident insurance")
         .replace("Unfallversicherung", "accident insurance").replace("Umlagen wie 2026 angenommen", "Levies assumed as in 2026");
       return (who === "Arbeitgeber" ? "Employer" : "Private household") + " pays on top " + a + " = " + b + ", " + c + " in total. In it: health insurance " + kv + ", pension " + rv + ", flat-rate tax " + st + ", levies " + um + r + ".";
     }],
    [/^Urlaub: Bei (\d+) Arbeitstagen pro Woche hast du Anspruch auf (\d+) Urlaubstage im Jahr, bezahlt wie Arbeitstage\.$/,
     "Holiday: at $1 working days per week you are entitled to $2 days of holiday per year, paid like working days."],
    [/^Achtung: (.+?) liegt unter dem Mindestlohn (\d+) von (.+?)\. So wenig darf ein Arbeitgeber normalerweise nicht zahlen\.$/,
     "Careful: $1 is below the $2 minimum wage of $3. An employer normally must not pay that little."],
    [/^Wecker (.+?), (\d+) Zyklen à (\d+) Minuten, (\d+) Minuten zum Einschlafen: Leg dich um (.+?) hin( \(am Vortag\))? - das sind (.+?) Stunden Schlaf\.$/,
     function (m, w, c, l, f, t, prev, h) { return "Alarm " + w + ", " + c + " cycles of " + l + " minutes, " + f + " minutes to fall asleep: go to bed at " + t + (prev ? " (the day before)" : "") + " - that is " + h + " hours of sleep."; }],
    [/^Für (.+?) empfiehlt die National Sleep Foundation (.+?) Stunden Schlaf\. Die Altersgruppe ändert nur die Empfehlung - die Rechnung bleibt gleich\.$/,
     function (m, label, h) {
       var l = label.replace("Erwachsene", "adults").replace("Kinder", "children").replace("Jugendliche", "teenagers")
         .replace("Senioren", "seniors").replace("Jahre", "years").replace("Jahr", "year");
       return "For " + l + ", the National Sleep Foundation recommends " + h + " hours of sleep. The age group only changes the recommendation, the calculation stays the same.";
     }],
    [/^(.+?) und (.+?) brutto, keine Kinder: III\/V bringt das meiste Netto im Monat: (.+?) mehr als IV\/IV - aber rechnet mit einer Nachzahlung von ca\. (.+?) mit der Steuererklärung\. Wenn ihr keine Nachzahlung wollt, nehmt IV\/IV mit Faktor \((.+?)\): (.+?) mehr als IV\/IV im Monat und die Steuererklärung ist (.+)\.$/,
     "$1 and $2 gross, no children: III/V brings the most net per month: $3 more than IV/IV, but expect an additional payment of about $4 with the tax return. If you do not want that, take IV/IV with factor ($5): $6 more than IV/IV per month and the tax return is $7."],
    [/^Das sind (.+?) im Jahr\. Die Jahressteuer ist in allen Kombinationen gleich: (.+)\.$/,
     "That is $1 per year. The annual tax is the same in all combinations: $2."],
    [/^Netto gemeinsam \((.*)\)$/, function (m, x) { return "Net together (" + x.replace("mit Faktor", "with factor") + ")"; }],
    [/^Jahressteuer \(Splitting, alle gleich\)$/, "Annual tax (splitting, same for all)"],
    [/^Steuererklärung (.+?) \(geschätzt\)$/, "Tax return $1 (estimated)"],
    [/^Mehr Netto im Monat \(III\/V statt IV\/IV\)$/, "More net per month (III/V instead of IV/IV)"],
    [/^GEMEINSAMES NETTO IM MONAT - (.*) \(RICHTWERT\)$/, function (m, x) { return "JOINT NET PER MONTH - " + x.replace("MIT FAKTOR", "WITH FACTOR") + " (GUIDE VALUE)"; }],
    [/^(.+?) brutto, Steuerklasse (.+?), (.+?), (.+?): (.+?) netto pro Stunde\. (.*)$/,
     function (m, g, tc, k, ch, n, rest) {
       var kk = k.replace("keine Kinder", "no children").replace(/(\d+) Kinder/, "$1 children").replace("1 Kind", "1 child");
       var cc = ch.replace("ohne Kirchensteuer", "without church tax").replace("mit Kirchensteuer", "with church tax");
       var rr = rest.replace("Das liegt über dem Mindestlohn", "That is above the minimum wage")
         .replace("Das liegt unter dem Mindestlohn", "That is below the minimum wage")
         .replace(/im Jahr (\d+)/, "in $1").replace(/ab (\d+)/, "from $1").replace(" und ", " and ");
       return g + " gross, tax class " + tc + ", " + kk + ", " + cc + ": " + n + " net per hour. " + rr;
     }],
    [/^Das sind (.+?) brutto im Monat und (.+?) im Jahr - bei (.+?) Arbeitsstunden im Monat\.$/,
     "That is $1 gross per month and $2 per year, at $3 working hours per month."],
    [/^\(unter Mindestlohn\)$/, "(below minimum wage)"],
    [/^Vom (.+?) bis zum (.+?) sind es (\d+) Tage - (\d+) Tage, wenn du beide Tage mitzählst\.$/,
     "From $1 to $2 is $3 days, $4 days if you count both days."],
    [/^Vom (.+?) bis zum (.+?) sind es (\d+) Tage - das Enddatum ist mitgezählt \((\d+) Tage dazwischen\)\.$/,
     "From $1 to $2 is $3 days, end date counted ($4 days in between)."],
    [/^Vom (.+?) bis zum (.+?) sind es (\d+) Arbeitstage \(Mo–Fr\)( - das Enddatum ist mitgezählt)?\.$/,
     function (m, a, b, n, inc) { return "From " + a + " to " + b + " is " + n + " working days (Mon-Fri)" + (inc ? ", end date counted" : "") + "."; }],
    [/^Das Enddatum \((.+?)\) liegt vor dem Startdatum \((.+?)\) - vom (.+?) bis zum (.+?) sind es (\d+) Arbeitstage \(Mo–Fr\)\.$/,
     "The end date ($1) is before the start date ($2), from $3 to $4 is $5 working days (Mon-Fri)."],
    [/^Das Enddatum \((.+?)\) liegt (\d+) (Tag|Tage) vor dem Startdatum \((.+?)\)\.$/,
     "The end date ($1) is $2 days before the start date ($4)."],
    [/^(\d+) Wochen und (\d+) Tage · (.+?) Stunden \((.+?) Minuten\)$/, "$1 weeks and $2 days · $3 hours ($4 minutes)"],
    [/^(\d+) Wochen und (\d+) Tage$/, "$1 weeks and $2 days"],
    [/^(Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag), (\d+)\. (\S+) (\d+) bis (Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag), (\d+)\. (\S+) (\d+)\.$/,
     function (m, w1, d1, mo1, y1, w2, d2, mo2, y2) {
       return WEEKDAYS[w1] + ", " + d1 + " " + (MONTHS[mo1] || mo1) + " " + y1 + " to " + WEEKDAYS[w2] + ", " + d2 + " " + (MONTHS[mo2] || mo2) + " " + y2 + ".";
     }],
    [/^Echte Länge berechnen$/, "Calculate real length"],
    [/^Länge auf dem Plan berechnen$/, "Calculate length on the plan"],
    [/^Länge auf der Zeichnung berechnen$/, "Calculate length on the drawing"],
    [/^Modell-Länge berechnen$/, "Calculate model length"],
    [/^Zum Leben bleiben: (.+?) im Monat \(Anspruch \+ Einkommen \+ Kindergeld\)\.$/,
     "Left to live on: $1 per month (entitlement + income + child benefit)."],
    [/^Kein Anspruch nach dieser Rechnung - dein Einkommen deckt den Bedarf\. Zum Leben bleiben: (.+?) im Monat\.$/,
     "No entitlement by this calculation, your income covers the need. Left to live on: $1 per month."],
    [/^(Alleinstehend|Mit Partner), (.+?) Warmmiete, (.+?): (.+?) Regelbedarf( \+ .+? Mehrbedarf)?( \+ .+? Sofortzuschlag)? \+ (.+?) Miete = (.+?) Bedarf\.$/,
     function (m, hh, warm, eink, rb, mb, sofo, rent, bedarf) {
       var e = eink.replace("kein Einkommen", "no income").replace(" Brutto", " gross");
       return (hh === "Alleinstehend" ? "Single" : "With partner") + ", " + warm + " warm rent, " + e + ": " +
         rb + " standard need" + (mb ? mb.replace("Mehrbedarf", "additional need") : "") +
         (sofo ? sofo.replace("Sofortzuschlag", "immediate supplement") : "") +
         " + " + rent + " rent = " + bedarf + " need.";
     }],
    [/^Maßstab berechnen$/, "Calculate scale"]

  ];

  function numEn(s) {
    return s.replace(/\b(\d{1,3}(?:\.\d{3})+)(?:,(\d+))?\b/g, function (m, a, b) {
      return a.replace(/\./g, ",") + (b ? "." + b : "");
    }).replace(/\b(\d+),(\d+)\b/g, "$1.$2");
  }

  function dateEn(s) {
    return s.replace(/(\d+)\.\s*(Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s*(\d{4})/g,
      function (m, d, mon, y) { return d + " " + MONTHS[mon] + " " + y; })
      .replace(/Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag/g, function (w) { return WEEKDAYS[w]; });
  }

  /* Last-resort word swaps for dynamic fragments only (units, labels
     assembled at runtime). Static page text is exact-matched above. */
  var DYNAMIC_WORDS = [
    ["Jahre", "years"], ["Jahr", "year"], ["Monate", "months"], ["Monat", "month"],
    ["Tagen", "days"], ["Tage", "days"], ["Tag", "day"], ["Wochen", "weeks"], ["Woche", "week"],
    ["Stunden", "hours"], ["Stunde", "hour"], ["Minuten", "minutes"], ["Minute", "minute"],
    ["Sekunden", "seconds"], ["Sekunde", "second"], ["Quadratmeter", "square metres"],
    ["Kubikmeter", "cubic metres"], ["Menschenjahre", "human years"], ["Hundejahre", "dog years"],
    ["Arbeitstage", "working days"], ["Arbeitstag", "working day"], ["Werktage", "working days"],
    ["Geburtstag", "birthday"], ["Sternzeichen", "star sign"], ["Ergebnis", "result"],
    ["im Monat", "per month"], ["im Jahr", "per year"], ["pro Stunde", "per hour"],
    ["pro Monat", "per month"], ["pro Jahr", "per year"], ["insgesamt", "in total"],
    ["Insgesamt", "Total"], ["ungefähr", "approx."], ["mindestens", "at least"],
    ["höchstens", "at most"], ["zwischen", "between"], ["größer als", "greater than"],
    ["kleiner als", "smaller than"], ["in echt", "for real"], ["auf dem Plan", "on the plan"],
    ["auf der Karte", "on the map"], ["im Modell", "in the model"],
    ["Januar", "January"], ["Februar", "February"], ["März", "March"], ["Mai", "May"],
    ["Juni", "June"], ["Juli", "July"], ["Oktober", "October"], ["Dezember", "December"],
    ["du", "you"], ["dir", "you"], ["dich", "you"], ["dein", "your"], ["deine", "your"], ["Modellbau", "Model building"], ["Gesamt", "Total"], ["Schlaf", "sleep"],
    ["Zyklen", "cycles"], ["Wecker", "alarm"], ["Arbeitgeber", "employer"],
    ["Krankenversicherung", "health insurance"], ["Rentenbeitrag", "pension contribution"],
    ["Pauschsteuer", "flat-rate tax"], ["Umlagen", "levies"], ["Insolvenzgeld", "insolvency benefit"],
    ["Auszahlung", "payout"], ["Annahme", "assumption"], ["Abzüge", "deductions"],
    ["Grenze", "limit"], ["Urlaubstage", "days of holiday"], ["Anspruch", "entitlement"],
    ["Steuerklasse", "tax class"], ["Kirchensteuer", "church tax"], ["Mindestlohn", "minimum wage"],
    ["Arbeitsstunden", "working hours"], ["brutto", "gross"], ["netto", "net"],
    ["Zinsen", "interest"], ["Kreditbetrag", "loan amount"], ["Messbetrag", "assessed amount"],
    ["Hebesatz", "multiplier"], ["Grundsteuer", "property tax"], ["Miete", "rent"],
    ["Erwachsene", "adults"], ["Empfehlung", "recommendation"], ["Rechnung", "calculation"],
    ["Einschlafen", "falling asleep"], ["Vortag", "day before"], ["Kinder", "children"],
    ["keine", "no"], ["ohne", "without"], ["über", "over"], ["unter", "under"],
    ["zusammen", "together"], ["insgesamt", "in total"], ["danach", "after that"],
    ["bezahlt", "paid"], ["ändert", "changes"], ["bleibt", "stays"], ["gleich", "the same"],
    ["steigt", "rises"], ["liegt", "is"], ["sind", "are"], ["ist", "is"], ["und", "and"],
    ["die", "the"], ["der", "the"], ["das", "the"], ["den", "the"], ["dem", "the"],
    ["bei", "at"], ["im", "in the"], ["am", "on the"], ["zum", "to the"], ["zur", "to the"],
    ["von", "from"], ["auf", "on"], ["für", "for"], ["mit", "with"], ["nur", "only"],
    ["noch", "still"], ["auch", "also"], ["mehr", "more"], ["weniger", "less"],
    ["Montag", "Monday"], ["Dienstag", "Tuesday"], ["Mittwoch", "Wednesday"],
    ["Donnerstag", "Thursday"], ["Freitag", "Friday"], ["Samstag", "Saturday"], ["Sonntag", "Sunday"]
  ];

  function translateText(s) {
    var trimmed = s.trim();
    if (!trimmed) return s;
    if (DICT && Object.prototype.hasOwnProperty.call(DICT, trimmed)) {
      return s.replace(trimmed, DICT[trimmed]);
    }
    for (var i = 0; i < PATTERNS.length; i++) {
      if (PATTERNS[i][0].test(trimmed)) {
        return s.replace(trimmed, numEn(trimmed.replace(PATTERNS[i][0], PATTERNS[i][1])));
      }
    }
    if (!/[äöüÄÖÜß]|\b(der|die|das|und|ist|du|mit|für|auf|von|ein|nicht|auch|wird|im|am|bei|nach|oder|Jahr|Monat|Tag|Stunde|Woche|Mindestlohn|unter|über|Gesamt|Modellbau|Schlaf|Zyklen|Grenze|Urlaub|Arbeitgeber|Steuerklasse|Kirchensteuer|brutto|netto)\b/i.test(trimmed)) return s;
    var out = trimmed;
    DYNAMIC_WORDS.forEach(function (pair) {
      out = out.replace(new RegExp("\\b" + pair[0].replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\b", "g"), pair[1]);
    });
    return s.replace(trimmed, numEn(out));
  }

  function walk(root, toEnglish) {
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        var p = node.parentElement;
        if (!p) return NodeFilter.FILTER_REJECT;
        if (p.closest("script, style, noscript, .lang-toggle")) return NodeFilter.FILTER_REJECT;
        return node.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      }
    });
    var nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(function (node) {
      if (!originals.has(node)) originals.set(node, node.nodeValue);
      node.nodeValue = toEnglish ? translateText(originals.get(node)) : originals.get(node);
    });
    var els = root.querySelectorAll ? root.querySelectorAll("[placeholder], [aria-label], [title], img[alt]") : [];
    Array.prototype.forEach.call(els, function (el) {
      if (el.closest(".lang-toggle")) return;
      ["placeholder", "aria-label", "title", "alt"].forEach(function (attr) {
        if (!el.hasAttribute(attr)) return;
        var store = "data-de-" + attr;
        if (!el.hasAttribute(store)) el.setAttribute(store, el.getAttribute(attr));
        el.setAttribute(attr, toEnglish ? translateText(el.getAttribute(store)) : el.getAttribute(store));
      });
    });
  }

  function swapHead(toEnglish) {
    if (!document.titleDe) document.titleDe = document.title;
    document.title = toEnglish ? translateText(document.titleDe) : document.titleDe;
    document.querySelectorAll('meta[name="description"], meta[property="og:title"], meta[property="og:description"], meta[name="twitter:title"], meta[name="twitter:description"]').forEach(function (el) {
      if (!el.hasAttribute("data-de-content")) el.setAttribute("data-de-content", el.getAttribute("content") || "");
      el.setAttribute("content", toEnglish ? translateText(el.getAttribute("data-de-content")) : el.getAttribute("data-de-content"));
    });
    /* FAQ / structured data follows the visible language. */
    document.querySelectorAll('script[type="application/ld+json"]').forEach(function (el) {
      if (!el.hasAttribute("data-de-json")) el.setAttribute("data-de-json", el.textContent);
      if (!toEnglish) { el.textContent = el.getAttribute("data-de-json"); return; }
      try {
        var obj = JSON.parse(el.getAttribute("data-de-json"));
        (function tr(o) {
          if (Array.isArray(o)) o.forEach(tr);
          else if (o && typeof o === "object") {
            Object.keys(o).forEach(function (k) {
              if (typeof o[k] === "string" && ["@type", "@context", "url", "image", "logo", "sameAs", "datePublished", "dateModified", "email", "priceCurrency", "operatingSystem", "applicationCategory"].indexOf(k) === -1) {
                o[k] = k === "inLanguage" ? "en" : translateText(o[k]);
              } else tr(o[k]);
            });
          }
        })(obj);
        el.textContent = JSON.stringify(obj);
      } catch (e) { /* leave original JSON-LD */ }
    });
  }

  function loadDict() {
    if (DICT) return Promise.resolve(DICT);
    if (!dictPromise) {
      var script = document.querySelector('script[src*="assets/lang.js"]');
      var base = script ? script.getAttribute("src").replace(/assets\/lang\.js.*$/, "") : "";
      dictPromise = fetch(base + "assets/lang-en.json?v=2")
        .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
        .then(function (d) { DICT = d; return d; })
        .catch(function () { dictPromise = null; return null; });
    }
    return dictPromise;
  }

  function apply(lang) {
    current = lang === "en" ? "en" : "de";
    document.documentElement.lang = current;
    try { localStorage.setItem(KEY, current); } catch (e) { /* private mode */ }
    document.querySelectorAll(".lang-toggle button").forEach(function (btn) {
      var active = btn.getAttribute("data-lang") === current;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-pressed", active ? "true" : "false");
    });
    var run = function () {
      if (observer) observer.disconnect();
      walk(document.body, current === "en");
      swapHead(current === "en");
      if (observer) observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    };
    if (current === "en" && !DICT) loadDict().then(run);
    else run();
  }

  function init() {
    var param = new URLSearchParams(location.search).get("lang");
    var saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) { /* ignore */ }
    document.querySelectorAll(".lang-toggle button").forEach(function (btn) {
      btn.addEventListener("click", function () { apply(btn.getAttribute("data-lang")); });
    });
    observer = new MutationObserver(function (mutations) {
      if (current !== "en") return;
      observer.disconnect();
      mutations.forEach(function (mu) {
        if (mu.type === "characterData") {
          var node = mu.target;
          if (node.parentElement && !node.parentElement.closest("script, style, .lang-toggle")) {
            originals.set(node, node.nodeValue);
            node.nodeValue = translateText(node.nodeValue);
          }
        } else {
          mu.addedNodes.forEach(function (n) {
            if (n.nodeType === 1) walk(n, true);
            else if (n.nodeType === 3 && n.nodeValue.trim()) {
              originals.set(n, n.nodeValue);
              n.nodeValue = translateText(n.nodeValue);
            }
          });
        }
      });
      observer.observe(document.body, { childList: true, subtree: true, characterData: true });
    });
    apply(param === "en" || param === "de" ? param : (saved === "en" ? "en" : "de"));
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
