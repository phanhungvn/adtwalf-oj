// pf-motion: lightweight scroll-reveal + smooth-motion helper.
// Elements are tagged and revealed progressively; without JS nothing is hidden.
(function () {
  'use strict';
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduce || !('IntersectionObserver' in window)) return;

  var io = new IntersectionObserver(function (entries) {
    for (var i = 0; i < entries.length; i++) {
      if (entries[i].isIntersecting) {
        entries[i].target.classList.add('pf-reveal-in');
        io.unobserve(entries[i].target);
      }
    }
  }, { rootMargin: '0px 0px -6% 0px', threshold: 0.04 });

  var scans = 0;

  function scan() {
    scans++;
    var groups = [
      document.querySelectorAll('#home-feed-sidebar .pf-card'),
      document.querySelectorAll('.pf-wrap > *'),
      document.querySelectorAll('[data-pf-reveal]')
    ];
    for (var g = 0; g < groups.length; g++) {
      var items = groups[g];
      for (var i = 0; i < items.length; i++) {
        var el = items[i];
        if (el.dataset.pfRevealDone) continue;
        el.dataset.pfRevealDone = '1';
        el.classList.add('pf-reveal');
        el.style.setProperty('--pf-reveal-delay', Math.min(i * (scans > 1 ? 60 : 45), 300) + 'ms');
        io.observe(el);
      }
    }
  }

  // Feed rows are appended by infinite scroll; re-scan when the DOM changes.
  var pendingScan = null;
  if ('MutationObserver' in window) {
    new MutationObserver(function () {
      clearTimeout(pendingScan);
      pendingScan = setTimeout(scan, 180);
    }).observe(document.body, { childList: true, subtree: true });
  }

  // Safety net: never leave content hidden.
  setTimeout(function () {
    var hidden = document.querySelectorAll('.pf-reveal:not(.pf-reveal-in)');
    for (var i = 0; i < hidden.length; i++) hidden[i].classList.add('pf-reveal-in');
  }, 4000);

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', scan);
  } else {
    scan();
  }
})();
