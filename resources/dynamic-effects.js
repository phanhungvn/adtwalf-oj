(function() {
  'use strict';

  var motionQuery = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : null;
  var overrideKey = 'dynamic-effects-motion-override';
  var motionOverride = false;
  try {
    motionOverride = localStorage.getItem(overrideKey) === 'true';
  } catch (error) {
    // Storage may be unavailable; the override still works for this page.
  }
  var particleInstances = [];
  var pendingLoads = [];
  var libraryPromise;
  var refreshQueue = Promise.resolve();
  var refreshVersion = 0;

  function setStatus(state) {
    var status = document.getElementById('dynamic-effect-status');
    if (status) {
      status.textContent = status.getAttribute('data-' + state) || '';
    }
    var override = document.getElementById('dynamic-effect-motion-override');
    if (override) {
      override.hidden = !(motionQuery && motionQuery.matches);
      override.querySelector('input').checked = motionOverride;
    }
    var retry = document.getElementById('dynamic-effect-retry-wrapper');
    if (retry) retry.hidden = state !== 'failed';
  }

  function clamp(value, min, max) {
    return Math.max(min, Math.min(max, value));
  }

  function getPerformanceProfile() {
    var ratio = window.innerWidth < 800 ? 0.6 : 1;
    var cores = navigator.hardwareConcurrency;
    var memory = navigator.deviceMemory;
    var dpr = window.devicePixelRatio || 1;
    var viewportArea = (window.innerWidth * window.innerHeight) / 1000000;

    if (cores && cores <= 2) {
      ratio *= 0.55;
    } else if (cores && cores <= 4) {
      ratio *= 0.75;
    }

    if (memory && memory <= 2) {
      ratio *= 0.65;
    } else if (memory && memory <= 4) {
      ratio *= 0.8;
    }

    if (dpr >= 2.5) {
      ratio *= 0.75;
    } else if (dpr >= 2) {
      ratio *= 0.85;
    }

    if (viewportArea >= 2.5) {
      ratio *= 0.8;
    } else if (viewportArea >= 1.5) {
      ratio *= 0.9;
    }

    return {
      particleRatio: clamp(ratio, 0.3, 1),
      fpsLimit: ratio < 0.65 ? 24 : 30
    };
  }

  var performanceProfile = getPerformanceProfile();

  function scaleParticleCount(value, minimum) {
    return Math.max(Math.ceil(minimum * (window.innerWidth < 800 ? 0.6 : 1)), Math.round(value * performanceProfile.particleRatio));
  }

  function mergeParticleOptions(options) {
    // Keep the explicit device budget: density scaling can round small layers to
    // zero on phones or inflate the budget on large screens.
    options.particles.number.density = { enable: false };
    options.fpsLimit = performanceProfile.fpsLimit;
    options.detectRetina = false;
    options.pauseOnBlur = true;
    options.pauseOnOutsideViewport = true;
    return options;
  }

  // Create container for effects
  function createContainer() {
    var container = document.getElementById('dynamic-effects-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'dynamic-effects-container';
      document.body.appendChild(container);
    }
    container.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 9999;';
    return container;
  }

  // Load tsParticles for effects
  function loadTsParticles(callback) {
    var version = refreshVersion;
    pendingLoads.push(ensureLibrary().then(function() {
      if (version === refreshVersion) callback();
    }));
  }

  function ensureLibrary() {
    if (typeof tsParticles !== 'undefined') return Promise.resolve();
    if (!libraryPromise) {
      libraryPromise = new Promise(function(resolve, reject) {
        var script = document.createElement('script');
        var timeout = setTimeout(function() { fail(); }, 15000);
        function fail() {
          clearTimeout(timeout);
          script.remove();
          reject(new Error('Unable to load particle effects'));
        }
        script.src = window.DYNAMIC_EFFECT_LIBRARY;
        script.onerror = fail;
        script.onload = function() {
          clearTimeout(timeout);
          if (typeof tsParticles === 'undefined') fail();
          else resolve();
        };
        document.head.appendChild(script);
      }).catch(function(error) {
        libraryPromise = null;
        throw error;
      });
    }
    return libraryPromise;
  }

  function loadParticleEffect(containerId, options) {
    var version = refreshVersion;
    var promise = tsParticles.load(containerId, mergeParticleOptions(options)).then(function(instance) {
      if (!instance) throw new Error('Unable to initialize particle effects');
      if (version !== refreshVersion) instance.destroy();
      else particleInstances.push(instance);
    });
    pendingLoads.push(promise);
    return promise;
  }

  // Snowflakes effect using tsParticles (blue snowflakes, gentle floating like blossoms)
  function initSnowflakes() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(25, 12) },
            color: { value: ['#87CEEB', '#B0E0E6', '#ADD8E6', '#E0FFFF'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['❄', '❅', '❆', '✻'],
                  font: 'Segoe UI Emoji',
                  weight: 400
                }
              }
            },
            opacity: { value: { min: 0.4, max: 0.9 } },
            size: { value: { min: 8, max: 14 } },
            move: {
              enable: true,
              speed: 0.5,
              direction: 'bottom',
              straight: true,
              outModes: { default: 'out' }
            },
            rotate: {
              value: { min: 0, max: 360 },
              direction: 'random',
              animation: { enable: true, speed: 2 }
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Snow effect using tsParticles (small falling snow particles, slower)
  function initSnow() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(60, 28) },
            color: { value: '#ffffff' },
            shape: { type: 'circle' },
            opacity: { value: { min: 0.3, max: 0.8 } },
            size: { value: { min: 1, max: 4 } },
            move: {
              enable: true,
              speed: 0.8,
              direction: 'bottom',
              straight: false,
              outModes: { default: 'out' },
              random: true
            },
            wobble: {
              enable: true,
              distance: 8,
              speed: 3
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Cherry blossoms effect using tsParticles (slow falling petals)
  function initCherryBlossoms() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(20, 10) },
            color: { value: ['#ffb7c5', '#ffc0cb', '#ff69b4', '#ffaec9'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['❀', '✿', '❁', '✾'],
                  font: 'Segoe UI Emoji',
                  weight: 400
                }
              }
            },
            opacity: { value: { min: 0.5, max: 0.9 } },
            size: { value: { min: 8, max: 14 } },
            move: {
              enable: true,
              speed: 0.4,
              direction: 'bottom',
              straight: true,
              outModes: { default: 'out' }
            },
            rotate: {
              value: { min: 0, max: 360 },
              direction: 'random',
              animation: { enable: true, speed: 2 }
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Red poinciana / phoenix flower (Hoa Phượng) effect.
  // Keep the same gentle pace as cherry blossoms, but use a warmer red-orange palette
  // and a custom five-petal flower with a pale spotted banner petal and long stamens.
  function initRedPoinciana() {
    var container = createContainer();
    container.className = (container.className + ' poinciana-effects').trim();

    if (!document.getElementById('poinciana-effects-style')) {
      var style = document.createElement('style');
      style.id = 'poinciana-effects-style';
      style.textContent = [
        '.poinciana-effects .poinciana-flower,.poinciana-effects .poinciana-petal{',
        'position:absolute;top:-8vh;left:0;will-change:transform,opacity;',
        'filter:drop-shadow(0 0 3px rgba(255,58,31,.45));',
        'animation-name:poinciana-fall;animation-timing-function:linear;animation-iteration-count:infinite;',
        '}',
        '.poinciana-effects .poinciana-petal{filter:none;}',
        '.poinciana-effects svg{display:block;width:100%;height:100%;}',
        '@keyframes poinciana-fall{',
        '0%{transform:translate3d(var(--x-start),-12vh,0) rotate(var(--r-start));opacity:0;}',
        '8%{opacity:var(--opacity);}',
        '100%{transform:translate3d(var(--x-end),112vh,0) rotate(var(--r-end));opacity:0;}',
        '}'
      ].join('');
      document.head.appendChild(style);
    }

    var flowerSvg = [
      '<svg viewBox="-38 -42 76 84" aria-hidden="true">',
      '<g>',
      '<path d="M0 -8 C-11 -35 19 -42 17 -14 C35 -23 44 4 18 7 C31 30 5 39 -5 14 C-24 31 -42 8 -17 0 C-33 -19 -12 -35 0 -8Z" fill="#e31b23"/>',
      '<path d="M0 -10 C-8 -32 16 -38 14 -13 C31 -21 39 3 16 5 C27 25 6 33 -4 12 C-21 27 -35 8 -14 0 C-28 -16 -10 -30 0 -10Z" fill="#ff3b1f" opacity=".86"/>',
      '<path d="M-4 -12 C-10 -38 15 -44 22 -18 C19 -8 8 -2 0 -5Z" fill="#fff2a6"/>',
      '<path d="M-2 -13 C4 -20 11 -21 18 -17 M1 -9 C7 -12 12 -12 17 -9 M2 -5 C7 -6 11 -5 15 -2" fill="none" stroke="#c8102e" stroke-width="2" stroke-linecap="round" opacity=".8"/>',
      '<circle cx="4" cy="-15" r="1.5" fill="#c8102e"/><circle cx="10" cy="-13" r="1.2" fill="#c8102e"/><circle cx="14" cy="-7" r="1.2" fill="#c8102e"/>',
      '<path d="M0 5 C-3 15 -10 22 -18 30 M3 5 C3 17 -1 25 -6 35 M6 4 C10 15 15 22 22 31" fill="none" stroke="#b40016" stroke-width="2" stroke-linecap="round"/>',
      '<circle cx="-18" cy="30" r="2" fill="#ffd166"/><circle cx="-6" cy="35" r="2" fill="#ffd166"/><circle cx="22" cy="31" r="2" fill="#ffd166"/>',
      '<circle cx="0" cy="2" r="5" fill="#9c0012"/>',
      '</g>',
      '</svg>'
    ].join('');

    var petalSvg = [
      '<svg viewBox="-14 -12 28 24" aria-hidden="true">',
      '<path d="M0 -10 C10 -6 12 5 0 11 C-12 5 -10 -6 0 -10Z" fill="#e31b23"/>',
      '<path d="M0 -8 C5 -4 6 4 0 8" fill="none" stroke="#ff7a18" stroke-width="1.4" stroke-linecap="round" opacity=".75"/>',
      '</svg>'
    ].join('');

    function addFallingItem(className, svg, index, total, minSize, maxSize, minDuration, maxDuration) {
      var item = document.createElement('div');
      var size = minSize + Math.random() * (maxSize - minSize);
      var xStart = Math.random() * 100;
      var drift = -8 + Math.random() * 16;
      var duration = minDuration + Math.random() * (maxDuration - minDuration);
      var delay = -(index / total) * duration;
      var opacity = 0.55 + Math.random() * 0.35;

      item.className = className;
      item.style.width = size + 'px';
      item.style.height = size + 'px';
      item.style.setProperty('--x-start', xStart + 'vw');
      item.style.setProperty('--x-end', Math.max(-5, Math.min(105, xStart + drift)) + 'vw');
      item.style.setProperty('--r-start', Math.floor(Math.random() * 360) + 'deg');
      item.style.setProperty('--r-end', Math.floor(360 + Math.random() * 540) + 'deg');
      item.style.setProperty('--opacity', opacity.toFixed(2));
      item.style.animationDuration = duration + 's';
      item.style.animationDelay = delay + 's';
      item.innerHTML = svg;
      container.appendChild(item);
    }

    var flowerCount = scaleParticleCount(20, 10);
    var petalCount = scaleParticleCount(14, 7);

    for (var i = 0; i < flowerCount; i++) {
      addFallingItem('poinciana-flower', flowerSvg, i, flowerCount, 18, 30, 24, 34);
    }
    for (var j = 0; j < petalCount; j++) {
      addFallingItem('poinciana-petal', petalSvg, j, petalCount, 7, 13, 24, 34);
    }
  }

  // Rain effect (falling raindrops - thin lines)
  function initRain() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(150, 65) },
            color: { value: ['#87CEEB', '#B0E0E6', '#ADD8E6', '#6eb5ff'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['|'],
                  font: 'monospace',
                  weight: 400
                }
              }
            },
            opacity: { value: { min: 0.3, max: 0.6 } },
            size: { value: { min: 6, max: 12 } },
            move: {
              enable: true,
              speed: 6,
              direction: 'bottom',
              straight: true,
              outModes: { default: 'out' }
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Fireflies effect (slow floating glowing particles - yellow/orange only)
  function initFireflies() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(40, 18) },
            color: { value: ['#ffff66', '#ffd700', '#ffa500', '#ffb347', '#ffe135'] },
            shape: { type: 'circle' },
            opacity: {
              value: { min: 0.1, max: 1 },
              animation: { enable: true, speed: 1.5, minimumValue: 0.1, sync: false }
            },
            size: { value: { min: 2, max: 4 } },
            move: {
              enable: true,
              speed: 0.5,
              direction: 'none',
              outModes: { default: 'bounce' },
              random: true
            },
            shadow: {
              enable: true,
              color: '#ffa500',
              blur: Math.max(8, Math.round(15 * performanceProfile.particleRatio))
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Lunar New Year (Tết) effect - combined festive elements
  // Includes: red envelopes, yellow blossoms (Hoa Mai), lanterns, sparkles, gold coins
  function initLunarNewYear() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        // Create multiple particle systems for different behaviors
        // Main falling particles (envelopes, blossoms, coins)
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(30, 14) },
            color: { value: ['#ff0000', '#ffd700', '#ffcc00', '#ff4500'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  // Vietnamese Tết: red envelopes 🧧, Hoa Mai blossoms ❀✿, firecrackers 🧨, fan 🪭
                  value: ['🧧', '❀', '✿', '🧨', '🪭', '❀', '✿', '🧧', '❀', '🧧'],
                  font: 'Segoe UI Emoji',
                  weight: 400
                }
              }
            },
            opacity: { value: { min: 0.6, max: 1 } },
            size: { value: { min: 8, max: 14 } },
            move: {
              enable: true,
              speed: 0.25,
              direction: 'bottom',
              straight: false,
              outModes: { default: 'out' }
            },
            rotate: {
              value: { min: 0, max: 360 },
              direction: 'random',
              animation: { enable: true, speed: 1.5 }
            },
            wobble: {
              enable: true,
              distance: 8,
              speed: 3
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });

        // Create second container for rising lanterns
        var lanternContainer = document.getElementById('lantern-effects-container');
        if (!lanternContainer) {
          lanternContainer = document.createElement('div');
          lanternContainer.id = 'lantern-effects-container';
          lanternContainer.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 9998;';
          document.body.appendChild(lanternContainer);
        }
        loadParticleEffect('lantern-effects-container', {
          particles: {
            number: { value: scaleParticleCount(5, 3) },
            color: { value: ['#ff4500', '#ff6600', '#ff0000'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['🏮'],
                  font: 'Segoe UI Emoji',
                  weight: 400
                }
              }
            },
            opacity: { value: { min: 0.7, max: 1 } },
            size: { value: { min: 18, max: 26 } },
            move: {
              enable: true,
              speed: 0.2,
              direction: 'top',
              straight: false,
              outModes: { default: 'out' },
              random: true
            },
            rotate: {
              value: { min: -5, max: 5 },
              animation: { enable: true, speed: 0.3 }
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });

        // Create third container for twinkling sparkles
        var sparkleContainer = document.getElementById('sparkle-effects-container');
        if (!sparkleContainer) {
          sparkleContainer = document.createElement('div');
          sparkleContainer.id = 'sparkle-effects-container';
          sparkleContainer.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; height: 100%; pointer-events: none; z-index: 9997;';
          document.body.appendChild(sparkleContainer);
        }
        loadParticleEffect('sparkle-effects-container', {
          particles: {
            number: { value: scaleParticleCount(20, 8) },
            color: { value: ['#ffd700', '#ffff00', '#fff68f', '#fffacd'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['✨', '⭐', '✦', '✧'],
                  font: 'Segoe UI Emoji',
                  weight: 400
                }
              }
            },
            opacity: {
              value: { min: 0.2, max: 1 },
              animation: { enable: true, speed: 1.5, minimumValue: 0.1, sync: false }
            },
            size: { value: { min: 6, max: 12 } },
            move: {
              enable: true,
              speed: 0.15,
              direction: 'none',
              outModes: { default: 'bounce' },
              random: true
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // ===== New effects (v2): shooting stars, aurora, twinkle stars, bubbles, matrix rain, bokeh =====

  // Shooting stars (Sao băng) - glowing meteors streaking down-left with long tails
  function initShootingStars() {
    var container = createContainer();
    container.className = (container.className + ' pf-shooting-effects').trim();

    if (!document.getElementById('pf-shooting-effects-style')) {
      var style = document.createElement('style');
      style.id = 'pf-shooting-effects-style';
      style.textContent = [
        '.pf-shooting-effects .pf-meteor{',
        'position:absolute;top:0;left:0;height:2px;border-radius:2px;',
        'background:linear-gradient(to left,rgba(255,255,255,.95),rgba(160,200,255,.5) 35%,transparent);',
        'box-shadow:0 0 10px 1px rgba(140,180,255,.55);',
        'will-change:transform,opacity;',
        'animation-name:pf-meteor-shoot;animation-timing-function:linear;animation-iteration-count:infinite;',
        '}',
        '@keyframes pf-meteor-shoot{',
        '0%{transform:translate3d(var(--sx),var(--sy),0) rotate(150deg);opacity:0;}',
        '10%{opacity:var(--o);}',
        '85%{opacity:calc(var(--o)*.7);}',
        '100%{transform:translate3d(var(--ex),var(--ey),0) rotate(150deg);opacity:0;}',
        '}'
      ].join('');
      document.head.appendChild(style);
    }

    var count = scaleParticleCount(10, 5);
    for (var i = 0; i < count; i++) {
      var m = document.createElement('div');
      var dur = 2.4 + Math.random() * 2.6;
      var sx = 55 + Math.random() * 70;
      var sy = -10 + Math.random() * 55;
      m.className = 'pf-meteor';
      m.style.width = (70 + Math.random() * 120) + 'px';
      m.style.setProperty('--sx', sx + 'vw');
      m.style.setProperty('--sy', sy + 'vh');
      m.style.setProperty('--ex', (sx - 150) + 'vw');
      m.style.setProperty('--ey', (sy + 78) + 'vh');
      m.style.setProperty('--o', (0.55 + Math.random() * 0.4).toFixed(2));
      m.style.animationDuration = dur + 's';
      m.style.animationDelay = -((i / count) * dur + Math.random() * 3) + 's';
      container.appendChild(m);
    }
  }

  // Aurora (Cực quang) - soft blurred color fields drifting slowly at the top
  function initAurora() {
    var container = createContainer();
    container.className = (container.className + ' pf-aurora-effects').trim();

    if (!document.getElementById('pf-aurora-effects-style')) {
      var style = document.createElement('style');
      style.id = 'pf-aurora-effects-style';
      style.textContent = [
        '.pf-aurora-effects .pf-aurora{position:absolute;border-radius:50%;',
        'will-change:transform,opacity;animation-name:pf-aurora-drift;',
        'animation-timing-function:ease-in-out;animation-iteration-count:infinite;animation-direction:alternate;}',
        '@keyframes pf-aurora-drift{',
        '0%{transform:translate3d(var(--dx1),var(--dy1),0) scale(var(--s1));}',
        '100%{transform:translate3d(var(--dx2),var(--dy2),0) scale(var(--s2));}}'
      ].join('');
      document.head.appendChild(style);
    }

    var blobs = [
      { color: 'rgba(56,224,190,.5)',  w: 46, h: 34, x: 4,  y: -8, d: 16 },
      { color: 'rgba(124,92,255,.4)',  w: 40, h: 30, x: 38, y: 2,  d: 20 },
      { color: 'rgba(47,178,255,.45)', w: 44, h: 32, x: 66, y: -6, d: 18 },
      { color: 'rgba(255,138,182,.28)', w: 34, h: 26, x: 22, y: 62, d: 22 }
    ];
    blobs.forEach(function (b, i) {
      var el = document.createElement('div');
      el.className = 'pf-aurora';
      el.style.width = b.w + 'vw';
      el.style.height = b.h + 'vh';
      el.style.left = b.x + 'vw';
      el.style.top = b.y + 'vh';
      el.style.background = 'radial-gradient(closest-side, ' + b.color + ', transparent 72%)';
      el.style.filter = 'blur(46px)';
      el.style.opacity = '0.55';
      el.style.setProperty('--dx1', '0vw');
      el.style.setProperty('--dy1', '0vh');
      el.style.setProperty('--s1', '1');
      el.style.setProperty('--dx2', ((i % 2 ? -1 : 1) * (4 + i)) + 'vw');
      el.style.setProperty('--dy2', (3 + i * 1.5) + 'vh');
      el.style.setProperty('--s2', '1.18');
      el.style.animationDuration = b.d + 's';
      container.appendChild(el);
    });
  }

  // Twinkle stars (Sao lấp lánh) - tiny stars pulsing + a few 4-point sparkles
  function initTwinkleStars() {
    var container = createContainer();
    container.className = (container.className + ' pf-twinkle-effects').trim();

    if (!document.getElementById('pf-twinkle-effects-style')) {
      var style = document.createElement('style');
      style.id = 'pf-twinkle-effects-style';
      style.textContent = [
        '.pf-twinkle-effects .pf-star{position:absolute;border-radius:50%;background:#fff;',
        'will-change:transform,opacity;animation-name:pf-twinkle;animation-timing-function:ease-in-out;animation-iteration-count:infinite;}',
        '.pf-twinkle-effects .pf-sparkle{position:absolute;color:#fff7d6;font-family:sans-serif;',
        'will-change:transform,opacity;animation-name:pf-sparkle;animation-timing-function:ease-in-out;animation-iteration-count:infinite;}',
        '@keyframes pf-twinkle{0%,100%{opacity:.12;transform:scale(.75);}50%{opacity:var(--o);transform:scale(1.15);}}',
        '@keyframes pf-sparkle{0%,100%{opacity:.15;transform:rotate(0deg) scale(.8);}50%{opacity:.95;transform:rotate(28deg) scale(1.15);}}'
      ].join('');
      document.head.appendChild(style);
    }

    var colors = ['#ffffff', '#ffffff', '#ffffff', '#ffe9a8', '#bfe3ff'];
    var count = scaleParticleCount(70, 30);
    for (var i = 0; i < count; i++) {
      var s = document.createElement('div');
      var size = 1.5 + Math.random() * 2.5;
      s.className = 'pf-star';
      s.style.width = size + 'px';
      s.style.height = size + 'px';
      s.style.left = (Math.random() * 100) + 'vw';
      s.style.top = (Math.random() * 100) + 'vh';
      s.style.background = colors[i % colors.length];
      s.style.boxShadow = '0 0 ' + (3 + Math.random() * 4) + 'px rgba(255,255,255,.8)';
      s.style.setProperty('--o', (0.5 + Math.random() * 0.5).toFixed(2));
      s.style.animationDuration = (1.8 + Math.random() * 2.8) + 's';
      s.style.animationDelay = -(Math.random() * 4) + 's';
      container.appendChild(s);
    }
    var sparkles = scaleParticleCount(9, 5);
    for (var j = 0; j < sparkles; j++) {
      var sp = document.createElement('span');
      sp.className = 'pf-sparkle';
      sp.textContent = '✦';
      sp.style.left = (Math.random() * 100) + 'vw';
      sp.style.top = (Math.random() * 100) + 'vh';
      sp.style.fontSize = (9 + Math.random() * 9) + 'px';
      sp.style.animationDuration = (2.5 + Math.random() * 3) + 's';
      sp.style.animationDelay = -(Math.random() * 5) + 's';
      container.appendChild(sp);
    }
  }

  // Bubbles (Bong bóng) - translucent bubbles rising and swaying
  function initBubbles() {
    var container = createContainer();
    container.className = (container.className + ' pf-bubbles-effects').trim();

    if (!document.getElementById('pf-bubbles-effects-style')) {
      var style = document.createElement('style');
      style.id = 'pf-bubbles-effects-style';
      style.textContent = [
        '.pf-bubbles-effects .pf-bubble{position:absolute;bottom:-10vh;border-radius:50%;',
        'background:radial-gradient(circle at 30% 28%, rgba(255,255,255,.9), rgba(140,200,255,.35) 42%, rgba(140,200,255,.12) 65%, rgba(255,255,255,.04));',
        'border:1px solid rgba(255,255,255,.28);',
        'will-change:transform,opacity;animation-name:pf-bubble-rise;animation-timing-function:linear;animation-iteration-count:infinite;}',
        '@keyframes pf-bubble-rise{',
        '0%{transform:translate3d(var(--sx),0,0) scale(.9);opacity:0;}',
        '10%{opacity:var(--o);}',
        '45%{transform:translate3d(var(--mx),calc(-45 * var(--rise)),0) scale(1.04);}',
        '100%{transform:translate3d(var(--ex),calc(-110 * var(--rise)),0) scale(1.1);opacity:0;}}'
      ].join('');
      document.head.appendChild(style);
    }

    var count = scaleParticleCount(16, 8);
    for (var i = 0; i < count; i++) {
      var b = document.createElement('div');
      var size = 8 + Math.random() * 34;
      var rise = 8 + Math.random() * 8;
      b.className = 'pf-bubble';
      b.style.width = size + 'px';
      b.style.height = size + 'px';
      b.style.left = Math.max(0, Math.random() * 98 - size / 40) + 'vw';
      b.style.setProperty('--sx', '0vw');
      b.style.setProperty('--ex', (2 + Math.random() * 6) + 'vw');
      b.style.setProperty('--mx', ((Math.random() < .5 ? -1 : 1) * (1 + Math.random() * 4)) + 'vw');
      b.style.setProperty('--rise', '1vh');
      b.style.setProperty('--o', (0.45 + Math.random() * 0.4).toFixed(2));
      b.style.animationDuration = rise + 's';
      b.style.animationDelay = -(Math.random() * rise) + 's';
      container.appendChild(b);
    }
  }

  // Matrix rain (Mã rơi) - falling code characters in green
  function initMatrixRain() {
    loadTsParticles(function() {
      if (typeof tsParticles !== 'undefined') {
        createContainer();
        loadParticleEffect('dynamic-effects-container', {
          particles: {
            number: { value: scaleParticleCount(70, 30) },
            color: { value: ['#00ff9c', '#25f27a', '#00e676', '#a8ff60'] },
            shape: {
              type: 'char',
              options: {
                char: {
                  value: ['0', '1', '{', '}', '<', '>', ';', '+', '=', '*', '#'],
                  font: 'monospace',
                  weight: 700
                }
              }
            },
            opacity: { value: { min: 0.3, max: 0.85 } },
            size: { value: { min: 9, max: 15 } },
            move: {
              enable: true,
              speed: 5.5,
              direction: 'bottom',
              straight: true,
              outModes: { default: 'out' }
            }
          },
          interactivity: { events: { onClick: { enable: false }, onHover: { enable: false } } },
          background: { color: 'transparent' }
        });
      }
    });
  }

  // Dreamy bokeh (Ánh sáng ảo mộng) - large soft glowing orbs floating slowly
  function initBokeh() {
    var container = createContainer();
    container.className = (container.className + ' pf-bokeh-effects').trim();

    if (!document.getElementById('pf-bokeh-effects-style')) {
      var style = document.createElement('style');
      style.id = 'pf-bokeh-effects-style';
      style.textContent = [
        '.pf-bokeh-effects .pf-bokeh{position:absolute;border-radius:50%;filter:blur(14px);',
        'will-change:transform,opacity;animation-name:pf-bokeh-float;animation-timing-function:ease-in-out;animation-iteration-count:infinite;animation-direction:alternate;}',
        '@keyframes pf-bokeh-float{',
        '0%{transform:translate3d(0,0,0) scale(var(--s1));opacity:calc(var(--o)*.55);}',
        '50%{opacity:var(--o);}',
        '100%{transform:translate3d(var(--dx),var(--dy),0) scale(var(--s2));opacity:calc(var(--o)*.55);}}'
      ].join('');
      document.head.appendChild(style);
    }

    var palettes = [
      'radial-gradient(circle at 35% 35%, rgba(255,214,120,.6), rgba(255,170,80,.2) 48%, transparent 72%)',
      'radial-gradient(circle at 35% 35%, rgba(150,220,255,.55), rgba(90,170,255,.18) 48%, transparent 72%)',
      'radial-gradient(circle at 35% 35%, rgba(255,160,200,.5), rgba(255,120,180,.16) 48%, transparent 72%)',
      'radial-gradient(circle at 35% 35%, rgba(190,160,255,.5), rgba(150,110,255,.16) 48%, transparent 72%)'
    ];
    var count = scaleParticleCount(13, 7);
    for (var i = 0; i < count; i++) {
      var o = document.createElement('div');
      var size = 50 + Math.random() * 110;
      o.className = 'pf-bokeh';
      o.style.width = size + 'px';
      o.style.height = size + 'px';
      o.style.left = (Math.random() * 96) + 'vw';
      o.style.top = (Math.random() * 92) + 'vh';
      o.style.background = palettes[i % palettes.length];
      o.style.setProperty('--dx', ((Math.random() - .5) * 12) + 'vw');
      o.style.setProperty('--dy', ((Math.random() - .5) * 14) + 'vh');
      o.style.setProperty('--s1', '0.92');
      o.style.setProperty('--s2', '1.12');
      o.style.setProperty('--o', (0.35 + Math.random() * 0.4).toFixed(2));
      o.style.animationDuration = (9 + Math.random() * 9) + 's';
      o.style.animationDelay = -(Math.random() * 8) + 's';
      container.appendChild(o);
    }
  }

  function init() {
    var effect = window.DYNAMIC_EFFECT;

    switch (effect) {
      case 'snowflakes':
        initSnowflakes();
        break;
      case 'snow':
        initSnow();
        break;
      case 'cherry_blossoms':
        initCherryBlossoms();
        break;
      case 'red_poinciana':
        initRedPoinciana();
        break;
      case 'rain':
        initRain();
        break;
      case 'fireflies':
        initFireflies();
        break;
      case 'lunar_new_year':
        initLunarNewYear();
        break;
      case 'shooting_stars':
        initShootingStars();
        break;
      case 'aurora':
        initAurora();
        break;
      case 'twinkle_stars':
        initTwinkleStars();
        break;
      case 'bubbles':
        initBubbles();
        break;
      case 'matrix_rain':
        initMatrixRain();
        break;
      case 'bokeh':
        initBokeh();
        break;
      default:
        console.warn('Unknown effect:', effect);
    }
  }

  function cleanup() {
    particleInstances.forEach(function(instance) { instance.destroy(); });
    particleInstances = [];
    ['dynamic-effects-container', 'lantern-effects-container', 'sparkle-effects-container'].forEach(function(id) {
      var container = document.getElementById(id);
      if (container) container.remove();
    });
  }

  function refresh() {
    var version = ++refreshVersion;
    // Respect a changed motion preference immediately, even during a slow load.
    if (motionQuery && motionQuery.matches && !motionOverride) {
      cleanup();
      setStatus(window.DYNAMIC_EFFECT && window.DYNAMIC_EFFECT !== 'none' ? 'paused' : 'none');
    }
    refreshQueue = refreshQueue.then(async function() {
      if (version !== refreshVersion) return;
      cleanup();
      if (!window.DYNAMIC_EFFECT || window.DYNAMIC_EFFECT === 'none') {
        setStatus('none');
        return;
      }
      if (motionQuery && motionQuery.matches && !motionOverride) {
        setStatus('paused');
        return;
      }
      performanceProfile = getPerformanceProfile();
      setStatus('loading');
      pendingLoads = [];
      try {
        init();
        // Library callbacks enqueue the individual particle systems.
        while (pendingLoads.length) {
          var results = await Promise.allSettled(pendingLoads.splice(0));
          var failure = results.find(function(result) { return result.status === 'rejected'; });
          if (failure) throw failure.reason;
        }
        if (version === refreshVersion) setStatus('running');
      } catch (error) {
        if (version !== refreshVersion) return;
        cleanup();
        setStatus('failed');
        console.warn('Dynamic effects failed:', error);
      }
    });
  }

  function start() {
    var override = document.querySelector('#dynamic-effect-motion-override input');
    if (override) override.addEventListener('change', function() {
      motionOverride = override.checked;
      try { localStorage.setItem(overrideKey, String(motionOverride)); } catch (error) {}
      refresh();
    });
    var retry = document.getElementById('dynamic-effect-retry');
    if (retry) retry.addEventListener('click', refresh);
    var resizeTimer;
    window.addEventListener('resize', function() {
      clearTimeout(resizeTimer);
      resizeTimer = setTimeout(refresh, 300);
    });
    if (motionQuery) {
      if (motionQuery.addEventListener) motionQuery.addEventListener('change', refresh);
      else if (motionQuery.addListener) motionQuery.addListener(refresh);
    }
    window.addEventListener('storage', function(event) {
      if (event.key === overrideKey || event.key === null) {
        motionOverride = event.key === overrideKey && event.newValue === 'true';
        refresh();
      }
    });
    refresh();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', start);
  } else {
    start();
  }
})();
