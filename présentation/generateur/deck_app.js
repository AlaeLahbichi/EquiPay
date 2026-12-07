// Présentation 1 : l'application EquiPay dans son ensemble (≈ 14 min, 13 diapositives)
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");
const { THEME, HEX, LOGO, LOGO_EMSI, setup, phone, badge, card, fixText } = require("./common");

const OUT = process.argv[2];

async function main() {
  const pres = new pptxgen();
  pres.title = "EquiPay — présentation du projet";
  pres.author = "Alae Lahbichi, Haytham Benladoul";
  const C = setup(pres, "EquiPay · EMSI · Génération Textuelle · 2026");
  const S = (masterName, sectionTitle) => pres.addSlide({ masterName, sectionTitle });
  const txt = (slide, text, o) => slide.addText(fixText(text), { isTextBox: true, margin: 0, valign: "top", ...o });

  // ---------------------------------------------------------------- 1. Titre
  pres.addSection({ title: "Introduction" });
  let s = S("EQ_DARK", "Introduction");
  s.addText("EquiPay", { placeholder: "title" });
  s.addText("Partager les dépenses d'un groupe et organiser ses sorties, avec l'aide de l'IA", { placeholder: "body" });
  card(s, C, 9.55, 1.55, 3.2, 3.2, "Fond du logo", C.background1);
  s.addImage({ path: LOGO, x: 9.7, y: 1.7, w: 2.9, h: 2.9, altText: "Logo EquiPay", objectName: "Logo EquiPay" });
  txt(s, [
    { text: "Alae Lahbichi · Haytham Benladoul", options: { bold: true, breakLine: true } },
    { text: "Encadrante : Mme Hasnââ Chaabi", options: { breakLine: true } },
    { text: "EMSI · 5e année IASDR · Module Génération Textuelle" },
  ], { x: 0.8, y: 5.55, w: 7.5, h: 1.1, fontSize: 15, color: C.background1, objectName: "Équipe" });
  card(s, C, 9.55, 5.55, 3.2, 0.95, "Fond logo EMSI", C.background1);
  s.addImage({ path: LOGO_EMSI, x: 9.75, y: 5.7, w: 2.8, h: 0.61, altText: "Logo EMSI", objectName: "Logo EMSI" });
  s.addNotes("Bonjour. Nous allons vous présenter EquiPay, une application mobile qui aide un groupe à partager ses dépenses et à organiser ses sorties. Sa particularité : plusieurs modèles d'IA, entraînés par nos soins et exécutés en local, réduisent la saisie au minimum.");

  // ---------------------------------------------------------------- 2. Plan
  s = S("EQ_CONTENT", "Introduction");
  s.addText("Plan de la présentation", { placeholder: "title" });
  const plan = ["Contexte", "Problématique", "Idée et objectifs", "Architecture et services",
    "L'application en images", "Le chatbot et votre compte", "Les autres modèles d'IA", "Conclusion et perspectives"];
  for (let i = 0; i < plan.length; i++) {
    const col = Math.floor(i / 4), row = i % 4;
    const x = 0.9 + col * 6.1, y = 1.65 + row * 1.25;
    card(s, C, x, y, 5.6, 0.95, `Plan ${i + 1} fond`);
    s.addShape("ellipse", { x: x + 0.2, y: y + 0.17, w: 0.62, h: 0.62, fill: { color: i === 5 ? C.accent2 : C.accent1 },
      line: { color: C.accent1, width: 0 }, objectName: `Plan ${i + 1} pastille` });
    txt(s, String(i + 1), { x: x + 0.2, y: y + 0.17, w: 0.62, h: 0.62, fontSize: 20, bold: true, color: C.background1,
      align: "center", valign: "middle", objectName: `Plan ${i + 1} numéro` });
    txt(s, plan[i], { x: x + 1.05, y: y + 0.1, w: 4.4, h: 0.75, fontSize: 20, color: C.text1, valign: "middle",
      objectName: `Plan ${i + 1} titre` });
  }
  s.addNotes("Nous commencerons par le contexte et la problématique, puis l'idée et les objectifs. Nous verrons ensuite l'architecture, l'application en images, le chatbot et les autres modèles, avant de conclure.");

  // ---------------------------------------------------------------- 3. Contexte
  s = S("EQ_CONTENT", "Introduction");
  s.addText("Contexte : un besoin du quotidien", { placeholder: "title" });
  const ctx = [
    ["FaPlaneDeparture", "Voyages et week-ends", "Hôtel, essence, restaurants : chacun avance une partie"],
    ["FaHome", "Colocation", "Loyer, courses et factures partagés chaque mois"],
    ["FaUtensils", "Dîners et sorties", "Une addition, plusieurs payeurs, des parts inégales"],
    ["FaUsers", "Organisation du groupe", "Choisir les lieux à visiter et l'ordre de la journée"],
  ];
  for (let i = 0; i < ctx.length; i++) {
    const x = 0.6 + (i % 2) * 3.95, y = 1.55 + Math.floor(i / 2) * 2.05;
    card(s, C, x, y, 3.7, 1.8, `Contexte ${i + 1}`);
    await badge(s, ctx[i][0], x + 0.25, y + 0.25, 0.7, HEX.accent1, `Contexte ${i + 1}`);
    txt(s, ctx[i][1], { x: x + 1.1, y: y + 0.3, w: 2.45, h: 0.6, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    txt(s, ctx[i][2], { x: x + 0.25, y: y + 1.05, w: 3.25, h: 0.65, fontSize: 14, color: C.text1 });
  }
  card(s, C, 8.75, 1.55, 3.95, 3.85, "Cadre du projet", C.text2);
  txt(s, "Cadre du projet", { x: 9.05, y: 1.8, w: 3.4, h: 0.45, fontSize: 18, bold: true, color: C.background1 });
  txt(s, [
    { text: "EMSI, 5e année IASDR, option IA", options: { bullet: true, breakLine: true } },
    { text: "Module Génération Textuelle : LLM, affinage, évaluation, mise en production", options: { bullet: true, breakLine: true } },
    { text: "Contrainte : aucun service payant, modèles ouverts exécutés en local", options: { bullet: true } },
  ], { x: 9.05, y: 2.4, w: 3.4, h: 2.85, fontSize: 14, color: C.background1, paraSpaceAfter: 8 });
  s.addNotes("Les dépenses partagées font partie de la vie de groupe : un voyage, une colocation, un dîner. Le calcul n'est pas difficile, mais il devient pénible quand les dépenses s'accumulent et que les parts ne sont pas égales. Pour un voyage, il faut aussi décider ensemble de ce que l'on visite. Le projet a été mené dans le module Génération Textuelle, avec une contrainte forte : rien de payant, tout en local.");

  // ---------------------------------------------------------------- 4. Problématique
  pres.addSection({ title: "Problème et solution" });
  s = S("EQ_CONTENT", "Problème et solution");
  s.addText("Problématique", { placeholder: "title" });
  const pb = [
    ["FaKeyboard", "Une saisie pénible", "Chaque dépense se saisit à la main : montant, payeur, participants, répartition. Beaucoup abandonnent et reviennent au calcul approximatif."],
    ["FaMapMarkedAlt", "Une organisation dispersée", "Rien ne relie les dépenses au programme du voyage. Les propositions de lieux se perdent dans la conversation du groupe."],
  ];
  for (let i = 0; i < 2; i++) {
    const x = 0.6 + i * 6.15;
    card(s, C, x, 1.5, 5.95, 2.75, `Difficulté ${i + 1}`);
    await badge(s, pb[i][0], x + 0.3, 1.8, 0.8, HEX.accent4, `Difficulté ${i + 1}`);
    txt(s, pb[i][1], { x: x + 1.3, y: 1.85, w: 4.4, h: 0.7, fontSize: 20, bold: true, color: C.text1, valign: "middle" });
    txt(s, pb[i][2], { x: x + 0.3, y: 2.85, w: 5.35, h: 1.25, fontSize: 15, color: C.text1 });
  }
  card(s, C, 0.6, 4.55, 12.1, 1.95, "Question centrale", "FFF7ED");
  await badge(s, "FaQuestion", 0.95, 5.05, 0.95, HEX.accent2, "Question");
  txt(s, "Comment intégrer des modèles de langage dans une application fiable, gratuite et utilisable au quotidien, tout en gardant la maîtrise de leur qualité ?",
    { x: 2.2, y: 4.8, w: 10.2, h: 1.45, fontSize: 20, italic: true, color: C.text1, valign: "middle" });
  s.addNotes("Deux difficultés ressortent. D'abord la saisie : tout se fait à la main, alors les utilisateurs abandonnent. Ensuite l'organisation : rien ne relie l'argent au programme. Les modèles de langage peuvent aider sur les deux points. La vraie question est donc : comment les intégrer dans une application fiable et gratuite, en contrôlant leur qualité ?");

  // ---------------------------------------------------------------- 5. Idée et objectifs
  s = S("EQ_CONTENT", "Problème et solution");
  s.addText("Notre idée et nos objectifs", { placeholder: "title" });
  card(s, C, 0.6, 1.5, 4.6, 5.0, "Idée", C.text2);
  await badge(s, "FaLightbulb", 0.95, 1.85, 0.9, HEX.accent2, "Idée");
  txt(s, "L'idée", { x: 2.05, y: 1.95, w: 2.9, h: 0.7, fontSize: 22, bold: true, color: C.background1, valign: "middle" });
  txt(s, "Une seule application pour les comptes et le programme du groupe, où l'IA fait la saisie à votre place : une photo du ticket ou une phrase suffit.",
    { x: 0.95, y: 3.0, w: 3.95, h: 3.2, fontSize: 18, color: C.background1 });
  const obj = [
    ["FaReceipt", "Réduire la saisie grâce à l'IA", "Scanner un ticket, décrire une dépense en une phrase, poser une question au chatbot"],
    ["FaRoute", "Organiser les sorties du groupe", "Programme partagé, votes, calendrier, carte et trajet optimisé"],
    ["FaChartLine", "Maîtriser la qualité des modèles", "Démarche MLOps : jeux de données, affinage LoRA, évaluation et suivi dans MLflow"],
  ];
  for (let i = 0; i < 3; i++) {
    const y = 1.5 + i * 1.72;
    card(s, C, 5.5, y, 7.2, 1.5, `Objectif ${i + 1}`);
    await badge(s, obj[i][0], 5.8, y + 0.3, 0.9, HEX.accent1, `Objectif ${i + 1}`);
    txt(s, obj[i][1], { x: 6.95, y: y + 0.2, w: 5.5, h: 0.5, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
    txt(s, obj[i][2], { x: 6.95, y: y + 0.72, w: 5.5, h: 0.65, fontSize: 14, color: C.text1 });
  }
  s.addNotes("Notre idée : une seule application pour les comptes et le programme du groupe, où l'IA saisit à votre place. Trois objectifs : réduire la saisie, organiser les sorties, et garder la maîtrise de la qualité des modèles grâce à une démarche MLOps complète.");

  // ---------------------------------------------------------------- 6. Architecture et services
  pres.addSection({ title: "Application" });
  s = S("EQ_CONTENT", "Application");
  s.addText("Architecture et services", { placeholder: "title" });
  const boxes = [
    ["FaMobileAlt", "Application mobile", "Flutter · iOS (Android prêt)\n5 langues, mode sombre", 0.6, 1.6],
    ["FaDatabase", "Supabase", "Comptes e-mail et Google\nPostgreSQL, RLS, temps réel", 0.6, 4.3],
    ["FaServer", "Backend d'IA", "FastAPI sur le Mac\nAppelé par l'application", 4.95, 1.6],
    ["FaBrain", "Modèles locaux", "MLX 4 bits sur Apple M3 Pro\nSuivi des essais dans MLflow", 4.95, 4.3],
  ];
  for (const [ic, t, d, x, y] of boxes) {
    card(s, C, x, y, 3.9, 2.1, t);
    await badge(s, ic, x + 0.25, y + 0.3, 0.8, HEX.accent1, t);
    txt(s, t, { x: x + 1.25, y: y + 0.35, w: 2.5, h: 0.7, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
    txt(s, d, { x: x + 0.25, y: y + 1.2, w: 3.5, h: 0.8, fontSize: 14, color: C.text1 });
  }
  const arrow = (x, y, w, h, name) => s.addShape("line", { x, y, w, h, line: { color: HEX.accent5, width: 2, endArrowType: "triangle", beginArrowType: "triangle" }, objectName: name });
  arrow(2.55, 3.8, 0, 0.42, "Flèche app-Supabase");
  arrow(4.55, 2.65, 0.35, 0, "Flèche app-backend");
  arrow(6.9, 3.8, 0, 0.42, "Flèche backend-modèles");
  card(s, C, 9.2, 1.6, 3.5, 4.8, "Services", C.text2);
  txt(s, "Services de l'IA", { x: 9.45, y: 1.8, w: 3.0, h: 0.5, fontSize: 18, bold: true, color: C.background1 });
  txt(s, [
    { text: "Chatbot d'aide", options: { bold: true, breakLine: true } },
    { text: "/chat", options: { color: C.accent6, breakLine: true } },
    { text: "Scanner de tickets", options: { bold: true, breakLine: true } },
    { text: "/receipts/scan", options: { color: C.accent6, breakLine: true } },
    { text: "Décrire une dépense", options: { bold: true, breakLine: true } },
    { text: "/expenses/describe", options: { color: C.accent6, breakLine: true } },
    { text: "Organiser le trajet", options: { bold: true, breakLine: true } },
    { text: "/trips/optimize", options: { color: C.accent6 } },
  ], { x: 9.45, y: 2.4, w: 3.0, h: 3.8, fontSize: 15, color: C.background1, paraSpaceAfter: 4 });
  s.addNotes("L'architecture tient en quatre blocs. L'application Flutter parle directement à Supabase pour les comptes, les activités et les dépenses : la sécurité au niveau des lignes protège les données de chaque groupe. Pour l'IA, l'application appelle notre backend FastAPI, qui fait tourner les modèles en local en 4 bits avec MLX. Le backend expose quatre services : chatbot, scanner, saisie par phrase et trajet.");

  // ---------------------------------------------------------------- 7. Interface : dépenses
  s = S("EQ_CONTENT", "Application");
  s.addText("L'application : gérer les dépenses du groupe", { placeholder: "title" });
  const H = 4.75, Y = 1.45;
  const shots1 = [["interface_après_ajout.jpeg", "Page d'une activité"], ["option_ajout_dépense.jpeg", "Trois façons d'ajouter"],
    ["depense_par_participan_solde.jpeg", "Soldes de chacun"], ["résumé_activit.jpeg", "Qui rembourse qui"]];
  shots1.forEach(([f, c], i) => phone(s, C, f, 0.95 + i * 3.1, Y, H, c, `Écran ${i + 1}`));
  s.addNotes("Voici l'application. Chaque activité, par exemple un voyage, regroupe ses membres, ses dépenses et ses photos. On ajoute une dépense de trois façons : à la main, en scannant un ticket ou en la décrivant en une phrase. L'application calcule les soldes et propose le minimum de virements pour équilibrer les comptes.");

  // ---------------------------------------------------------------- 8. Interface : saisie par l'IA
  s = S("EQ_CONTENT", "Application");
  s.addText("L'IA remplit la dépense à votre place", { placeholder: "title" });
  const shots2 = [["scaner_document.jpeg", "1. Photo du ticket"], ["formulaire_relative_scan_document.jpeg", "2. Formulaire pré-rempli"]];
  shots2.forEach(([f, c], i) => phone(s, C, f, 0.95 + i * 3.1, Y, H, c, `Scan ${i + 1}`));
  phone(s, C, "formulaire_decrire_depense_suite.jpeg", 7.15, Y, H, "Rempli depuis une phrase", "Phrase");
  card(s, C, 10.0, 1.45, 2.7, 4.75, "Phrase exemple", "FFF7ED");
  txt(s, [
    { text: "On écrit :", options: { bold: true, breakLine: true } },
    { text: "« Haythame a payé le taxi 18 DH pour nous deux »", options: { italic: true, breakLine: true } },
    { text: " ", options: { breakLine: true } },
    { text: "L'IA déduit le montant, le payeur, les participants et la répartition.", options: {} },
  ], { x: 10.25, y: 1.75, w: 2.25, h: 4.3, fontSize: 15, color: C.text1 });
  s.addNotes("Deux modèles font la saisie à la place de l'utilisateur. À gauche, on photographie un ticket : le modèle vision-langage lit l'enseigne, la date, le total et les articles, puis pré-remplit le formulaire en indiquant l'origine de chaque champ. À droite, on décrit la dépense en une phrase et le modèle en tire une dépense structurée. Dans les deux cas, l'utilisateur vérifie avant d'enregistrer.");

  // ---------------------------------------------------------------- 9. Interface : voyage
  s = S("EQ_CONTENT", "Application");
  s.addText("Organiser le voyage : programme, carte et trajet", { placeholder: "title" });
  const shots3 = [["afficher_liste_programmes.jpeg", "Lieux et votes"], ["calendrier_programmes.jpeg", "Calendrier"],
    ["display_programme_map.jpeg", "Carte Apple Plans"], ["resultat_trajet_proposé.jpeg", "Trajet optimisé"]];
  shots3.forEach(([f, c], i) => phone(s, C, f, 0.95 + i * 3.1, Y, H, c, `Voyage ${i + 1}`));
  s.addNotes("Pour un voyage, le groupe propose des lieux et vote pour ou contre. On les voit en liste, en calendrier ou sur la carte. Le bouton Organiser le trajet calcule le meilleur ordre de visite avec les vrais temps de trajet d'OSRM ; un modèle de langage rédige seulement l'explication, il ne calcule rien.");

  // ---------------------------------------------------------------- 10. Chatbot
  pres.addSection({ title: "Intelligence artificielle" });
  s = S("EQ_CONTENT", "Intelligence artificielle");
  s.addText("Le chatbot : un assistant qui connaît l'application", { placeholder: "title" });
  const steps = [
    ["FaCalculator", "Question sur mon compte ?", "Soldes, voyages, budget : lus dans Supabase et calculés"],
    ["FaFilter", "Routeur", "Écarte le hors sujet, oriente vers le support"],
    ["FaSearch", "Recherche (RAG)", "Trouve 3 passages parmi 271 sujets vérifiés"],
    ["FaRobot", "Qwen3-4B affiné (LoRA)", "Rédige la réponse en direct ; chaque réponse peut être notée"],
  ];
  steps.forEach(([ic, t, d], i) => {
    const y = 1.45 + i * 1.32;
    card(s, C, 0.6, y, 7.3, 1.12, `Étape ${i + 1}`);
    txt(s, t, { x: 1.75, y: y + 0.12, w: 6.0, h: 0.45, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    txt(s, d, { x: 1.75, y: y + 0.58, w: 6.0, h: 0.45, fontSize: 14, color: C.text1, valign: "middle" });
  });
  for (let i = 0; i < steps.length; i++) await badge(s, steps[i][0], 0.82, 1.6 + i * 1.32, 0.8, i === 3 ? HEX.accent2 : HEX.accent1, `Étape ${i + 1}`);
  const stats = [["0,731", "score global (v20, 939 questions de test)"], ["2,6 %", "de questions hors sujet encore traitées"], ["0", "montant inventé : compte lu, jamais généré"]];
  stats.forEach(([v, l], i) => {
    const y = 1.45 + i * 1.75;
    card(s, C, 8.3, y, 4.4, 1.55, `Chiffre ${i + 1}`, C.text2);
    txt(s, v, { x: 8.55, y: y + 0.12, w: 3.9, h: 0.8, fontSize: 40, bold: true, color: C.background1, valign: "middle" });
    txt(s, l, { x: 8.55, y: y + 0.95, w: 3.9, h: 0.5, fontSize: 14, color: C.accent6 });
  });
  s.addNotes("Le chatbot répond aux questions sur l'application. Une question sur vos soldes ne passe pas par le modèle : les montants sont lus dans Supabase et calculés, donc jamais inventés. Sinon, un routeur écarte le hors sujet, une recherche retrouve les passages utiles parmi 271 sujets, et Qwen3-4B affiné par LoRA rédige la réponse. La version servie, v20, obtient 0,731 sur 939 questions de test et ne répond plus qu'à 2,6 % des questions hors sujet.");

  // ---------------------------------------------------------------- 10 bis. Chatbot connecté au compte
  s = S("EQ_CONTENT", "Intelligence artificielle");
  s.addText("Le chatbot agit aussi sur votre compte", { placeholder: "title" });
  const asks = [
    ["FaSuitcase", "« Liste mes voyages »", "Voyages en cours : lieu, dates, membres, total, mon solde"],
    ["FaUsers", "« Les partenaires et les dépenses de Marrakech »", "Participants, total, ma part, remboursements, dernières dépenses"],
    ["FaExternalLinkAlt", "« Ouvre Marrakech »", "La page du voyage s'ouvre toute seule"],
    ["FaWallet", "« Mes dépenses de ce mois-ci »", "Revenus, dépenses, charges à payer, reste à vivre, catégories"],
    ["FaRedo", "« Ajoute Netflix 65 MAD chaque mois le 5 »", "Charge mensuelle proposée, ajoutée seulement si je confirme"],
  ];
  for (let i = 0; i < asks.length; i++) {
    const y = 1.4 + i * 1.05;
    card(s, C, 0.6, y, 7.0, 0.92, `Demande ${i + 1}`);
    await badge(s, asks[i][0], 0.78, y + 0.14, 0.64, i === 4 ? HEX.accent2 : HEX.accent1, `Demande ${i + 1}`);
    txt(s, asks[i][1], { x: 1.6, y: y + 0.08, w: 5.85, h: 0.4, fontSize: 15, bold: true, color: C.text1, valign: "middle",
      objectName: `Demande ${i + 1} exemple` });
    txt(s, asks[i][2], { x: 1.6, y: y + 0.48, w: 5.85, h: 0.38, fontSize: 13, color: C.text1, valign: "middle",
      objectName: `Demande ${i + 1} réponse` });
  }
  // Maquette de l'échange (données d'exemple)
  card(s, C, 8.0, 1.4, 4.75, 5.12, "Maquette fond", C.text2);
  txt(s, "Exemple d'échange", { x: 8.25, y: 1.52, w: 4.3, h: 0.35, fontSize: 13, bold: true, color: C.accent6,
    objectName: "Maquette titre" });
  s.addShape("roundRect", { x: 9.75, y: 1.98, w: 2.8, h: 0.62, rectRadius: 0.14, fill: { color: C.accent1 },
    line: { color: C.accent1, width: 0 }, objectName: "Maquette question fond" });
  txt(s, "Ajoute Netflix 65 MAD chaque mois le 5", { x: 9.87, y: 2.02, w: 2.6, h: 0.55, fontSize: 12,
    color: C.background1, valign: "middle", objectName: "Maquette question" });
  s.addShape("roundRect", { x: 8.2, y: 2.75, w: 4.35, h: 1.25, rectRadius: 0.14, fill: { color: C.background1 },
    line: { color: C.background1, width: 0 }, objectName: "Maquette réponse fond" });
  txt(s, "Je te propose d'ajouter cette charge mensuelle : Netflix — 65,00 MAD, le 5 de chaque mois, catégorie Abonnements.",
    { x: 8.35, y: 2.83, w: 4.05, h: 1.1, fontSize: 12, color: C.text1, valign: "middle", objectName: "Maquette réponse" });
  s.addShape("roundRect", { x: 8.2, y: 4.15, w: 4.35, h: 1.35, rectRadius: 0.14, fill: { color: C.background2 },
    line: { color: C.accent1, width: 1 }, objectName: "Maquette carte fond" });
  txt(s, [
    { text: "Netflix", options: { bold: true, breakLine: true } },
    { text: "−65,00 MAD · le 5 de chaque mois · Abonnements" },
  ], { x: 8.35, y: 4.22, w: 4.05, h: 0.62, fontSize: 12, color: C.text1, objectName: "Maquette carte texte" });
  s.addShape("roundRect", { x: 8.35, y: 4.92, w: 2.3, h: 0.45, rectRadius: 0.2, fill: { color: C.accent1 },
    line: { color: C.accent1, width: 0 }, objectName: "Maquette bouton fond" });
  txt(s, "+ Ajouter au budget", { x: 8.35, y: 4.92, w: 2.3, h: 0.45, fontSize: 12, bold: true, color: C.background1,
    align: "center", valign: "middle", objectName: "Maquette bouton" });
  txt(s, "Rien n'est écrit sans ce toucher : l'assistant lit et propose, l'app enregistre.", { x: 8.25, y: 5.65, w: 4.3,
    h: 0.75, fontSize: 12, italic: true, color: C.accent6, objectName: "Maquette légende" });
  s.addNotes("Connecté, l'assistant ne se limite plus aux questions d'usage : il liste vos voyages, donne le détail d'un voyage avec les participants, le total, votre part et les dernières dépenses, ouvre la page d'un voyage, résume votre budget du mois et propose d'ajouter une charge qui revient chaque mois. Comme pour les soldes, ces réponses ne passent pas par le modèle de langue : elles sont calculées à partir de Supabase, avec vos droits, donc aucun montant n'est inventé. Les actions arrivent sous forme de boutons. Et pour une charge mensuelle, l'assistant ne fait que proposer : elle n'est ajoutée que si vous touchez « Ajouter au budget ».");

  // ---------------------------------------------------------------- 11. Autres modèles
  s = S("EQ_CONTENT", "Intelligence artificielle");
  s.addText("Les autres modèles : l'affinage change tout", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [
    { name: "Modèle de base", labels: ["Chatbot", "Scanner de tickets", "Saisie par phrase"], values: [0.276, 0.792, 0.656] },
    { name: "Modèle affiné", labels: ["Chatbot", "Scanner de tickets", "Saisie par phrase"], values: [0.770, 0.954, 0.976] },
  ], {
    x: 0.6, y: 1.4, w: 6.9, h: 5.2, barDir: "col", barGapWidthPct: 60,
    chartColors: [HEX.accent5, HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelFormatCode: "0.000", dataLabelFontSize: 12, dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt",
    valAxisHidden: true, valAxisMaxVal: 1.1, valAxisMinVal: 0, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt",
    showLegend: true, legendPos: "t", legendFontSize: 13, legendFontFace: "+mn-lt", legendColor: HEX.dk1,
    showTitle: true, title: "Score global sur le jeu de test de chaque modèle", titleFontSize: 14, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    objectName: "Graphique des scores",
  });
  const models = [
    ["FaReceipt", "Scanner de tickets", "Qwen3-VL-4B + LoRA · total exact sur 97,2 % des tickets"],
    ["FaCommentDots", "Décrire la dépense", "Qwen3-4B + LoRA · montant juste à 99,3 %"],
    ["FaRoute", "Trajet du voyage", "Algorithme exact + OSRM · Qwen3-4B ne fait que rédiger"],
  ];
  for (let i = 0; i < 3; i++) {
    const y = 1.5 + i * 1.72;
    card(s, C, 7.9, y, 4.8, 1.5, `Modèle ${i + 1}`);
    await badge(s, models[i][0], 8.15, y + 0.3, 0.85, HEX.accent1, `Modèle ${i + 1}`);
    txt(s, models[i][1], { x: 9.2, y: y + 0.18, w: 3.35, h: 0.45, fontSize: 17, bold: true, color: C.text1, valign: "middle" });
    txt(s, models[i][2], { x: 9.2, y: y + 0.65, w: 3.35, h: 0.75, fontSize: 14, color: C.text1 });
  }
  s.addNotes("Le graphique compare chaque modèle avant et après affinage, sur son propre jeu de test. Le chatbot passe de 0,28 à 0,77, le scanner de 0,79 à 0,95 et la saisie par phrase de 0,66 à 0,98. Pour le trajet, nous n'avons pas confié le calcul au modèle : un algorithme exact choisit l'ordre de visite, et le modèle explique le résultat.");

  // ---------------------------------------------------------------- 12. Conclusion
  pres.addSection({ title: "Conclusion" });
  s = S("EQ_DARK_TOP", "Conclusion");
  s.addText("Conclusion", { placeholder: "title" });
  card(s, C, 0.8, 1.9, 5.7, 3.9, "Bilan", C.accent1);
  txt(s, "Ce que nous avons réalisé", { x: 1.1, y: 2.1, w: 5.1, h: 0.5, fontSize: 20, bold: true, color: C.background1 });
  txt(s, [
    { text: "Une application iOS complète, testée sur iPhone", options: { bullet: true, breakLine: true } },
    { text: "Quatre services d'IA locaux et gratuits", options: { bullet: true, breakLine: true } },
    { text: "Des modèles affinés, évalués et suivis de bout en bout", options: { bullet: true } },
  ], { x: 1.1, y: 2.75, w: 5.1, h: 2.9, fontSize: 17, color: C.background1, paraSpaceAfter: 10 });
  card(s, C, 6.85, 1.9, 5.7, 3.9, "Perspectives", C.background1);
  txt(s, "Et ensuite", { x: 7.15, y: 2.1, w: 5.1, h: 0.5, fontSize: 20, bold: true, color: C.text2 });
  txt(s, [
    { text: "Enrichir la base du chatbot chaque semaine (KB-Flow)", options: { bullet: true, breakLine: true } },
    { text: "Réentraîner le chatbot sur les nouvelles fonctions", options: { bullet: true, breakLine: true } },
    { text: "Héberger le backend et publier sur les stores", options: { bullet: true, breakLine: true } },
    { text: "Paiements entre membres", options: { bullet: true } },
  ], { x: 7.15, y: 2.75, w: 5.1, h: 2.9, fontSize: 17, color: C.text1, paraSpaceAfter: 10 });
  txt(s, "Merci de votre attention. Place aux questions !", { x: 0.8, y: 6.2, w: 11.7, h: 0.6, fontSize: 22, bold: true,
    color: C.accent6, align: "center", valign: "middle" });
  s.addNotes("Pour conclure : nous avons livré une application iOS complète, quatre services d'IA qui tournent en local et gratuitement, et une chaîne d'entraînement et d'évaluation suivie. La suite : enrichir la base du chatbot chaque semaine avec KB-Flow, qui fait l'objet de la seconde présentation, réentraîner le chatbot sur les nouvelles fonctions, puis héberger le backend et publier l'application. Merci, nous sommes prêts pour vos questions.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("→", OUT);
}

main().catch((e) => { console.error(e); process.exit(1); });
