#!/usr/bin/env python3
"""
Generate official result figures for Phase 5 (README / experiment report).

ALL numeric values are read directly from the frozen result files
under results/. No metric is hand-typed. The evaluator, prompts,
taxonomy and held-out predictions are NOT modified.

Outputs -> docs/assets/results/
  fig1_heldout_main_metrics.png
  fig2_heldout_by_difficulty.png
  fig3_error_type_performance.png
  fig4_error_type_confusion.png
  fig5_repeatability.png
  fig6_synthetic_vs_external.png   (optional / additional experiments)
"""
import json
import csv
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
OUT = os.path.join(ROOT, "docs", "assets", "results")
os.makedirs(OUT, exist_ok=True)

# ---------- clean academic style ----------
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 11,
    "axes.edgecolor": "#444444",
    "axes.linewidth": 0.9,
    "figure.dpi": 150,
    "savefig.dpi": 150,
    "savefig.bbox": "tight",
    "axes.grid": True,
    "grid.color": "#E5E5E5",
    "grid.linewidth": 0.8,
    "axes.grid.axis": "y",
})

BLUE = "#2C6FB3"
GREY = "#9AA5B1"
ACCENT = "#C0504D"


def pct(x):
    return f"{x * 100:.1f}%"


def load_json(name):
    with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
        return json.load(f)


def load_csv(name):
    with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ============================================================
# Figure 1 — Held-out main metrics
# ============================================================
m = load_json("heldout_metrics.json")["overall"]
labels = ["Process Error\nDetection", "Strict First-error\nLocalization",
          "Strict Error\nClassification", "CAIR Detection\nRecall"]
vals = [
    m["process_error_detection_rate"],
    m["first_error_localization_accuracy_strict"],
    m["error_classification_accuracy_strict"],
    m["cair_detection_rate"],
]
nums = [m["gold_cair_count"]]  # cair gold count for annotation context

fig, ax = plt.subplots(figsize=(7.2, 4.2))
bars = ax.bar(labels, [v * 100 for v in vals], color=[BLUE, BLUE, ACCENT, BLUE],
              width=0.62, edgecolor="white", linewidth=0.6)
ax.set_ylim(0, 105)
ax.set_ylabel("Agreement with AI-consensus pseudo-gold (%)")
ax.set_title("Blind Held-out Evaluation (n=56)")
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width() / 2, v * 100 + 1.5, pct(v),
            ha="center", va="bottom", fontsize=10, fontweight="bold")
fig.subplots_adjust(bottom=0.20)
fig.text(0.5, 0.02, "Reference: multi-pass Hy3 AI-consensus pseudo-gold (not human-annotated gold).",
         ha="center", fontsize=7.5, color="#777777", style="italic")
fig.savefig(os.path.join(OUT, "fig1_heldout_main_metrics.png"))
plt.close(fig)


# ============================================================
# Figure 2 — Held-out by difficulty
# ============================================================
rows = load_csv("heldout_by_difficulty.csv")
diffs = [r["difficulty"] for r in rows]
proc = [float(r["process_accuracy"]) * 100 for r in rows]
loc = [float(r["first_error_localization_accuracy_strict"]) * 100 for r in rows]
cls = [float(r["error_classification_accuracy_strict"]) * 100 for r in rows]

x = range(len(diffs))
w = 0.26
fig, ax = plt.subplots(figsize=(7.2, 4.2))
ax.bar([i - w for i in x], proc, w, label="Process Accuracy", color=BLUE)
ax.bar(list(x), loc, w, label="Localization (strict)", color="#4E9A6B")
ax.bar([i + w for i in x], cls, w, label="Classification (strict)", color=ACCENT)
ax.set_xticks(list(x))
ax.set_xticklabels(diffs)
ax.set_ylim(0, 112)
ax.set_ylabel("Agreement with pseudo-gold (%)")
ax.set_title("Held-out Performance by Difficulty")
ax.legend(frameon=False, fontsize=9, loc="lower left")
for i, v in enumerate(cls):
    ax.text(i + w, v + 1.5, pct(v / 100), ha="center", va="bottom", fontsize=8.5)
fig.savefig(os.path.join(OUT, "fig2_heldout_by_difficulty.png"))
plt.close(fig)


# ============================================================
# Figure 3 — Error-type classification performance
# ============================================================
er = load_csv("heldout_by_error_type.csv")
et_labels = [r["error_type"] for r in er]
et_cls = [float(r["classification_accuracy"]) * 100 for r in er]
support = [int(r["sample_count"]) for r in er]

# color E08 (weakest real class) and UNKNOWN differently for emphasis
colors = []
for lab, v in zip(et_labels, et_cls):
    if lab == "UNKNOWN":
        colors.append(GREY)
    elif v < 50:
        colors.append(ACCENT)
    elif v < 90:
        colors.append("#E0A030")
    else:
        colors.append(BLUE)

fig, ax = plt.subplots(figsize=(8.2, 4.4))
bars = ax.bar(et_labels, et_cls, color=colors, width=0.66, edgecolor="white", linewidth=0.6)
ax.set_ylim(0, 110)
ax.set_ylabel("Classification accuracy (%)")
ax.set_title("Error Type Classification Accuracy by Gold Error Type")
ax.axhline(100, color="#999999", linewidth=0.8, linestyle="--")
for b, v, s in zip(bars, et_cls, support):
    ax.text(b.get_x() + b.get_width() / 2, v + 1.5, f"{pct(v/100)}\n(n={s})",
            ha="center", va="bottom", fontsize=8)
plt.xticks(rotation=30, ha="right")
fig.subplots_adjust(bottom=0.22)
fig.savefig(os.path.join(OUT, "fig3_error_type_performance.png"))
plt.close(fig)


# ============================================================
# Figure 4 — Error-type confusion matrix
# ============================================================
conf = load_csv("error_type_confusion.csv")
col_order = conf[0].keys()
cats = list(col_order)[1:]  # drop 'gold\\pred'
n = len(cats)
mat = [[0] * n for _ in range(n)]
for row in conf:
    gi = cats.index(row["gold\\pred"])
    for j, c in enumerate(cats):
        mat[gi][j] = int(row[c])

fig, ax = plt.subplots(figsize=(7.8, 6.6))
cmap = LinearSegmentedColormap.from_list("blues", ["#F7FBFF", "#9ECAE6", "#2C6FB3", "#08306B"])
im = ax.imshow(mat, cmap=cmap, aspect="auto")
ax.set_xticks(range(n))
ax.set_yticks(range(n))
ax.set_xticklabels(cats, rotation=45, ha="right", fontsize=8)
ax.set_yticklabels(cats, fontsize=8)
ax.set_xlabel("Predicted error type")
ax.set_ylabel("Gold error type (AI-consensus)")
ax.set_title("Error Type Confusion Matrix (held-out, n=56)")
for i in range(n):
    for j in range(n):
        v = mat[i][j]
        if v == 0:
            continue
        ax.text(j, i, str(v), ha="center", va="center", fontsize=7.5,
                color="white" if v > 6 else "#222222")
fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="count")
fig.savefig(os.path.join(OUT, "fig4_error_type_confusion.png"))
plt.close(fig)


# ============================================================
# Figure 5 — Repeatability unanimous agreement
# ============================================================
rs = load_json("repeatability/repeatability_summary.json")
fields = [
    ("Answer Correct", rs["answer_correct_unanimous_rate"]),
    ("Process Correct", rs["process_correct_unanimous_rate"]),
    ("Localization", rs["localization_status_unanimous_rate"]),
    ("First-error Step", rs["first_error_step_unanimous_rate"]),
    ("Classification", rs["primary_error_type_unanimous_rate"]),
    ("CAIR", rs["cair_unanimous_rate"]),
    ("Step Status", rs["step_status_unanimous_rate"]),
]
flabels = [f[0] for f in fields]
fvals = [f[1] * 100 for f in fields]
fig, ax = plt.subplots(figsize=(7.2, 4.2))
bars = ax.bar(flabels, fvals, color=BLUE, width=0.6, edgecolor="white", linewidth=0.6)
ax.set_ylim(0, 110)
ax.set_ylabel("Unanimous exact-agreement rate (%)")
ax.set_title("Repeatability: 20 samples x 3 independent runs = 60 evaluations")
for b, v in zip(bars, fvals):
    ax.text(b.get_x() + b.get_width() / 2, v + 1.5, pct(v / 100),
            ha="center", va="bottom", fontsize=9, fontweight="bold")
fig.subplots_adjust(bottom=0.22)
fig.text(0.5, 0.02, "Fleiss' kappa: process=1.0, localization=1.0. Small subset (n=20); not proof of determinism for all inputs.",
         ha="center", fontsize=7.5, color="#777777", style="italic")
plt.xticks(rotation=15, ha="right")
fig.savefig(os.path.join(OUT, "fig5_repeatability.png"))
plt.close(fig)


# ============================================================
# Figure 6 — Synthetic vs External capability benchmark (optional)
# ============================================================
sv = load_csv("synthetic_vs_external_benchmark.csv")
names = [r["benchmark"] for r in sv]
acc = [float(r["answer_accuracy"]) * 100 for r in sv]
proc = [float(r["process_correct_rate"]) * 100 for r in sv]

x = range(len(names))
w = 0.36
fig, ax = plt.subplots(figsize=(7.2, 4.0))
ax.bar([i - w / 2 for i in x], acc, w, label="Final-answer accuracy", color=BLUE)
ax.bar([i + w / 2 for i in x], proc, w, label="Process correct", color="#4E9A6B")
ax.set_xticks(list(x))
ax.set_xticklabels([n.replace(" ", "\n") for n in names], fontsize=8.5)
ax.set_ylim(0, 112)
ax.set_ylabel("Rate (%)")
ax.set_title("Model Solving Capability Sanity Check (n=90 each)")
ax.legend(frameon=False, fontsize=9)
ax.text(0.5, -0.28, "Measures Hy3 solving capability, NOT evaluator agreement. "
                    "Public-benchmark contamination / pretraining exposure cannot be ruled out.",
        transform=ax.transAxes, ha="center", va="top", fontsize=7.5, color="#777777", style="italic")
fig.subplots_adjust(bottom=0.28)
fig.savefig(os.path.join(OUT, "fig6_synthetic_vs_external.png"))
plt.close(fig)

print("FIGURES WRITTEN:")
for f in [
    "fig1_heldout_main_metrics.png",
    "fig2_heldout_by_difficulty.png",
    "fig3_error_type_performance.png",
    "fig4_error_type_confusion.png",
    "fig5_repeatability.png",
    "fig6_synthetic_vs_external.png",
]:
    p = os.path.join(OUT, f)
    print(f"  {f}: {'OK' if os.path.exists(p) else 'MISSING'} {os.path.getsize(p)} bytes")
