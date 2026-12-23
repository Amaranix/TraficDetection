// Présentation de soutenance Vigie. Construire : node deck.js (depuis ce dossier, NODE_PATH vers pptxgenjs).
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const lu = require("react-icons/lu");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const HERE = __dirname;
const IMG = (f) => path.join(HERE, "img", f);
const F = JSON.parse(fs.readFileSync(path.join(HERE, "facts.json"), "utf8"));
const OUT = path.join(HERE, "..", "2_Presentation_Vigie.pptx");

const THEME = {
  name: "Vigie",
  headFontFace: "Bahnschrift SemiBold Condensed",
  bodyFontFace: "Segoe UI",
  colors: {
    dk1: "0E1013", lt1: "F2F2F2", dk2: "1A1D23", lt2: "9A9EA6",
    accent1: "FFB000", accent2: "2DBE60", accent3: "FF5A4F", accent4: "5AA9FF", accent5: "2A2E36", accent6: "C9CBD1",
    hlink: "FFB000", folHlink: "C98A00",
  },
};
const HEX = { bg: "0E1013", panel: "1A1D23", panel2: "22262E", line: "2A2E36", amber: "FFB000", text: "F2F2F2", muted: "9A9EA6", good: "2DBE60", bad: "FF5A4F", dim: "6B6F78" };
const HEAD = THEME.headFontFace, BODY = THEME.bodyFontFace;

async function icon(name, color = HEX.amber, px = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(lu[name], { color: "#" + color, size: px }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13,333 x 7,5 in
  pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
  pres.title = "Vigie : comptage et suivi de véhicules";
  pres.author = "Lamzouri Ishak, Amrani Ismail";
  pres.company = "EMSI";
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "CONTENU",
    background: { color: HEX.bg },
    objects: [
      { text: { text: "VIGIE · SUJET 21 · EMSI 5IIR IAD", options: { x: 0.6, y: 7.0, w: 6, h: 0.3, fontFace: HEAD, fontSize: 10, color: HEX.dim, charSpacing: 2, margin: 0 } } },
      { placeholder: { options: { name: "title", type: "title", x: 1.45, y: 0.5, w: 11.3, h: 0.75, fontFace: HEAD, fontSize: 34, color: HEX.text, align: "left", valign: "middle", margin: 0 }, text: "" } },
    ],
    slideNumber: { x: 12.2, y: 6.98, w: 0.55, h: 0.3, fontFace: HEAD, fontSize: 11, color: HEX.amber, align: "right" },
  });
  pres.defineSlideMaster({ title: "PLEIN", background: { color: HEX.bg }, objects: [] });

  // ---------- éléments réutilisables ----------
  const tile = (s, x, y, w, h, txt, size = 20) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.06, fill: { color: HEX.panel }, line: { color: HEX.line, width: 0.75 } });
    s.addText(txt, { x, y, w, h, align: "center", valign: "middle", fontFace: HEAD, fontSize: size, color: HEX.amber, bold: true, margin: 0, isTextBox: true });
    // trait de palette seulement sur les grandes tuiles : sur les petites il rend les chiffres illisibles
    if (h >= 0.9) s.addShape(pres.shapes.RECTANGLE, { x: x + 0.02, y: y + h / 2 - 0.008, w: w - 0.04, h: 0.016, fill: { color: HEX.bg }, line: { color: HEX.bg, width: 0 } });
  };
  const card = (s, x, y, w, h, fill = HEX.panel, lineColor = null) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: lineColor ? { color: lineColor, width: 1.25 } : { color: fill, width: 0 } });
  const text = (s, t, o) => s.addText(t, { fontFace: BODY, fontSize: 15, color: HEX.text, margin: 0, isTextBox: true, valign: "top", ...o });
  const head = (s, t, o) => s.addText(t, { fontFace: HEAD, fontSize: 20, color: HEX.text, margin: 0, isTextBox: true, valign: "top", ...o });
  // PowerPoint refuse les dimensions négatives : on retourne la forme à la place
  const arrow = (s, x, y, w, h, color = HEX.muted) =>
    s.addShape(pres.shapes.LINE, { x: Math.min(x, x + w), y: Math.min(y, y + h), w: Math.abs(w), h: Math.abs(h), flipH: w < 0, flipV: h < 0,
      line: { color, width: 2, endArrowType: "triangle" } });
  const slide = (num, title, notes) => {
    const s = pres.addSlide({ masterName: "CONTENU" });
    tile(s, 0.6, 0.55, 0.65, 0.65, num, 18);
    s.addText(title, { placeholder: "title" });
    if (notes) s.addNotes(notes);
    return s;
  };
  const I = {};
  for (const n of ["LuCar", "LuGauge", "LuTimer", "LuRoute", "LuShieldCheck", "LuCpu", "LuDatabase", "LuMonitor", "LuServer", "LuVideo",
    "LuTriangleAlert", "LuChartBar", "LuFileSpreadsheet", "LuEye", "LuHand", "LuClock", "LuCircleCheck", "LuFlaskConical", "LuContainer",
    "LuGitBranch", "LuMoon", "LuTarget", "LuLayers", "LuCamera", "LuBrain", "LuTrendingUp", "LuSparkles", "LuMapPin"]) I[n] = await icon(n);
  I.check = await icon("LuCircleCheck", HEX.good);
  I.cross = await icon("LuCircleX", HEX.bad);
  const ic = (s, n, x, y, size = 0.5) => s.addImage({ data: I[n], x, y, w: size, h: size });

  // =============== 1. Couverture ===============
  {
    const s = pres.addSlide({ masterName: "PLEIN" });
    card(s, 0.6, 0.5, 3.7, 1.78, "FFFFFF");
    s.addImage({ path: IMG("logo_emsi.png"), x: 0.75, y: 0.62, w: 3.4, h: 1.53, altText: "Logo EMSI" });
    s.addText("SOUTENANCE · SUJET 21", { x: 9.0, y: 0.75, w: 3.73, h: 0.4, align: "right", fontFace: HEAD, fontSize: 14, color: HEX.amber, charSpacing: 3, margin: 0, isTextBox: true });
    "VIGIE".split("").forEach((ch, i) => tile(s, 0.6 + i * 1.13, 2.85, 1.0, 1.3, ch, 48));
    s.addText("Comptage et suivi de véhicules\npar vision par ordinateur", { x: 0.6, y: 4.4, w: 8.3, h: 1.25, fontFace: HEAD, fontSize: 34, color: HEX.text, margin: 0, isTextBox: true, valign: "top" });
    // tableau de départs miniature
    card(s, 8.75, 2.85, 3.98, 2.8, HEX.panel);
    s.addText("AUTOROUTE · 35 PASSAGES RÉELS", { x: 9.0, y: 3.02, w: 3.6, h: 0.3, fontFace: HEAD, fontSize: 11, color: HEX.muted, charSpacing: 2, margin: 0, isTextBox: true });
    [["COMPTÉS", "35"], ["ERREURS", "0"], ["F1", "1,00"]].forEach(([k, v], i) => {
      const y = 3.45 + i * 0.7;
      s.addText(k, { x: 9.0, y, w: 1.6, h: 0.55, fontFace: HEAD, fontSize: 16, color: HEX.text, valign: "middle", margin: 0, isTextBox: true });
      v.split("").forEach((ch, j, arr) => tile(s, 12.48 - (arr.length - j) * 0.45, y, 0.4, 0.55, ch, 20));
    });
    [["RÉALISÉ PAR", "Lamzouri Ishak · Amrani Ismail"], ["ENCADRANTE", "Pr Houda Harkat"], ["FILIÈRE", "5IIR · Spécialité IAD · Groupe 3"], ["ANNÉE", "2026–2027"]].forEach(([k, v], i) => {
      const x = 0.6 + i * 3.08;
      s.addShape(pres.shapes.LINE, { x, y: 6.15, w: 2.85, h: 0, line: { color: HEX.line, width: 1 } });
      s.addText(k, { x, y: 6.27, w: 2.85, h: 0.28, fontFace: HEAD, fontSize: 11, color: HEX.dim, charSpacing: 2, margin: 0, isTextBox: true });
      s.addText(v, { x, y: 6.55, w: 2.95, h: 0.4, fontFace: HEAD, fontSize: 15, color: HEX.text, margin: 0, isTextBox: true });
    });
    s.addNotes("Bonjour. Nous sommes Lamzouri Ishak et Amrani Ismail, groupe 3 de 5IIR IAD. Notre projet, sujet 21, s'appelle Vigie : un système qui compte et suit les véhicules d'une vidéo de circulation. Sur une vidéo comptée à la main, il retrouve les 35 passages sans aucune erreur.");
  }

  // =============== 2. Plan ===============
  {
    const s = slide("00", "Plan", "Voici le déroulé : le besoin, le cahier des charges, l'architecture, les algorithmes, l'application, l'évaluation objective, puis la conclusion.");
    const rows = [["01", "Le besoin", "Pourquoi compter le trafic automatiquement"], ["02", "Le cahier des charges", "Sujet 21 et ce que nous avons ajouté"],
      ["03", "Architecture", "Interface, serveur, processus d'analyse"], ["04", "Algorithmes", "Détection, suivi, comptage, mesures"],
      ["05", "L'application", "Démonstration en vidéo"], ["06", "Évaluation", "Deux méthodes face à un comptage manuel"], ["07", "Conclusion", "Limites et perspectives"]];
    card(s, 0.6, 1.6, 12.13, 5.1, HEX.panel);
    rows.forEach(([n, t, d], i) => {
      const y = 1.83 + i * 0.68;
      tile(s, 0.9, y, 0.62, 0.52, n, 16);
      s.addText(t, { x: 1.8, y, w: 4.2, h: 0.52, fontFace: HEAD, fontSize: 21, color: HEX.text, valign: "middle", margin: 0, isTextBox: true });
      s.addText(d, { x: 6.1, y, w: 6.3, h: 0.52, fontFace: BODY, fontSize: 15, color: HEX.muted, valign: "middle", margin: 0, isTextBox: true });
    });
  }

  // =============== 3. Le besoin ===============
  {
    const s = slide("01", "Compter le trafic à la main ne passe pas à l'échelle", "Aujourd'hui, les comptages de trafic sont encore souvent faits par des agents, quelques heures par an. C'est lent, coûteux, et les erreurs de fatigue sont inévitables. Pourtant, les caméras sont déjà partout. Il manque le logiciel qui transforme la vidéo en chiffres.");
    const items = [["LuHand", "Lent et coûteux", "Des agents comptent pendant quelques heures, puis tout s'arrête"], ["LuTriangleAlert", "Sujet aux erreurs", "Fatigue, véhicules rapprochés, plusieurs voies à surveiller"],
      ["LuCamera", "Les caméras existent déjà", "Vidéosurveillance, chantiers, drones : l'image est là, pas les chiffres"]];
    items.forEach(([n, t, d], i) => {
      const x = 0.6 + i * 4.1;
      card(s, x, 1.75, 3.85, 2.9, HEX.panel);
      s.addShape(pres.shapes.OVAL, { x: x + 0.35, y: 2.05, w: 0.95, h: 0.95, fill: { color: HEX.panel2 }, line: { color: HEX.line, width: 1 } });
      ic(s, n, x + 0.55, 2.25, 0.55);
      head(s, t, { x: x + 0.35, y: 3.2, w: 3.2, h: 0.45, fontSize: 22 });
      text(s, d, { x: x + 0.35, y: 3.7, w: 3.2, h: 0.85, fontSize: 14, color: HEX.muted });
    });
    card(s, 0.6, 5.0, 12.13, 1.55, HEX.panel2, HEX.amber);
    ic(s, "LuTarget", 0.95, 5.47, 0.6);
    s.addText([{ text: "Objectif : ", options: { color: HEX.amber, bold: true } }, { text: "transformer une vidéo de trafic en chiffres fiables (combien, dans quel sens, de quel type, à quelle vitesse), sur un ordinateur ordinaire, sans carte graphique." }],
      { x: 1.85, y: 5.15, w: 10.6, h: 1.25, fontFace: BODY, fontSize: 18, color: HEX.text, valign: "middle", margin: 0, isTextBox: true });
  }

  // =============== 4. Cahier des charges ===============
  {
    const s = slide("02", "Sujet 21 : la chaîne demandée, implémentée à l'identique", "Le cahier des charges impose quatre étapes. Nous les avons toutes implémentées dans un mode « classique ». La seule différence volontaire : le point suivi est le bas de la boîte, le contact avec la route, plus juste avec la perspective. La base Kaggle suggérée n'existe plus, nous l'avons remplacée par des vidéos équivalentes.");
    const steps = [["1", "Prétraitement", "Soustraction de fond MOG2", "MOG2 OpenCV, ombres retirées"], ["2", "Extraction", "Contours et centroïdes", "Morphologie, contours ≥ 0,15 % de l'image"],
      ["3", "Association", "Ligne virtuelle, distance", "Plus proche voisin, < 6 % de la diagonale"], ["4", "Reconnaissance", "Trajectoires, compteur", "IN / OUT, anti-double comptage"]];
    steps.forEach(([n, k, d, v], i) => {
      const x = 0.6 + i * 3.08;
      s.addShape(i === 0 ? pres.shapes.PENTAGON : pres.shapes.CHEVRON, { x, y: 1.75, w: 2.95, h: 1.0, fill: { color: HEX.amber }, line: { color: HEX.amber, width: 0 } });
      s.addText(`${n}. ${k}`, { x: x + (i === 0 ? 0.25 : 0.62), y: 1.75, w: 2.1, h: 1.0, fontFace: HEAD, fontSize: 20, color: HEX.bg, bold: true, valign: "middle", margin: 0, isTextBox: true });
      card(s, x, 3.0, 2.85, 2.25, HEX.panel);
      s.addText("DEMANDÉ", { x: x + 0.25, y: 3.18, w: 2.4, h: 0.25, fontFace: HEAD, fontSize: 11, color: HEX.dim, charSpacing: 2, margin: 0, isTextBox: true });
      head(s, d, { x: x + 0.25, y: 3.45, w: 2.4, h: 0.65, fontSize: 18 });
      s.addText("DANS VIGIE", { x: x + 0.25, y: 4.15, w: 2.4, h: 0.25, fontFace: HEAD, fontSize: 11, color: HEX.amber, charSpacing: 2, margin: 0, isTextBox: true });
      text(s, v, { x: x + 0.25, y: 4.42, w: 2.15, h: 0.75, fontSize: 13, color: HEX.muted });
      s.addImage({ data: I.check, x: x + 2.33, y: 4.62, w: 0.4, h: 0.4 });
    });
    card(s, 0.6, 5.55, 12.13, 1.05, HEX.panel2);
    s.addText([{ text: "En plus : ", options: { color: HEX.amber, bold: true } }, { text: "une seconde méthode (YOLOv8m + ByteTrack), plusieurs lignes, vitesse, congestion, files d'attente, trajets, floutage, application web et évaluation objective." }],
      { x: 0.95, y: 5.6, w: 11.5, h: 0.95, fontFace: BODY, fontSize: 16, color: HEX.text, valign: "middle", margin: 0, isTextBox: true });
  }

  // =============== 5. Solution ===============
  {
    const s = slide("02", "Vigie : une vidéo en entrée, des indicateurs en sortie", "Le principe tient en une image : on donne une vidéo, on dessine des lignes sur la première image, et Vigie restitue six familles d'indicateurs. Deux méthodes sont au choix : la classique et la nôtre.");
    card(s, 0.6, 2.55, 2.6, 2.4, HEX.panel);
    ic(s, "LuVideo", 1.55, 2.85, 0.7);
    head(s, "Vidéo de trafic", { x: 0.6, y: 3.75, w: 2.6, h: 0.45, align: "center", fontSize: 20 });
    text(s, "caméra fixe en hauteur\nMP4, AVI, MOV, MKV", { x: 0.6, y: 4.2, w: 2.6, h: 0.65, align: "center", fontSize: 12, color: HEX.muted });
    arrow(s, 3.3, 3.75, 0.75, 0);
    card(s, 4.15, 2.2, 3.2, 3.1, HEX.panel2, HEX.amber);
    "VIGIE".split("").forEach((ch, i) => tile(s, 4.45 + i * 0.53, 2.55, 0.47, 0.65, ch, 24));
    text(s, "Détection\nSuivi\nComptage\nMesures", { x: 4.45, y: 3.45, w: 2.6, h: 1.5, fontSize: 15, color: HEX.text, align: "center" });
    arrow(s, 7.45, 3.75, 0.75, 0);
    const outs = [["LuRoute", "Passages IN / OUT", "par ligne"], ["LuCar", "Type de véhicule", "voiture, moto, bus, camion"], ["LuGauge", "Vitesse estimée", "au passage"],
      ["LuChartBar", "Congestion", "fluide, dense, bouché"], ["LuTimer", "Files d'attente", "aux feux"], ["LuMapPin", "Trajets", "origine → destination"]];
    outs.forEach(([n, t, d], i) => {
      const x = 8.3 + (i % 2) * 2.25, y = 1.75 + Math.floor(i / 2) * 1.35;
      card(s, x, y, 2.13, 1.2, HEX.panel);
      ic(s, n, x + 0.2, y + 0.2, 0.42);
      head(s, t, { x: x + 0.2, y: y + 0.65, w: 1.85, h: 0.3, fontSize: 14 });
      text(s, d, { x: x + 0.2, y: y + 0.92, w: 1.85, h: 0.25, fontSize: 10.5, color: HEX.muted });
    });
    text(s, "Deux méthodes au choix dans l'interface : classique (MOG2) ou YOLOv8m + ByteTrack", { x: 0.6, y: 6.05, w: 12.13, h: 0.4, fontSize: 15, color: HEX.muted, align: "center" });
  }

  // =============== 6. Architecture ===============
  {
    const s = slide("03", "Trois blocs indépendants", "L'interface React tourne dans le navigateur. Le serveur FastAPI reçoit les vidéos et gère une file d'analyses. Chaque analyse tourne dans un processus séparé : le calcul ne bloque jamais le serveur, et fermer le navigateur n'arrête rien. Les résultats vont dans SQLite, en mode WAL, et dans un dossier de fichiers.");
    const boxes = [[0.6, "LuMonitor", "Navigateur", "Interface React", "React 19 · TypeScript · Vite\néditeur, suivi en direct, résultats", HEX.panel, null],
      [4.85, "LuServer", "Serveur", "API FastAPI", "vidéos, analyses, fichiers\nfile d'attente : une à la fois", HEX.panel, null],
      [9.1, "LuCpu", "Processus d'analyse", "Pipeline vidéo", "OpenCV · YOLOv8m ou MOG2\nun processus par analyse", HEX.panel2, HEX.amber]];
    boxes.forEach(([x, n, k, t, d, fill, ln]) => {
      card(s, x, 1.7, 3.63, 2.15, fill, ln);
      ic(s, n, x + 0.3, 1.95, 0.5);
      s.addText(k.toUpperCase(), { x: x + 0.95, y: 1.97, w: 2.5, h: 0.25, fontFace: HEAD, fontSize: 11, color: HEX.dim, charSpacing: 2, margin: 0, isTextBox: true });
      head(s, t, { x: x + 0.95, y: 2.2, w: 2.5, h: 0.4, fontSize: 21 });
      text(s, d, { x: x + 0.3, y: 2.85, w: 3.15, h: 0.85, fontSize: 13, color: HEX.muted });
    });
    arrow(s, 4.28, 2.55, 0.52, 0, HEX.amber); arrow(s, 4.8, 3.15, -0.52, 0);
    text(s, "/api", { x: 4.25, y: 2.18, w: 0.6, h: 0.3, fontSize: 11, color: HEX.amber, align: "center" });
    arrow(s, 8.53, 2.75, 0.52, 0, HEX.amber);
    text(s, "lance", { x: 8.45, y: 2.38, w: 0.7, h: 0.3, fontSize: 11, color: HEX.amber, align: "center" });
    const store = [[4.85, "LuDatabase", "SQLite (WAL)", "sessions · passages · alertes\ncongestion · files d'attente"], [9.1, "LuFileSpreadsheet", "Fichiers de résultats", "vidéo annotée · CSV · JSON\nExcel · carte de chaleur"]];
    store.forEach(([x, n, t, d]) => {
      card(s, x, 4.55, 3.63, 1.85, HEX.panel);
      ic(s, n, x + 0.3, 4.8, 0.45);
      head(s, t, { x: x + 0.95, y: 4.85, w: 2.5, h: 0.4, fontSize: 19 });
      text(s, d, { x: x + 0.3, y: 5.45, w: 3.15, h: 0.8, fontSize: 13, color: HEX.muted });
    });
    arrow(s, 10.9, 3.88, 0, 0.62, HEX.amber); arrow(s, 9.6, 3.88, -2.4, 0.62, HEX.amber);
    arrow(s, 6.2, 4.52, 0, -0.62);
    card(s, 0.6, 4.55, 3.63, 1.85, HEX.panel2);
    head(s, "Pourquoi un processus séparé ?", { x: 0.9, y: 4.75, w: 3.1, h: 0.4, fontSize: 17, color: HEX.amber });
    text(s, "Le calcul sature le CPU : le serveur reste réactif, une erreur n'arrête pas tout, et l'analyse survit à la fermeture du navigateur.", { x: 0.9, y: 5.2, w: 3.1, h: 1.1, fontSize: 12.5, color: HEX.text });
  }

  // =============== 7. Pipeline ===============
  {
    const s = slide("04", "Le pipeline, appliqué à chaque image", "Chaque image passe par les mêmes étapes : lecture et redimensionnement à 960 pixels, détection, suivi, comptage sur les lignes, puis les mesures. Ensuite on floute, on annote, et on écrit les résultats.");
    const st = [["01", "Lecture", "960 px de large"], ["02", "Détection", "YOLOv8m ou MOG2"], ["03", "Suivi", "ByteTrack ou distance"], ["04", "Comptage", "ligne virtuelle"], ["05", "Mesures", "vitesse, congestion, files"]];
    st.forEach(([n, t, d], i) => {
      const x = 0.6 + i * 2.5;
      card(s, x, 1.85, 2.2, 2.2, HEX.panel);
      tile(s, x + 0.25, 2.1, 0.62, 0.52, n, 16);
      head(s, t, { x: x + 0.25, y: 2.85, w: 1.8, h: 0.45, fontSize: 21 });
      text(s, d, { x: x + 0.25, y: 3.35, w: 1.8, h: 0.6, fontSize: 13, color: HEX.muted });
      if (i < 4) arrow(s, x + 2.22, 2.95, 0.26, 0, HEX.amber);
    });
    const st2 = [["06", "Floutage", "plaques et têtes pixellisées"], ["07", "Annotation", "boîtes, trajectoires, compteurs"], ["08", "Sorties", "SQLite, MP4, CSV, JSON, Excel"]];
    st2.forEach(([n, t, d], i) => {
      const x = 0.6 + i * 4.18;
      card(s, x, 4.55, 3.9, 1.6, i === 2 ? HEX.panel2 : HEX.panel, i === 2 ? HEX.amber : null);
      tile(s, x + 0.25, 4.8, 0.62, 0.52, n, 16);
      head(s, t, { x: x + 1.1, y: 4.8, w: 2.6, h: 0.5, fontSize: 21, valign: "middle" });
      text(s, d, { x: x + 0.25, y: 5.5, w: 3.5, h: 0.5, fontSize: 13, color: HEX.muted });
      if (i < 2) arrow(s, x + 3.92, 5.35, 0.24, 0, HEX.amber);
    });
    text(s, "Les deux méthodes partagent tout, sauf les étapes 02 et 03.", { x: 0.6, y: 6.4, w: 12.13, h: 0.35, fontSize: 14, color: HEX.muted, align: "center" });
  }

  // =============== 8. Deux méthodes ===============
  {
    const s = slide("04", "Deux méthodes, un seul pipeline", "En haut, la méthode du cahier des charges : on modélise le fond, on isole ce qui bouge, on regroupe en contours, on associe par distance. En bas, notre méthode : YOLOv8m reconnaît chaque véhicule et son type, ByteTrack le suit. Le comptage est strictement le même : c'est ce qui rend la comparaison équitable.");
    const lanes = [["CLASSIQUE · CAHIER DES CHARGES", HEX.muted, HEX.panel, null, [["Soustraction de fond", "MOG2, ombres retirées"], ["Contours", "morphologie, aire minimale"], ["Suivi par distance", "plus proche centroïde"], ["Comptage", "type inconnu"]]],
      ["NOTRE MÉTHODE · YOLOv8m + BYTETRACK", HEX.amber, HEX.panel2, HEX.amber, [["Redimensionnement", "960 px de large"], ["Détection YOLOv8m", "boîte + type + confiance"], ["Suivi ByteTrack", "Kalman, IoU, 2 passes"], ["Comptage", "avec le type"]]]];
    lanes.forEach(([label, col, fill, ln, steps], li) => {
      const y = 1.7 + li * 2.55;
      s.addText(label, { x: 0.6, y, w: 12, h: 0.35, fontFace: HEAD, fontSize: 14, color: col, charSpacing: 2, margin: 0, isTextBox: true });
      steps.forEach(([t, d], i) => {
        const x = 0.6 + i * 3.08;
        card(s, x, y + 0.45, 2.8, 1.55, fill, ln);
        head(s, t, { x: x + 0.25, y: y + 0.65, w: 2.4, h: 0.45, fontSize: 19 });
        text(s, d, { x: x + 0.25, y: y + 1.15, w: 2.4, h: 0.6, fontSize: 13, color: HEX.muted });
        if (i < 3) arrow(s, x + 2.82, y + 1.22, 0.24, 0, col);
      });
    });
  }

  // =============== 9. Comptage ===============
  {
    const s = slide("04", "Compter : un changement de côté de la ligne", "Le comptage repose sur un produit vectoriel. Son signe dit de quel côté de la ligne se trouve le véhicule. Quand le signe change entre deux images, la ligne est franchie. Trois garde-fous : on ne compte qu'entre les deux extrémités, on conserve le côté précédent si le point est pile sur la ligne, et on attend cinq images avant de recompter le même véhicule.");
    card(s, 0.6, 1.7, 6.0, 4.9, HEX.panel);
    s.addShape(pres.shapes.LINE, { x: 1.1, y: 4.15, w: 5.0, h: 0, line: { color: HEX.good, width: 4 } });
    s.addShape(pres.shapes.OVAL, { x: 1.0, y: 4.05, w: 0.2, h: 0.2, fill: { color: HEX.good }, line: { color: HEX.good, width: 0 } });
    s.addShape(pres.shapes.OVAL, { x: 6.0, y: 4.05, w: 0.2, h: 0.2, fill: { color: HEX.good }, line: { color: HEX.good, width: 0 } });
    head(s, "P1", { x: 0.85, y: 4.35, w: 0.5, h: 0.35, fontSize: 16 }); head(s, "P2", { x: 5.85, y: 4.35, w: 0.5, h: 0.35, fontSize: 16 });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.0, y: 2.4, w: 0.95, h: 0.7, rectRadius: 0.06, fill: { color: HEX.panel }, line: { color: HEX.muted, width: 1.5, dashType: "dash" } });
    text(s, "image t−1", { x: 4.1, y: 2.55, w: 1.5, h: 0.35, fontSize: 12, color: HEX.muted });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 3.15, y: 4.5, w: 0.95, h: 0.7, rectRadius: 0.06, fill: { color: HEX.amber }, line: { color: HEX.amber, width: 0 } });
    text(s, "image t", { x: 4.25, y: 4.68, w: 1.5, h: 0.35, fontSize: 12, color: HEX.text });
    arrow(s, 3.5, 3.15, 0.1, 1.3, "5AA9FF");
    text(s, "point suivi = bas de la boîte (contact avec la route)", { x: 0.9, y: 5.75, w: 5.4, h: 0.5, fontSize: 12.5, color: HEX.muted, align: "center" });
    card(s, 6.9, 1.7, 5.83, 1.75, HEX.panel2, HEX.amber);
    s.addText("s = signe( (C − P1) × (P2 − P1) )", { x: 7.15, y: 1.9, w: 5.4, h: 0.6, fontFace: "Consolas", fontSize: 20, color: HEX.amber, margin: 0, isTextBox: true, valign: "middle" });
    text(s, "s change de signe entre deux images → la ligne est franchie ; le sens (IN ou OUT) suit la flèche de la ligne.", { x: 7.15, y: 2.55, w: 5.4, h: 0.8, fontSize: 14 });
    const g = [["Segment, pas droite", "Compté seulement entre P1 et P2 : une ligne par voie possible"], ["Point pile sur la ligne", "Le côté précédent est conservé : aucun passage perdu"], ["Délai de 5 images", "Un véhicule qui oscille n'est compté qu'une fois"]];
    g.forEach(([t, d], i) => {
      const y = 3.7 + i * 0.98;
      s.addImage({ data: I.check, x: 6.95, y: y + 0.05, w: 0.38, h: 0.38 });
      head(s, t, { x: 7.5, y, w: 5.2, h: 0.4, fontSize: 18 });
      text(s, d, { x: 7.5, y: y + 0.42, w: 5.2, h: 0.45, fontSize: 13, color: HEX.muted });
    });
  }

  // =============== 10. Suivi ===============
  {
    const s = slide("04", "Suivre : un identifiant stable par véhicule", "Pour compter un véhicule une seule fois, il faut le reconnaître d'une image à l'autre. ByteTrack prédit la position de chaque véhicule avec un filtre de Kalman, puis associe les détections en deux passes : d'abord les détections sûres, puis les détections de faible confiance, qui permettent de retrouver un véhicule partiellement caché. Le type est stabilisé par un vote sur 30 images.");
    const fl = [["Prédire", "Filtre de Kalman : où sera chaque véhicule à l'image suivante ?"], ["Associer (1)", "Détections sûres ↔ prédictions, par recouvrement (IoU)"], ["Associer (2)", "Détections faibles : véhicules partiellement cachés"], ["Identifier", "Identifiant stable, gardé 30 images si le véhicule disparaît"]];
    fl.forEach(([t, d], i) => {
      const x = 0.6 + i * 3.08;
      card(s, x, 1.8, 2.8, 2.35, HEX.panel);
      tile(s, x + 0.25, 2.05, 0.52, 0.52, String(i + 1), 16);
      head(s, t, { x: x + 0.95, y: 2.05, w: 1.7, h: 0.52, fontSize: 20, valign: "middle" });
      text(s, d, { x: x + 0.25, y: 2.8, w: 2.35, h: 1.2, fontSize: 13.5, color: HEX.muted });
      if (i < 3) arrow(s, x + 2.82, 2.97, 0.24, 0, HEX.amber);
    });
    card(s, 0.6, 4.5, 12.13, 2.05, HEX.panel2, HEX.amber);
    ic(s, "LuLayers", 0.95, 4.8, 0.55);
    head(s, "Le vote de classe", { x: 1.7, y: 4.8, w: 4, h: 0.5, fontSize: 21, color: HEX.amber, valign: "middle" });
    text(s, "Un bus vu de loin est parfois détecté comme une voiture. Pour chaque identifiant, Vigie garde les 30 dernières détections et retient la classe au plus grand poids : poids = surface de la boîte × confiance. Les vues proches et nettes l'emportent.", { x: 1.7, y: 5.35, w: 10.7, h: 1.05, fontSize: 14.5 });
  }

  // =============== 11. Indicateurs ===============
  {
    const s = slide("04", "Au-delà du comptage : quatre indicateurs de trafic", "Grâce au suivi, Vigie mesure aussi la vitesse, estimée à partir de la taille connue des véhicules ; la congestion, chaque seconde ; les files d'attente aux feux ; et les trajets entre lignes. Trois alertes : vitesse, contresens et bouchon de plus de 10 secondes.");
    const cards = [["LuGauge", "Vitesse", "Taille réelle des véhicules comme règle (voiture 4,5 m). Lissée sur 15 images, bornée de 5 à 160 km/h."],
      ["LuChartBar", "Congestion", "Chaque seconde : fluide, dense ou bouché, selon l'occupation et la vitesse moyenne."],
      ["LuTimer", "Files d'attente", "Zone avant un feu : véhicules arrêtés et durée de chaque arrêt."],
      ["LuMapPin", "Trajets", "Matrice origine-destination entre les lignes franchies, par type."]];
    cards.forEach(([n, t, d], i) => {
      const x = 0.6 + i * 3.08;
      card(s, x, 1.75, 2.85, 3.3, HEX.panel);
      s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: 2.05, w: 0.85, h: 0.85, fill: { color: HEX.panel2 }, line: { color: HEX.line, width: 1 } });
      ic(s, n, x + 0.48, 2.23, 0.5);
      head(s, t, { x: x + 0.3, y: 3.1, w: 2.4, h: 0.45, fontSize: 21 });
      text(s, d, { x: x + 0.3, y: 3.6, w: 2.35, h: 1.35, fontSize: 13, color: HEX.muted });
    });
    s.addText("ALERTES", { x: 0.6, y: 5.45, w: 2, h: 0.3, fontFace: HEAD, fontSize: 13, color: HEX.dim, charSpacing: 2, margin: 0, isTextBox: true });
    [["Vitesse", "au-delà de la limite réglée"], ["Contresens", "passage dans le sens interdit"], ["Bouchon", "« bouché » 10 s d'affilée"]].forEach(([t, d], i) => {
      const x = 0.6 + i * 4.1;
      card(s, x, 5.85, 3.85, 0.75, HEX.panel2);
      ic(s, "LuTriangleAlert", x + 0.2, 6.03, 0.38);
      s.addText([{ text: t + "  ", options: { fontFace: HEAD, fontSize: 17, color: HEX.amber, bold: true } }, { text: d, options: { fontSize: 13, color: HEX.muted } }],
        { x: x + 0.75, y: 5.85, w: 3.0, h: 0.75, fontFace: BODY, valign: "middle", margin: 0, isTextBox: true });
    });
  }

  // =============== 12. Application ===============
  {
    const s = slide("05", "Une application web complète", "L'interface reprend l'univers d'un tableau des départs. Quatre pages : le tableau des analyses avec le suivi en direct, la nouvelle analyse avec l'éditeur de lignes, les résultats en cinq onglets, et la comparaison de deux analyses.");
    s.addImage({ path: IMG("ecran_tableau.png"), x: 0.6, y: 1.7, w: 7.6, h: 4.75, altText: "Tableau des analyses de Vigie", sizing: { type: "cover", w: 7.6, h: 4.75 } });
    const pages = [["Tableau des analyses", "suivi en direct, file d'attente"], ["Nouvelle analyse", "lignes et zones dessinées sur l'image"], ["Résultats", "5 onglets, relecture vidéo des passages"], ["Comparer", "deux analyses côte à côte"]];
    pages.forEach(([t, d], i) => {
      const y = 1.7 + i * 1.22;
      card(s, 8.55, y, 4.18, 1.05, HEX.panel);
      tile(s, 8.75, y + 0.25, 0.55, 0.55, String(i + 1), 16);
      head(s, t, { x: 9.5, y: y + 0.15, w: 3.1, h: 0.4, fontSize: 18 });
      text(s, d, { x: 9.5, y: y + 0.55, w: 3.1, h: 0.4, fontSize: 12.5, color: HEX.muted });
    });
  }

  // =============== 13. Démonstration ===============
  {
    const s = pres.addSlide({ masterName: "PLEIN" });
    "DÉMO".split("").forEach((ch, i) => tile(s, 0.6 + i * 1.13, 1.6, 1.0, 1.3, ch, 48));
    s.addText("Démonstration", { x: 0.6, y: 3.25, w: 9, h: 0.9, fontFace: HEAD, fontSize: 44, color: HEX.text, margin: 0, isTextBox: true });
    s.addText("Le logiciel réel, de bout en bout, puis le comparatif des deux méthodes", { x: 0.6, y: 4.15, w: 9.5, h: 0.5, fontFace: BODY, fontSize: 18, color: HEX.muted, margin: 0, isTextBox: true });
    [["LuRoute", "Autoroute", "trafic fluide"], ["LuMapPin", "Carrefour de jour", "bus, foule"], ["LuMoon", "Carrefour de nuit", "lumières"], ["LuTimer", "Pont embouteillé", "drone mobile"]].forEach(([n, t, d], i) => {
      const x = 0.6 + i * 3.08;
      card(s, x, 5.2, 2.85, 1.25, HEX.panel);
      ic(s, n, x + 0.25, 5.45, 0.5);
      s.addText(t, { x: x + 0.95, y: 5.38, w: 1.85, h: 0.45, fontFace: HEAD, fontSize: 17, color: HEX.text, margin: 0, isTextBox: true, valign: "middle" });
      s.addText(d, { x: x + 0.95, y: 5.82, w: 1.85, h: 0.4, fontFace: BODY, fontSize: 12.5, color: HEX.muted, margin: 0, isTextBox: true });
    });
    s.addText("VIGIE · SUJET 21 · EMSI 5IIR IAD", { x: 0.6, y: 7.0, w: 6, h: 0.3, fontFace: HEAD, fontSize: 10, color: HEX.dim, charSpacing: 2, margin: 0, isTextBox: true });
    s.addNotes("Place à la démonstration. La vidéo montre le vrai logiciel : création d'une analyse, suivi en direct, résultats, puis quatre situations différentes et le comparatif des deux méthodes.");
  }

  // =============== 14. Protocole ===============
  {
    const s = slide("06", "Une vérité terrain comptée à la main", "Pour comparer objectivement, il faut un comptage de référence. Sur la vidéo d'autoroute, on prend la rangée de pixels de la ligne de comptage et on l'empile image après image. Chaque véhicule qui passe y laisse une trace. On compte 35 traces : 21 montantes et 14 descendantes. Chaque passage détecté par une méthode est ensuite apparié à un passage réel.");
    s.addImage({ path: IMG("balayage.png"), x: 0.6, y: 1.7, w: 7.4, h: 3.22, altText: "Image de balayage temporel de la ligne de comptage" });
    text(s, "Image de balayage temporel : de 0 s (en haut) à 16 s (en bas), une trace = un véhicule.", { x: 0.6, y: 5.0, w: 7.4, h: 0.4, fontSize: 12, color: HEX.muted });
    const st = [["Rangée de pixels de la ligne", "empilée image après image"], ["Une trace = un passage", "compté à la main, vérifié sur la vidéo"], ["Appariement automatique", "même sens, ± 0,6 s, ± 90 px"]];
    st.forEach(([t, d], i) => {
      const y = 1.7 + i * 1.05;
      card(s, 8.35, y, 4.38, 0.9, HEX.panel);
      tile(s, 8.55, y + 0.19, 0.52, 0.52, String(i + 1), 16);
      head(s, t, { x: 9.25, y: y + 0.1, w: 3.4, h: 0.38, fontSize: 16.5 });
      text(s, d, { x: 9.25, y: y + 0.48, w: 3.4, h: 0.35, fontSize: 12.5, color: HEX.muted });
    });
    card(s, 8.35, 4.95, 4.38, 1.6, HEX.panel2, HEX.amber);
    s.addText("35", { x: 8.6, y: 5.05, w: 1.6, h: 1.4, fontFace: HEAD, fontSize: 60, color: HEX.amber, bold: true, margin: 0, isTextBox: true, valign: "middle" });
    text(s, "passages réels\n21 montants · 14 descendants", { x: 10.2, y: 5.3, w: 2.45, h: 0.95, fontSize: 14.5 });
    text(s, "Vidéo : autoroute, 16,3 s, 407 images. Relevé : docs/verite_terrain_autoroute.json", { x: 0.6, y: 5.55, w: 7.4, h: 0.9, fontSize: 12, color: HEX.dim });
  }

  // =============== 15. Résultats ===============
  {
    const s = slide("06", "Résultat : 0 erreur contre 4", "Les deux méthodes voient tous les véhicules de cette scène : le rappel vaut 1. Mais la méthode classique compte quatre véhicules deux fois, quand MOG2 coupe un véhicule et son ombre en deux contours. Elle dépasse de 11,4 % le comptage réel ; notre méthode tombe juste, 35 sur 35. Le critère de 5 % d'écart est respecté par notre méthode, pas par la classique.");
    const big = [["CLASSIQUE (MOG2)", "39", "comptés · +11,4 %", "4 doubles comptages", HEX.panel, null, HEX.text], ["YOLOv8m + BYTETRACK", "35", "comptés · 0 %", "aucune erreur", HEX.panel2, HEX.amber, HEX.amber]];
    big.forEach(([k, v, d, e, fill, ln, col], i) => {
      const y = 1.7 + i * 2.5;
      card(s, 0.6, y, 5.1, 2.25, fill, ln);
      s.addText(k, { x: 0.9, y: y + 0.2, w: 4.6, h: 0.3, fontFace: HEAD, fontSize: 13, color: i ? HEX.amber : HEX.muted, charSpacing: 2, margin: 0, isTextBox: true });
      s.addText(v, { x: 0.9, y: y + 0.55, w: 1.9, h: 1.45, fontFace: HEAD, fontSize: 72, color: col, bold: true, margin: 0, isTextBox: true, valign: "middle" });
      text(s, d, { x: 2.85, y: y + 0.75, w: 2.7, h: 0.4, fontSize: 15 });
      s.addImage({ data: i ? I.check : I.cross, x: 2.85, y: y + 1.3, w: 0.38, h: 0.38 });
      text(s, e, { x: 3.35, y: y + 1.32, w: 2.3, h: 0.38, fontSize: 15, color: i ? HEX.good : HEX.bad });
    });
    s.addChart(pres.charts.BAR, [
      { name: "Classique (MOG2)", labels: ["Précision", "Rappel", "F1"], values: [0.897, 1.0, 0.946] },
      { name: "YOLOv8m + ByteTrack", labels: ["Précision", "Rappel", "F1"], values: [1.0, 1.0, 1.0] },
    ], {
      x: 6.0, y: 1.7, w: 6.73, h: 4.75, barDir: "col", barGapWidthPct: 60,
      chartColors: ["6B6F78", "FFB000"], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.000",
      dataLabelColor: "F2F2F2", dataLabelFontSize: 12, dataLabelFontFace: "+mn-lt",
      valAxisMinVal: 0.8, valAxisMaxVal: 1.04, valAxisMajorUnit: 0.05, valAxisLabelFormatCode: "0.00",
      valAxisLabelColor: "9A9EA6", catAxisLabelColor: "F2F2F2", valAxisLabelFontSize: 11, catAxisLabelFontSize: 14,
      valAxisLabelFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt",
      valGridLine: { color: "2A2E36", size: 0.75 }, catGridLine: { style: "none" },
      showLegend: true, legendPos: "b", legendColor: "F2F2F2", legendFontSize: 12, legendFontFace: "+mn-lt",
      showTitle: true, title: "Autoroute · 35 passages réels", titleColor: "9A9EA6", titleFontSize: 13, titleFontFace: "+mj-lt",
    });
  }

  // =============== 16. Situations difficiles ===============
  {
    const s = slide("06", "Situations difficiles : la méthode classique décroche", "Sur trois scènes plus difficiles, sans comptage manuel, on compare ce que chaque méthode est capable de voir. La nuit, la méthode classique rate la plupart des véhicules. En plein jour, elle prend la foule et les façades pour des véhicules. Sur le pont, filmé par un drone qui bouge, elle détecte les immeubles : c'est hors des hypothèses de MOG2, qui suppose une caméra fixe. YOLO, lui, ne détecte que des véhicules et donne leur type.");
    F.scenes.forEach((sc, i) => {
      const x = 0.6 + i * 4.1;
      card(s, x, 1.7, 3.85, 4.95, HEX.panel);
      s.addImage({ path: IMG(sc.image), x: x + 0.2, y: 1.9, w: 3.45, h: 0.97, altText: sc.name + " : méthode classique à gauche, YOLOv8m à droite" });
      text(s, "classique", { x: x + 0.2, y: 2.9, w: 1.7, h: 0.25, fontSize: 10, color: HEX.dim });
      text(s, "YOLOv8m", { x: x + 1.95, y: 2.9, w: 1.7, h: 0.25, fontSize: 10, color: HEX.amber });
      head(s, sc.name, { x: x + 0.2, y: 3.2, w: 3.45, h: 0.4, fontSize: 19 });
      text(s, sc.desc, { x: x + 0.2, y: 3.6, w: 3.45, h: 0.3, fontSize: 11.5, color: HEX.muted });
      const [seen, passages] = sc.rows;
      [[I.cross, seen[1], HEX.text], [I.check, seen[2], HEX.amber]].forEach(([im, t, col], j) => {
        const yy = 4.1 + j * 0.62;
        s.addImage({ data: im, x: x + 0.2, y: yy + 0.03, w: 0.3, h: 0.3 });
        text(s, t, { x: x + 0.62, y: yy, w: 3.05, h: 0.55, fontSize: 13, color: col });
      });
      s.addShape(pres.shapes.LINE, { x: x + 0.2, y: 5.45, w: 3.45, h: 0, line: { color: HEX.line, width: 0.75 } });
      text(s, "Passages comptés", { x: x + 0.2, y: 5.55, w: 3.45, h: 0.3, fontSize: 11.5, color: HEX.muted });
      text(s, passages[1], { x: x + 0.2, y: 5.85, w: 1.6, h: 0.55, fontSize: 24, color: HEX.text, fontFace: HEAD });
      text(s, passages[2], { x: x + 1.95, y: 5.85, w: 1.7, h: 0.55, fontSize: 24, color: HEX.amber, fontFace: HEAD, bold: true });
    });
  }

  // =============== 17. Qualité ===============
  {
    const s = slide("06", "Un logiciel testé et livrable", "Le code est couvert par 46 tests automatisés, 91 % du Python. Le pipeline est testé avec un faux détecteur, sans modèle ni GPU. Une intégration continue lance l'analyse de code et les tests à chaque envoi, et une image Docker permet d'installer l'application en une commande.");
    [["46", "tests automatisés", "tous réussis"], ["91 %", "du code Python couvert", "minimum exigé : 70 %"], ["0", "avertissement", "ruff et ESLint"], ["1", "commande pour lancer", "Docker multi-étapes"]].forEach(([v, t, d], i) => {
      const x = 0.6 + i * 3.08;
      card(s, x, 1.75, 2.85, 2.4, i === 0 ? HEX.panel2 : HEX.panel, i === 0 ? HEX.amber : null);
      s.addText(v, { x: x + 0.3, y: 1.95, w: 2.3, h: 1.0, fontFace: HEAD, fontSize: 50, color: HEX.amber, bold: true, margin: 0, isTextBox: true, valign: "middle" });
      head(s, t, { x: x + 0.3, y: 3.0, w: 2.4, h: 0.4, fontSize: 17 });
      text(s, d, { x: x + 0.3, y: 3.45, w: 2.4, h: 0.4, fontSize: 13, color: HEX.muted });
    });
    [["LuFlaskConical", "Ce qui est testé", "comptage et cas limites, vitesse, congestion, files, trajets, floutage, base, exports, API, méthode classique"],
      ["LuGitBranch", "Intégration continue", "GitHub Actions : ruff puis pytest à chaque envoi"],
      ["LuShieldCheck", "Vie privée", "aucune plaque lue ; plaques et piétons pixellisés"]].forEach(([n, t, d], i) => {
      const y = 4.5 + i * 0.72;
      ic(s, n, 0.6, y + 0.05, 0.45);
      s.addText([{ text: t + " : ", options: { fontFace: HEAD, fontSize: 17, color: HEX.text, bold: true } }, { text: d, options: { fontSize: 14, color: HEX.muted } }],
        { x: 1.25, y, w: 11.4, h: 0.55, fontFace: BODY, valign: "middle", margin: 0, isTextBox: true });
    });
  }

  // =============== 18. Limites ===============
  {
    const s = slide("07", "Limites et perspectives", "Nous annonçons nos limites. Le modèle est pré-entraîné : l'affiner sur des images marocaines est la première suite. Une seule vidéo a une vérité terrain. Les vitesses sont estimées. Le temps réel demande un GPU. Les perspectives : affinage, flux de caméra en direct, tableau de bord multi-caméras.");
    const cols = [["Limites", HEX.muted, HEX.panel, null, [["Modèle pré-entraîné", "utilisé tel quel (classes COCO)"], ["Une seule vérité terrain", "35 passages, une vidéo"], ["Vitesse estimée", "≈ 20 à 30 % d'erreur attendue"], ["1 à 2 images/s sur CPU", "analyse en arrière-plan"]]],
      ["Perspectives", HEX.amber, HEX.panel2, HEX.amber, [["Affiner YOLO", "images de trafic marocain, GPU Colab"], ["Plus de vérités terrain", "nuit, pluie, carrefour"], ["Calibration au sol", "vitesse mesurée, pas estimée"], ["Temps réel", "GPU et flux de caméra (RTSP)"]]]];
    cols.forEach(([t, col, fill, ln, items], c) => {
      const x = 0.6 + c * 6.2;
      card(s, x, 1.7, 5.93, 4.9, fill, ln);
      head(s, t, { x: x + 0.35, y: 1.95, w: 5, h: 0.5, fontSize: 24, color: col });
      items.forEach(([a, b], i) => {
        const y = 2.7 + i * 0.95;
        s.addShape(pres.shapes.OVAL, { x: x + 0.38, y: y + 0.12, w: 0.16, h: 0.16, fill: { color: col }, line: { color: col, width: 0 } });
        head(s, a, { x: x + 0.75, y, w: 4.9, h: 0.4, fontSize: 18 });
        text(s, b, { x: x + 0.75, y: y + 0.42, w: 4.9, h: 0.38, fontSize: 13.5, color: HEX.muted });
      });
    });
  }

  // =============== 19. Conclusion ===============
  {
    const s = pres.addSlide({ masterName: "PLEIN" });
    s.addText("CONCLUSION", { x: 0.6, y: 0.7, w: 6, h: 0.4, fontFace: HEAD, fontSize: 16, color: HEX.amber, charSpacing: 3, margin: 0, isTextBox: true });
    const take = [["Le cahier des charges", "implémenté à l'identique : MOG2, contours, distance, ligne virtuelle"], ["Une méthode mesurée meilleure", "35 passages sur 35, aucune erreur, contre 4 pour la méthode classique"], ["Un produit complet", "application web, indicateurs de trafic, vie privée, 46 tests"]];
    take.forEach(([t, d], i) => {
      const y = 1.4 + i * 1.3;
      tile(s, 0.6, y, 0.85, 0.95, String(i + 1), 28);
      s.addText(t, { x: 1.75, y: y - 0.02, w: 10.5, h: 0.5, fontFace: HEAD, fontSize: 26, color: HEX.text, margin: 0, isTextBox: true });
      s.addText(d, { x: 1.75, y: y + 0.5, w: 10.5, h: 0.42, fontFace: BODY, fontSize: 16, color: HEX.muted, margin: 0, isTextBox: true });
    });
    "MERCI".split("").forEach((ch, i) => tile(s, 0.6 + i * 1.0, 5.4, 0.9, 1.15, ch, 40));
    s.addText("Vos questions sont les bienvenues", { x: 5.85, y: 5.4, w: 6.9, h: 1.15, fontFace: HEAD, fontSize: 26, color: HEX.text, valign: "middle", margin: 0, isTextBox: true });
    s.addText("Lamzouri Ishak · Amrani Ismail · Encadrante : Pr Houda Harkat", { x: 0.6, y: 6.95, w: 12, h: 0.3, fontFace: HEAD, fontSize: 11, color: HEX.dim, charSpacing: 1, margin: 0, isTextBox: true });
    s.addNotes("Pour conclure : le cahier des charges est implémenté à l'identique ; notre méthode est mesurée meilleure, 35 sur 35 sans erreur ; et Vigie est un produit complet. Merci de votre attention, nous sommes prêts pour vos questions.");
  }

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("PPTX :", OUT);
})();
