// Présentation 2 : KB-Flow, l'automatisation qui enrichit la base du chatbot (≈ 13 min, 12 diapositives)
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
const { THEME, HEX, LOGO, LOGO_EMSI, setup, badge, card, fixText } = require("./common");

const OUT = process.argv[2];

async function main() {
  const pres = new pptxgen();
  pres.title = "KB-Flow — automatiser la base de connaissances du chatbot EquiPay";
  pres.author = "Alae Lahbichi, Haytham Benladoul";
  const C = setup(pres, "KB-Flow · EquiPay · EMSI · 2026");
  const S = (masterName, sectionTitle) => pres.addSlide({ masterName, sectionTitle });
  const txt = (slide, text, o) => slide.addText(fixText(text), { isTextBox: true, margin: 0, valign: "top", ...o });
  const ORANGE_TINT = "FFF7ED";

  // ---------------------------------------------------------------- 1. Titre
  pres.addSection({ title: "Introduction" });
  let s = S("EQ_DARK", "Introduction");
  s.addText("KB-Flow", { placeholder: "title" });
  s.addText("Transformer les questions ratées du chatbot en nouvelles connaissances, chaque semaine", { placeholder: "body" });
  card(s, C, 9.55, 1.55, 3.2, 3.2, "Fond du logo", C.background1);
  s.addImage({ path: LOGO, x: 9.7, y: 1.7, w: 2.9, h: 2.9, altText: "Logo EquiPay", objectName: "Logo EquiPay" });
  txt(s, [
    { text: "Alae Lahbichi · Haytham Benladoul", options: { bold: true, breakLine: true } },
    { text: "Encadrante : Mme Hasnââ Chaabi", options: { breakLine: true } },
    { text: "EMSI · 5e année IASDR · Module Génération Textuelle" },
  ], { x: 0.8, y: 5.55, w: 7.5, h: 1.1, fontSize: 15, color: C.background1, objectName: "Équipe" });
  card(s, C, 9.55, 5.55, 3.2, 0.95, "Fond logo EMSI", C.background1);
  s.addImage({ path: LOGO_EMSI, x: 9.75, y: 5.7, w: 2.8, h: 0.61, altText: "Logo EMSI", objectName: "Logo EMSI" });
  s.addNotes("Bonjour. Cette présentation porte sur KB-Flow, l'automatisation que nous avons ajoutée au chatbot d'EquiPay. Son but : transformer chaque semaine les questions auxquelles le chatbot a mal répondu en nouvelles connaissances, sans jamais laisser l'IA publier seule.");

  // ---------------------------------------------------------------- 2. Plan
  s = S("EQ_CONTENT", "Introduction");
  s.addText("Plan de la présentation", { placeholder: "title" });
  const plan = ["Contexte", "Problématique", "Idée et objectifs", "Le workflow en 8 étapes",
    "IA, humain et garde-fous", "Les outils", "Exemple d'exécution", "Conclusion et limites"];
  for (let i = 0; i < plan.length; i++) {
    const col = Math.floor(i / 4), row = i % 4;
    const x = 0.9 + col * 6.1, y = 1.65 + row * 1.25;
    card(s, C, x, y, 5.6, 0.95, `Plan ${i + 1} fond`);
    s.addShape("ellipse", { x: x + 0.2, y: y + 0.17, w: 0.62, h: 0.62, fill: { color: i === 3 ? C.accent2 : C.accent1 },
      line: { color: C.accent1, width: 0 }, objectName: `Plan ${i + 1} pastille` });
    txt(s, String(i + 1), { x: x + 0.2, y: y + 0.17, w: 0.62, h: 0.62, fontSize: 20, bold: true, color: C.background1,
      align: "center", valign: "middle", objectName: `Plan ${i + 1} numéro` });
    txt(s, plan[i], { x: x + 1.05, y: y + 0.1, w: 4.4, h: 0.75, fontSize: 20, color: C.text1, valign: "middle",
      objectName: `Plan ${i + 1} titre` });
  }
  s.addNotes("Après le contexte et la problématique, nous présenterons l'idée, puis le workflow étape par étape, la place de l'IA et de l'humain, les outils, un exemple d'exécution, et enfin les limites.");

  // ---------------------------------------------------------------- 3. Contexte
  s = S("EQ_CONTENT", "Introduction");
  s.addText("Contexte : un chatbot qui répond grâce à sa base", { placeholder: "title" });
  txt(s, "Le chatbot d'EquiPay cherche ses réponses dans une base de connaissances écrite à la main. Chaque sujet contient une réponse vérifiée, des mots-clés et des variantes de questions. Les utilisateurs peuvent noter chaque réponse.",
    { x: 0.6, y: 1.5, w: 12.1, h: 1.1, fontSize: 18, color: C.text1 });
  const ctx = [["271", "sujets dans la base aujourd'hui"], ["≈ 15 min", "pour écrire un sujet à la main"], ["75", "sujets ajoutés d'un coup en novembre"]];
  ctx.forEach(([v, l], i) => {
    const x = 0.6 + i * 4.1;
    card(s, C, x, 2.95, 3.85, 2.2, `Chiffre ${i + 1}`, C.text2);
    txt(s, v, { x: x + 0.3, y: 3.15, w: 3.3, h: 1.0, fontSize: 48, bold: true, color: C.background1, valign: "middle" });
    txt(s, l, { x: x + 0.3, y: 4.25, w: 3.3, h: 0.7, fontSize: 16, color: C.accent6 });
  });
  card(s, C, 0.6, 5.5, 12.1, 1.1, "Constat", ORANGE_TINT);
  await badge(s, "FaClock", 0.85, 5.67, 0.76, HEX.accent2, "Constat");
  txt(s, "L'application évolue chaque semaine : chaque nouvelle fonction crée de nouvelles questions.",
    { x: 1.85, y: 5.6, w: 10.6, h: 0.9, fontSize: 18, color: C.text1, valign: "middle" });
  s.addNotes("Le chatbot répond à partir d'une base de 271 sujets écrits à la main. Écrire un sujet prend environ un quart d'heure. Or l'application change sans cesse : en novembre, il a fallu ajouter 75 sujets d'un coup pour couvrir les nouvelles fonctions.");

  // ---------------------------------------------------------------- 4. Problématique
  pres.addSection({ title: "Problème et solution" });
  s = S("EQ_CONTENT", "Problème et solution");
  s.addText("Problématique : une base toujours en retard", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Réponses correctes", labels: ["Fonctions d'origine", "Fonctions de novembre"], values: [87.4, 37.8] }], {
    x: 0.6, y: 1.45, w: 5.8, h: 4.0, barDir: "col", barGapWidthPct: 70,
    chartColors: [HEX.accent1, HEX.accent4], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: '0.0" %"',
    dataLabelFontSize: 16, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontBold: true,
    valAxisHidden: true, valAxisMaxVal: 100, valAxisMinVal: 0, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 14, catAxisLabelFontFace: "+mn-lt", showLegend: false,
    showTitle: true, title: "Réponses correctes du chatbot", titleFontSize: 14, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    objectName: "Graphique des réponses correctes",
  });
  const manual = ["Lire les messages ratés de la semaine", "Repérer les questions qui parlent du même sujet",
    "Vérifier ce qui existe vraiment dans l'app", "Écrire la réponse, les mots-clés, 8 variantes", "Reconstruire la base et réévaluer"];
  card(s, C, 6.8, 1.45, 5.9, 4.0, "Travail manuel");
  txt(s, "Aujourd'hui, tout est manuel", { x: 7.1, y: 1.65, w: 5.3, h: 0.5, fontSize: 18, bold: true, color: C.text1 });
  txt(s, manual.map((t, i) => ({ text: `${i + 1}.  ${t}`, options: { breakLine: i < manual.length - 1 } })),
    { x: 7.1, y: 2.3, w: 5.3, h: 3.0, fontSize: 16, color: C.text1, paraSpaceAfter: 8 });
  card(s, C, 0.6, 5.7, 12.1, 1.0, "Question centrale", ORANGE_TINT);
  await badge(s, "FaQuestion", 0.85, 5.82, 0.76, HEX.accent2, "Question");
  txt(s, "Comment transformer automatiquement les questions ratées en connaissances, sans laisser l'IA publier seule ?",
    { x: 1.85, y: 5.75, w: 10.6, h: 0.9, fontSize: 18, italic: true, color: C.text1, valign: "middle" });
  s.addNotes("Le problème se mesure : sur les fonctions d'origine, le chatbot répond correctement dans 87 % des cas ; sur les fonctions ajoutées en novembre, seulement 38 %. La base est toujours en retard sur l'application. La mettre à jour demande cinq étapes manuelles, alors en pratique les questions ratées s'accumulent sans être lues. D'où notre question : comment automatiser cela sans laisser l'IA publier seule ?");

  // ---------------------------------------------------------------- 5. Idée et objectifs
  s = S("EQ_CONTENT", "Problème et solution");
  s.addText("Notre idée : une boucle hebdomadaire", { placeholder: "title" });
  // Boucle : quatre cartes en carré, reliées par des flèches dans le sens des aiguilles d'une montre
  const loop = [["FaCommentDots", "Les utilisateurs posent leurs questions", 0.6, 1.45],
    ["FaThumbsDown", "Les réponses ratées reçoivent un avis négatif", 3.95, 1.45],
    ["FaUserCheck", "L'IA rédige, un humain valide", 3.95, 4.15],
    ["FaSync", "La base enrichie répond mieux", 0.6, 4.15]];
  for (let i = 0; i < loop.length; i++) {
    const [ic, t, x, y] = loop[i];
    card(s, C, x, y, 2.95, 2.35, `Boucle ${i + 1}`);
    await badge(s, ic, x + 0.25, y + 0.25, 0.8, i === 2 ? HEX.accent2 : HEX.accent1, `Boucle ${i + 1}`);
    txt(s, String(i + 1), { x: x + 2.2, y: y + 0.3, w: 0.5, h: 0.6, fontSize: 26, bold: true, color: C.accent5, align: "right", valign: "middle" });
    txt(s, t, { x: x + 0.25, y: y + 1.25, w: 2.5, h: 0.95, fontSize: 16, bold: true, color: C.text1 });
  }
  const ar = (x, y, w, h, n) => s.addShape("line", { x, y, w, h, flipH: w < 0, flipV: h < 0, line: { color: HEX.accent5, width: 2.5, endArrowType: "triangle" }, objectName: n });
  s.addShape("line", { x: 3.58, y: 2.62, w: 0.34, h: 0, line: { color: HEX.accent5, width: 2.5, endArrowType: "triangle" }, objectName: "Flèche 1-2" });
  s.addShape("line", { x: 5.42, y: 3.83, w: 0, h: 0.3, line: { color: HEX.accent5, width: 2.5, endArrowType: "triangle" }, objectName: "Flèche 2-3" });
  s.addShape("line", { x: 3.58, y: 5.32, w: 0.34, h: 0, flipH: true, line: { color: HEX.accent5, width: 2.5, endArrowType: "triangle" }, objectName: "Flèche 3-4" });
  s.addShape("line", { x: 2.07, y: 3.83, w: 0, h: 0.3, flipV: true, line: { color: HEX.accent5, width: 2.5, endArrowType: "triangle" }, objectName: "Flèche 4-1" });
  const obj = [["FaClock", "Gagner du temps", "Valider un brouillon au lieu d'écrire un sujet"],
    ["FaCommentDots", "Partir des vraies questions", "Fautes, anglais, darija entrent dans la base"],
    ["FaShieldAlt", "Garder l'humain aux commandes", "Rien n'est publié sans validation"],
    ["FaChartLine", "Mesurer chaque ajout", "Pas de mise en service si le score régresse"]];
  for (let i = 0; i < obj.length; i++) {
    const y = 1.45 + i * 1.32;
    card(s, C, 7.2, y, 5.5, 1.15, `Objectif ${i + 1}`);
    await badge(s, obj[i][0], 7.42, y + 0.2, 0.75, HEX.accent2, `Objectif ${i + 1}`);
    txt(s, obj[i][1], { x: 8.4, y: y + 0.12, w: 4.15, h: 0.45, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    txt(s, obj[i][2], { x: 8.4, y: y + 0.58, w: 4.15, h: 0.45, fontSize: 14, color: C.text1, valign: "middle" });
  }
  s.addNotes("Notre idée est une boucle qui tourne chaque semaine. Les utilisateurs posent leurs questions ; celles qui échouent reçoivent un avis négatif ; l'IA rédige un brouillon de réponse et un humain le valide ; la base enrichie répond mieux la semaine suivante. Quatre objectifs : gagner du temps, partir des vraies formulations, garder l'humain aux commandes, et mesurer chaque ajout.");

  // ---------------------------------------------------------------- 6. Workflow
  pres.addSection({ title: "Fonctionnement" });
  s = S("EQ_CONTENT", "Fonctionnement");
  s.addText("Le workflow en 8 étapes", { placeholder: "title" });
  const wf = [
    ["FaInbox", "Collecter", "n8n lit les avis négatifs dans Supabase, chaque lundi", "det"],
    ["FaFilter", "Filtrer", "Le routeur du chatbot écarte le hors sujet", "det"],
    ["FaLayerGroup", "Regrouper", "Questions proches réunies ; groupe d'au moins 3 avis", "det"],
    ["FaRobot", "Rédiger", "Qwen3-4B propose un sujet à partir de la documentation", "ia"],
    ["FaTelegramPlane", "Valider", "Message Telegram : Valider, Modifier ou Rejeter", "hum"],
    ["FaCodeBranch", "Pull request", "Le sujet validé est ajouté au dépôt GitHub", "det"],
    ["FaFlask", "Évaluer", "GitHub Actions vérifie que le score ne régresse pas", "det"],
    ["FaRocket", "Déployer", "Après fusion, la base est rechargée à chaud", "det"],
  ];
  const col = { det: HEX.accent1, ia: HEX.accent2, hum: HEX.accent3 };
  for (let i = 0; i < wf.length; i++) {
    const r = Math.floor(i / 4), c = i % 4, x = 0.6 + c * 3.1, y = 1.45 + r * 2.45;
    card(s, C, x, y, 2.8, 2.15, `Étape ${i + 1}`);
    await badge(s, wf[i][0], x + 0.2, y + 0.2, 0.75, col[wf[i][3]], `Étape ${i + 1}`);
    txt(s, `${i + 1}. ${wf[i][1]}`, { x: x + 1.08, y: y + 0.25, w: 1.65, h: 0.65, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    txt(s, wf[i][2], { x: x + 0.2, y: y + 1.1, w: 2.45, h: 0.95, fontSize: 14, color: C.text1 });
    if (c < 3) s.addShape("line", { x: x + 2.83, y: y + 1.07, w: 0.24, h: 0, line: { color: HEX.accent5, width: 2, endArrowType: "triangle" }, objectName: `Flèche ${i + 1}` });
  }
  const legend = [["Automatique, sans IA", HEX.accent1], ["IA générative", HEX.accent2], ["Décision humaine", HEX.accent3]];
  legend.forEach(([t, c2], i) => {
    s.addShape("ellipse", { x: 0.6 + i * 3.6, y: 6.5, w: 0.25, h: 0.25, fill: { color: c2 }, line: { color: c2, width: 0 }, objectName: `Légende ${i + 1}` });
    txt(s, t, { x: 0.95 + i * 3.6, y: 6.45, w: 3.0, h: 0.35, fontSize: 14, color: C.text1, valign: "middle" });
  });
  s.addNotes("Voici les huit étapes. Chaque lundi, n8n collecte les avis négatifs dans Supabase. Le routeur du chatbot écarte les questions hors sujet. Les questions proches sont regroupées ; un groupe doit compter au moins trois avis, sinon il attend la semaine suivante. Ensuite, et seulement là, l'IA rédige un brouillon. Il part sur Telegram, où le responsable valide, modifie ou rejette. Un sujet validé devient une pull request GitHub, évaluée automatiquement, puis déployée après fusion. La couleur montre qui agit : vert foncé, du code classique ; orange, l'IA ; vert, l'humain.");

  // ---------------------------------------------------------------- 7. IA, humain, garde-fous
  s = S("EQ_CONTENT", "Fonctionnement");
  s.addText("L'IA rédige, l'humain décide", { placeholder: "title" });
  const cols3 = [
    ["FaRobot", "Ce que fait l'IA", HEX.accent2, ["Une seule étape : rédiger le brouillon", "Réponse fondée uniquement sur la documentation", "Format imposé : id, réponse, 3 à 5 mots-clés, 8 variantes"]],
    ["FaShieldAlt", "Contrôles automatiques", HEX.accent1, ["JSON et champs vérifiés", "Chaque mot-clé doit figurer dans la réponse", "Sujet déjà existant ou douteux : « à revoir »"]],
    ["FaUserCheck", "Ce que fait l'humain", HEX.accent3, ["Valider un brouillon correct", "Modifier en répondant au message", "Rejeter une réponse fausse ou une fonction absente"]],
  ];
  for (let i = 0; i < 3; i++) {
    const x = 0.6 + i * 4.1;
    card(s, C, x, 1.45, 3.85, 4.1, cols3[i][1]);
    await badge(s, cols3[i][0], x + 0.25, 1.7, 0.8, cols3[i][2], cols3[i][1]);
    txt(s, cols3[i][1], { x: x + 1.2, y: 1.75, w: 2.5, h: 0.7, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
    txt(s, cols3[i][3].map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < 2 } })),
      { x: x + 0.25, y: 2.75, w: 3.4, h: 2.7, fontSize: 15, color: C.text1, paraSpaceAfter: 10 });
  }
  card(s, C, 0.6, 5.8, 12.1, 0.85, "Règle", C.text2);
  txt(s, "Règle de conception : aucune réponse n'entre dans la base sans validation humaine.",
    { x: 0.9, y: 5.8, w: 11.5, h: 0.85, fontSize: 18, bold: true, color: C.background1, valign: "middle" });
  s.addNotes("Le guide du module le rappelle : il ne faut pas mettre de l'IA partout. Ici, elle n'intervient qu'à une étape, la rédaction, et seulement à partir de la documentation. Ses sorties sont contrôlées automatiquement : format, mots-clés présents dans la réponse, sujet déjà connu. Si un contrôle échoue, le brouillon est marqué « à revoir ». La décision finale revient toujours à un humain.");

  // ---------------------------------------------------------------- 8. Outils
  pres.addSection({ title: "Mise en œuvre" });
  s = S("EQ_CONTENT", "Mise en œuvre");
  s.addText("Les outils, tous gratuits", { placeholder: "title" });
  const tools = [
    ["FaProjectDiagram", "n8n (Docker)", "Planifie et enchaîne les étapes ; workflow visuel exporté en JSON"],
    ["FaDatabase", "Supabase", "Stocke les avis et l'état de chaque lot de propositions"],
    ["FaServer", "Backend FastAPI", "Routes internes : filtrer, regrouper, rédiger, recharger"],
    ["FaBrain", "Qwen3-4B (MLX)", "Le modèle du chatbot, déjà affiné, rédige les brouillons"],
    ["FaTelegramPlane", "Bot Telegram", "Envoie les brouillons avec boutons, reçoit la décision"],
    ["FaGithub", "GitHub et Actions", "Trace chaque ajout, évalue, puis déploie sur le Mac"],
  ];
  for (let i = 0; i < tools.length; i++) {
    const r = Math.floor(i / 3), c = i % 3, x = 0.6 + c * 4.1, y = 1.5 + r * 2.6;
    card(s, C, x, y, 3.85, 2.3, tools[i][1]);
    await badge(s, tools[i][0], x + 0.25, y + 0.25, 0.8, HEX.accent1, tools[i][1]);
    txt(s, tools[i][1], { x: x + 1.2, y: y + 0.3, w: 2.5, h: 0.7, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
    txt(s, tools[i][2], { x: x + 0.25, y: y + 1.25, w: 3.35, h: 0.95, fontSize: 15, color: C.text1 });
  }
  s.addNotes("Tous les outils sont gratuits. n8n, lancé avec Docker, orchestre le workflow. Supabase garde les avis et l'état de chaque proposition. Le backend FastAPI expose des routes internes protégées par une clé. Le modèle qui rédige est celui du chatbot, qui connaît déjà le style des réponses. Telegram sert à la validation, et GitHub trace, évalue et déploie chaque ajout.");

  // ---------------------------------------------------------------- 9. Exemple d'exécution
  s = S("EQ_CONTENT", "Mise en œuvre");
  s.addText("Exemple d'exécution : un lot de test", { placeholder: "title" });
  txt(s, "19 avis négatifs de test passés dans le vrai classifieur et la vraie recherche :", { x: 0.6, y: 1.4, w: 6.3, h: 0.5, fontSize: 16, color: C.text1 });
  const res = [["6", "écartés comme hors sujet", HEX.accent4], ["3", "groupes proposés (10 avis)", HEX.accent1], ["3", "avis reportés à la semaine suivante", HEX.accent5]];
  res.forEach(([v, l, c2], i) => {
    const y = 2.05 + i * 1.5;
    card(s, C, 0.6, y, 6.3, 1.3, `Résultat ${i + 1}`);
    s.addShape("ellipse", { x: 0.85, y: y + 0.2, w: 0.9, h: 0.9, fill: { color: c2 }, line: { color: c2, width: 0 }, objectName: `Résultat ${i + 1} pastille` });
    txt(s, v, { x: 0.85, y: y + 0.2, w: 0.9, h: 0.9, fontSize: 28, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, l, { x: 2.0, y: y + 0.2, w: 4.7, h: 0.9, fontSize: 17, color: C.text1, valign: "middle" });
  });
  txt(s, "Exemple reporté : « Est-ce que l'app marche sur Apple Watch ? », posée une seule fois.", { x: 0.6, y: 6.55, w: 6.3, h: 0.4, fontSize: 13, italic: true, color: C.accent5 });
  // Message Telegram (maquette)
  card(s, C, 7.3, 1.4, 5.4, 4.6, "Message Telegram", "E7F3FA");
  await badge(s, "FaTelegramPlane", 7.55, 1.6, 0.6, "229ED9", "Telegram");
  txt(s, "KB-Flow · nouveau sujet proposé", { x: 8.3, y: 1.62, w: 4.2, h: 0.55, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
  txt(s, [
    { text: "4 questions cette semaine, dont :", options: { breakLine: true } },
    { text: "« Comment envoyer le récapitulatif des dettes par e-mail ? »", options: { italic: true, breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "Réponse proposée :", options: { bold: true, breakLine: true } },
    { text: "« L'envoi par e-mail n'existe pas encore. Ouvre l'activité, puis Résumé, et copie-le pour le partager. »", options: { italic: true } },
  ], { x: 7.55, y: 2.35, w: 4.95, h: 2.7, fontSize: 14, color: C.text1 });
  const btn = [["Valider", HEX.accent3], ["Modifier", HEX.accent1], ["Rejeter", HEX.accent4]];
  btn.forEach(([t, c2], i) => {
    s.addShape("roundRect", { x: 7.55 + i * 1.68, y: 5.2, w: 1.55, h: 0.55, rectRadius: 0.1, fill: { color: c2 }, line: { color: c2, width: 0 }, objectName: `Bouton ${t}` });
    txt(s, t, { x: 7.55 + i * 1.68, y: 5.2, w: 1.55, h: 0.55, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle" });
  });
  txt(s, "Maquette : le texte proposé dépend du modèle.", { x: 7.3, y: 6.15, w: 5.4, h: 0.4, fontSize: 13, italic: true, color: C.accent5 });
  s.addNotes("Pour tester, nous avons préparé 19 avis négatifs fictifs et les avons passés dans le vrai classifieur et la vraie recherche. Six sont écartés comme hors sujet. Dix forment trois groupes, par exemple quatre personnes qui veulent envoyer le récapitulatif des dettes par e-mail. Trois questions isolées sont reportées. Pour chaque groupe, le responsable reçoit un message Telegram avec la réponse proposée et trois boutons. Ici, la réponse doit dire honnêtement que la fonction n'existe pas encore.");

  // ---------------------------------------------------------------- 10. Évaluation et déploiement
  s = S("EQ_CONTENT", "Mise en œuvre");
  s.addText("Évaluer puis déployer sans risque", { placeholder: "title" });
  const ev = [
    ["FaFlask", "Avant la fusion : évaluation", [
      "Le code d'évaluation vient de la branche principale ; seule la nouvelle fiche est copiée",
      "La base est reconstruite à part, puis l'assistant passe le jeu de test",
      "Refus si le score baisse de plus de 0,01 par rapport à 0,731",
      "Le score est publié en commentaire sur la pull request"]],
    ["FaRocket", "Après la fusion : déploiement", [
      "La nouvelle base est construite à côté de l'ancienne",
      "Elle la remplace en une seule opération",
      "Le backend la recharge sans redémarrer le modèle",
      "En cas d'échec : retour automatique à l'ancienne base"]],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.6 + i * 6.15;
    card(s, C, x, 1.45, 5.95, 5.15, ev[i][1]);
    await badge(s, ev[i][0], x + 0.3, 1.7, 0.85, i ? HEX.accent3 : HEX.accent1, ev[i][1]);
    txt(s, ev[i][1], { x: x + 1.35, y: 1.75, w: 4.4, h: 0.75, fontSize: 19, bold: true, color: C.text1, valign: "middle" });
    txt(s, ev[i][2].map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < 3 } })),
      { x: x + 0.3, y: 2.85, w: 5.35, h: 3.6, fontSize: 16, color: C.text1, paraSpaceAfter: 12 });
  }
  s.addNotes("Une fois le sujet validé, deux protections s'enchaînent. Avant la fusion, GitHub Actions évalue la base candidate avec le code de confiance de la branche principale. Le jeu de test ne contient pas les nouvelles questions, donc on vérifie l'absence de régression : le score ne doit pas baisser de plus de 0,01. Après la fusion, la nouvelle base remplace l'ancienne en une opération, le backend la recharge à chaud, et en cas d'échec on revient automatiquement à l'ancienne.");

  // ---------------------------------------------------------------- 11. Limites
  pres.addSection({ title: "Conclusion" });
  s = S("EQ_CONTENT", "Conclusion");
  s.addText("Limites constatées et pistes", { placeholder: "title" });
  const lim = [
    ["Le routeur écarte « exporter en Excel » comme hors sujet", "Ajouter ces demandes de fonctions à ses données d'entraînement"],
    ["Le regroupement dépend d'un seuil (similarité 0,78)", "Le régler sur de vrais avis, une fois l'app en usage"],
    ["Telegram exige une adresse HTTPS publique pour n8n", "Héberger n8n ou passer par un tunnel sécurisé"],
    ["Enrichir la base ne corrige pas tout : le modèle résiste parfois", "Réentraînement LoRA mensuel, évalué à part"],
  ];
  txt(s, "Limite", { x: 1.55, y: 1.4, w: 5.3, h: 0.4, fontSize: 15, bold: true, color: C.accent5 });
  txt(s, "Piste", { x: 7.45, y: 1.4, w: 5.0, h: 0.4, fontSize: 15, bold: true, color: C.accent5 });
  for (let i = 0; i < lim.length; i++) {
    const y = 1.9 + i * 1.18;
    card(s, C, 0.6, y, 6.25, 1.0, `Limite ${i + 1}`, ORANGE_TINT);
    await badge(s, "FaExclamationTriangle", 0.78, y + 0.2, 0.6, HEX.accent2, `Limite ${i + 1}`);
    txt(s, lim[i][0], { x: 1.55, y, w: 5.15, h: 1.0, fontSize: 15, color: C.text1, valign: "middle" });
    card(s, C, 7.05, y, 5.65, 1.0, `Piste ${i + 1}`);
    txt(s, lim[i][1], { x: 7.3, y, w: 5.2, h: 1.0, fontSize: 15, color: C.text1, valign: "middle" });
  }
  s.addNotes("Les tests ont montré des limites. Le routeur classe une vraie demande comme « exporter en Excel » en hors sujet : il faut l'entraîner sur ce type de demandes. Le regroupement dépend d'un seuil qu'il faudra régler sur de vrais avis. Les boutons Telegram exigent une adresse publique en HTTPS. Enfin, enrichir la base ne suffit pas toujours : un réentraînement mensuel reste nécessaire.");

  // ---------------------------------------------------------------- 12. Conclusion
  s = S("EQ_DARK_TOP", "Conclusion");
  s.addText("Conclusion", { placeholder: "title" });
  const concl = [["FaSync", "Une boucle chaque semaine", "Les questions ratées deviennent des réponses"],
    ["FaUserCheck", "L'humain garde la main", "L'IA propose, le responsable décide"],
    ["FaShieldAlt", "Des ajouts mesurés", "Évaluation, déploiement réversible"]];
  for (let i = 0; i < 3; i++) {
    const x = 0.8 + i * 3.95;
    card(s, C, x, 1.9, 3.7, 3.4, `Conclusion ${i + 1}`, C.accent1);
    await badge(s, concl[i][0], x + 0.3, 2.15, 0.9, HEX.lt1, `Conclusion ${i + 1}`, HEX.accent1);
    txt(s, concl[i][1], { x: x + 0.3, y: 3.3, w: 3.1, h: 0.85, fontSize: 20, bold: true, color: C.background1 });
    txt(s, concl[i][2], { x: x + 0.3, y: 4.2, w: 3.1, h: 0.9, fontSize: 16, color: C.background1 });
  }
  txt(s, "Merci de votre attention. Place aux questions !", { x: 0.8, y: 6.0, w: 11.7, h: 0.6, fontSize: 22, bold: true,
    color: C.accent6, align: "center", valign: "middle" });
  s.addNotes("En résumé, KB-Flow transforme chaque semaine les questions ratées en nouvelles réponses. L'IA ne fait que proposer : le responsable décide, et chaque ajout est évalué et déployé de façon réversible. Merci, nous sommes prêts pour vos questions.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("→", OUT);
}

main().catch((e) => { console.error(e); process.exit(1); });
