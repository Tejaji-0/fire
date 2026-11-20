// Title banner, 24 x 9.5 in, with 5 in of blank white space below (page 24 x 14.5 in), plus PDF export.
// Separate file from the 36 in banner (build_banner.jsx).
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var ROOT = "C:/Users/ptejaji/Tejaji/git_clones/fire/paper/";
var TMP = "C:/Users/ptejaji/AppData/Local/Temp/idscripts/";
var log = [];
var NAME = "poster_title_banner_24in";
var W = 24, BH = 9.5, WHITE = 5;   // banner width, banner height, white space below (in)

function main() {
  var TITLE = "Hyperspectral Imaging for Multimodal Wildfire Prediction";
  var doc = app.documents.add(false);
  doc.viewPreferences.horizontalMeasurementUnits = MeasurementUnits.INCHES;
  doc.viewPreferences.verticalMeasurementUnits = MeasurementUnits.INCHES;
  doc.documentPreferences.properties = { pageWidth: W, pageHeight: BH + WHITE, facingPages: false, pagesPerDocument: 1 };
  var page = doc.pages[0];
  page.marginPreferences.properties = { top: 0.5, bottom: 0.5, left: 0.5, right: 0.5 };
  var navy = doc.colors.add({ name: "Navy", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [95, 75, 30, 25] });
  var fire = doc.colors.add({ name: "Fire", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [10, 80, 90, 5] });
  var ocean = doc.colors.add({ name: "Ocean", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [85, 30, 35, 10] });

  page.rectangles.add({ geometricBounds: [0, 0, BH, W], fillColor: navy, strokeColor: "None" });
  // three-colour accent bar matching the poster's panel colours
  var third = W / 3;
  page.rectangles.add({ geometricBounds: [BH - 0.55, 0, BH, third], fillColor: ocean, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [BH - 0.55, third, BH, 2 * third], fillColor: navy, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [BH - 0.55, 2 * third, BH, W], fillColor: fire, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [BH - 0.65, 0, BH - 0.55, W], fillColor: "Paper", strokeColor: "None" });
  // the bottom WHITE inches are left blank (paper white)

  var f = page.textFrames.add({ geometricBounds: [0.55, 0.75, BH - 0.95, W - 0.75], contents: TITLE });
  f.textFramePreferences.verticalJustification = VerticalJustification.CENTER_ALIGN;
  f.textFramePreferences.insetSpacing = [0, 0, 0, 0];
  var t = f.parentStory.texts[0];
  t.appliedFont = "Myriad Pro"; t.fontStyle = "Bold"; t.fillColor = "Paper";
  t.justification = Justification.CENTER_ALIGN; t.hyphenation = false; t.balanceRaggedLines = BalanceLinesStyle.FULLY_BALANCED;
  var size = 176;  // largest size that fits the 24 in banner
  do { t.pointSize = size; t.leading = size * 1.02; size -= 2; } while (f.overflows && size >= 100);
  log.push("title size " + t.pointSize + " pt, lines " + f.lines.length + ", overflow " + f.overflows);
  log.push("page " + doc.documentPreferences.pageWidth + " x " + doc.documentPreferences.pageHeight + " in");

  for (var di = app.documents.length - 1; di >= 0; di--) if (app.documents[di].name === NAME + ".indd") app.documents[di].close(SaveOptions.NO);
  doc.save(File(ROOT + NAME + ".indd"));
  doc.exportFile(ExportFormat.PDF_TYPE, File(ROOT + NAME + ".pdf"), false, app.pdfExportPresets.itemByName("[High Quality Print]"));
  app.jpegExportPreferences.exportResolution = 40;
  doc.exportFile(ExportFormat.JPG, File(TMP + "banner24_preview.jpg"));
  doc.close(SaveOptions.NO);
}
try { main(); log.push("wrote " + NAME + ".indd + .pdf"); } catch (e) { log.push("JS ERROR: " + e.message + " (line " + e.line + ")"); }
var lf = File(TMP + "banner24.txt"); lf.encoding = "UTF-8"; lf.open("w"); lf.write(log.join("\n")); lf.close();
