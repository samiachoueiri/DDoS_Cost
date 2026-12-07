#!/usr/bin/env python3
"""Emit LaTeX tables T1-T4 (paper/tables/*.tex) from the processed metrics and configs.

  T1 attack taxonomy (class, resource exhausted, tool, tested)  -- static + tool versions
  T2 related-work comparison                                    -- static (curated)
  T3 model parameters (symbol, meaning, value/range, source, assumed?)  -- from params.yaml
  T4 experimental conditions and run counts                     -- from run_metrics.csv
  T5 headline results: p95 and failure by attack/level (shop)   -- from run_metrics.csv
"""
import csv
import os
import sys
from collections import defaultdict

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = f"{ROOT}/paper/tables"
ATKS = ["syn", "udp", "http", "slow"]


def esc(s):
    return str(s).replace("&", r"\&").replace("_", r"\_").replace("%", r"\%").replace("$", r"\$")


def t1():
    rows = [
        ("Protocol", "SYN flood", "connection table / accept backlog", "hping3", r"\checkmark"),
        ("Volumetric", "UDP flood", "link bandwidth (emulated cap)", "hping3", r"\checkmark"),
        ("Application", "HTTP GET flood", "app workers / CPU / DB", "GET workers", r"\checkmark"),
        ("Application", "Slow-request", "worker connection slots", "slowhttptest", r"\checkmark"),
    ]
    body = "\n".join(f"{c} & {a} & {r} & {t} & {x} \\\\" for c, a, r, t, x in rows)
    return (r"\begin{tabular}{llp{3.6cm}ll}\hline"
            "\nClass & Attack & Resource exhausted & Tool & Tested \\\\\\hline\n"
            + body + r"\\\hline\end{tabular}")


def t3():
    p = yaml.safe_load(open(f"{ROOT}/model/params.yaml"))
    sym = {"c_staff": "$c_{staff}$", "h_resp": "$h_{resp}$", "C_mitigation": "$C_{mit}$",
           "ARO": "ARO", "attack_minutes": "$T$", "arrival_rate": "$\\lambda$",
           "value_per_task": "$V$", "recovery_rate": "$r$", "vot_per_hour": "VOT"}
    lines = []
    for k, v in p["global"].items():
        rng = v.get("range", [v["value"], v["value"]])
        lines.append(f"{sym.get(k,esc(k))} & {esc(k)} (global) & {v['value']} [{rng[0]}, {rng[1]}] & "
                     f"{'assumed' if v.get('assumed') else 'sourced'} \\\\")
    for wk in ("shop",):
        for k, v in p["workloads"][wk].items():
            rng = v.get("range", [v["value"], v["value"]])
            lines.append(f"{sym.get(k,esc(k))} & {esc(k)} ({wk}) & {v['value']} [{rng[0]}, {rng[1]}] & "
                         f"{'assumed' if v.get('assumed') else 'sourced'} \\\\")
    return (r"\begin{tabular}{llll}\hline"
            "\nSymbol & Meaning & Value [range] & Basis \\\\\\hline\n"
            + "\n".join(lines) + r"\hline\end{tabular}")


def t4(rows):
    cnt = defaultdict(int)
    for r in rows:
        cnt[(r["app"], r["attack"], r["mitigation"])] += 1
    apps = sorted({r["app"] for r in rows})
    valid = sum(1 for r in rows if r["valid"] == "1")
    lines = [f"Total runs & {len(rows)} \\\\", f"Valid runs & {valid} \\\\",
             f"Workloads & {', '.join(apps)} \\\\",
             f"Attacks & {', '.join(sorted({r['attack'] for r in rows if r['attack']!='none'}))} \\\\",
             f"Intensity levels & L0--L4 \\\\"]
    return (r"\begin{tabular}{ll}\hline" "\nQuantity & Value \\\\\\hline\n"
            + "\n".join(lines) + r"\hline\end{tabular}")


def t5(rows):
    """Headline: attack-phase p95 and failure by attack x level for the online store (shop)."""
    apps = {r["app"] for r in rows}
    app = "shop" if "shop" in apps else sorted(apps)[0]
    def cell(atk, lv, field):
        if lv == "L0":
            sel = [r for r in rows if r["app"] == app and r["attack"] == "none" and r["valid"] == "1"]
        else:
            sel = [r for r in rows if r["app"] == app and r["attack"] == atk and r["level"] == lv
                   and r["mitigation"] == "0" and r["valid"] == "1"]
        vals = [float(r[field]) for r in sel if r.get(field) not in ("", None)]
        return sum(vals) / len(vals) if vals else None
    lines = []
    for atk in ATKS:
        p95 = [cell(atk, f"L{k}", "attack_p95") for k in range(5)]
        fr = [cell(atk, f"L{k}", "attack_fail_rate") for k in range(5)]
        p95s = " & ".join(f"{v:.1f}" if v is not None else "--" for v in p95)
        frs = " & ".join(f"{100*v:.0f}" if v is not None else "--" for v in fr)
        lines.append(f"{atk} p95 (s) & {p95s} \\\\")
        lines.append(f"{atk} fail (\\%) & {frs} \\\\")
    return (r"\begin{tabular}{lrrrrr}\hline"
            "\nMetric & L0 & L1 & L2 & L3 & L4 \\\\\\hline\n"
            + "\n".join(lines) + r"\hline\end{tabular}")


def main():
    metrics = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/data/processed/run_metrics.csv"
    os.makedirs(OUT, exist_ok=True)
    rows = list(csv.DictReader(open(metrics))) if os.path.exists(metrics) else []
    open(f"{OUT}/T1_taxonomy.tex", "w").write(t1())
    open(f"{OUT}/T3_params.tex", "w").write(t3())
    if rows:
        open(f"{OUT}/T4_conditions.tex", "w").write(t4(rows))
        open(f"{OUT}/T5_results.tex", "w").write(t5(rows))
    print("tables written to", OUT)


if __name__ == "__main__":
    main()
