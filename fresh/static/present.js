
(function () {
  'use strict';

  var hasDOM = typeof document !== 'undefined' && typeof location !== 'undefined';

  if (hasDOM) {
    try {
      var qs = new URLSearchParams(location.search);
      if (qs.has('present')) document.documentElement.classList.add('present');
    } catch (e) {  }
  }

  // A "name word": Title-Case, at least one lowercase letter after the initial
  // capital (this is what excludes ALL-CAPS tokens: "T1", "CV", "DM" all fail),
  // an optional "-Capitalised" second half for a compound surname
  // ("Brownlee-Smith"), and a trailing negative lookahead so it can never match
  // a PREFIX of a longer alnum/hyphen run ("Fresh4cast", "YunoJuno" both fail
  // outright -- there is no position in either token where the lookahead holds).
  var WORD = "[A-Z][a-z’']+(?:-[A-Z][a-z’']+)?(?![A-Za-z0-9’'-])";
  var LEADING_RE = new RegExp('^(' + WORD + '(?:\\s+' + WORD + '){1,2})');
  var VIA_RE = new RegExp('\\bvia\\s+(' + WORD + '(?:\\s+' + WORD + '){1,2})', 'g');
  var FULL_RE = new RegExp('^(' + WORD + '(?:\\s+' + WORD + '){1,3})$');

  // Keeps the run's first word verbatim (the first name) and reduces every
  // word after it to an initial (hyphenated compounds keep one initial per
  // half, e.g. "Brownlee-Smith" -> "B-S"). A single-word run is returned as-is.
  function initialsForRun(run) {
    var words = run.split(/\s+/);
    var first = words[0];
    var rest = words.slice(1).map(function (word) {
      return word.split('-').map(function (p) { return p.charAt(0).toUpperCase(); }).join('-');
    });
    return rest.length ? first + ' ' + rest.join('. ') + '.' : first;
  }

  function redactBareName(s) {
    if (typeof s !== 'string') return s;
    var m = FULL_RE.exec(s.trim());
    return m ? initialsForRun(m[1]) : s;
  }

  function redactRowText(text) {
    if (typeof text !== 'string' || !text) return text;
    var out = text.replace(VIA_RE, function (_, run) { return 'via ' + initialsForRun(run); });
    out = out.replace(LEADING_RE, function (_, run) { return initialsForRun(run); });
    return out;
  }

  // The run feed under ROUTINES reads the box's LIVE runs.log even in demo mode.
  // Its one-line heads must not show a home-directory username on camera, and a
  // non-English run summary is blanked so the page prints its own
  // "<kind> · <status>" fallback instead.
  var HOME_RE = /\/(?:Users|home)\/[^\/\s]+/g;
  var CYRILLIC_RE = /[\u0400-\u04FF]/;
  function redactFeedHead(text) {
    if (typeof text !== 'string' || !text) return text;
    if (CYRILLIC_RE.test(text)) return '';
    return text.replace(HOME_RE, '~');
  }

  var PRESENT = {
    initialsForRun: initialsForRun,
    redactBareName: redactBareName,
    redactRowText: redactRowText,
    redactFeedHead: redactFeedHead
  };

  if (hasDOM) window.PRESENT = PRESENT;
  if (typeof module !== 'undefined' && module.exports) module.exports = PRESENT;
})();
