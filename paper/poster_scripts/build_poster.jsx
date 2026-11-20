// Builds the IRIS poster (48 x 36 in) from the template, with placeholders for all figures and numbers.
// Placeholders are written as {{...}} and turned into orange "[...]" text with the "Placeholder" character style.
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var ROOT = "C:/Users/ptejaji/Tejaji/git_clones/fire/paper/";
var TMP = "C:/Users/ptejaji/AppData/Local/Temp/idscripts/";
var log = [];
function isOpen(name) { for (var i = 0; i < app.documents.length; i++) if (app.documents[i].name === name) return true; return false; }
var OUTNAME = "poster_project_v2.indd";
function main() {




var src = File(ROOT + "poster.indd");
var dst = File(ROOT + OUTNAME);
if (dst.exists) { var removed = dst.remove(); log.push("removed old " + OUTNAME + ": " + removed); }
var copied = src.copy(dst); log.push("copied template: " + copied);
var doc = app.open(dst, false);
// Start from a clean page even if the old file could not be replaced: keep only the template's fold lines.
var keepers = 0;
for (var pi = doc.pages[0].allPageItems.length - 1; pi >= 0; pi--) {
  var itm = doc.pages[0].allPageItems[pi];
  if (itm.constructor.name === "GraphicLine") {   // keep only the template's vertical fold lines
    var gb = itm.geometricBounds;
    if (Math.abs(gb[3] - gb[1]) < 0.05 && Math.abs(gb[2] - gb[0]) > 20) { keepers++; continue; }
  }
  try { itm.remove(); } catch (e) {}
}
log.push("page cleared; kept " + keepers + " template lines");
doc.viewPreferences.horizontalMeasurementUnits = MeasurementUnits.INCHES;
doc.viewPreferences.verticalMeasurementUnits = MeasurementUnits.INCHES;
var page = doc.pages[0];

// ---------------------------------------------------------------- colours
function swatch(name, cmyk) {
  var c = doc.colors.itemByName(name);
  if (!c.isValid) c = doc.colors.add({ name: name, model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: cmyk });
  return c;
}
var INK = swatch("Ink", [75, 60, 50, 75]);        // near-black blue-grey
var OCEAN = swatch("Ocean", [85, 30, 35, 10]);    // teal (left panel)
var NAVY = swatch("Navy", [95, 75, 30, 25]);      // centre panel
var FIRE = swatch("Fire", [10, 80, 90, 5]);       // orange-red (right panel, placeholders)
var SOFT = swatch("Soft", [4, 2, 4, 0]);          // light panel fill
var LINE = swatch("Line", [20, 12, 12, 0]);
var MUTED = swatch("Muted", [45, 30, 30, 5]);
var PAPER = doc.swatches.itemByName("Paper");

// ---------------------------------------------------------------- styles
function pstyle(name, props) {
  var s = doc.paragraphStyles.itemByName(name);
  if (!s.isValid) s = doc.paragraphStyles.add({ name: name });
  s.properties = props;
  return s;
}
var base = { appliedFont: "Myriad Pro", fontStyle: "Regular", pointSize: 25, leading: 29.5, fillColor: INK,
             hyphenation: false, spaceAfter: 0.1, justification: Justification.LEFT_ALIGN };
var BODY = pstyle("Body", base);
var BULLET = pstyle("Bullet", { basedOn: BODY, bulletsAndNumberingListType: ListType.BULLET_LIST,
  leftIndent: 0.38, firstLineIndent: -0.38, spaceAfter: 0.1, keepAllLinesTogether: true });
var LEAD = pstyle("Lead", { basedOn: BODY, fontStyle: "Bold", fillColor: OCEAN, spaceAfter: 0.03 });
var HEAD = pstyle("Header", { basedOn: BODY, fontStyle: "Bold", pointSize: 38, leading: 42, fillColor: PAPER,
  capitalization: Capitalization.ALL_CAPS, tracking: 40, spaceAfter: 0 });
var FIGLAB = pstyle("FigLabel", { basedOn: BODY, fontStyle: "Bold", pointSize: 32, leading: 36, fillColor: MUTED,
  justification: Justification.CENTER_ALIGN, spaceAfter: 0.08 });
var FIGDESC = pstyle("FigDesc", { basedOn: BODY, pointSize: 25, leading: 29, fillColor: MUTED,
  justification: Justification.CENTER_ALIGN, spaceAfter: 0.05 });
var NOTE = pstyle("FigNote", { basedOn: BODY, fontStyle: "Bold", pointSize: 21, leading: 25, fillColor: FIRE, justification: Justification.CENTER_ALIGN, spaceAfter: 0 });
var CAPTION = pstyle("Caption", { basedOn: BODY, fontStyle: "Italic", pointSize: 20, leading: 23.5, spaceAfter: 0 });
var TILENUM = pstyle("TileNumber", { basedOn: BODY, fontStyle: "Bold", pointSize: 50, leading: 54, fillColor: FIRE,
  justification: Justification.CENTER_ALIGN, spaceAfter: 0.03 });
var TILELAB = pstyle("TileLabel", { basedOn: BODY, pointSize: 20, leading: 23, justification: Justification.CENTER_ALIGN, spaceAfter: 0 });
var TABLE = pstyle("TableText", { basedOn: BODY, pointSize: 21, leading: 24.5, spaceAfter: 0 });
var TABLEHEAD = pstyle("TableHead", { basedOn: TABLE, fontStyle: "Bold", fillColor: PAPER });
var REF = pstyle("Reference", { basedOn: BODY, pointSize: 17.5, leading: 21, spaceAfter: 0.04,
  leftIndent: 0.4, firstLineIndent: -0.4 });
var BOXHEAD = pstyle("BoxHead", { basedOn: BODY, fontStyle: "Bold", pointSize: 27, leading: 31, fillColor: OCEAN, spaceAfter: 0.06 });
var FIGTITLE = pstyle("FigTitle", { basedOn: BODY, fontStyle: "Bold", pointSize: 32, leading: 36, fillColor: INK, spaceAfter: 0 });

var PH = doc.characterStyles.itemByName("Placeholder");
if (!PH.isValid) PH = doc.characterStyles.add({ name: "Placeholder" });
PH.properties = { fontStyle: "Bold", fillColor: FIRE };
var BOLD = doc.characterStyles.itemByName("Bold");
if (!BOLD.isValid) BOLD = doc.characterStyles.add({ name: "Bold" });
BOLD.properties = { fontStyle: "Bold" };

// ---------------------------------------------------------------- layout helpers
// Every block is built at y = 0 and returns {items, h}; panels then stack blocks and share leftover space.
var HEAD_H = 0.72, GAP = 0.15;
function rect(items, b, fill, stroke, weight, dashed) {
  var r = page.rectangles.add({ geometricBounds: b, fillColor: fill || "None", strokeColor: stroke || "None", strokeWeight: weight || 0 });
  if (dashed) r.strokeType = doc.strokeStyles.itemByName("Dashed");
  items.push(r); return r;
}
function markup(f) {   // **bold** and {{placeholder}} inside one frame, so heights are measured on the final text
  var pairs = [["\\*\\*(.+?)\\*\\*", "$1", BOLD], ["\\{\\{(.+?)\\}\\}", "[$1]", PH]];
  for (var i = 0; i < pairs.length; i++) {
    app.findGrepPreferences = app.changeGrepPreferences = NothingEnum.NOTHING;
    app.findGrepPreferences.findWhat = pairs[i][0];
    app.changeGrepPreferences.changeTo = pairs[i][1];
    app.changeGrepPreferences.appliedCharacterStyle = pairs[i][2];
    f.parentStory.changeGrep();
  }
  app.findGrepPreferences = app.changeGrepPreferences = NothingEnum.NOTHING;
  app.findGrepPreferences.findWhat = "→";
  var hits = f.parentStory.findGrep();
  for (var k = 0; k < hits.length; k++) { hits[k].appliedFont = "Segoe UI"; hits[k].fontStyle = "Regular"; }
  app.findGrepPreferences = NothingEnum.NOTHING;
}
function setText(f, paras) {
  var txt = [], styles = [];
  for (var i = 0; i < paras.length; i++) { txt.push(paras[i][1]); styles.push(paras[i][0] || BODY); }
  f.contents = txt.join("\r");
  for (var j = 0; j < f.paragraphs.length && j < styles.length; j++) f.paragraphs[j].appliedParagraphStyle = styles[j];
  markup(f);
}
// Text frame whose height shrinks to fit its text (binary search also works for balanced multi-column frames).
function fitText(items, y, x1, x2, paras, opts) {
  opts = opts || {};
  var f = page.textFrames.add({ geometricBounds: [y, x1, y + 30, x2] });
  var p = f.textFramePreferences;
  p.insetSpacing = [0, 0, 0, 0];
  if (opts.cols) { p.textColumnCount = opts.cols; p.textColumnGutter = opts.gutter || 0.6; p.verticalBalanceColumns = true; }
  setText(f, paras);
  var lo = 0.3, hi = 30;
  for (var it = 0; it < 22; it++) {
    var mid = (lo + hi) / 2;
    f.geometricBounds = [y, x1, y + mid, x2];
    if (f.overflows) lo = mid; else hi = mid;
  }
  f.geometricBounds = [y, x1, y + hi + 0.02, x2];
  items.push(f);
  return hi + 0.02;
}
function fixedText(items, b, paras, opts) {
  opts = opts || {};
  var f = page.textFrames.add({ geometricBounds: b });
  f.textFramePreferences.insetSpacing = [0, 0, 0, 0];
  if (opts.valign) f.textFramePreferences.verticalJustification = opts.valign;
  setText(f, paras);
  items.push(f); return f;
}
function headerBlock(x1, x2, num, title, color) {
  var items = [];
  rect(items, [0, x1, HEAD_H, x2], color);
  fixedText(items, [0, x1 + 0.3, HEAD_H, x2 - 0.2], [[HEAD, num + "   " + title]], { valign: VerticalJustification.CENTER_ALIGN });
  return { items: items, h: HEAD_H };
}
function figureBox(items, b, num, title, desc) {
  rect(items, b, SOFT, MUTED, 2.5, true);
  fixedText(items, [b[0] + 0.3, b[1] + 0.4, b[2] - 0.3, b[3] - 0.4],
    [[FIGLAB, "FIGURE " + num + " — PLACEHOLDER"], [FIGDESC, title], [FIGDESC, desc]],
    { valign: VerticalJustification.CENTER_ALIGN });
}
function tileBox(items, b, number, label) {
  rect(items, b, SOFT, LINE, 1.5);
  fixedText(items, [b[0] + 0.15, b[1] + 0.15, b[2] - 0.15, b[3] - 0.15], [[TILENUM, number], [TILELAB, label]],
    { valign: VerticalJustification.CENTER_ALIGN });
}
function shift(items, dy) { for (var i = 0; i < items.length; i++) items[i].move(undefined, [0, dy]); }
// Stack sections (each a list of blocks) top to bottom; leftover space is spread evenly between sections.
function stack(sections, top, bottom) {
  var total = 0, i, j, hs = [];
  for (i = 0; i < sections.length; i++) for (j = 0; j < sections[i].length; j++) { total += sections[i][j].h + (j ? GAP : 0); hs.push(sections[i][j].h.toFixed(2)); }
  log.push("block heights: " + hs.join(", ") + " | total " + total.toFixed(2) + " of " + (bottom - top));
  var spare = bottom - top - total;
  // spread spare space over every gap: gaps between sections weigh 2.5x gaps inside a section
  // (the header-to-first-block gap stays tight so headers sit on their content)
  var inner = 0, nb = Math.max(1, sections.length - 1);
  for (i = 0; i < sections.length; i++) inner += Math.max(0, sections[i].length - 2);
  var unit = Math.max(0, Math.min(0.4, spare / (inner + 2.5 * nb)));   // small extra inside sections
  var between = Math.max(0, (spare - unit * inner) / nb);              // the rest separates sections
  var y = top;
  for (i = 0; i < sections.length; i++) {
    for (j = 0; j < sections[i].length; j++) {
      if (j) y += GAP + (j >= 2 ? unit : 0);
      shift(sections[i][j].items, y);
      y += sections[i][j].h;
    }
    y += between;
  }
  return spare;
}
function textBlock(x1, x2, paras, opts) { var items = []; var h = fitText(items, 0, x1, x2, paras, opts); return { items: items, h: h }; }

// Panel columns (folds at 12 and 36 in).
var L1 = 1.0, L2 = 11.5, C1 = 12.5, C2 = 35.5, R1 = 36.5, R2 = 47.0, TOP = 0.5, BOT = 35.5;
var FIGDIR = "figures/";   // = paper/isef_latex/figures/
var FGAP = 0.5;

function figAt(items, y, x1, w, h, num, file, desc, note) {
  var img = File(ROOT + "isef_latex/" + FIGDIR + file);
  if (img.exists) {   // place the real graph, scaled to fit the frame with its aspect ratio kept
    var fr = page.rectangles.add({ geometricBounds: [y, x1, y + h, x1 + w], fillColor: "None", strokeColor: LINE, strokeWeight: 1 });
    app.pdfPlacePreferences.pdfCrop = PDFCrop.CROP_MEDIA;   // vector figures: keep the full page so aspect = figsize
    fr.place(img);
    fr.fit(FitOptions.PROPORTIONALLY); fr.fit(FitOptions.CENTER_CONTENT);
    items.push(fr); return;
  }
  log.push("MISSING FIGURE: " + file);
  rect(items, [y, x1, y + h, x1 + w], SOFT, MUTED, 2.5, true);
  var paras = [[FIGLAB, "FIGURE " + num + " — PLACEHOLDER"], [FIGDESC, "Place: " + FIGDIR + file],
               [FIGDESC, desc], [FIGDESC, "Frame " + w.toFixed(2) + " × " + h.toFixed(2) + " in (image aspect kept)"]];
  if (note) paras.push([NOTE, note]);
  fixedText(items, [y + 0.3, x1 + 0.35, y + h - 0.3, x1 + w - 0.35], paras, { valign: VerticalJustification.CENTER_ALIGN });
}
function figRow(x1, x2, figs, maxH) {
  var sumA = 0, i;
  for (i = 0; i < figs.length; i++) sumA += figs[i].aspect;
  var h = (x2 - x1 - FGAP * (figs.length - 1)) / sumA;
  if (maxH && h > maxH) h = maxH;
  var total = h * sumA + FGAP * (figs.length - 1);
  var x = x1 + (x2 - x1 - total) / 2, items = [], capH = 0, xs = [];
  for (i = 0; i < figs.length; i++) {
    var w = figs[i].aspect * h;
    figAt(items, 0, x, w, h, figs[i].num, figs[i].file, figs[i].desc, figs[i].note);
    xs.push([x, w]); x += w + FGAP;
  }
  for (i = 0; i < figs.length; i++) capH = Math.max(capH, fitText(items, h + 0.12, xs[i][0], xs[i][0] + xs[i][1], [[CAPTION, figs[i].caption]]));
  return { items: items, h: h + 0.12 + capH, figH: h };
}
function tableBlock(x1, x2, rows, widths, headColor, captionText) {
  var items = [];
  var f = page.textFrames.add({ geometricBounds: [0, x1, 25, x2] });
  f.textFramePreferences.insetSpacing = [0, 0, 0, 0];
  var lines = [];
  for (var r = 0; r < rows.length; r++) lines.push(rows[r].join("\t"));
  f.contents = lines.join("\r");
  f.parentStory.texts[0].appliedParagraphStyle = TABLE;
  var table = f.parentStory.texts[0].convertToTable("\t", "\r");
  for (var c = 0; c < widths.length; c++) table.columns[c].width = widths[c];
  for (var rr = 0; rr < table.rows.length; rr++) {
    var row = table.rows[rr];
    row.cells.everyItem().topInset = 0.06; row.cells.everyItem().bottomInset = 0.06;
    row.cells.everyItem().leftInset = 0.1; row.cells.everyItem().rightInset = 0.1;
    row.cells.everyItem().verticalJustification = VerticalJustification.CENTER_ALIGN;
    if (rr === 0) { row.fillColor = headColor; row.cells.everyItem().texts[0].appliedParagraphStyle = TABLEHEAD; }
    else if (rr % 2 === 0) row.fillColor = SOFT;
  }
  table.cells.everyItem().topEdgeStrokeColor = LINE; table.cells.everyItem().bottomEdgeStrokeColor = LINE;
  table.cells.everyItem().leftEdgeStrokeWeight = 0; table.cells.everyItem().rightEdgeStrokeWeight = 0;
  markup(f);
  var lo = 0.5, hi = 25;
  for (var it = 0; it < 22; it++) { var mid = (lo + hi) / 2; f.geometricBounds = [0, x1, mid, x2]; if (f.overflows) lo = mid; else hi = mid; }
  f.geometricBounds = [0, x1, hi + 0.03, x2];
  items.push(f);
  var h = hi + 0.03;
  if (captionText) h += 0.12 + fitText(items, h + 0.12, x1, x2, [[CAPTION, captionText]]);
  return { items: items, h: h };
}
function boxBlock(x1, x2, title, paras, color, opts) {
  var items = [], h, HD = (opts && opts.head) || BOXHEAD;
  if (opts && opts.cols === 2) {   // full-width title, then each column in its own frame so no bullet is split
    var th = fitText(items, 0.3, x1 + 0.35, x2 - 0.35, [[HD, title]]);
    var g = opts.gutter || 0.7, mid = (x1 + x2) / 2, k = Math.ceil(paras.length / 2);
    var ha = fitText(items, 0.3 + th, x1 + 0.35, mid - g / 2, paras.slice(0, k));
    var hb = fitText(items, 0.3 + th, mid + g / 2, x2 - 0.35, paras.slice(k));
    h = th + Math.max(ha, hb);
  } else {
    h = fitText(items, 0.3, x1 + 0.35, x2 - 0.35, [[HD, title]].concat(paras));
  }
  rect(items, [0, x1, h + 0.6, x2], SOFT, color, 3.5).sendToBack();
  return { items: items, h: h + 0.6 };
}
function sideBySide(a, b) {   // two blocks built at the same x-range pair; equalise box heights
  var h = Math.max(a.h, b.h);
  return { items: a.items.concat(b.items), h: h };
}

// ---------------------------------------------------------------- native Fig. 2 (study workflow)
var FLOWHEAD = pstyle("FlowHead", { basedOn: BODY, fontStyle: "Bold", pointSize: 22, leading: 25, fillColor: PAPER,
  justification: Justification.CENTER_ALIGN, spaceAfter: 0 });
var FLOWBODY = pstyle("FlowBody", { basedOn: BODY, pointSize: 19, leading: 22.5, spaceAfter: 0.05 });
function arrow(items, xa, xb, y, color) {
  var ln = page.graphicLines.add();
  ln.paths[0].entirePath = [[xa, y], [xb, y]];
  ln.strokeWeight = 5; ln.strokeColor = color; ln.rightLineEnd = ArrowHead.TRIANGLE_ARROW_HEAD;
  items.push(ln); return ln;
}
function flowBlock(x1, x2, steps, captionText) {
  var items = [], n = steps.length, ag = 0.6, w = (x2 - x1 - ag * (n - 1)) / n, TB = 0.75, maxH = 0, i, bx;
  for (i = 0; i < n; i++) {
    bx = x1 + i * (w + ag);
    maxH = Math.max(maxH, fitText(items, TB + 0.15, bx + 0.2, bx + w - 0.2, steps[i].body));
  }
  var H = TB + 0.15 + maxH + 0.15;
  for (i = 0; i < n; i++) {
    bx = x1 + i * (w + ag);
    rect(items, [0, bx, H, bx + w], SOFT, steps[i].color, 3).sendToBack();
    rect(items, [0, bx, TB, bx + w], steps[i].color);
    fixedText(items, [0, bx + 0.1, TB, bx + w - 0.1], [[FLOWHEAD, steps[i].title]], { valign: VerticalJustification.CENTER_ALIGN });
    if (i < n - 1) arrow(items, bx + w + 0.06, bx + w + ag - 0.06, H / 2, MUTED);
  }
  var h = H;
  if (captionText) h += 0.12 + fitText(items, H + 0.12, x1, x2, [[CAPTION, captionText]]);
  return { items: items, h: h };
}

// ================================================================ LEFT: introduction (frozen), hypotheses, background
var purpose = textBlock(L1, L2, [
  [BODY, "Wildfire reports are rare at the 5 km, single-day scale: only **0.404%** of cell-days in this study contained one. Weather-based danger indices estimate fire potential but do not observe the vegetation itself. Imaging spectroscopy records hundreds of narrow bands sensitive to leaf water, chlorophyll and dry matter, directly measuring **fuel state**. This study tests whether hyperspectral reflectance adds predictive information to a multimodal model of official wildfire reports, evaluated at the natural fire rate."]
]);
var rq = boxBlock(L1, L2, "Research question", [
  [BODY, "Does pre-issue hyperspectral reflectance improve prediction of an official wildfire report within 7 days, beyond environmental, historical, human-access and thunder data?"]
], OCEAN);
var hyp = textBlock(L1, L2, [
  [BULLET, "Each new type of data we add improves the predictions."],
  [BULLET, "Hyperspectral images add information the other data types miss."],
  [BULLET, "If not, any gain would be within normal random variation."]
]);
var design = boxBlock(L1, L2, "Variables & controls", [
  [BULLET, "**What we changed:** which data types the model gets"],
  [BULLET, "**What we measured:** AP and precision at 85% recall"],
  [BULLET, "**Kept the same:** cell-days, test years, model settings, alert rule"],
  [BULLET, "**Compared against:** random guessing; model without hyperspectral"]
], OCEAN);
var gap = boxBlock(L1, L2, "Research gap", [
  [BULLET, "Most hyperspectral fire studies map burning or burned areas, not **pre-fire fuel state**."],
  [BULLET, "Satellite heat-detection labels mix up heat with fire starts."],
  [BULLET, "Balanced (50:50) fire/no-fire designs make results look better than real life."],
  [BULLET, "Operational fire indices (Canadian FWI, US NFDRS, USGS WFPI) use weather and broad-band vegetation; hyperspectral imaging is rarely used in them."]
], OCEAN);
var bg = textBlock(L1, L2, [
  [BULLET, "**Hyperspectral** means hundreds of narrow color bands. **Leaf water** absorbs near 970, 1,200, 1,450 and 1,940 nm; **dry matter** near 2,100 nm."],
  [BULLET, "**Sensors:** NASA **EMIT** (ISS, 2022–; 285 bands, 380–2,500 nm, ~60 m), **AVIRIS** (airborne, 224 bands), **PRISMA** (ASI, 2019–; ~240 bands)."],
  [BULLET, "**Rare events:** accuracy misleads when fires are rare; precision–recall is more informative than ROC (Saito & Rehmsmeier 2015). Random guessing scores AP = fire rate."]
]);
var recon = (function () {   // multispectral -> hyperspectral reconstruction: title, 3-step diagram, details
  var items = [], xa = L1 + 0.35, xb = L2 - 0.35;
  var th = fitText(items, 0.3, xa, xb, [[BOXHEAD, "Rebuilding hyperspectral from multispectral"]]);
  var flow = flowBlock(xa, xb, [
    { title: "HLS input", color: OCEAN, body: [[FLOWBODY, "13 broad bands, 30 m (Landsat + Sentinel-2), 2018–19"]] },
    { title: "Transformer (AI model)", color: NAVY, body: [[FLOWBODY, "pretrained spatial-spectral model, fine-tuned on matched HLS–EMIT pairs"]] },
    { title: "240 bands", color: FIRE, body: [[FLOWBODY, "narrow bands at EMIT wavelengths, 400–2,500 nm"]] }
  ]);
  var fy = 0.3 + th + 0.1;
  shift(flow.items, fy); items = items.concat(flow.items);
  var bh = fitText(items, fy + flow.h + 0.2, xa, xb, [
    [BULLET, "**Why:** EMIT began in mid-2022, so the 2018–19 training years had little real hyperspectral coverage."],
    [BULLET, "**How close:** MSE 0.0042 (error; 0 = perfect); SSIM 0.847 (similarity; 1 = perfect)."],
    [BULLET, "**Use:** same cleaning, indices and principal components (a few numbers that summarize hundreds of bands) as real spectra; real AVIRIS images replace them where available."]
  ]);
  var h = fy + flow.h + 0.2 + bh + 0.3;
  rect(items, [0, L1, h, L2], SOFT, FIRE, 3.5).sendToBack();
  return { items: items, h: h };
})();
var indexTable = tableBlock(L1, L2, [
  ["Hyperspectral index", "EMIT bands (nm)", "What it measures"],
  ["NDVI", "664, 858", "Leaf area"],
  ["NDRE", "708, 753", "Chlorophyll"],
  ["PRI", "530, 567", "Plant stress"],
  ["NDWI / NDII", "858, 1238 / 1640", "Leaf & canopy water"],
  ["Water band depth", "970; 1201", "Water absorption"],
  ["CAI", "2019, 2101, 2197", "Dry matter"],
  ["NBR", "858, 2197", "Dry / burnt cover"]
], [3.3, 3.7, 3.5], OCEAN, "Table 1. Narrow-band plant indices we computed from hyperspectral reflectance.");
var leftFixedH = 3 * HEAD_H + purpose.h + rq.h + hyp.h + design.h + gap.h + bg.h + indexTable.h + recon.h + 9 * GAP + 0.2;
var fig1 = figRow(L1, L2, [{ aspect: 2620 / 989, num: "1", file: "coverage_map_timeline.png",
  desc: "Sampled cells and wildfire reports", caption: "Fig. 1. Where and when we sampled: map (left), rows per year (right), 2018–2023." }],
  (BOT - TOP) - leftFixedH - 0.9);
log.push("left spare: " + stack([[headerBlock(L1, L2, "1", "Introduction", OCEAN), purpose, rq],
       [headerBlock(L1, L2, "2", "Hypotheses", OCEAN), hyp, design],
       [headerBlock(L1, L2, "3", "Background", OCEAN), gap, bg, recon, indexTable, fig1]], TOP, BOT).toFixed(2));

// ================================================================ CENTRE: methodology, data analysis
var BODYM = pstyle("BodyMethods", { basedOn: BODY, pointSize: 28, leading: 33.5 });
var BULLETM = pstyle("BulletMethods", { basedOn: BULLET, pointSize: 28, leading: 33.5 });
var BOXHEADM = pstyle("BoxHeadMethods", { basedOn: BOXHEAD, pointSize: 30, leading: 34 });
var methodText = textBlock(C1, C2, [
  [BODYM, "**Study design.** We split the western US into 5 km cells. Each cell on each day (May–October 2018–2023) is one cell-day. We picked cell-days at random **before** looking at fires, so the data keep the real fire rate. A cell-day counts as a fire if an official wildfire report appears there within 7 days. Using only data from at least 2 days before, we scored **351,055** cell-days with **1,419** reports (0.404%)."]
], { cols: 2, gutter: 0.7 });
var fig2 = figRow(C1, C2, [{ aspect: 23 / 5.7, num: "2", file: "poster/fig2_workflow.pdf", desc: "Study workflow",
  caption: "Fig. 2. How the study works. Both kinds of data (all from at least 2 days before the issue date) form one row per cell-day. A model trained only on earlier years scores each row, and one alert cutoff, set once and never changed, turns scores into alerts." }], 4.8);
var BW = (C2 - C1 - 0.5) / 2;
var boxM = boxBlock(C1, C1 + BW, "Ten other data types", [
  [BULLETM, "**Fire history:** past fires nearby"],
  [BULLETM, "**Weather:** temperature, rain, wind, humidity"],
  [BULLETM, "**Fire danger:** danger ratings, dead-fuel dryness"],
  [BULLETM, "**Land:** fuel wetness, terrain, plant greenness"],
  [BULLETM, "**People:** roads, past fire causes, calendar"],
  [BULLETM, "**Storms:** thunder reports"]
], NAVY, { head: BOXHEADM });
var boxH = boxBlock(C1 + BW + 0.5, C2, "Hyperspectral reflectance", [
  [BULLETM, "**Sensors:** EMIT, AVIRIS and PRISMA; 2018–19 rebuilt from HLS"],
  [BULLETM, "**Quality and cleaning:** we dropped cloudy or low-plant cells and water-vapor bands"],
  [BULLETM, "**Features:** plant indices (Table 1) and principal components"]
], FIRE, { head: BOXHEADM });
var boxes = (function () {
  var h = Math.max(boxM.h, boxH.h);
  boxM.items[boxM.items.length - 1].geometricBounds = [0, C1, h, C1 + BW];
  boxH.items[boxH.items.length - 1].geometricBounds = [0, C1 + BW + 0.5, h, C2];
  return { items: boxM.items.concat(boxH.items), h: h };
})();
var shared = boxBlock(C1, C2, "How the model was built", [
  [BULLETM, "**Data table:** one row per cell-day with all data types."],
  [BULLETM, "**Model:** gradient-boosted decision trees."],
  [BULLETM, "**Training:** trained on past years, tested on years it never saw."],
  [BULLETM, "**Alert cutoff:** one cutoff, set once, that catches at least 85% of fires."],
  [BULLETM, "**Fair test:** all data ended at least 2 days before the forecast; no fire appears in both training and testing."]
], NAVY, { cols: 2, gutter: 0.7, head: BOXHEADM });
var foldW = 11.6;
var folds = (function () {   // Table 2 beside a data summary
  var t = tableBlock(C1, C1 + foldW, [
    ["Test year", "Training years", "Test cell-days", "Shared fires"],
    ["2020", "2018–2019", "86,943", "0"],
    ["2021", "2018–2020", "87,544", "0"],
    ["2022", "2018–2021", "88,439", "0"],
    ["2023", "2018–2022", "88,129", "0"],
    ["**Total**", "", "**351,055**", "**0**"]
  ], [2.3, 3.2, 3.1, 3.0], NAVY, "Table 2. Tested on years the model never saw: each test year is left out of its own training years.");
  var s = textBlock(C1 + foldW + 0.6, C2, [
    [BOXHEADM, "Data summary"],
    [BULLETM, "**351,055** test cell-days: 1,419 reports, 349,636 without (0.404%)"],
    [BULLETM, "**178,888** training-only cell-days (2018–19), never scored"],
    [BULLETM, "**127** cell-days removed: fire still burning at issue"]
  ]);
  return { items: t.items.concat(s.items), h: Math.max(t.h, s.h) };
})();
var centreFixed = 2 * HEAD_H + methodText.h + fig2.h + boxes.h + shared.h + folds.h + 6 * GAP + 0.5;
var avail = (BOT - TOP) - centreFixed + 0.5;
var hero = figRow(C1, C2, [{ aspect: 2021 / 941, num: "3", file: "emit_spectral_signatures.png",
    desc: "Mean EMIT reflectance, future-fire cells vs matched controls",
    caption: "Fig. 3. Future-fire cells reflected light differently from matched controls. Average EMIT reflectance (± standard error) of 189 cells with a satellite fire detection in the next 7 days. Controls: 1,161 cells from the same scene and date. Fire cells were darker at 750–1,300 nm and brighter in visible and shortwave-infrared bands; grey = water-vapor bands." }],
    Math.min(avail * 0.5 - 0.7, 7.0));
var row2 = figRow(C1, C2, [
  { aspect: 1662 / 1061, num: "4", file: "ablation_progression.png", desc: "AP as each data family is added",
    caption: "Fig. 4. Hyperspectral data gave the biggest single gain. Adding one data type at a time (85% recall), AP rose from 0.045 to 0.623; the last step added 0.125." },
  { aspect: 1219 / 909, num: "5", file: "precision_recall_progression_v2.png", desc: "Precision–recall, final model",
    caption: "Fig. 5. Precision vs recall for the final model. Scored on 351,055 cell-days from years the model never saw; dot = alert cutoff; dashed = random guessing." }
], Math.min(avail - hero.h - GAP - 1.35, 7.0));
log.push("centre spare: " + stack([[headerBlock(C1, C2, "4", "Methodology", NAVY), methodText, fig2, boxes, shared, folds],
       [headerBlock(C1, C2, "5", "Data analysis", NAVY), hero, row2]], TOP, BOT).toFixed(2));

// ================================================================ RIGHT: results, conclusion (light touch)
var tiles = (function () {
  var items = [], tw = (R2 - R1 - 0.4) / 2, th = 1.6, tx = [R1, R2 - (R2 - R1 - 0.4) / 2];
  var data = [
    ["0.623", "Average precision of the final model (random guessing: 0.004)"],
    ["+0.125", "AP gain from adding hyperspectral data"],
    ["73.3%", "Precision (95% range 68.5–77.8%)"],
    ["85.0%", "Recall (95% range 82.5–87.4%)"]
  ];
  for (var t = 0; t < 4; t++) {
    var yy = Math.floor(t / 2) * (th + 0.3);
    tileBox(items, [yy, tx[t % 2], yy + th, tx[t % 2] + tw], data[t][0], data[t][1]);
  }
  return { items: items, h: 2 * th + 0.3 };
})();
var takeaways = textBlock(R1, R2, [
  [BULLET, "**More data types, better model:** AP rose step by step from 0.045 (fire history) to 0.498 as ten other data types were added (Fig. 4)."],
  [BULLET, "**Hyperspectral gave the biggest gain:** +0.125 AP, and an estimated 49% fewer false alarms at the same 85% recall (Table 3)."],
  [BULLET, "**Spectral evidence:** on EMIT scenes with matched controls (8,108 test rows), reflectance alone beat weather alone (AP 0.698 vs 0.624); combined, 0.741. This is a separate check on EMIT scenes, using satellite fire detections as the label, so it is not the main result."],
  [BULLET, "**Final result:** 1,206 of 1,419 reports flagged; 439 false alarms among 349,636 no-fire cell-days (0.13%); F1 0.79 (95% range 75.8–80.6%) (Fig. 6)."]
]);
var hsiTable = tableBlock(R1, R2, [
  ["Measure", "Without HSI", "With HSI", "Change"],
  ["Average precision", "0.498", "**0.623**", "+0.125"],
  ["Precision @ 85% recall", "58.2%", "**73.3%**", "+15.1 pts"],
  ["False alarms", "≈ 866 (est.)", "**439**", "−49% (est.)"]
], [4.0, 2.2, 2.1, 2.2], FIRE, "Table 3. Effect of hyperspectral imaging (HSI) on the same 351,055 cell-days. False alarms without HSI are estimated from its precision at equal recall.");
var opTable = figRow(R1, R2, [
  { aspect: 1231 / 976, num: "6", file: "confusion_matrix.png", desc: "Confusion matrix",
    caption: "Fig. 6. Hits and misses at the alert cutoff (0 = no report, 1 = report)." },
  { aspect: 1299 / 1060, num: "7", file: "calibration.png", desc: "Calibration",
    caption: "Fig. 7. Calibration check. Scores are research rankings, not exact probabilities." }
], 3.25);
var defs = boxBlock(R1, R2, "What the numbers mean", [
  [BULLET, "**Precision:** of all alerts, the share that were real fire reports."],
  [BULLET, "**Recall:** of all real fire reports, the share we flagged."],
  [BULLET, "**Average precision (AP):** one overall score for how well fires are ranked; random guessing scores 0.004 (the fire rate)."],
  [BULLET, "**F1:** balance of precision and recall. **95% range:** spread from resampling 100 km map blocks 1,000 times."]
], FIRE);
var discussion = textBlock(R1, R2, [
  [BULLET, "**Possible reason:** the spectral differences fall in bands linked to canopy water and green biomass, which weather and danger indices only approximate."],
  [BULLET, "**Rebuilt spectra:** used only for the 2018–19 training years. If test years used only measured spectra, rebuild errors affect learning, not scoring."],
  [BULLET, "**Generalization:** tested in the western US only; fixed features like terrain may let the model partly memorize places."]
]);
var concl = textBlock(R1, R2, [
  [BULLET, "Many data types together predicted official wildfire reports far above random guessing (AP 0.623 vs 0.004). This matches our first idea."],
  [BULLET, "Hyperspectral images added information the other ten data types lacked: AP +0.125 and an estimated 49% fewer false alarms at equal recall. The low end of its precision 95% range (68.5%) is above the 58.2% without it. This matches our second idea."],
  [BULLET, "**Future work:** test on the sealed 2024 season; add event-level lightning data; denser hyperspectral revisits; other regions."]
]);
var limits = boxBlock(R1, R2, "Limitations", [
  [BULLET, "Report dates can lag or precede fire starts, and are day-level."],
  [BULLET, "EMIT revisits are irregular; 2018–19 spectra are rebuilt."],
  [BULLET, "POWER and gridMET are coarse; ISD thunder is not a lightning network."],
  [BULLET, "The alert cutoff was chosen on the test-year scores; one region only."]
], FIRE);
var ack = (function () {
  var items = [];
  var h = fitText(items, 0, R1, R2 - 2.9, [
    [BODY, "Data: NASA JPL & LP DAAC (EMIT, AVIRIS), ASI (PRISMA), NASA HLS, FIRMS, NIFC WFIGS, USFS FPA-FOD, NASA POWER, gridMET, MODIS, SRTM, US Census TIGER, NOAA ISD & GOES GLM. Analysis: scikit-learn."]
  ]);
  var q = 2.5;
  rect(items, [0, R2 - 2.5, q, R2], SOFT, MUTED, 2.5, true);
  fixedText(items, [0.05, R2 - 2.45, q - 0.05, R2 - 0.05], [[FIGDESC, "QR CODE"], [FIGDESC, "pending approval"]],
    { valign: VerticalJustification.CENTER_ALIGN });
  return { items: items, h: Math.max(h, q) };
})();
var spare = stack([[headerBlock(R1, R2, "6", "Results & discussion", FIRE), tiles, takeaways, hsiTable, opTable, defs, discussion],
       [headerBlock(R1, R2, "7", "Conclusion", FIRE), concl, limits],
       [headerBlock(R1, R2, "8", "Acknowledgements", FIRE), ack]], TOP, BOT);
log.push("right panel spare height: " + spare.toFixed(2) + " in");

// ---------------------------------------------------------------- report overset text
var over = 0;
var allFrames = page.textFrames;
for (var q = 0; q < allFrames.length; q++) {
  if (allFrames[q].overflows || allFrames[q].geometricBounds[2] > 35.51) { over++; log.push("OVERSET: " + allFrames[q].contents.substring(0, 60).replace(/\r/g, " | ")); }
}
log.push("frames=" + allFrames.length + " overset=" + over);

doc.save(dst);
app.displayPerformancePreferences.defaultDisplaySettings = ViewDisplaySettings.HIGH_QUALITY;  // sharp placed graphics on screen
var preset = app.pdfExportPresets.itemByName("[High Quality Print]");
var pdfOut = File(ROOT + OUTNAME.replace(".indd", ".pdf"));
try { doc.exportFile(ExportFormat.PDF_TYPE, pdfOut, false, preset); }
catch (pe) { pdfOut = File(ROOT + "poster_project_v3.pdf"); doc.exportFile(ExportFormat.PDF_TYPE, pdfOut, false, preset); }
log.push("PDF: " + pdfOut.name + " · page " + doc.documentPreferences.pageWidth + " x " + doc.documentPreferences.pageHeight + " in");
app.jpegExportPreferences.exportResolution = 40;
app.jpegExportPreferences.jpegQuality = JPEGOptionsQuality.HIGH;
app.jpegExportPreferences.jpegExportRange = ExportRangeOrAllPages.EXPORT_ALL;
doc.exportFile(ExportFormat.JPG, File(TMP + "poster_preview.jpg"));
doc.close(SaveOptions.NO);
}
try { main(); log.push("saved " + OUTNAME); } catch (e) { log.push("JS ERROR: " + e.message + " (line " + e.line + ")"); }
var lf = File(TMP + "build.txt"); lf.encoding = "UTF-8"; lf.open("w"); lf.write(log.join("\n")); lf.close();
