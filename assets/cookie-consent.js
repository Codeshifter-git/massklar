/* Cookie-Einstellungen für maßklar (2026-11-27, Consent-Gating 2026-12-20).
 *
 * Was das hier tut: Es zeigt den Cookie-Banner, bis der Besucher
 * "Alle akzeptieren" oder "Ablehnen" tippt, und merkt sich die Auswahl
 * im localStorage (Schlüssel "massklar-cookie-consent").
 *
 * Statistik gibt es, aber nur mit Zustimmung: Jede Seite enthält zwei
 * inerte Platzhalter (<script type="text/plain" data-consent-tracker
 * data-src="...">), die der Browser weder lädt noch ausführt -
 * Cloudflare Web Analytics (beacon.min.js) und assets/time.js
 * (anonyme Besuchsdauer). Erst wenn die Auswahl "accepted" ist
 * (gespeichert oder gerade getippt), lädt loadTrackers() sie als
 * echte Skripte nach. Bei "rejected" oder noch keiner Auswahl wird
 * kein Tracker geladen. Werbung gibt es im Moment nicht.
 * Ehrliche Grenze: Wer erst akzeptiert und dann über
 * "Cookie-Einstellungen" zurücksetzt und ablehnt, stoppt das Laden
 * ab dem nächsten Seitenaufruf - schon geladene Skripte lassen sich
 * in derselben Seite nicht wieder entladen.
 *
 * Der Banner gleitet von unten herein und wieder heraus (CSS-Übergang
 * in styles.css, Klasse "cookie-banner--visible"); wer "weniger
 * Bewegung" eingestellt hat, bekommt keine Animation.
 *
 * Hook für später (Werbung):
 *   window.massklarConsent ist "accepted", "rejected" oder null
 *   (null = noch keine Auswahl getroffen).
 *   window.massklarCookieConsent hat get(), accept(), reject() und
 *   reset() - reset() löscht die Auswahl und zeigt den Banner wieder.
 *   Bei jeder Änderung feuert ein "massklar:consent"-Event auf dem
 *   document (detail.consent = "accepted" | "rejected" | null).
 *   Wenn Werbung live geht, ist der richtige Weg Googles kostenloses
 *   CMP (Funding Choices) - das ersetzt diesen Banner, liest aber
 *   dieselbe Frage ("akzeptieren oder ablehnen"). Dann muss auch die
 *   Datenschutzerklärung für Google/Cookies neu geschrieben werden.
 */
(function () {
  'use strict';

  var KEY = 'massklar-cookie-consent';
  var banner = document.getElementById('cookie-banner');
  if (!banner) return; // Seite ohne Banner - nichts zu tun.

  var memory = null; // Falls localStorage nicht geht (z. B. Privatmodus).

  function storeGet() {
    try { return window.localStorage.getItem(KEY); } catch (e) { return null; }
  }
  function storeSet(value) {
    try { window.localStorage.setItem(KEY, value); } catch (e) { /* nur Sitzung */ }
  }
  function storeRemove() {
    try { window.localStorage.removeItem(KEY); } catch (e) { /* egal */ }
  }

  function read() {
    var stored = storeGet();
    if (stored === 'accepted' || stored === 'rejected') return stored;
    return memory;
  }

  function announce(value) {
    window.massklarConsent = value;
    try {
      document.dispatchEvent(new CustomEvent('massklar:consent', {
        detail: { consent: value }
      }));
    } catch (e) { /* alte Browser ohne CustomEvent - die Auswahl gilt trotzdem */ }
  }

  function syncPadding() {
    // Solange der Banner sichtbar ist, bekommt der Seitenfuß unten
    // so viel Luft, wie der Banner hoch ist - damit er nichts verdeckt.
    if (!banner.hidden) {
      document.body.style.paddingBottom = banner.offsetHeight + 'px';
    }
  }

  function show() {
    banner.hidden = false;
    document.body.classList.add('has-cookie-banner');
    syncPadding();
    // Den Browser zwingen, den Banner erst in seiner Startposition
    // (unter dem Bildschirm) zu malen, bevor wir ihn hochgleiten
    // lassen - sonst wird die Animation übersprungen.
    void banner.offsetHeight;
    banner.classList.add('cookie-banner--visible');
  }

  function hide() {
    banner.classList.remove('cookie-banner--visible');
    document.body.classList.remove('has-cookie-banner');
    document.body.style.paddingBottom = '';
    // Erst nach dem Herausgleiten aus dem Layout nehmen (hidden),
    // sonst würde der Banner sofort verschwinden.
    var done = false;
    function finish() {
      if (done) return;
      done = true;
      banner.hidden = true;
    }
    banner.addEventListener('transitionend', finish, { once: true });
    // Falls transitionend nie feuert (z. B. reduzierte Bewegung),
    // nach kurzer Zeit trotzdem ausblenden.
    setTimeout(finish, 400);
  }

  var trackersLoaded = false;
  function loadTrackers() {
    // Nur bei "accepted" aufgerufen: aus den inerten Platzhaltern
    // echte Skripte machen. data-src ist der relative Pfad von der
    // Seite aus (assets/time.js, ../assets/time.js, ...), damit das
    // auch unter einem Unterpfad (GitHub Pages) stimmt.
    if (trackersLoaded) return;
    trackersLoaded = true;
    var nodes = document.querySelectorAll('script[data-consent-tracker][data-src]');
    for (var i = 0; i < nodes.length; i++) {
      var s = document.createElement('script');
      var type = nodes[i].getAttribute('data-tracker-type');
      if (type) s.type = type; else s.defer = true;
      var cf = nodes[i].getAttribute('data-cf-beacon');
      if (cf) s.setAttribute('data-cf-beacon', cf);
      s.src = nodes[i].getAttribute('data-src');
      document.body.appendChild(s);
    }
  }

  function choose(value) {
    memory = value;
    storeSet(value);
    announce(value);
    if (value === 'accepted') loadTrackers();
    hide();
  }

  function reset() {
    memory = null;
    storeRemove();
    announce(null);
    show();
  }

  // Buttons im Banner.
  var acceptBtn = banner.querySelector('[data-cookie-accept]');
  var rejectBtn = banner.querySelector('[data-cookie-reject]');
  if (acceptBtn) acceptBtn.addEventListener('click', function () { choose('accepted'); });
  if (rejectBtn) rejectBtn.addEventListener('click', function () { choose('rejected'); });

  // "Cookie-Einstellungen" im Fuß der Seite (und überall sonst mit
  // data-cookie-settings): Auswahl löschen, Banner wieder zeigen.
  var settingsLinks = document.querySelectorAll('[data-cookie-settings]');
  for (var i = 0; i < settingsLinks.length; i++) {
    settingsLinks[i].addEventListener('click', function (event) {
      event.preventDefault();
      reset();
    });
  }

  // Wenn das Fenster kleiner oder größer wird, passt sich der Abstand an.
  window.addEventListener('resize', syncPadding);

  // Start: Auswahl schon getroffen? Dann bleibt der Banner versteckt.
  // Sonst zeigen wir ihn - einmal, bis der Besucher sich entscheidet.
  window.massklarConsent = read();
  window.massklarCookieConsent = {
    get: read,
    accept: function () { choose('accepted'); },
    reject: function () { choose('rejected'); },
    reset: reset
  };
  if (window.massklarConsent === 'accepted') loadTrackers();
  if (window.massklarConsent === null) show();
})();
