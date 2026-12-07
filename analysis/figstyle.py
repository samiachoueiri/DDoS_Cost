"""Shared figure style for all paper/journal charts.

Soft, low-saturation house palette (muted steel-blue, tan, sage, terracotta),
thin dotted gridlines, small sans-serif labels sized to match the paper body/caption
font, and consistent figure sizes so every chart renders at ~1:1 scale in the
two-column IEEE layout (no up- or down-scaling that would distort font size).
Import ``apply()`` and the palette constants from every chart script."""
import matplotlib

# soft, desaturated categorical palette (print-friendly, not flashy)
ATK = {"syn": "#5B86B0", "udp": "#D9A45B", "http": "#74A36E", "slow": "#C77B6B"}
ATK_LABEL = {"syn": "SYN flood", "udp": "UDP flood", "http": "HTTP flood", "slow": "Slow-request"}
# neutral pair for two-series bar charts (no-mitigation vs mitigation, planned vs actual)
PRIMARY = "#5B86B0"      # soft steel blue
SECONDARY = "#AEC7DD"    # pale blue
ACCENT = "#C77B6B"       # soft terracotta (sparingly, e.g. deadline line)
ASSUMED = "#D9A45B"      # soft tan (assumed parameters)
SOURCED = "#5B86B0"      # soft steel blue (sourced parameters)
GREY = "#8A8A8A"
# muted, low-saturation risk bands (green -> amber -> orange -> red)
RISK_BANDS = ["#D7E3D0", "#EDE4C8", "#E8D4BD", "#DEC2C2"]
# pale phase-shading fills (attack / recovery)
ATTACK_FILL = "#EBD3D0"
RECOVERY_FILL = "#DCE8D4"

RC = {
    "font.size": 8,
    "font.family": "sans-serif",
    "axes.titlesize": 8.5,
    "axes.labelsize": 8,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7,
    "axes.linewidth": 0.6,
    "lines.linewidth": 1.2,
    "patch.linewidth": 0.5,
    "axes.edgecolor": "#555555",
    "grid.color": "#d7d7d7",
    "grid.linewidth": 0.5,
    "grid.linestyle": ":",
    "xtick.major.width": 0.5,
    "ytick.major.width": 0.5,
    "xtick.color": "#555555",
    "ytick.color": "#555555",
    "text.color": "#222222",
    "axes.labelcolor": "#222222",
    "figure.dpi": 200,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02,
    "legend.frameon": True,
    "legend.framealpha": 0.9,
    "legend.edgecolor": "#cccccc",
}

# standard sizes (inches): single IEEE column is ~3.5in wide, \textwidth ~7.16in.
# Figures are included at these physical widths so scale stays ~1.0 (font ~8pt).
COL = (3.45, 2.0)        # single-column chart
COL_TALL = (3.45, 2.6)   # single-column, taller (tornado, risk matrix)
WIDE = (7.1, 2.4)        # double-column (figure*) multi-panel


def apply():
    matplotlib.rcParams.update(RC)
