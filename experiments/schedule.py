#!/usr/bin/env python3
"""Generate the randomized run schedule and execute it (resumable).

  python3 schedule.py plan  --out <dir> [--apps ...] [--attacks ...] [--levels ...] [--reps N]
                            [--mitigation-levels L2 L4] [--seed S]
  python3 schedule.py run   --out <dir>        # runs every pending row; safe to re-invoke

The schedule is the full grid of (app x attack x level x rep) plus a mitigation subset, shuffled
with a saved seed (so order is randomized but reproducible). Each row has a stable run_id; a row
whose <out>/runs/<run_id>/run.json exists and is valid is skipped, so a crashed batch resumes.
Before each batch, isolation is re-checked (abort if any testbed network can reach outside).
"""
import argparse
import csv
import itertools
import json
import os
import random
import subprocess
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load_cfg():
    return yaml.safe_load(open(f"{HERE}/intensity.yaml"))


def plan(a):
    cfg = load_cfg()
    rows = []
    # baselines: attack=none, level L0, for every app
    for app in a.apps:
        for rep in range(a.reps):
            rows.append(dict(app=app, attack="none", level="L0", rep=rep, mitigation=0))
    # attack runs
    for app, attack, level, rep in itertools.product(a.apps, a.attacks, a.levels, range(a.reps)):
        rows.append(dict(app=app, attack=attack, level=level, rep=rep, mitigation=0))
    # mitigation subset (selected levels), attacks only
    for app, attack, level, rep in itertools.product(a.apps, a.attacks, a.mitigation_levels, range(a.reps)):
        rows.append(dict(app=app, attack=attack, level=level, rep=rep, mitigation=1))

    for i, r in enumerate(rows):
        r["run_id"] = f"{r['app']}_{r['attack']}_{r['level']}_m{r['mitigation']}_r{r['rep']}"
        r["seed"] = a.seed + i
        r["rate"] = cfg["baseline_rate"][r["app"]]
        r["link_mbit"] = cfg["link_mbit"]
        r["intensity"] = json.dumps(cfg["levels"].get(r["attack"], {}).get(r["level"], {}))
    random.Random(a.seed).shuffle(rows)
    os.makedirs(a.out, exist_ok=True)
    with open(f"{a.out}/schedule.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["run_id", "app", "attack", "level", "mitigation", "rep",
                                          "seed", "rate", "link_mbit", "intensity"])
        w.writeheader()
        w.writerows(rows)
    json.dump({"seed": a.seed, "apps": a.apps, "attacks": a.attacks, "levels": a.levels,
               "reps": a.reps, "mitigation_levels": a.mitigation_levels, "n_runs": len(rows),
               "warmup": a.warmup, "attack_dur": a.attack_dur, "cooldown": a.cooldown},
              open(f"{a.out}/schedule_meta.json", "w"), indent=2)
    est_min = len(rows) * (a.warmup + a.attack_dur + a.cooldown + 45) / 60
    print(f"planned {len(rows)} runs -> {a.out}/schedule.csv  (~{est_min:.0f} min, {est_min/60:.1f} h)")


def check_isolation():
    r = subprocess.run(["bash", f"{ROOT}/testbed/check_isolation.sh"], capture_output=True, text=True)
    # a REACHABLE on any tb_* network (not the control block) aborts the batch
    bad = [ln for ln in r.stdout.splitlines() if "REACHABLE" in ln]
    # the control section intentionally has REACHABLE lines; count only those before it
    pre = r.stdout.split("POSITIVE CONTROL")[0]
    return "REACHABLE" not in pre, pre


def run(a):
    meta = json.load(open(f"{a.out}/schedule_meta.json"))
    rows = list(csv.DictReader(open(f"{a.out}/schedule.csv")))
    ok, msg = check_isolation()
    if not ok:
        sys.exit("ABORT: isolation check failed (a testbed network can reach outside):\n" + msg)
    runs_dir = f"{a.out}/runs"
    os.makedirs(runs_dir, exist_ok=True)
    done = 0
    for i, r in enumerate(rows):
        rd = f"{runs_dir}/{r['run_id']}"
        rj = f"{rd}/run.json"
        if os.path.exists(rj):
            try:
                if json.load(open(rj)).get("valid"):
                    done += 1
                    continue
            except Exception:
                pass
        cmd = ["python3", f"{HERE}/run_one.py", "--app", r["app"], "--attack", r["attack"],
               "--level", r["level"], "--rep", r["rep"], "--seed", r["seed"], "--rate", r["rate"],
               "--intensity", r["intensity"], "--link-mbit", r["link_mbit"],
               "--warmup", str(meta["warmup"]), "--attack-dur", str(meta["attack_dur"]),
               "--cooldown", str(meta["cooldown"]), "--out", rd]
        if r["mitigation"] == "1":
            cmd.append("--mitigation")
        print(f"[{i + 1}/{len(rows)}] {r['run_id']}", flush=True)
        subprocess.run(["sudo"] + cmd)
    print(f"done: {done + 1 if done < len(rows) else done}/{len(rows)} complete")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("--out", required=True)
    pl.add_argument("--apps", nargs="+", default=["shop", "lms", "book"])
    pl.add_argument("--attacks", nargs="+", default=["syn", "udp", "http", "slow"])
    pl.add_argument("--levels", nargs="+", default=["L1", "L2", "L3", "L4"])
    pl.add_argument("--mitigation-levels", nargs="*", default=["L2", "L4"])
    pl.add_argument("--reps", type=int, default=5)
    pl.add_argument("--seed", type=int, default=20261202)
    pl.add_argument("--warmup", type=float, default=60)
    pl.add_argument("--attack-dur", type=float, default=120)
    pl.add_argument("--cooldown", type=float, default=120)
    pl.set_defaults(func=plan)
    rn = sub.add_parser("run")
    rn.add_argument("--out", required=True)
    rn.set_defaults(func=run)
    args = p.parse_args()
    args.func(args)
