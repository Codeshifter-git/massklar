(function () {
  'use strict';
  // Verified rates, fact-check 14 Dec 2026 (Minijob-Zentrale / BMAS).
  // 2027: KV gewerblich 17.5% enacted, Haushalt stays 5%; Pauschsteuer
  // stays 2% (5% is draft only); Umlagen carried as labelled assumption.
  var YEARS = {
    2026: { grenze: 603, jahr: 7236, mindestlohn: 13.90, kvBetrieb: 13 },
    2027: { grenze: 633, jahr: 7596, mindestlohn: 14.60, kvBetrieb: 17.5 }
  };
  var RV_GESAMT = 18.6;
  var MINDESTBASIS = 175; // Mindestbeitragsbemessung RV

  function arbeitgeberSaetze(jahr, haushalt) {
    if (haushalt) {
      return { kv: 5, rv: 5, steuer: 2, u1: 0.8, u2: 0.22, unfall: 1.6, insolvenz: 0 };
    }
    return { kv: YEARS[jahr].kvBetrieb, rv: 15, steuer: 2, u1: 0.8, u2: 0.22, unfall: 0, insolvenz: 0.15 };
  }

  function parseDE(s) {
    if (typeof s !== 'string') return NaN;
    s = s.trim().replace(/\s/g, '').replace(/\u2212/g, '-');
    if (!s) return NaN;
    if (s.indexOf(',') >= 0) s = s.replace(/\./g, '').replace(',', '.');
    else if (/^-?\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, ''); // 1.000 = tausend
    var n = Number(s);
    return isFinite(n) ? n : NaN;
  }
  function fmt(n, digits) {
    return n.toLocaleString('de-DE', { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }
  function eur(n) { return fmt(n, 2) + ' €'; }

  function berechne(o) {
    var y = YEARS[o.jahr];
    var ag = arbeitgeberSaetze(o.jahr, o.haushalt);
    var stundenMonat = o.stundenWoche * 13 / 3;
    var verdienst = o.lohn * stundenMonat;
    var sonderMonat = (o.sonderzahlungJahr || 0) / 12;
    var gesamt = verdienst + sonderMonat + (o.andererVerdienst || 0);
    // Employee RV: 18.6% of max(verdienst, 175) minus employer RV share.
    // Nie mehr abziehen als verdient: sonst wird die Auszahlung bei
    // Mini-Verdienst unter der 175-€-Mindestbasis negativ.
    var rvAbzug = o.rvPflichtig
      ? Math.min(verdienst, Math.max(0, RV_GESAMT / 100 * Math.max(verdienst, MINDESTBASIS) - ag.rv / 100 * verdienst))
      : 0;
    var agSatz = ag.kv + ag.rv + ag.steuer + ag.u1 + ag.u2 + ag.unfall + ag.insolvenz;
    var agKosten = verdienst * agSatz / 100;
    return {
      grenze: y.grenze, jahresgrenze: y.jahr, mindestlohn: y.mindestlohn,
      stundenMonat: stundenMonat, verdienst: verdienst, sonderMonat: sonderMonat,
      gesamt: gesamt, abstand: y.grenze - gesamt,
      abstandStunden: (y.grenze - gesamt) / o.lohn,
      // Anderer Verdienst und Sonderzahlung fressen Grenze: Max-Stunden
      // nur aus dem, was von der Grenze noch übrig ist.
      maxStundenMonat: Math.max(0, y.grenze - (o.andererVerdienst || 0) - sonderMonat) / o.lohn,
      maxStundenWoche: Math.max(0, y.grenze - (o.andererVerdienst || 0) - sonderMonat) / o.lohn * 3 / 13,
      rvAbzug: rvAbzug, auszahlung: Math.max(0, verdienst - rvAbzug),
      rvEigenSatz: RV_GESAMT - ag.rv,
      agSaetze: ag, agSatz: agSatz, agKosten: agKosten, agGesamt: verdienst + agKosten,
      ueberGrenze: gesamt > y.grenze,
      unterMindestlohn: o.lohn < y.mindestlohn,
      urlaubstage: o.arbeitstageWoche ? o.arbeitstageWoche * 24 / 6 : null
    };
  }

  var jahr = 2026, rvPflichtig = true, haushalt = false;
  var $ = function (id) { return document.getElementById(id); };

  function render() {
    var lohn = parseDE($('mj-lohn').value);
    var stunden = parseDE($('mj-stunden').value);
    var anderer = parseDE($('mj-anderer').value); if (isNaN(anderer)) anderer = 0;
    var sonder = parseDE($('mj-sonder').value); if (isNaN(sonder)) sonder = 0;
    var err = $('mj-error');
    if (isNaN(lohn) || lohn <= 0 || isNaN(stunden) || stunden < 0 || anderer < 0 || sonder < 0) {
      err.textContent = 'Bitte trag einen Stundenlohn über 0 € und deine Wochenstunden ein.';
      err.hidden = false;
      $('mj-result').hidden = true;
      $('mj-copy').disabled = true;
      return;
    }
    err.hidden = true;
    $('mj-result').hidden = false;
    $('mj-copy').disabled = false;
    var r = berechne({ jahr: jahr, lohn: lohn, stundenWoche: stunden, rvPflichtig: rvPflichtig,
      haushalt: haushalt, andererVerdienst: anderer, sonderzahlungJahr: sonder,
      arbeitstageWoche: Number($('mj-tage').value) });

    $('result-label').textContent = 'MINIJOB-VERDIENST IM MONAT (' + jahr + ')';
    $('result-value').textContent = eur(r.verdienst);
    var ctx = 'Grenze ' + jahr + ': ' + eur(r.grenze) + ' im Monat, ' + eur(r.jahresgrenze) + ' im Jahr. ';
    if (r.ueberGrenze) {
      ctx += 'Zusammen liegst du ' + eur(-r.abstand) + ' über der Grenze. So ist es kein Minijob mehr.';
    } else {
      ctx += 'Dir bleiben noch ' + eur(r.abstand) + ' Luft, das sind etwa ' + fmt(r.abstandStunden, 2) + ' Stunden mehr im Monat.';
    }
    if (anderer > 0 || sonder > 0) {
      ctx += ' Gezählt wird alles zusammen: ' + eur(r.gesamt) + ' im Monat im Schnitt';
      if (sonder > 0) ctx += ', Sonderzahlung mit ' + eur(r.sonderMonat) + ' pro Monat eingerechnet';
      ctx += '.';
    }
    $('result-context').textContent = ctx;

    var warn = [];
    if (r.unterMindestlohn) {
      warn.push('Achtung: ' + eur(lohn) + ' liegt unter dem Mindestlohn ' + jahr + ' von ' + fmt(r.mindestlohn, 2) + ' €. So wenig darf ein Arbeitgeber normalerweise nicht zahlen.');
    }
    if (r.ueberGrenze) {
      warn.push('Über der Grenze wird daraus ein Midijob oder normaler Job mit Abgaben. Nur unvorhersehbares Mehr, etwa Krankheitsvertretung, darf zweimal im Jahr bis zum Doppelten gehen.');
    }
    $('mj-warn').textContent = warn.join(' ');
    $('mj-warn').hidden = warn.length === 0;

    $('result-also').textContent = 'Höchstens ' + fmt(r.maxStundenMonat, 2) + ' Stunden im Monat (' +
      fmt(r.maxStundenWoche, 2) + ' pro Woche) gehen bei ' + eur(lohn) + ', ohne die Grenze zu reißen' +
      (anderer > 0 || sonder > 0 ? ' - anderer Verdienst und Sonderzahlung sind da schon abgezogen.' : '.');

    var rvText = rvPflichtig
      ? 'Rentenbeitrag: −' + eur(r.rvAbzug) + ' · Auszahlung danach: ' + eur(r.auszahlung) +
        ' (Annahme: Pauschsteuer zahlt der Arbeitgeber, keine weiteren Abzüge' +
        (r.verdienst < MINDESTBASIS ? '; bei unter 175 € zählt der Mindestbeitrag, darum ist der Abzug höher als ' + fmt(r.rvEigenSatz, 1) + ' %' : '') + ').'
      : 'Von der Rentenversicherung befreit: kein Abzug, Auszahlung ' + eur(r.auszahlung) +
        ' (Annahme: Pauschsteuer zahlt der Arbeitgeber).';
    var ag = r.agSaetze;
    var agText = (haushalt ? 'Privathaushalt' : 'Arbeitgeber') + ' zahlt obendrauf ' + fmt(r.agSatz, 2) +
      ' % = ' + eur(r.agKosten) + ', insgesamt ' + eur(r.agGesamt) + '. Darin: Krankenversicherung ' +
      fmt(ag.kv, 2) + ' %, Rente ' + fmt(ag.rv, 2) + ' %, Pauschsteuer ' + fmt(ag.steuer, 2) +
      ' %, Umlagen ' + fmt(ag.u1 + ag.u2, 2) + ' %' +
      (haushalt ? ', Unfallversicherung ' + fmt(ag.unfall, 2) + ' %' : ', Insolvenzgeld ' + fmt(ag.insolvenz, 2) + ' %, ohne Unfallversicherung') +
      (jahr === 2027 && !haushalt ? '. Umlagen wie 2026 angenommen' : '') + '.';
    var urlaubText = 'Urlaub: Bei ' + $('mj-tage').value + ' Arbeitstagen pro Woche hast du Anspruch auf ' +
      fmt(r.urlaubstage, 0) + ' Urlaubstage im Jahr, bezahlt wie Arbeitstage.';
    $('result-extra').innerHTML = '';
    [rvText, agText, urlaubText].forEach(function (t) {
      var p = document.createElement('p');
      p.className = 'result-also';
      p.textContent = t;
      $('result-extra').appendChild(p);
    });

    $('result-formula').textContent = eur(lohn) + ' × ' + fmt(stunden, 2) + ' Std./Woche × 13 ÷ 3 = ' + eur(r.verdienst) + ' im Monat';

    $('mj-copy').onclick = function () {
      var text = 'Minijob ' + jahr + ': ' + eur(r.verdienst) + ' im Monat bei ' + eur(lohn) + ' und ' +
        fmt(stunden, 2) + ' Std./Woche. Grenze ' + eur(r.grenze) + ', Abstand ' + eur(r.abstand) +
        '. Auszahlung nach Rentenbeitrag: ' + eur(r.auszahlung) + '.';
      if (navigator.clipboard) navigator.clipboard.writeText(text);
      $('mj-copy').textContent = 'Kopiert';
      setTimeout(function () { $('mj-copy').textContent = 'Ergebnis kopieren'; }, 2000);
    };
  }

  function bindMode(id, attr, cb) {
    var box = $(id);
    box.addEventListener('click', function (e) {
      var btn = e.target.closest('button');
      if (!btn) return;
      Array.prototype.forEach.call(box.querySelectorAll('button'), function (b) {
        b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
      });
      cb(btn.getAttribute(attr));
      render();
    });
  }
  bindMode('mj-jahr', 'data-jahr', function (v) { jahr = Number(v); });
  bindMode('mj-art', 'data-art', function (v) { haushalt = v === 'haushalt'; });
  bindMode('mj-rv', 'data-rv', function (v) { rvPflichtig = v === 'ja'; });
  ['mj-lohn', 'mj-stunden', 'mj-anderer', 'mj-sonder'].forEach(function (id) {
    $(id).addEventListener('input', render);
  });
  $('mj-tage').addEventListener('change', render);
  $('mj-form').addEventListener('submit', function (e) { e.preventDefault(); render(); });
  function setModeUI(id, attr, value) {
    Array.prototype.forEach.call($(id).querySelectorAll('button'), function (b) {
      b.setAttribute('aria-pressed', b.getAttribute(attr) === value ? 'true' : 'false');
    });
  }
  $('mj-reset').addEventListener('click', function () {
    $('mj-lohn').value = '15'; $('mj-stunden').value = '10';
    $('mj-anderer').value = '0'; $('mj-sonder').value = '0'; $('mj-tage').value = '2';
    jahr = 2026; haushalt = false; rvPflichtig = true;
    setModeUI('mj-jahr', 'data-jahr', '2026');
    setModeUI('mj-art', 'data-art', 'betrieb');
    setModeUI('mj-rv', 'data-rv', 'ja');
    render();
  });
  render();
  window.__minijob = { berechne: berechne, YEARS: YEARS };
})();
