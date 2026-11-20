"""Flatten the modular paper into one self-contained LaTeX source file."""
from __future__ import annotations
import re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'paper/isef_latex';MODULAR=SOURCE/'archive/main_modular.tex';OUTPUT=SOURCE/'main.tex'
def main():
 main_text=MODULAR.read_text(encoding='utf-8');preamble=(SOURCE/'preamble.tex').read_text(encoding='utf-8');bibliography=(SOURCE/'references.bib').read_text(encoding='utf-8');head,tail=main_text.split(r'\input{preamble}',1);prebody,body=tail.split(r'\begin{document}',1)
 def inline(match):return (SOURCE/'sections'/f"{match.group(1)}.tex").read_text(encoding='utf-8')
 body=re.sub(r'\\input\{sections/([^}]+)\}',inline,body)
 content='% Generated from the validated modular source by scripts/flatten_latex_paper.py.\n'+r'\begin{filecontents*}{references.bib}'+"\n"+bibliography+"\n"+r'\end{filecontents*}'+"\n"+head+preamble+prebody+r'\begin{document}'+body
 OUTPUT.write_text(content,encoding='utf-8');print(f'Wrote {OUTPUT} ({len(content):,} characters)')
if __name__=='__main__':main()