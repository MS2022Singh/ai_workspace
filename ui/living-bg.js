/* AI Workspace OS — living, state-reactive background (vanilla, dependency-free).
   Drop-in: <script src="/ui/living-bg.js"></script>
   Reacts to real state via window.AIWS_BG:
     AIWS_BG.setEnergy(0..1)   // from backend CPU load
     AIWS_BG.setAlert(bool)    // Network permission ON -> amber edge glow
     AIWS_BG.setConnected(b)   // /health reachable -> full brightness, else dim
     AIWS_BG.setTheme(name)    // 'Neural'|'Aurora'|'Plasma'|'Minimal' (persisted)
     AIWS_BG.pulse()           // brief flare on a real event
*/
(function () {
  var THEMES = ['Neural', 'Aurora', 'Plasma', 'Minimal'];
  var PAL = {
    Neural: { node: '56,189,248', line: '56,189,248', blobs: [['14,165,233', .10], ['129,140,248', .08]], density: 1, blobSpeed: .00006, motion: 1 },
    Aurora: { node: '52,211,153', line: '52,211,153', blobs: [['52,211,153', .13], ['56,189,248', .12], ['129,140,248', .10]], density: .45, blobSpeed: .00012, motion: 1 },
    Plasma: { node: '167,139,250', line: '167,139,250', blobs: [['167,139,250', .13], ['56,189,248', .10], ['236,72,153', .08]], density: .55, blobSpeed: .00018, motion: 1 },
    Minimal: { node: '56,189,248', line: '56,189,248', blobs: [['14,165,233', .06]], density: .3, blobSpeed: 0, motion: 0 },
  };
  var theme = (function () { try { return localStorage.getItem('aiws.theme') || 'Neural'; } catch (e) { return 'Neural'; } })();
  if (THEMES.indexOf(theme) < 0) theme = 'Neural';

  var cv = document.createElement('canvas');
  cv.id = 'aiws-living-bg';
  cv.style.cssText = 'position:fixed;inset:0;z-index:0;pointer-events:none;display:block';
  document.body.insertBefore(cv, document.body.firstChild);
  var ctx = cv.getContext('2d');

  var W = 0, H = 0, DPR = 1, nodes = [], blobs = [], raf = 0;
  var mx = innerWidth / 2, my = innerHeight / 2, tmx = mx, tmy = my;
  var energy = .4, alertv = 0, connected = true, flash = 0;
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  function resize() {
    DPR = Math.min(devicePixelRatio || 1, 2); W = innerWidth; H = innerHeight;
    cv.width = W * DPR; cv.height = H * DPR; cv.style.width = W + 'px'; cv.style.height = H + 'px';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    var th = PAL[theme], n = Math.max(12, Math.floor(W * H / 15000 * th.density));
    nodes = []; for (var i = 0; i < n; i++) nodes.push({ x: Math.random() * W, y: Math.random() * H, vx: (Math.random() - .5) * .28, vy: (Math.random() - .5) * .28 });
    blobs = th.blobs.map(function (b, i) { return { c: b[0], a: b[1], ph: Math.random() * 6.283, r: Math.max(W, H) * (.42 + .14 * i) }; });
  }
  function draw(now) {
    var th = PAL[theme], animate = !reduce;
    if (animate) { mx += (tmx - mx) * .05; my += (tmy - my) * .05; }
    var px = (mx - W / 2) * .012, py = (my - H / 2) * .012;
    var dim = connected ? 1 : .45, boost = 1 + flash * .9; flash *= .92;
    var speed = .4 + energy * 1.3;
    ctx.clearRect(0, 0, W, H);
    ctx.globalCompositeOperation = 'lighter';
    for (var i = 0; i < blobs.length; i++) {
      var b = blobs[i], a = now * th.blobSpeed + b.ph;
      var cx = W * (.5 + .3 * Math.cos(a + i * 1.3)) + px * 2, cy = H * (.5 + .3 * Math.sin(a * 1.25 + i)) + py * 2;
      var g = ctx.createRadialGradient(cx, cy, 0, cx, cy, b.r);
      g.addColorStop(0, 'rgba(' + b.c + ',' + (b.a * dim * boost) + ')'); g.addColorStop(1, 'rgba(' + b.c + ',0)');
      ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    }
    ctx.globalCompositeOperation = 'source-over';
    if (animate && th.motion) for (var k = 0; k < nodes.length; k++) { var nn = nodes[k]; nn.x += nn.vx * speed; nn.y += nn.vy * speed; if (nn.x < 0 || nn.x > W) nn.vx *= -1; if (nn.y < 0 || nn.y > H) nn.vy *= -1; }
    var D = 132, lb = (.1 + energy * .12) * dim * boost;
    for (var p = 0; p < nodes.length; p++) {
      var A = nodes[p], ax = A.x + px, ay = A.y + py;
      for (var q = p + 1; q < nodes.length; q++) {
        var B = nodes[q], bx = B.x + px, by = B.y + py, dx = ax - bx, dy = ay - by, d = Math.hypot(dx, dy);
        if (d < D) { ctx.strokeStyle = 'rgba(' + th.line + ',' + (lb * (1 - d / D)) + ')'; ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke(); }
      }
      ctx.fillStyle = 'rgba(' + th.node + ',' + (.5 * dim * boost) + ')'; ctx.beginPath(); ctx.arc(ax, ay, 1.6, 0, 6.283); ctx.fill();
    }
    if (alertv > 0) {
      var ag = ctx.createRadialGradient(W / 2, H / 2, Math.min(W, H) * .35, W / 2, H / 2, Math.max(W, H) * .75);
      ag.addColorStop(0, 'rgba(251,191,36,0)'); ag.addColorStop(1, 'rgba(251,191,36,' + (.07 * alertv) + ')');
      ctx.fillStyle = ag; ctx.fillRect(0, 0, W, H);
    }
  }
  function loop(now) { draw(now); if (!reduce) raf = requestAnimationFrame(loop); }
  function start() { cancelAnimationFrame(raf); resize(); if (reduce) { draw(performance.now()); } else { raf = requestAnimationFrame(loop); } }
  addEventListener('resize', function () { clearTimeout(window.__aiwsrz); window.__aiwsrz = setTimeout(start, 120); });
  addEventListener('pointermove', function (e) { tmx = e.clientX; tmy = e.clientY; });

  window.AIWS_BG = {
    themes: THEMES,
    setEnergy: function (e) { energy = Math.max(0, Math.min(1, e)); },
    setAlert: function (b) { alertv = b ? 1 : 0; if (reduce) draw(performance.now()); },
    setConnected: function (b) { connected = !!b; if (reduce) draw(performance.now()); },
    setTheme: function (t) { if (PAL[t]) { theme = t; try { localStorage.setItem('aiws.theme', t); } catch (e) {} start(); } },
    getTheme: function () { return theme; },
    pulse: function () { flash = 1; if (reduce) draw(performance.now()); },
  };
  start();
})();
