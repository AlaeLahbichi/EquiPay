// Briques communes aux deux présentations (thème « Lagon » d'EquiPay, layouts, icônes, cadres de téléphone)
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");

const ROOT = "/Users/alaethelegend/Desktop/EMSI_5/Projets/Generation_Textuelle_Mardi";
const SCREENS = ROOT + "/rapport/screens/";
const LOGO = ROOT + "/rapport/rapport_automatisation/images/logo_equipay.png";
const LOGO_EMSI = ROOT + "/rapport/rapport_automatisation/images/logo_emsi.png";

const THEME = {
  name: "EquiPay Lagon",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "0F172A", lt1: "FFFFFF", dk2: "134E4A", lt2: "F0FDFA",
    accent1: "0D9488", accent2: "F97316", accent3: "16A34A", accent4: "DC2626",
    accent5: "64748B", accent6: "CCFBF1", hlink: "0D9488", folHlink: "0F766E",
  },
};
const HEX = THEME.colors;

async function icon(name, color) {
  const svg = ReactDOMServer.renderToStaticMarkup(
    React.createElement(fa[name], { color: "#" + color, size: 256 }));
  const buf = await sharp(Buffer.from(svg)).resize(256, 256).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

function setup(pres, footer) {
  pres.layout = "LAYOUT_WIDE"; // 13,33 × 7,5 pouces
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  pres.defineSlideMaster({
    title: "EQ_DARK",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.3, w: 8.2, h: 1.6, fontSize: 48,
        bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.05, w: 8.2, h: 1.2, fontSize: 20,
        color: C.accent6, valign: "top", margin: 0 }, text: "" } },
    ],
  });

  pres.defineSlideMaster({
    title: "EQ_DARK_TOP",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 0.45, w: 11.7, h: 1.0, fontSize: 40,
        bold: true, color: C.background1, valign: "middle", align: "left", margin: 0 }, text: "" } },
    ],
  });

  pres.defineSlideMaster({
    title: "EQ_CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 32,
        bold: true, color: C.text1, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: footer, options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: HEX.accent5, align: "right" },
  });
  return C;
}

// Capture d'écran dans un cadre de téléphone (le cadre est le motif visuel des deux présentations)
function phone(slide, C, file, x, y, h, caption, name) {
  const w = h * 590 / 1280;
  const pad = 0.07;
  slide.addShape("roundRect", { x: x - pad, y: y - pad, w: w + 2 * pad, h: h + 2 * pad, rectRadius: 0.22,
    fill: { color: C.text1 }, line: { color: C.text1, width: 0 },
    shadow: { type: "outer", color: "000000", opacity: 0.25, blur: 8, offset: 3, angle: 90 },
    objectName: `${name} cadre` });
  slide.addImage({ path: SCREENS + file, x, y, w, h, altText: caption, objectName: `${name} capture` });
  if (caption) {
    slide.addText(caption, { x: x - 0.4, y: y + h + 0.15, w: w + 0.8, h: 0.35, fontSize: 13, color: C.text1,
      align: "center", isTextBox: true, margin: 0, objectName: `${name} légende` });
  }
  return w;
}

// Icône blanche dans un disque coloré
async function badge(slide, name, x, y, d, fillColor, objectName, iconColor = "FFFFFF") {
  slide.addShape("ellipse", { x, y, w: d, h: d, fill: { color: fillColor }, line: { color: fillColor, width: 0 },
    objectName: `${objectName} disque` });
  const s = d * 0.52;
  slide.addImage({ data: await icon(name, iconColor), x: x + (d - s) / 2, y: y + (d - s) / 2, w: s, h: s,
    altText: "", objectName: `${objectName} icône` });
}

function card(slide, C, x, y, w, h, objectName, fill) {
  slide.addShape("roundRect", { x, y, w, h, rectRadius: 0.12, fill: { color: fill || C.background2 },
    line: { color: fill || C.background2, width: 0 }, objectName });
}

// Espaces et traits d'union insécables : « 97,2 % » et « KB-Flow » ne se coupent pas en fin de ligne
const nb = (t) => t.replace(/ %/g, "\u00A0%").replace(/KB-Flow/g, "KB\u2011Flow").replace(/ :/g, "\u00A0:");
function fixText(t) { return typeof t === "string" ? nb(t) : t.map((r) => ({ ...r, text: nb(r.text) })); }

module.exports = { fixText, THEME, HEX, SCREENS, LOGO, LOGO_EMSI, icon, setup, phone, badge, card };
