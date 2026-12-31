// À l'import d'une vidéo : choisir le passage à garder, puis une version allégée ou l'originale. Appelé par aide.js.
// La conversion se fait dans le navigateur (WebCodecs), avec Mediabunny 1.66.3 (licence MPL 2.0, libs/mediabunny), chargé seulement à ce moment.
window.preparerVideo = (() => {
  // petit : petit côté de l'image, en pixels ; debit : bits par seconde
  const QUALITES = { normale: { nom: "Normale", petit: 720, debit: 2e6 }, belle: { nom: "Belle", petit: 1080, debit: 4.5e6 } };
  const IMAGES_S = 30;
  const pair = n => Math.max(2, Math.round(n / 2) * 2);
  const temps = s => `${Math.floor(s / 60)} min ${(s % 60).toLocaleString("fr-FR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} s`.replace(/^0 min /, "");
  const TELEPHONE = "Sur un iPhone, choisis Réglages > Appareil photo > Formats > « Le plus compatible » avant de filmer.";

  /** Rend le fichier à importer, ou null si l'on annule. outils : { el, mo, MAX, restant } d'aide.js. */
  return async (f, { el, mo, MAX, restant }, rang = "") => {
    const ouvrir = d => { d.addEventListener("keydown", e => e.stopPropagation()); document.body.append(d); d.showModal(); };
    const fermer = d => { d.close(); d.remove(); };
    const bouton = (texte, classe = "") => el("button", { type: "button", textContent: texte, className: classe });

    const attente = el("dialog", { className: "aide" }, el("h2", { textContent: "Lecture de la vidéo…" }));
    attente.addEventListener("cancel", e => e.preventDefault());
    ouvrir(attente);
    const M = await import("./libs/mediabunny/index.js").catch(() => null);
    globalThis[Symbol.for("mediabunny:workerUrl")] = new URL("libs/mediabunny/mediabunny.worker.js", document.baseURI);
    let duree = 0, large = 0, haut = 0, codec = "", lisible = false, probleme = "";
    const entree = () => new M.Input({ source: new M.BlobSource(f), formats: M.ALL_FORMATS });
    try {
      if (!M) throw 0;
      const e = entree(), piste = await e.getPrimaryVideoTrack();
      duree = await e.computeDuration();
      [large, haut, codec, lisible] = [await piste.getDisplayWidth(), await piste.getDisplayHeight(), await piste.getCodec(), await piste.canDecode()];
      if (!lisible) probleme = "Ce navigateur ne sait pas lire le format de cette vidéo. Essaie avec Chrome ou Edge à jour, sur un autre appareil. " + TELEPHONE;
      else if (!await M.canEncodeVideo("avc", { width: 1280, height: 720 })) probleme = "Ce navigateur ne sait pas alléger les vidéos. Essaie avec Chrome ou Edge à jour, sur un ordinateur.";
    } catch { probleme = "La vidéo n'a pas pu être lue : elle est peut-être abîmée, ou dans un format inconnu."; }
    fermer(attente);

    // L'originale : seulement si un site peut la montrer
    const enLigne = /\.(mp4|webm)$/i.test(f.name), place = n => n > restant() ? `Attention : il ne reste que ${mo(Math.max(0, restant()))} sur l'hébergement.` : "";
    const refus = f.size > MAX ? `Trop lourde : ${mo(MAX)} au plus.` : !enLigne ? "Ce format ne s'affiche pas sur un site : il faut l'alléger." : "";
    const mise = refus || (codec === "hevc" ? "Son format (HEVC) ne s'affiche pas chez tous les visiteurs." : "") || place(f.size);

    let debut = 0, fin = duree, qualite = "normale";
    const taille = q => { const e = Math.min(1, QUALITES[q].petit / Math.min(large, haut)); return [pair(large * e), pair(haut * e)]; };
    const debit = q => Math.min(QUALITES[q].debit, duree ? f.size * 8 / duree : Infinity);

    // ----- 1. Passage et qualité -----
    const regler = () => new Promise(fini => {
      const adresse = URL.createObjectURL(f), film = el("video", { src: adresse, muted: true, playsInline: true, controls: true, preload: "auto" });
      const sansImage = el("p", { className: "mot", textContent: "Pas d'aperçu possible dans ce navigateur, mais la vidéo peut être allégée.", hidden: true });
      film.addEventListener("error", () => { film.hidden = true; sansImage.hidden = !!probleme; });
      const curseur = (texte, valeur) => { const i = el("input", { type: "range", min: 0, max: duree, step: .1 }), o = el("output"); i.value = valeur; return [el("label", { className: "reglage" }, el("span", {}, texte), i, o), i, o]; };
      const [ligneD, D, oD] = curseur("Début", debut), [ligneF, F, oF] = curseur("Fin", fin);
      const choix = el("fieldset", { className: "qualites" }, el("legend", {}, "Qualité")), poids = {};
      for (const [cle, q] of Object.entries(QUALITES)) {
        poids[cle] = el("small");
        const r = el("input", { type: "radio", name: "qualite", value: cle, checked: cle === qualite });
        r.addEventListener("change", () => { qualite = cle; ecrire(); });
        choix.append(el("label", { className: "choix" }, r, el("b", {}, q.nom), poids[cle]));
      }
      const avis = el("p", { className: "mot avis" });
      const ecrire = () => {
        oD.textContent = temps(debut); oF.textContent = temps(fin);
        for (const cle in poids) poids[cle].textContent = `${taille(cle).join(" × ")} pixels, environ ${mo(debit(cle) * (fin - debut) / 8)}`;
        const n = debit(qualite) * (fin - debut) / 8;
        avis.textContent = n > MAX ? `Trop long pour cette qualité : ${mo(MAX)} au plus. Raccourcis le passage, ou mets la vidéo sur YouTube.` : place(n) || `Passage gardé : ${temps(fin - debut)}. Plus il est court, plus la page s'affiche vite.`;
        oui.disabled = n > MAX;
      };
      const oui = bouton("Alléger", "oui"), garder = bouton(`Garder l'originale (${mo(f.size)})`), non = bouton("Annuler");
      garder.disabled = !!refus;
      D.addEventListener("input", () => { debut = Math.min(+D.value, Math.max(0, fin - .5)); D.value = debut; film.currentTime = debut; ecrire(); });
      F.addEventListener("input", () => { fin = Math.max(+F.value, Math.min(duree, debut + .5)); if (duree - fin < .1) fin = duree; F.value = fin; film.currentTime = Math.max(0, fin - .05); ecrire(); });
      film.addEventListener("timeupdate", () => { if (!film.paused && film.currentTime >= fin) film.currentTime = debut; });
      const corps = el("div", { className: "liste" }, film, sansImage);
      if (probleme) corps.append(el("p", { className: "mot avis", textContent: probleme })); else { corps.append(ligneD, ligneF, choix, avis); ecrire(); }
      if (mise) corps.append(el("p", { className: "mot", textContent: "Version originale : " + mise }));
      const d = el("dialog", { className: "aide video" }, el("form", { method: "dialog", onsubmit: e => e.preventDefault() },
        el("h2", {}, "Quelle version garder ?" + rang), el("p", { className: "mot" }, `${f.name}. Sur le site, la vidéo est lue en boucle et sans son : la version allégée n'a donc pas de son.`),
        corps, el("div", { className: "bas" }, non, garder, ...(probleme ? [] : [oui]))));
      const rendre = r => { film.pause(); film.removeAttribute("src"); film.load(); URL.revokeObjectURL(adresse); fermer(d); fini(r); };
      oui.onclick = () => rendre("alleger"); garder.onclick = () => rendre("garder"); non.onclick = () => rendre(null);
      d.addEventListener("cancel", e => { e.preventDefault(); rendre(null); });
      ouvrir(d);
    });

    // ----- 2. Conversion -----
    const convertir = () => new Promise(async fini => {
      const barre = el("progress", { max: 1, value: 0 }), mot = el("p", { className: "mot", textContent: "Garde cette page ouverte et au premier plan." }), non = bouton("Annuler");
      const d = el("dialog", { className: "aide video" }, el("h2", { textContent: "Allègement de la vidéo…" }), mot, barre, el("div", { className: "bas" }, non));
      let c = null, arret = false;
      const annuler = () => { arret = true; if (c) c.cancel().catch(() => {}); };
      non.onclick = annuler; d.addEventListener("cancel", e => { e.preventDefault(); annuler(); });
      ouvrir(d);
      try {
        const [w, h] = taille(qualite), toile = el("canvas", { width: w, height: h }), x = toile.getContext("2d", { alpha: false });
        x.imageSmoothingQuality = "high";
        const sortie = new M.Output({ format: new M.Mp4OutputFormat({ fastStart: "in-memory" }), target: new M.BufferTarget() });
        c = await M.Conversion.init({
          input: entree(), output: sortie, tags: {}, audio: { discard: true },      // sans son, ni lieu ni date de tournage
          ...(debut > 0 || fin < duree ? { trim: { start: debut, end: fin } } : {}),
          video: {
            codec: "avc", quality: new M.Quality({ bitrate: Math.round(debit(qualite)) }), frameRate: IMAGES_S, forceTranscode: true, allowTransformationMetadata: false, processedWidth: w, processedHeight: h,
            // Redessinée : bonne taille, et couleurs normales pour les vidéos HDR de téléphone
            process: s => { s.draw(x, 0, 0, w, h); return new M.VideoSample(toile, { timestamp: s.timestamp, duration: s.duration }); },
          },
        });
        if (arret) throw 0;
        if (!c.isValid) throw new Error("conversion impossible : " + c.discardedTracks.map(t => t.reason).join(", "));
        const t0 = Date.now();
        c.onProgress = p => { barre.value = p; const s = (Date.now() - t0) / 1000; if (p > .05 && s > 3) mot.textContent = `${Math.round(p * 100)} %, encore ${temps(Math.round(s / p * (1 - p)))} environ. Garde cette page ouverte et au premier plan.`; };
        await c.execute();
        fermer(d);
        fini(new File([sortie.target.buffer], f.name.replace(/\.[^.]*$/, "") + ".mp4", { type: "video/mp4" }));
      } catch (e) {
        fermer(d);
        if (!arret) { console.warn("Vidéo non allégée :", f.name, e); probleme = "L'allègement n'a pas marché. Essaie avec Chrome ou Edge à jour, sur un ordinateur, ou avec un passage plus court."; }
        fini(null);
      }
    });

    // ----- 3. Résultat -----
    const comparer = legere => new Promise(fini => {
      const adresse = URL.createObjectURL(legere), film = el("video", { src: adresse, muted: true, playsInline: true, controls: true, loop: true, autoplay: true });
      const oui = bouton("Utiliser cette version", "oui"), revoir = bouton("Changer les réglages"), non = bouton("Annuler"), trop = legere.size > MAX;
      oui.disabled = trop;
      const d = el("dialog", { className: "aide video" }, el("h2", {}, `Version allégée : ${mo(legere.size)} au lieu de ${mo(f.size)}`),
        el("p", { className: "mot avis" }, trop ? `Encore trop lourde : ${mo(MAX)} au plus. Raccourcis le passage.` : legere.size >= f.size ? "Elle n'est pas plus légère que l'originale : l'originale convient peut-être mieux." : place(legere.size) || "Voici ce que verront tes visiteurs."),
        el("div", { className: "liste" }, film), el("div", { className: "bas" }, non, revoir, oui));
      const rendre = r => { film.pause(); film.removeAttribute("src"); film.load(); URL.revokeObjectURL(adresse); fermer(d); fini(r); };
      oui.onclick = () => rendre("oui"); revoir.onclick = () => rendre("revoir"); non.onclick = () => rendre(null);
      d.addEventListener("cancel", e => { e.preventDefault(); rendre(null); });
      ouvrir(d); oui.focus();
    });

    for (;;) {
      const r = await regler();
      if (!r) return null;
      if (r === "garder") return f;
      const legere = await convertir();
      if (!legere) continue;
      const suite = await comparer(legere);
      if (!suite) return null;
      if (suite === "oui") return legere;
    }
  };
})();
