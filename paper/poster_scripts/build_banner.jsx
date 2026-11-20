// Title banner (36 x 9.5 in, IRIS tri-fold top banner) with PDF export.
app.scriptPreferences.userInteractionLevel = UserInteractionLevels.NEVER_INTERACT;
var ROOT = "C:/Users/ptejaji/Tejaji/git_clones/fire/paper/";
var TMP = "C:/Users/ptejaji/AppData/Local/Temp/idscripts/";
var log = [];
var BANNER = "poster_title_banner";   // poster PDF is exported by build_poster.jsx

function main() {
  var TITLE = "Hyperspectral Imaging for Multimodal Wildfire Prediction";
  var doc = app.documents.add(false);
  doc.viewPreferences.horizontalMeasurementUnits = MeasurementUnits.INCHES;
  doc.viewPreferences.verticalMeasurementUnits = MeasurementUnits.INCHES;
  doc.documentPreferences.properties = { pageWidth: 36, pageHeight: 9.5, facingPages: false, pagesPerDocument: 1 };
  var page = doc.pages[0];
  page.marginPreferences.properties = { top: 0.5, bottom: 0.5, left: 0.5, right: 0.5 };
  var navy = doc.colors.add({ name: "Navy", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [95, 75, 30, 25] });
  var fire = doc.colors.add({ name: "Fire", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [10, 80, 90, 5] });
  var ocean = doc.colors.add({ name: "Ocean", model: ColorModel.PROCESS, space: ColorSpace.CMYK, colorValue: [85, 30, 35, 10] });

  page.rectangles.add({ geometricBounds: [0, 0, 9.5, 36], fillColor: navy, strokeColor: "None" });
  // three-colour accent bar matching the poster's panel colours
  page.rectangles.add({ geometricBounds: [8.95, 0, 9.5, 12], fillColor: ocean, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [8.95, 12, 9.5, 24], fillColor: navy, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [8.95, 24, 9.5, 36], fillColor: fire, strokeColor: "None" });
  page.rectangles.add({ geometricBounds: [8.85, 0, 8.95, 36], fillColor: "Paper", strokeColor: "None" });

  var f = page.textFrames.add({ geometricBounds: [0.55, 1.0, 8.55, 35.0], contents: TITLE });
  f.textFramePreferences.verticalJustification = VerticalJustification.CENTER_ALIGN;
  f.textFramePreferences.insetSpacing = [0, 0, 0, 0];
  var t = f.parentStory.texts[0];
  t.appliedFont = "Myriad Pro"; t.fontStyle = "Bold"; t.fillColor = "Paper";
  t.justification = Justification.CENTER_ALIGN; t.hyphenation = false; t.balanceRaggedLines = BalanceLinesStyle.FULLY_BALANCED;
  var size = 176;  // shrink until it fits, never below 5 cm lettering (~142 pt)
  do { t.pointSize = size; t.leading = size * 1.02; size -= 2; } while (f.overflows && size >= 142);
  log.push("title size " + t.pointSize + " pt, lines " + f.lines.length + ", overflow " + f.overflows);


  for (var di = app.documents.length - 1; di >= 0; di--) if (app.documents[di].name === BANNER + ".indd") app.documents[di].close(SaveOptions.NO);
  var banner = File(ROOT + BANNER + ".indd");
  doc.save(banner);
  var preset = app.pdfExportPresets.itemByName("[High Quality Print]");
  var pdfOut = File(ROOT + BANNER + ".pdf");
  try { doc.exportFile(ExportFormat.PDF_TYPE, pdfOut, false, preset); }
  catch (pe) { pdfOut = File(ROOT + BANNER + "_isef.pdf"); doc.exportFile(ExportFormat.PDF_TYPE, pdfOut, false, preset); }
  log.push("banner PDF: " + pdfOut.name);
  app.jpegExportPreferences.exportResolution = 40;
  doc.exportFile(ExportFormat.JPG, File(TMP + "banner_preview.jpg"));
  doc.close(SaveOptions.NO);
}
try { main(); log.push("wrote " + BANNER); } catch (e) { log.push("JS ERROR: " + e.message + " (line " + e.line + ")"); }
var lf = File(TMP + "banner.txt"); lf.encoding = "UTF-8"; lf.open("w"); lf.write(log.join("\n")); lf.close();
