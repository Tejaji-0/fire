// Copies poster_project_v2.indd to poster_project_v2_rotated.indd, turns the page to portrait (36 x 48 in)
// and rotates the whole layout 90 degrees clockwise. Exports poster_project_v2_rotated.pdf.
// The original poster file is never modified.
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var ROOT = "C:/Users/ptejaji/Tejaji/git_clones/fire/paper/";
var TMP = Folder.temp + "/idscripts/";
var log = [];
function main() {
  var src = File(ROOT + "poster_project_v2.indd"), dst = File(ROOT + "poster_project_v2_rotated.indd");
  for (var i = app.documents.length - 1; i >= 0; i--) if (app.documents[i].fullName.fsName == dst.fsName) app.documents[i].close(SaveOptions.NO);
  if (dst.exists) dst.remove();
  log.push("copied: " + src.copy(dst));
  var doc = app.open(dst, false);
  doc.viewPreferences.horizontalMeasurementUnits = MeasurementUnits.INCHES;
  doc.viewPreferences.verticalMeasurementUnits = MeasurementUnits.INCHES;
  try { doc.adjustLayoutPreferences.enableAdjustLayout = false; } catch (e1) {}
  doc.zeroPoint = [0, 0];
  var pg = doc.pages[0];
  var W = doc.documentPreferences.pageWidth, H = doc.documentPreferences.pageHeight;   // 48 x 36
  // group everything on the page, rotate it, then swap the page orientation and place the group on the new page
  var items = pg.pageItems.everyItem().getElements();
  var over0 = [];
  for (i = 0; i < pg.textFrames.length; i++) if (pg.textFrames[i].overflows) over0.push(pg.textFrames[i].contents.substring(0, 40));
  log.push("overset before rotating: " + over0.length + (over0.length ? " (" + over0.join(" | ") + ")" : ""));
  var grp = pg.groups.add(items);
  var pb0 = pg.bounds, g0 = grp.geometricBounds;
  // clockwise turn of the page: a point (x, y) moves to (H - y, x), so the group's new
  // top-left is (H - bottom, left) measured from the page corner
  var newLeft = H - (g0[2] - pb0[0]), newTop = g0[1] - pb0[1];
  grp.rotationAngle = -90;                       // InDesign: negative = clockwise
  doc.documentPreferences.pageWidth = H;
  doc.documentPreferences.pageHeight = W;
  var pb = pg.bounds, gb = grp.geometricBounds;
  grp.move(undefined, [pb[1] + newLeft - gb[1], pb[0] + newTop - gb[0]]);
  gb = grp.geometricBounds;
  log.push("page " + doc.documentPreferences.pageWidth + " x " + doc.documentPreferences.pageHeight + " in; content " +
           (gb[3] - gb[1]).toFixed(3) + " x " + (gb[2] - gb[0]).toFixed(3) + " in at " + gb[1].toFixed(3) + ", " + gb[0].toFixed(3));
  grp.ungroup();
  var over = 0;
  for (i = 0; i < pg.textFrames.length; i++) if (pg.textFrames[i].overflows) { over++; log.push("OVERSET: " + pg.textFrames[i].contents.substring(0, 50)); }
  log.push("overset frames " + over);
  doc.save(dst);
  doc.exportFile(ExportFormat.PDF_TYPE, File(ROOT + "poster_project_v2_rotated.pdf"), false, app.pdfExportPresets.itemByName("[High Quality Print]"));
  app.jpegExportPreferences.exportResolution = 30;
  doc.exportFile(ExportFormat.JPG, File(TMP + "rotated_preview.jpg"));
  doc.close(SaveOptions.NO);
}
try { main(); log.push("saved poster_project_v2_rotated.indd + .pdf"); } catch (e) { log.push("JS ERROR: " + e.message + " (line " + e.line + ")"); }
var lf = File(TMP + "rotate.txt"); lf.encoding = "UTF-8"; lf.open("w"); lf.write(log.join("\n")); lf.close();
