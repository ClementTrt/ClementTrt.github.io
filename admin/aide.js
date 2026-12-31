// À l'import d'une photo ou d'une vidéo (video.js) : choix entre une version allégée et l'originale, avec leur poids.
(() => {
  const LARGEUR = 2048, QUALITE = .85;      // version allégée
  const MAX = 50e6;                         // comme max_file_size dans config.yml et MAX_MEDIA_MB dans build.py
  const mo = n => n < 1e6 ? Math.max(1, Math.round(n / 1e3)) + " Ko" : (n / 1e6).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " Mo";
  const el = (nom, attributs = {}, ...dedans) => { const e = document.createElement(nom); Object.assign(e, attributs); e.append(...dedans); return e; };

  const style = el("style", { textContent: `
.aide, .aide * { box-sizing: border-box; }
dialog.aide { width: min(960px, 94vw); max-height: 92vh; padding: 0; border: 0; border-radius: 14px; color-scheme: light; background: #fff; color: #222; font: 16px/1.45 system-ui, sans-serif; box-shadow: 0 20px 70px rgb(0 0 0 / .5); }
dialog.aide::backdrop { background: rgb(0 0 0 / .6); }
.aide form { display: flex; flex-direction: column; max-height: 92vh; margin: 0; }
.aide h2 { margin: 0; padding: 20px 24px 4px; font-size: 21px; }
.aide .mot { margin: 0; padding: 0 24px 14px; color: #555; }
.aide .liste { overflow: auto; padding: 0 24px; }
.aide fieldset { margin: 0 0 18px; padding: 0; border: 0; min-width: 0; }
.aide legend { padding: 0 0 6px; font-weight: 600; overflow-wrap: anywhere; }
.aide .deux { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.aide .choix { display: block; padding: 10px; border: 2px solid #ddd; border-radius: 10px; cursor: pointer; }
.aide .choix:has(:checked) { border-color: #2563c9; background: #eef4ff; }
.aide .choix:has(:disabled) { opacity: .55; cursor: default; }
.aide .choix:focus-within { outline: 3px solid #2563c9; outline-offset: 2px; }
.aide .choix img { display: block; width: 100%; height: min(38vh, 300px); object-fit: contain; border-radius: 6px; margin-bottom: 8px; cursor: zoom-in; background: repeating-conic-gradient(#ddd 0 25%, #fff 0 50%) 0 0 / 20px 20px; }
.aide .choix input { width: 18px; height: 18px; margin: 0 6px 0 0; vertical-align: -3px; accent-color: #2563c9; }
.aide .choix b { font-size: 18px; }
.aide .choix small { display: block; color: #555; }
.aide .bas { display: flex; flex-wrap: wrap; gap: 10px; justify-content: flex-end; padding: 14px 24px 18px; border-top: 1px solid #e5e5e5; }
.aide button { font: inherit; padding: 9px 18px; border: 1px solid #bbb; border-radius: 8px; background: #fff; color: #222; cursor: pointer; }
.aide button.oui { background: #2563c9; border-color: #2563c9; color: #fff; }
.aide button:focus-visible { outline: 3px solid #2563c9; outline-offset: 2px; }
dialog.aide.grande { width: 100vw; height: 100vh; max-width: none; max-height: none; border-radius: 0; background: #111; cursor: zoom-out; }
dialog.aide.grande img { width: 100%; height: 100%; object-fit: contain; }
.aide progress { display: block; width: calc(100% - 48px); height: 14px; margin: 0 24px 18px; accent-color: #2563c9; }
.aide video { display: block; width: 100%; max-height: 42vh; margin-bottom: 12px; border-radius: 8px; background: #000; }
dialog.aide.video { width: min(720px, 94vw); }
.aide [hidden] { display: none; }
.aide .liste .mot { padding: 0 0 12px; }
.aide .avis { color: #222; font-weight: 600; }
.aide .reglage { display: grid; grid-template-columns: 4em 1fr 6.5em; gap: 10px; align-items: center; min-height: 40px; }
.aide .reglage input { width: 100%; accent-color: #2563c9; }
.aide .qualites { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 8px; }
.aide button:disabled { opacity: .5; cursor: default; }
@media (max-width: 640px) { .aide .deux { gap: 8px; } .aide h2, .aide .mot, .aide .liste, .aide .bas { padding-inline: 14px; } .aide .choix img { height: 26vh; } }
` });
  document.head.append(style);

  // ===== 1. Photos =====
  const enPhoto = f => /^image\/(jpeg|png|webp|avif|bmp|tiff|heic|heif)$/.test(f.type) || /\.(jpe?g|png|webp|avif|bmp|tiff?|hei[cf])$/i.test(f.name);
  const enVideo = f => /^video\//.test(f.type) || /\.(mp4|webm|mov|m4v|mkv|avi)$/i.test(f.name);
  const aPreparer = champ => f => enPhoto(f) || (enVideo(f) && (!champ.accept || /video/.test(champ.accept)));   // une vidéo donnée à un champ photo est refusée par l'éditeur
  const restant = Infinity;                 // demandé par video.js : pas de limite de place ici
  const heic = f => /hei[cf]/.test(f.type) || /\.hei[cf]$/i.test(f.name);
  const webable = f => /\.(jpe?g|png|webp|avif)$/i.test(f.name);   // affichable telle quelle
  const renomme = (f, fin) => f.name.replace(/\.[^.]*$/, "") + fin;

  const dessiner = (image, large) => {
    const e = Math.min(1, large / image.width), c = el("canvas", { width: Math.round(image.width * e), height: Math.round(image.height * e) });
    const x = c.getContext("2d");
    x.imageSmoothingQuality = "high";
    x.drawImage(image, 0, 0, c.width, c.height);
    return c;
  };
  const enBlob = (c, type, q) => new Promise(r => c.toBlob(r, type, q));
  const enWebp = async c => {
    const b = await enBlob(c, "image/webp", QUALITE);
    if (b && b.type === "image/webp") return b;
    const { default: encoder } = await import("./libs/webp/encode.js");   // Safari ne sait pas le faire seul
    return new Blob([await encoder(c.getContext("2d").getImageData(0, 0, c.width, c.height), { quality: QUALITE * 100 })], { type: "image/webp" });
  };
  const lire = async f => {
    if (!heic(f)) return createImageBitmap(f);
    try { return await createImageBitmap(f); } catch {}   // Safari sait lire le HEIC
    const { decode } = await import("./libs/heic/index.js"), d = await decode(await f.arrayBuffer());
    return createImageBitmap(d instanceof ImageData ? d : new ImageData(new Uint8ClampedArray(d.data), d.width, d.height));
  };

  const preparer = async f => {
    const image = await lire(f), petite = dessiner(image, LARGEUR), b = await enWebp(petite);
    const legere = { fichier: new File([b], renomme(f, ".webp"), { type: "image/webp" }), taille: `${petite.width} × ${petite.height}` };
    let original = f, note = "";
    if (!webable(f)) {   // photo d'iPhone, BMP, TIFF : les navigateurs ne l'affichent pas
      original = new File([await enBlob(dessiner(image, Infinity), "image/jpeg", .95)], renomme(f, ".jpg"), { type: "image/jpeg" });
      note = "Enregistrée en JPEG de haute qualité : son format de départ ne s'affiche pas sur un site.";
    }
    return { nom: f.name, legere, originale: { fichier: original, taille: `${image.width} × ${image.height}`, note } };
  };

  const agrandir = src => {
    const d = el("dialog", { className: "aide grande" }, el("img", { src, alt: "Photo agrandie" }));
    d.addEventListener("click", () => d.close());
    d.addEventListener("close", () => d.remove());
    document.body.append(d); d.showModal();
  };

  const demander = photos => new Promise(fini => {
    const adresses = [], liste = el("div", { className: "liste" });
    photos.forEach((p, i) => {
      const a = p.legere.fichier.size, o = p.originale.fichier.size, trop = o > MAX, conseil = a < o || trop;
      const carte = (v, valeur, titre, texte, coche, bloque) => {
        const src = URL.createObjectURL(v.fichier); adresses.push(src);
        const img = el("img", { src, alt: `${titre}, cliquer pour agrandir` });
        img.addEventListener("click", e => { e.preventDefault(); agrandir(src); });
        const radio = el("input", { type: "radio", name: "photo" + i, value: valeur, checked: coche, disabled: bloque });
        return el("label", { className: "choix" }, img, radio, titre + " ", el("b", {}, mo(v.fichier.size)), el("small", {}, `${v.taille} pixels. ${texte}`));
      };
      const ecart = a < o ? `${Math.round((1 - a / o) * 100)} % plus légère.` : "Pas plus légère que l'originale.";
      liste.append(el("fieldset", {}, el("legend", {}, p.nom), el("div", { className: "deux" },
        carte(p.legere, "legere", conseil ? "Allégée (conseillé)" : "Allégée", ecart + " Format webp.", conseil, false),
        carte(p.originale, "originale", conseil ? "Originale" : "Originale (conseillé)", trop ? `Trop lourde : ${mo(MAX)} au plus.` : p.originale.note || "Aucun changement.", !conseil, trop))));
    });
    const tout = valeur => liste.querySelectorAll(`input[value="${valeur}"]:enabled`).forEach(r => { r.checked = true; });
    const bas = el("div", { className: "bas" });
    if (photos.length > 1) bas.append(el("button", { type: "button", textContent: "Tout alléger", onclick: () => tout("legere") }), el("button", { type: "button", textContent: "Tout garder en original", onclick: () => tout("originale") }));
    bas.append(el("button", { type: "button", textContent: "Annuler", onclick: () => d.close() }), el("button", { className: "oui", textContent: "Continuer" }));
    const d = el("dialog", { className: "aide" }, el("form", { method: "dialog" }, el("h2", {}, photos.length > 1 ? "Quelles versions garder ?" : "Quelle version garder ?"),
      el("p", { className: "mot" }, "Clique sur une image pour la voir en grand et comparer. Plus une photo est légère, plus la page s'affiche vite."), liste, bas));
    let reponse = null;
    d.querySelector("form").addEventListener("submit", () => { reponse = photos.map((p, i) => p[liste.querySelector(`input[name="photo${i}"]:checked`).value].fichier); });
    d.addEventListener("keydown", e => e.stopPropagation());
    d.addEventListener("close", () => { adresses.forEach(URL.revokeObjectURL); d.remove(); fini(reponse); });
    document.body.append(d); d.showModal(); d.querySelector(".oui").focus();
  });

  /** Les fichiers à importer après la question, ou null si l'on a annulé. Un fichier illisible passe tel quel : l'éditeur ou build.py le signalera. */
  const choisir = async fichiers => {
    const videos = fichiers.filter(enVideo), gardees = new Map();
    for (const [i, v] of videos.entries()) {
      const g = await window.preparerVideo(v, { el, mo, MAX, restant: () => restant }, videos.length > 1 ? ` (${i + 1} sur ${videos.length})` : "");
      if (!g) return null;
      gardees.set(v, g);
    }
    fichiers = fichiers.map(f => gardees.get(f) || f);
    if (!fichiers.some(enPhoto)) return fichiers;
    const attente = el("dialog", { className: "aide" }, el("h2", { textContent: "Préparation des photos…" }), el("p", { className: "mot", textContent: "Quelques secondes." }));
    document.body.append(attente); attente.showModal();
    const pretes = [];
    for (const f of fichiers) pretes.push(enPhoto(f) ? await preparer(f).catch(e => { console.warn("Photo non préparée :", f.name, e); return f; }) : f);
    attente.close(); attente.remove();
    const photos = pretes.filter(p => p.legere);
    const gardes = photos.length ? await demander(photos) : [];
    return gardes && pretes.map(p => p.legere ? gardes.shift() : p);
  };

  const donner = (champ, fichiers) => {
    const d = new DataTransfer();
    (champ.multiple ? fichiers : fichiers.slice(0, 1)).forEach(f => d.items.add(f));
    champ.files = d.files;
    const e = new Event("change", { bubbles: true });
    deja.add(e); champ.dispatchEvent(e);
  };
  const deja = new WeakSet();
  addEventListener("change", async e => {
    const champ = e.target;
    if (deja.has(e) || !(champ instanceof HTMLInputElement) || champ.type !== "file") return;
    const fichiers = [...champ.files];
    if (!fichiers.some(aPreparer(champ))) return;
    e.stopImmediatePropagation();
    const gardes = await choisir(fichiers);
    if (gardes) donner(champ, gardes); else { champ.value = ""; champ.dispatchEvent(new Event("cancel", { bubbles: true })); }
  }, true);
  // Photo déposée avec la souris : elle passe par le même bouton d'import que les autres.
  addEventListener("drop", async e => {
    const fichiers = [...(e.dataTransfer?.files || [])];
    if (!fichiers.some(f => enPhoto(f) || enVideo(f))) return;
    let zone = e.target, champ = null;
    while (zone && !champ) { champ = zone.querySelector?.('input[type="file"]'); zone = zone.parentElement; }
    if (!champ || !fichiers.some(aPreparer(champ))) return;
    e.preventDefault(); e.stopImmediatePropagation();
    e.target.dispatchEvent(new DragEvent("dragleave", { bubbles: true }));
    const gardes = await choisir(champ.multiple ? fichiers : fichiers.slice(0, 1));
    if (gardes) donner(champ, gardes);
  }, true);
})();
