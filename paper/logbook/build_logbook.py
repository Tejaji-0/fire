"""Render LOGBOOK.md into a printable HTML/PDF styled like paper/templete.pdf.

Usage: python paper/logbook/build_logbook.py   (LOGBOOK.md -> LOGBOOK.html/.pdf)
If LOGBOOK.md contains "<!-- example -->", every sheet gets an EXAMPLE banner and every
printed page an EXAMPLE watermark.
"""
import html
import re
import shutil
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[2]
STEM = "LOGBOOK"
SRC = ROOT / f"{STEM}.md"
EXAMPLE = "<!-- example -->" in SRC.read_text(encoding="utf-8")
OUT_DIR = Path(__file__).resolve().parent
OUT_HTML = OUT_DIR / f"{STEM}.html"
OUT_PDF = OUT_DIR / f"{STEM}.pdf"
BANNER = ('<div class="banner"><b>Example</b> &nbsp;·&nbsp; for student participants'
          ' &nbsp;·&nbsp; fictional student, mentor &amp; dates</div>')

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400;1,600&family=Hind:wght@400;600&display=swap');
:root { --maroon:#7a1f2b; --ink:#1d1d1d; --rule:#d9b98a; }
@page { size: Letter; margin: 0.6in 0.75in; }
* { box-sizing: border-box; }
body { margin:0; color:var(--ink);
       font-family:'Cormorant Garamond','EB Garamond',Garamond,Georgia,serif; font-size:12.5pt; line-height:1.45; }
.cover { padding-top:0.2in; }
.crumb { font-family:'Hind',Arial,sans-serif; font-size:8.5pt; letter-spacing:.32em; text-transform:uppercase; color:#b06a72; }
.crumb b { color:var(--maroon); font-weight:400; }
h1.title { font-size:32pt; font-weight:700; margin:.25in 0 .1in; letter-spacing:-.01em; }
h1.title em { color:var(--maroon); }
.lede { font-style:italic; margin-left:.25in; font-size:14pt; }
.sheet { position:relative; border:1px solid #333; page-break-before:always; break-before:page; }
.sheet::before { content:''; position:absolute; top:10px; left:8px; width:14px; height:14px;
                 border-top:2px solid var(--maroon); border-left:2px solid var(--maroon); }
.sheet::after { content:''; position:absolute; bottom:10px; right:14px; width:14px; height:14px;
                border-bottom:2px solid var(--maroon); border-right:2px solid var(--maroon); }
.head { display:grid; grid-template-columns:1fr 1fr; border-bottom:1px solid var(--maroon); }
.head > div { padding:14px 16px 10px; }
.head > div:nth-child(odd) { border-right:1px solid #333; }
.lab { font-family:'Hind',Arial,sans-serif; font-weight:600; font-size:7.5pt; letter-spacing:.22em;
       text-transform:uppercase; color:var(--maroon); }
.val { font-size:15pt; margin-top:2px; }
.body { padding:18px 26px 40px; }
h4 { font-family:'Hind',Arial,sans-serif; font-weight:600; font-size:7.5pt; letter-spacing:.24em;
     text-transform:uppercase; color:var(--maroon); margin:18px 0 6px; }
h4:first-child { margin-top:4px; }
p { margin:0 0 8px; }
ol, ul { margin:0 0 8px; padding-left:1.4em; }
table { border-collapse:collapse; width:100%; margin:4px 0 10px; font-family:Arial,sans-serif; font-size:9.5pt; }
th { text-align:left; font-weight:600; font-size:7pt; letter-spacing:.14em; text-transform:uppercase;
     border:1px solid var(--rule); padding:5px 9px; }
td { border:1px solid var(--rule); padding:5px 9px; }
.none { color:#777; font-style:italic; }
.summary { page-break-before:always; break-before:page; padding:0 .2in; }
.summary h2 { font-size:22pt; margin:0 0 10px; }
.summary h2 em { color:var(--maroon); }
.summary ol { font-family:'Hind',Arial,sans-serif; font-size:11.5pt; color:#555; line-height:1.9;
              background:#fafafa; padding:6px 10px 6px 2em; }
.summary ol strong { color:#222; font-weight:600; }
.banner { font-family:'Hind',Arial,sans-serif; font-size:7.5pt; letter-spacing:.2em; text-transform:uppercase;
          color:#fff; background:var(--maroon); text-align:center; padding:4px 0 3px; }
.banner b { font-weight:600; letter-spacing:.35em; }
.sheet .banner { margin:0; }
.sheet.ex::before { top:36px; }
.cover .banner, .summary .banner { margin-bottom:18px; }
.watermark { position:fixed; top:46%; left:0; right:0; text-align:center; transform:rotate(-30deg);
             font-family:'Hind',Arial,sans-serif; font-weight:600; font-size:96pt; letter-spacing:.2em;
             color:rgba(122,31,43,.07); z-index:-1; pointer-events:none; }
"""

HEADER_RE = re.compile(
    r"\|\s*PROJECT\s*\|\s*DATE\s*\|\s*\n\|[-| ]+\|\s*\n"
    r"\|\s*(?P<project>[^|]+?)\s*\|\s*(?P<date>[^|]+?)\s*\|\s*\n"
    r"\|\s*\*\*PAGE\*\*\s*\|\s*\*\*TIME\*\*\s*\|\s*\n"
    r"\|\s*(?P<page>[^|]+?)\s*\|\s*(?P<time>[^|]+?)\s*\|"
)


def md(text: str) -> str:
    out = markdown.markdown(text.strip(), extensions=["tables"])
    return out.replace("<p>None recorded.</p>", '<p class="none">None recorded.</p>')


def render_entry(block: str) -> str:
    m = HEADER_RE.search(block)
    if not m:
        raise ValueError(f"Entry header not found in block:\n{block[:200]}")
    rest = block[m.end():]
    cells = "".join(
        f'<div><div class="lab">{lab}</div><div class="val">{html.escape(m[key])}</div></div>'
        for lab, key in (("Project", "project"), ("Date", "date"), ("Page", "page"), ("Time", "time"))
    )
    banner = BANNER if EXAMPLE else ""
    cls = "sheet ex" if EXAMPLE else "sheet"
    return f'<section class="{cls}">{banner}<div class="head">{cells}</div><div class="body">{md(rest)}</div></section>'


def main() -> None:
    text = SRC.read_text(encoding="utf-8")
    intro, _, rest = text.partition("<!-- entry -->")
    entries_part, _, summary = rest.partition("<!-- summary -->")
    blocks = [b.strip().rstrip("-").strip() for b in entries_part.split("<!-- entry -->")]

    intro_lines = [l for l in intro.splitlines() if l.strip() and l.strip() != "---"]
    lede = "".join(f"<p>{markdown.markdown(l.strip())[3:-4]}</p>" for l in intro_lines[1:])
    summary_html = md(summary).replace("<h2>Research Summary</h2>", "<h2>Research <em>Summary</em></h2>")

    banner = BANNER if EXAMPLE else ""
    mark = '<div class="watermark">EXAMPLE</div>' if EXAMPLE else ""
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Research Logbook</title>
<style>{CSS}</style></head><body>{mark}
<div class="cover">{banner}<div class="crumb">Research &nbsp;/&nbsp; Wildfire Prediction &nbsp;/&nbsp; <b>Logbook</b></div>
<h1 class="title">Research <em>Logbook</em></h1><div class="lede">{lede}</div></div>
{''.join(render_entry(b) for b in blocks)}
<div class="summary">{banner}{summary_html}</div>
</body></html>"""
    OUT_HTML.write_text(page, encoding="utf-8")
    print(f"wrote {OUT_HTML} ({len(blocks)} entries)")

    browser = next((p for p in (
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        shutil.which("chrome"), shutil.which("msedge")) if p and Path(p).exists()), None)
    if browser:
        subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri()], check=True, timeout=120)
        print(f"wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
