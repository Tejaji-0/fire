# Overleaf-Compatible ISEF Paper

Upload the contents of this directory to Overleaf and set `main.tex` as the main
document. The project uses BibLaTeX with the BibTeX backend and only standard
TeX Live packages.

Local build with Tectonic:

```powershell
tectonic main.tex --keep-logs --keep-intermediates
```

Regenerate all statistical figures and bootstrap endpoints from repository
artifacts:

```powershell
python -B -m scripts.build_latex_paper_assets
```

Bracketed identity, mentor, fair, and project-date placeholders require student
completion. The manuscript intentionally does not claim 70/70, 90/90, verified
ignition prediction, independent final acceptance, or production readiness.
