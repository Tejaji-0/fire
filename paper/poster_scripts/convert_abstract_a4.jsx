// Copies abstract_A3.indd to abstract_A4.indd and scales the page and all content by 1/sqrt(2) (A3 -> A4).
// The A3 file is never modified. Also exports abstract_A4.pdf and a preview JPEG.
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var ROOT = "C:/Users/ptejaji/Tejaji/git_clones/fire/paper/";
var TMP = Folder.temp + "/idscripts/";
var log = [];
function main() {
  var src = File(ROOT + "abstract_A3.indd"), dst = File(ROOT + "abstract_A4.indd");
  for (var i = app.documents.length - 1; i >= 0; i--) if (app.documents[i].fullName.fsName == dst.fsName) app.documents[i].close(SaveOptions.NO);
  if (dst.exists) dst.remove();
  log.push("copied: " + src.copy(dst));
  var doc = app.open(dst, false);
  doc.viewPreferences.horizontalMeasurementUnits = MeasurementUnits.MILLIMETERS;
  doc.viewPreferences.verticalMeasurementUnits = MeasurementUnits.MILLIMETERS;
  var s = 210 / 297;                                   // A3 -> A4 scale (same aspect ratio)
  try { doc.adjustLayoutPreferences.enableAdjustLayout = false; } catch (e1) {}
  doc.zeroPoint = [0, 0];
  var pg = doc.pages[0], mp = pg.marginPreferences;
  // 1. remember every item's page-relative bounds before touching the page
  var items = pg.pageItems.everyItem().getElements(), pb = pg.bounds, saved = [], k;
  for (k = 0; k < items.length; k++) {
    var b = items[k].geometricBounds;
    saved.push([b[0] - pb[0], b[1] - pb[1], b[2] - pb[0], b[3] - pb[1]]);
  }
  // 2. resize the page and margins
  doc.documentPreferences.pageWidth = 210;
  doc.documentPreferences.pageHeight = 297;
  mp.properties = { top: mp.top * s, bottom: mp.bottom * s, left: mp.left * s, right: mp.right * s };
  pb = pg.bounds;
  // 3. put every item back at its scaled position and scale its text (size, leading, spacing, indents)
  for (k = 0; k < items.length; k++) {
    var o = saved[k];
    items[k].geometricBounds = [pb[0] + o[0] * s, pb[1] + o[1] * s, pb[0] + o[2] * s, pb[1] + o[3] * s];
    if (items[k].constructor.name !== "TextFrame") continue;
    var r = items[k].parentStory.textStyleRanges.everyItem().getElements();
    for (var j = 0; j < r.length; j++) {
      r[j].pointSize = r[j].pointSize * s;
      if (typeof r[j].leading === "number") r[j].leading = r[j].leading * s;
    }
    var ps = items[k].parentStory.paragraphs.everyItem().getElements();
    for (j = 0; j < ps.length; j++) {
      ps[j].spaceBefore *= s; ps[j].spaceAfter *= s;
      ps[j].leftIndent *= s; ps[j].rightIndent *= s; ps[j].firstLineIndent *= s;
    }
    var tp = items[k].textFramePreferences, ins = tp.insetSpacing;
    if (ins instanceof Array) tp.insetSpacing = [ins[0] * s, ins[1] * s, ins[2] * s, ins[3] * s];
  }
  var over = 0;
  for (k = 0; k < pg.textFrames.length; k++) {
    var f = pg.textFrames[k];
    if (f.overflows) over++;
    log.push("frame " + f.geometricBounds.join(", ") + " | " + Math.round(f.texts[0].pointSize * 10) / 10 + " pt");
  }
  log.push("page " + doc.documentPreferences.pageWidth + " x " + doc.documentPreferences.pageHeight + " mm, overset frames " + over);
  doc.save(dst);
  doc.exportFile(ExportFormat.PDF_TYPE, File(ROOT + "abstract_A4.pdf"), false, app.pdfExportPresets.itemByName("[High Quality Print]"));
  app.jpegExportPreferences.exportResolution = 50;
  doc.exportFile(ExportFormat.JPG, File(TMP + "abstract_A4_preview.jpg"));
  doc.close(SaveOptions.NO);
}
try { main(); log.push("saved abstract_A4.indd + .pdf"); } catch (e) { log.push("JS ERROR: " + e.message + " (line " + e.line + ")"); }
var lf = File(TMP + "abstract_a4.txt"); lf.encoding = "UTF-8"; lf.open("w"); lf.write(log.join("\n")); lf.close();
