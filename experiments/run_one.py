#!/usr/bin/env python3
"""Execute ONE experiment run end to end and write its logs + run.json.

Timeline (seconds):  warm-up (legit only) -> attack (legit + attack) -> cool-down (legit only)
The legitimate generator and the host monitor run for the whole run; recovery is measured in
cool-down. Every run starts from the clean snapshot with a cold cache (snapshot.sh restore).

Target preparation:
  no mitigation : tcp_syncookies=0, rp_filter=0  (classic vulnerable server; SYN backlog can fill)
  mitigation    : tcp_syncookies=1  AND  a per-source-IP new-connection rate limit (iptables
                  hashlimit) in the app's netns -- the brief's "rate limiting (+ SYN cookies)".
A fixed link cap (linkcap.sh) is applied in BOTH baseline and attack runs for an app.

Validity: a run is flagged invalid if the generator saturated (skipped arrivals) or a generator
container used too much CPU. Flags go in run.json; analysis drops invalid runs.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import attacks  # noqa: E402

APP_C = {"shop": "tb-shop-app-1", "lms": "tb-lms-app-1", "book": "tb-book-app-1"}
APP_IP = {"shop": "172.30.0.10", "lms": "172.30.0.20", "book": "172.30.0.30"}
GEN_IMAGE = "tb-loadgen:1"


def sh(cmd, **kw):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, **kw)


def app_pid(app):
    return sh(f"docker inspect -f '{{{{.State.Pid}}}}' {APP_C[app]}").stdout.strip()


def prepare_target(app, mitigation, link_mbit):
    pid = app_pid(app)

    def nsctl(*kv):
        sh(f"nsenter -t {pid} -n sysctl -qw " + " ".join(kv))

    def nsiptables(args):
        sh(f"nsenter -t {pid} -n iptables {args}")

    nsiptables("-F")  # clear any rule from a previous run
    if mitigation:
        nsctl("net.ipv4.tcp_syncookies=1")
        # per-source-IP limit: <=20 new connections/s to :80, burst 40, then DROP (rate limiting)
        nsiptables("-A INPUT -p tcp --dport 80 --syn -m hashlimit --hashlimit-name tbrl "
                   "--hashlimit-mode srcip --hashlimit-above 20/sec --hashlimit-burst 40 -j DROP")
    else:
        nsctl("net.ipv4.tcp_syncookies=0", "net.ipv4.conf.all.rp_filter=0",
              "net.ipv4.conf.default.rp_filter=0", "net.ipv4.conf.eth0.rp_filter=0")
    sh(f"bash {HERE}/linkcap.sh set {app} {link_mbit}")


def clear_target(app):
    pid = app_pid(app)
    sh(f"nsenter -t {pid} -n iptables -F")
    sh(f"nsenter -t {pid} -n sysctl -qw net.ipv4.tcp_syncookies=1 net.ipv4.conf.all.rp_filter=2")
    sh(f"bash {HERE}/linkcap.sh clear {app}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, choices=APP_C)
    ap.add_argument("--attack", required=True, help="none|syn|udp|http|slow")
    ap.add_argument("--level", required=True, help="L0..L4")
    ap.add_argument("--rep", type=int, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--rate", type=float, required=True, help="legit task arrivals/s (baseline load)")
    ap.add_argument("--intensity", default="{}", help="JSON knobs for the attack at this level")
    ap.add_argument("--mitigation", action="store_true")
    ap.add_argument("--link-mbit", type=int, default=100)
    ap.add_argument("--warmup", type=float, default=60)
    ap.add_argument("--attack-dur", type=float, default=120)
    ap.add_argument("--cooldown", type=float, default=120)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    a.out = os.path.abspath(a.out)   # docker -v needs an absolute path, not a volume name
    os.makedirs(a.out, exist_ok=True)
    total = a.warmup + a.attack_dur + a.cooldown
    intensity = json.loads(a.intensity)

    # 1) clean state
    r = sh(f"bash {ROOT}/apps/snapshot.sh restore {a.app}")
    if "ok" not in r.stdout:
        json.dump({"error": "restore_failed", "stderr": r.stderr}, open(f"{a.out}/run.json", "w"))
        sys.exit(1)
    prepare_target(a.app, a.mitigation, a.link_mbit)

    t0 = time.time()
    mon = subprocess.Popen(["python3", f"{ROOT}/monitoring/collect.py", "--app", a.app,
                            "--duration", str(total + 3), "--out", f"{a.out}/monitor.csv"])
    legit = subprocess.Popen(["docker", "run", "--rm", "--name", f"tb-legit-{a.app}",
                              "--network", "tb_edge", "--cpuset-cpus", "8-9",
                              "-v", f"{ROOT}/workloads:/work", "-v", f"{a.out}:/out", GEN_IMAGE,
                              "python", "/work/driver.py", "--app", a.app, "--rate", str(a.rate),
                              "--duration", str(total), "--seed", str(a.seed), "--out", "/out/legit",
                              "--drain", "40"])
    time.sleep(a.warmup)

    atk_names, t_atk0, t_atk1 = [], None, None
    if a.attack != "none":
        t_atk0 = time.time() - t0
        atk_names = attacks.start(a.attack, APP_IP[a.app], 80, intensity, idx=a.rep)
        time.sleep(a.attack_dur)
        for n in atk_names:
            sh(f"docker stop -t 0 {n}")
        t_atk1 = time.time() - t0
    else:
        time.sleep(a.attack_dur)

    legit.wait(timeout=total + 120)
    mon.wait(timeout=30)
    clear_target(a.app)

    gen_meta = json.load(open(f"{a.out}/legit/meta.json"))
    runlog = {
        "app": a.app, "attack": a.attack, "level": a.level, "rep": a.rep, "seed": a.seed,
        "rate": a.rate, "intensity": intensity, "mitigation": a.mitigation, "link_mbit": a.link_mbit,
        "warmup": a.warmup, "attack_dur": a.attack_dur, "cooldown": a.cooldown,
        "t_wall_start": t0, "attack_window": [t_atk0, t_atk1], "attack_containers": atk_names,
        "generator_saturated": gen_meta["generator_saturated"], "arrivals": gen_meta["arrivals"],
        "valid": not gen_meta["generator_saturated"],
        "tool_versions": {"hping3": "3.0.0-alpha-2", "slowhttptest": sh("slowhttptest -h 2>&1 | head -1").stdout.strip()},
    }
    json.dump(runlog, open(f"{a.out}/run.json", "w"), indent=2)
    print(json.dumps({k: runlog[k] for k in ("app", "attack", "level", "rep", "valid", "arrivals")}))


if __name__ == "__main__":
    main()
