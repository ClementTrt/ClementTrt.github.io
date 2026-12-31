// Le champ « Cadrage » de l'éditeur : on déplace l'image ou la vidéo dans son cadre, et on zoome (image seulement).
// Il enregistre « horizontal vertical zoom », en pour cent : « 50 50 100 » = au centre, sans zoom.
// build.py lit ces valeurs (fonction frame_style).
(() => {
  const { createElement: h, useState, useRef, useEffect } = CMS.React;
  const CADRE = 16 / 9;    // largeur ÷ hauteur, comme .media dans site.css
  const MOTS = { centre: [50, 50], haut: [50, 0], bas: [50, 100], gauche: [0, 50], droite: [100, 50] };
  const ZOOM = 300;
  const borne = (x, a, b) => Math.min(b, Math.max(a, x));
  const lire = texte => {
    const mot = MOTS[texte || "centre"];
    if (mot) return [...mot, 100];
    const n = String(texte).split(/\s+/).map(Number);
    return n.length === 3 && n.every(Number.isFinite) ? [borne(n[0], 0, 100), borne(n[1], 0, 100), borne(n[2], 100, ZOOM)] : [50, 50, 100];
  };
  const ecrire = v => v.map(Math.round).join(" ");

  const style = document.createElement("style");
  style.textContent = `
.cadrage { font-size: 14px; }
.cadrage .vues { display: flex; flex-wrap: wrap; gap: 18px; align-items: flex-end; }
.cadrage figure { margin: 0; max-width: 100%; }
.cadrage figcaption { margin-top: 5px; opacity: .8; }
.cadrage .vue { box-sizing: border-box; position: relative; overflow: hidden; border: 1px solid #8886; border-radius: 6px; background: repeating-conic-gradient(#8884 0 25%, transparent 0 50%) 0 0 / 18px 18px; cursor: grab; touch-action: none; user-select: none; }
.cadrage .vue.prise { cursor: grabbing; }
.cadrage .vue:focus-visible { outline: 3px solid #2f7df6; outline-offset: 2px; }
.cadrage .vue > * { display: block; width: 100%; height: 100%; pointer-events: none; }
.cadrage .reglages { display: flex; flex-wrap: wrap; gap: 8px 16px; align-items: center; margin-top: 12px; }
.cadrage label { display: flex; gap: 8px; align-items: center; }
.cadrage input { width: 190px; accent-color: #2f7df6; }
.cadrage output { min-width: 3.4em; }
.cadrage button { padding: 6px 12px; border: 1px solid #8888; border-radius: 6px; background: none; color: inherit; font: inherit; cursor: pointer; }
.cadrage p { margin: 8px 0 0; opacity: .75; }
`;
  document.head.append(style);

  const Champ = ({ value, onChange, entry, getAsset, forID }) => {
    const boite = useRef(null), prise = useRef(null);
    const [source, setSource] = useState(null);     // { url, video }
    const [taille, setTaille] = useState(null);     // [largeur, hauteur] du fichier
    const [ou, setOu] = useState([]);               // chemin du champ : blocs.0.media.cadrage
    const v = lire(value);

    useEffect(() => {
      const c = boite.current && boite.current.closest("[data-key-path]");
      const chemin = c ? c.dataset.keyPath.split(".") : [];
      if (chemin.join() !== ou.join()) setOu(chemin);
    });
    const lu = chemin => { let x = entry && entry.get && entry.get("data"); for (const k of chemin) x = x && x.get ? x.get(/^\d+$/.test(k) ? +k : k) : undefined; return x; };
    const parent = ou.slice(0, -1), fichier = ou.length ? lu([...parent, "src"]) : "";

    useEffect(() => {
      let vivant = true, minuteur, essais = 0;
      setTaille(null);
      if (!fichier) { setSource(null); return; }
      const video = /\.(mp4|webm)$/i.test(fichier) || lu([...parent, "type"]) === "loop";   // tout juste importée, son adresse provisoire (blob:) ne finit pas par .mp4
      const chercher = async () => {
        // 1. ce que donne l'éditeur ; 2. l'aperçu qu'il montre déjà au-dessus (fichier tout juste importé) ; 3. le fichier du site en ligne
        let url = "";
        try { const a = await getAsset(fichier); url = typeof a === "string" ? a : (a && a.url) || String(a || ""); } catch {}
        if (!/^(blob|data):/.test(url)) {
          const voisin = document.querySelector(`[data-key-path="${[...parent, "src"].join(".")}"]`);
          const vu = voisin && voisin.querySelector(video ? "video" : "img");
          const src = vu ? vu.currentSrc || vu.src : "";
          url = src || (essais >= 3 && /^\/assets\//.test(fichier) ? new URL(".." + fichier, location.href).href : "");
        }
        if (!vivant) return;
        if (url) setSource({ url, video }); else if (essais++ < 12) minuteur = setTimeout(chercher, 400); else setSource(null);
      };
      chercher();
      return () => { vivant = false; clearTimeout(minuteur); };
    }, [fichier, ou.join()]);

    const changer = n => onChange(ecrire(n));
    // La partie de l'image qui dépasse du cadre, en pixels : c'est la course possible.
    const course = e => {
      if (!taille) return [0, 0];
      const L = e.clientWidth, H = e.clientHeight, k = Math.max(L / taille[0], H / taille[1]) * v[2] / 100;
      return [taille[0] * k - L, taille[1] * k - H];
    };
    const deplacer = (e, dx, dy, depuis) => {
      const [cx, cy] = course(e);
      changer([Math.abs(cx) < 1 ? depuis[0] : borne(depuis[0] - dx / cx * 100, 0, 100), Math.abs(cy) < 1 ? depuis[1] : borne(depuis[1] - dy / cy * 100, 0, 100), depuis[2]]);
    };
    const image = { objectFit: "cover", objectPosition: `${v[0]}% ${v[1]}%`, transform: v[2] > 100 ? `scale(${v[2] / 100})` : undefined, transformOrigin: `${v[0]}% ${v[1]}%` };
    const vue = (titre, ratio, large) => h("figure", { key: titre },
      h("div", {
        className: "vue", tabIndex: 0, role: "group", "aria-label": `${titre} : faire glisser l'image, ou utiliser les flèches du clavier`,
        style: { width: large, maxWidth: "100%", aspectRatio: String(ratio) },
        onPointerDown: e => { if (e.button) return; e.preventDefault(); e.currentTarget.focus(); e.currentTarget.setPointerCapture(e.pointerId); e.currentTarget.classList.add("prise"); prise.current = { x: e.clientX, y: e.clientY, v }; },
        onPointerMove: e => { const p = prise.current; if (p) deplacer(e.currentTarget, e.clientX - p.x, e.clientY - p.y, p.v); },
        onPointerUp: e => { prise.current = null; e.currentTarget.classList.remove("prise"); },
        onPointerCancel: e => { prise.current = null; e.currentTarget.classList.remove("prise"); },
        onKeyDown: e => {
          const d = { ArrowLeft: [-2, 0], ArrowRight: [2, 0], ArrowUp: [0, -2], ArrowDown: [0, 2] }[e.key];
          if (d) { e.preventDefault(); e.stopPropagation(); changer([borne(v[0] + d[0], 0, 100), borne(v[1] + d[1], 0, 100), v[2]]); }
        },
      }, source && (source.video
        ? h("video", { src: source.url, muted: true, playsInline: true, preload: "auto", style: image, onError: () => setSource({ url: "", video: true }), onLoadedMetadata: e => { setTaille([e.target.videoWidth, e.target.videoHeight]); e.target.currentTime = Math.min(1, e.target.duration / 2 || 0); } })
        : h("img", { src: source.url, alt: "", draggable: false, style: image, onError: () => setSource({ url: "", video: false }), onLoad: e => setTaille([e.target.naturalWidth, e.target.naturalHeight]) }))),
      h("figcaption", null, titre));

    return h("div", { className: "cadrage", ref: boite, id: forID },
      !fichier ? h("p", null, "Choisis d'abord le fichier : son cadrage se réglera ici.")
        : !source ? h("p", null, "Chargement de l'aperçu…")
        : !source.url ? h("p", null, "L'aperçu n'est pas encore disponible. Enregistre la page, attends deux minutes, puis rouvre-la.")
          : h("div", null,
            h("div", { className: "vues" }, vue("Sur la page et sur les cartes", CADRE, 420)),
            h("div", { className: "reglages" },
              !source.video && h("label", null, "Zoom", h("input", { type: "range", min: 100, max: ZOOM, step: 5, value: v[2], onChange: e => changer([v[0], v[1], +e.target.value]) }), h("output", null, `${Math.round(v[2])} %`)),
              h("button", { type: "button", onClick: () => changer([50, 50, 100]) }, "Recentrer")),
            h("p", null, v[2] > 100 ? "Fais glisser l'image dans un cadre. Un zoom fort peut la rendre floue." : "Fais glisser l'image dans son cadre. Si elle ne bouge pas dans un sens, c'est qu'elle y est entière." + (source.video ? "" : " Le visiteur la voit toujours en entier quand il l'agrandit."))));
  };
  CMS.registerFieldType("cadrage", Champ);
})();
