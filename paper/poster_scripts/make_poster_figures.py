"""Vector (PDF) poster figure, drawn at its printed size so font sizes are true points.

Fig. 2  study workflow diagram (23 x 5.7 in)

Run:  py -3.10 -I make_poster_figures.py
Output: isef_latex/figures/poster/fig2_workflow.pdf
"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "isef_latex", "figures", "poster")
os.makedirs(OUT, exist_ok=True)

INK, OCEAN, NAVY, FIRE = "#172126", "#287C8E", "#1F3D6B", "#C84C2F"
MUTED, SOFT, GREY = "#5F6B72", "#F2F4F1", "#9AA3A8"
plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 18, "text.color": INK,
                     "pdf.fonttype": 42})


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))          # fixed figsize, no tight bbox: aspect = figsize
    if os.environ.get("FIG_PREVIEW"):
        fig.savefig(os.path.join(os.environ["FIG_PREVIEW"], name.replace(".pdf", ".png")), dpi=70)
    plt.close(fig)
    w, h = fig.get_size_inches()
    print(f"{name}: {w:.2f} x {h:.2f} in (aspect {w / h:.4f})")


def fig2():
    W, H = 23.0, 5.7
    fig = plt.figure(figsize=(W, H)); ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")

    def box(x, y, w, h, title, body, color, fs=17):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", fc=SOFT, ec=color, lw=2.5))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.62), w, 0.62, boxstyle="round,pad=0,rounding_size=0.12", fc=color, ec=color, lw=2.5))
        ax.add_patch(Rectangle((x, y + h - 0.62), w, 0.3, fc=color, ec="none"))
        ax.text(x + w / 2, y + h - 0.31, title, ha="center", va="center", color="white", fontsize=19, fontweight="bold")
        ax.text(x + 0.2, y + h - 0.82, body, ha="left", va="top", fontsize=fs, linespacing=1.35)

    def arrow(p, q, rad=0.0, color=MUTED):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=28, lw=3, color=color,
                                     connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))

    top, bh = 2.55, 3.1           # main row
    box(0.05, 3.75, 6.1, 1.9, "Ten other data types",
        "fire history · weather · fire danger\nsoil wetness · terrain · plant greenness\nroads · past causes · calendar · thunder", NAVY)
    box(0.05, 1.15, 6.1, 2.35, "Hyperspectral images",
        "EMIT · AVIRIS · PRISMA (2018–19 rebuilt)\nremove clouds & water-vapor bands\naverage 60 m pixels over each 5 km cell\n→ plant indices + principal components", FIRE)
    box(7.0, top, 3.75, bh, "Data table",
        "1 row = 5 km cell × 1 day\nMay–Oct, 11 western states\npicked before seeing fires\nall data ≥ 2 days old\nfire rate 0.404%", OCEAN)
    box(11.55, top, 3.6, bh, "Model",
        "gradient-boosted\ndecision trees\n(250 trees), trained\nonly on earlier years", NAVY)
    box(15.95, top, 3.2, bh, "Risk score",
        "chance of an official\nwildfire report in\nthe cell within\n7 days", OCEAN)
    box(19.95, top, 3.0, bh, "Alert",
        "one alert cutoff, set\nonce and never changed;\ncatches ≥ 85% of fires\n\n1,645 alerts\n1,206 real fires", FIRE)
    arrow((6.2, 4.7), (6.95, 4.6))
    arrow((6.2, 2.3), (6.95, 3.05), rad=0.25, color=FIRE)
    arrow((10.8, 4.1), (11.5, 4.1)); arrow((15.2, 4.1), (15.9, 4.1)); arrow((19.2, 4.1), (19.9, 4.1))

    # train on the past, test on the next year
    years = list(range(2018, 2025)); x0, cw, rh = 10.1, 1.835, 0.34
    ax.text(7.0, 1.3, "Train on past\nyears, test on\nthe next one", fontsize=17, fontweight="bold", va="center", color=INK)
    for j, yr in enumerate(years):
        ax.text(x0 + j * cw + cw / 2, 2.2, str(yr), ha="center", va="bottom", fontsize=15, color=MUTED)
    for k in range(4):
        yb = 1.82 - k * (rh + 0.07)
        for j, yr in enumerate(years):
            if yr <= 2019 + k: c, t = "#C9D3E0", ""
            elif yr == 2020 + k: c, t = FIRE, "test"
            elif yr == 2024: c, t = "white", "sealed"
            else: c, t = "white", ""
            ax.add_patch(Rectangle((x0 + j * cw + 0.04, yb), cw - 0.08, rh, fc=c, ec=GREY if c == "white" else c,
                                   lw=1, hatch="///" if t == "sealed" else None))
            if t == "test": ax.text(x0 + j * cw + cw / 2, yb + rh / 2, t, ha="center", va="center", color="white", fontsize=13, fontweight="bold")
        ax.text(x0 - 0.15, yb + rh / 2, f"round {k + 1}", ha="right", va="center", fontsize=13.5, color=MUTED)
    ax.add_patch(Rectangle((x0, 0.03), 0.4, 0.24, fc="#C9D3E0", ec="none"))
    ax.text(x0 + 0.5, 0.15, "train", va="center", fontsize=13.5)
    ax.add_patch(Rectangle((x0 + 1.5, 0.03), 0.4, 0.24, fc=FIRE, ec="none"))
    ax.text(x0 + 2.0, 0.15, "test (351,055 cell-days in total)", va="center", fontsize=13.5)
    ax.add_patch(Rectangle((x0 + 6.3, 0.03), 0.4, 0.24, fc="white", ec=GREY, hatch="///"))
    ax.text(x0 + 6.8, 0.15, "2024 kept sealed for a final test", va="center", fontsize=13.5)
    save(fig, "fig2_workflow.pdf")


if __name__ == "__main__":
    fig2()
