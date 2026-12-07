#!/usr/bin/env python3
"""Project-management figures for the journal version (result-independent).

  PM1 Gantt chart: planned vs actual timeline of project phases.
  PM2 (data) risk register and RACI are LaTeX tables emitted by analysis/pm_tables.py.
Dates are the real project dates (proposal approved; 6-day execution window 2026-12-01..07).
"""
import os
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{ROOT}/analysis")
import figstyle  # noqa: E402
figstyle.apply()
FIG = f"{ROOT}/figures"

# (phase, planned_start_day, planned_len, actual_start_day, actual_len)   day 0 = Dec 1
PHASES = [
    ("P0 Setup & isolation",       0.0, 0.5, 0.0, 0.4),
    ("P1 Literature & refs",       0.0, 1.5, 0.0, 1.2),
    ("P2 Testbed & apps",          0.3, 1.2, 0.3, 0.9),
    ("P3 Calibration & pilot",     1.0, 1.0, 0.9, 0.7),
    ("P4 Full experiment matrix",  2.0, 1.5, 1.6, 1.5),
    ("P5 Analysis & figures",      3.0, 1.0, 3.2, 0.8),
    ("P6 6-page paper",            4.0, 1.5, 4.0, 1.2),
    ("P7 10-page journal (PM)",    5.0, 1.5, 5.2, 1.3),
    ("P8 Reproducibility docs",    5.5, 1.0, 1.0, 5.0),
]


def main():
    os.makedirs(FIG, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.1, 2.9))
    for i, (name, ps, pl, as_, al) in enumerate(PHASES):
        y = len(PHASES) - i
        ax.barh(y + 0.18, pl, left=ps, height=0.32, color=figstyle.SECONDARY,
                edgecolor="#5a5a5a", lw=0.3)
        ax.barh(y - 0.18, al, left=as_, height=0.32, color=figstyle.PRIMARY,
                edgecolor="#5a5a5a", lw=0.3)
        ax.text(-0.1, y, name, ha="right", va="center", fontsize=7.5)
    ax.set_yticks([])
    ax.set_xlim(-2.6, 7)
    ax.set_xticks(range(0, 8))
    ax.set_xticklabels([f"Dec {1+d}" for d in range(0, 8)])
    ax.set_xlabel("project day")
    ax.axvline(6, color=figstyle.ACCENT, ls="--", lw=0.9)
    ax.text(6.02, len(PHASES) + 0.6, "deadline", color=figstyle.ACCENT, fontsize=7)
    ax.legend(handles=[Patch(facecolor=figstyle.SECONDARY, edgecolor="#5a5a5a", label="planned"),
                       Patch(facecolor=figstyle.PRIMARY, edgecolor="#5a5a5a", label="actual")],
              loc="lower right")
    ax.set_title("Project schedule: planned vs. actual")
    fig.tight_layout()
    fig.savefig(f"{FIG}/PM1_gantt.pdf", bbox_inches="tight")
    print("wrote", f"{FIG}/PM1_gantt.pdf")


if __name__ == "__main__":
    main()
