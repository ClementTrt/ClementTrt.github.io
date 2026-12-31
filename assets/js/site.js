/* Site animations: dotted background lit by the mouse, Blueprint graph (home page), 3D tilt of the cards.
   Project pages: small pictures that change the large one, and enlarged view.
   Settings are in the SETTINGS block just below. */
(function () {
  "use strict";

  /* ===== SETTINGS ===== */
  var SETTINGS = {
    gridStep: 24,          /* px between background dots */
    lightRadius: 260,      /* px lit around the mouse */
    gridDrift: 90,         /* higher = slower background drift */
    pulseDuration: 1100,   /* ms for the pulse to run along one wire */
    pulsePause: 500,       /* ms the next node stays lit */
    cardTilt: 10,          /* degrees of tilt on project cards */
    dataColors: { d1: "#b78cff", d2: "#4fa3ff", d3: "#ffb547" }
  };

  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Videos: on a card or a node, they play while the mouse or the keyboard is on it; on a project page, once they can be seen.
     Visitors who ask their system for less motion start them themselves; the background and the graph stay still. */
  var play = function (v) { if (v && !reduce) { var p = v.play(); if (p) p.catch(function () {}); } };
  document.querySelectorAll(".card, .node").forEach(function (box) {
    var v = box.querySelector("video");
    if (!v) return;
    ["mouseenter", "focusin"].forEach(function (e) { box.addEventListener(e, function () { play(v); }); });
    ["mouseleave", "focusout"].forEach(function (e) { box.addEventListener(e, function () { v.pause(); }); });
  });

  /* ===== Background ===== */
  var cv = document.getElementById("bg");
  if (cv && cv.getContext) {
    var cx = cv.getContext("2d"), W, H, mx = -9999, my = -9999, t0 = performance.now();
    var resize = function () {
      var d = window.devicePixelRatio || 1;
      W = cv.width = innerWidth * d; H = cv.height = innerHeight * d;
      cv.style.width = innerWidth + "px"; cv.style.height = innerHeight + "px";
    };
    resize();
    addEventListener("resize", function () { resize(); if (reduce) frame(t0); });
    if (!reduce) addEventListener("mousemove", function (e) { var d = window.devicePixelRatio || 1; mx = e.clientX * d; my = e.clientY * d; });
    var frame = function (now) {
      var d = window.devicePixelRatio || 1, s = SETTINGS.gridStep * d, off = reduce ? 0 : ((now - t0) / SETTINGS.gridDrift * d) % s;
      var R = SETTINGS.lightRadius * d;
      cx.clearRect(0, 0, W, H);
      for (var x = -s; x < W + s; x += s) {
        for (var y = -s; y < H + s; y += s) {
          var X = x + off * 0.4, Y = y + off * 0.2, k = Math.max(0, 1 - Math.hypot(X - mx, Y - my) / R);
          var big = (Math.round(x / s) % 5 === 0 && Math.round(y / s) % 5 === 0);
          cx.fillStyle = k > 0 ? "rgba(" + Math.round(95 + 160 * k) + ",227," + Math.round(154 + 100 * k) + "," + (0.12 + 0.75 * k) + ")"
                               : (big ? "rgba(255,255,255,.14)" : "rgba(255,255,255,.06)");
          cx.beginPath(); cx.arc(X, Y, ((big ? 1.6 : 1) + k * 1.6) * d, 0, 6.283); cx.fill();
        }
      }
      if (!reduce) requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  /* ===== Blueprint graph ===== */
  var g = document.getElementById("graph");
  if (g) {
    var P = document.getElementById("paths"), pulse = document.getElementById("pulse"), execPaths = [];
    var centre = function (el) {
      var r = el.getBoundingClientRect(), G = g.getBoundingClientRect();
      return [r.left - G.left + r.width / 2, r.top - G.top + r.height / 2];
    };
    var draw = function () {
      P.innerHTML = ""; execPaths = [];
      g.querySelectorAll("[data-o]").forEach(function (o) {
        var k = o.getAttribute("data-o"), i = g.querySelector('[data-i="' + k + '"]');
        if (!i) return;
        var A = centre(o), B = centre(i), dx = B[0] < A[0] ? 90 : Math.max(70, (B[0] - A[0]) * 0.5);
        var p = document.createElementNS("http://www.w3.org/2000/svg", "path");
        p.setAttribute("d", "M" + A[0] + "," + A[1] + " C" + (A[0] + dx) + "," + A[1] + " " + (B[0] - dx) + "," + B[1] + " " + B[0] + "," + B[1]);
        var exec = k.charAt(0) === "e";
        p.setAttribute("class", "wire" + (exec ? " exec" : ""));
        if (!exec) { var c = SETTINGS.dataColors[k] || "#ffffff"; p.style.stroke = c; p.style.filter = "drop-shadow(0 0 4px " + c + ")"; }
        P.appendChild(p);
        if (exec) execPaths.push([p, o.closest(".node"), i.closest(".node")]);
      });
    };
    var step = 0, st = performance.now();
    var run = function (now) {
      if (execPaths.length) {
        var cur = execPaths[step % execPaths.length], p = cur[0], a = cur[1], b = cur[2], e = now - st;
        if (e < SETTINGS.pulseDuration) {
          var L = p.getTotalLength(), q = p.getPointAtLength(L * (e / SETTINGS.pulseDuration));
          pulse.setAttribute("cx", q.x); pulse.setAttribute("cy", q.y); pulse.style.opacity = 1; a.classList.add("active");
        } else {
          pulse.style.opacity = 0; a.classList.remove("active"); b.classList.add("active");
          if (e > SETTINGS.pulseDuration + SETTINGS.pulsePause) { b.classList.remove("active"); step++; st = now; }
        }
      }
      requestAnimationFrame(run);
    };
    if (!reduce) requestAnimationFrame(run);
    g.querySelectorAll(".node").forEach(function (n) {
      var sx, sy, ox, oy, moved, href = n.getAttribute("data-href"), rest = href ? "" : "grab";
      n.addEventListener("pointerdown", function (e) {
        if (e.target.closest("a")) return;
        if (e.button) return;
        moved = false; sx = e.clientX; sy = e.clientY; ox = n.offsetLeft; oy = n.offsetTop; n.setPointerCapture(e.pointerId);
      });
      n.addEventListener("pointermove", function (e) {
        if (sx === undefined) return;
        if (!moved && Math.hypot(e.clientX - sx, e.clientY - sy) < 5) return;   /* a small move is still a click */
        moved = true; n.style.cursor = "grabbing";
        n.style.left = ox + e.clientX - sx + "px"; n.style.top = oy + e.clientY - sy + "px"; draw();
      });
      n.addEventListener("pointerup", function () {
        if (sx !== undefined && !moved && href) location.href = href;
        sx = undefined; n.style.cursor = rest;
      });
      n.addEventListener("pointercancel", function () { sx = undefined; n.style.cursor = rest; });
      n.addEventListener("transitionend", draw);
    });
    addEventListener("resize", draw);
    if (document.fonts) document.fonts.ready.then(draw);
    draw();
  }

  /* ===== Project page: strip of small pictures, enlarged view ===== */
  document.querySelectorAll(".gallery").forEach(function (gal) {
    var figs = [].slice.call(gal.querySelectorAll("figure")), thumbs = [].slice.call(gal.querySelectorAll(".strip button"));
    var stop = function (fig) {
      var v = fig.querySelector("video"), f = fig.querySelector("iframe");
      if (v) v.pause();
      if (f) f.src = f.src;   /* the only way to silence a YouTube player that is no longer shown */
    };
    var show = function (i) {
      figs.forEach(function (f, j) {
        if (j !== i && f.classList.contains("on")) { f.classList.remove("on"); stop(f); }
      });
      figs[i].classList.add("on"); play(figs[i].querySelector("video"));
      thumbs.forEach(function (t, j) { t.setAttribute("aria-pressed", j === i); });
    };
    thumbs.forEach(function (t, i) { t.addEventListener("click", function () { if (!figs[i].classList.contains("on")) show(i); }); });
    var first = figs[0] && figs[0].querySelector("video");
    if (first && window.IntersectionObserver) new IntersectionObserver(function (seen, eye) {
      if (seen[0].isIntersecting) { eye.disconnect(); play(first); }   /* only once: afterwards, the visitor decides */
    }, { threshold: 0.3 }).observe(first);

    var big = figs.filter(function (f) { return f.querySelector(".zoom"); });
    if (!big.length || !window.HTMLDialogElement) { big.forEach(function (f) { f.querySelector(".zoom").remove(); }); return; }
    var box = document.createElement("dialog"), stage = document.createElement("div"), bar = document.createElement("div"), text = document.createElement("span"), at = 0;
    var button = function (sign, word, action) {
      var b = document.createElement("button"); b.type = "button"; b.textContent = sign; b.setAttribute("aria-label", word);
      b.addEventListener("click", action); return b;
    };
    var go = function (i) {
      at = (i + big.length) % big.length;
      var from = big[at].querySelector(".media img, .media video"), copy = from.cloneNode(true), name = big[at].dataset.name;
      copy.removeAttribute("loading"); copy.removeAttribute("style");   /* enlarged: the whole picture, not its framing */
      if (copy.tagName === "VIDEO") copy.muted = true;
      else copy.style.maxWidth = from.naturalWidth ? from.naturalWidth * 2 + "px" : "";   /* a small image is not blown up */
      stage.replaceChildren(copy); play(copy.tagName === "VIDEO" ? copy : null);
      text.textContent = (big.length > 1 ? (at + 1) + " / " + big.length + " · " : "") + name;
      box.setAttribute("aria-label", name);
    };
    box.className = "viewer"; bar.className = "bar"; text.setAttribute("aria-live", "polite");
    if (big.length > 1) bar.append(button("←", gal.dataset.previous, function () { go(at - 1); }));
    bar.append(text);
    if (big.length > 1) bar.append(button("→", gal.dataset.next, function () { go(at + 1); }));
    bar.append(button("✕", gal.dataset.close, function () { box.close(); }));
    box.append(stage, bar); document.body.append(box);
    box.addEventListener("click", function (e) { if (e.target === box) box.close(); });
    box.addEventListener("keydown", function (e) {
      if (e.target.tagName === "VIDEO") return;   /* there, the arrows move inside the video */
      if (e.key === "ArrowLeft") go(at - 1); else if (e.key === "ArrowRight") go(at + 1);
    });
    box.addEventListener("close", function () {
      stage.replaceChildren();
      var i = figs.indexOf(big[at]); show(i); (big[at].querySelector(".zoom")).focus();
    });
    big.forEach(function (f, i) {
      var open = function () { var v = f.querySelector("video"); if (v) v.pause(); go(i); box.showModal(); };
      f.querySelector(".zoom").addEventListener("click", open);
      var img = f.querySelector(".media img"); if (img) img.addEventListener("click", open);
    });
  });

  /* ===== Card tilt ===== */
  document.querySelectorAll(".card").forEach(function (cd) {
    cd.addEventListener("mousemove", function (e) {
      if (reduce) return;
      var r = cd.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - 0.5, y = (e.clientY - r.top) / r.height - 0.5;
      cd.style.transform = "rotateY(" + (x * SETTINGS.cardTilt) + "deg) rotateX(" + (-y * SETTINGS.cardTilt) + "deg) translateY(-4px)";
    });
    cd.addEventListener("mouseleave", function () { cd.style.transform = ""; });
  });
})();
