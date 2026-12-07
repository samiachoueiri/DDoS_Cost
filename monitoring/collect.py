#!/usr/bin/env python3
"""Host-side 1 Hz monitor for one run (target + network; generators log themselves).

Runs on the host (cores 0-1, outside the containers under test) and reads kernel counters
directly, so it adds no traffic to the testbed and does not depend on the target answering.

Columns written to --out (CSV, one row per second per series):
  container metrics  (every container of the stacks under test + generators):
      cpu_pct (100 = one core), mem_mb, procs (processes in the cgroup; for Apache prefork this
      is the number of worker processes)
  app TCP state (inside the app container's network namespace, port 80):
      tcp_estab, tcp_synrecv, tcp_timewait, tcp_closewait, listen_overflows, listen_drops,
      retrans_segs, syncookies_sent
  link (the app's tb_edge veth on the host side + tc qdisc):
      rx_bytes, tx_bytes, rx_packets, rx_dropped, tx_dropped, qdisc_drops, qdisc_backlog
  database: threads_connected, threads_running, aborted_connects (via one persistent client)
"""
import argparse
import csv
import os
import re
import subprocess
import threading
import time


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def cgroup_dir(cid):
    for p in (f"/sys/fs/cgroup/system.slice/docker-{cid}.scope", f"/sys/fs/cgroup/docker/{cid}"):
        if os.path.isdir(p):
            return p
    return None


def read_int(path, default=0):
    try:
        with open(path) as f:
            return int(f.read().split()[0])
    except Exception:
        return default


def cpu_usec(cg):
    try:
        with open(f"{cg}/cpu.stat") as f:
            for line in f:
                if line.startswith("usage_usec"):
                    return int(line.split()[1])
    except Exception:
        pass
    return 0


TCP_STATES = {"01": "estab", "03": "synrecv", "06": "timewait", "08": "closewait"}


def tcp_counts(pid, port=80):
    """Count TCP states for local port `port` in the container's netns (/proc/<pid>/net/tcp*)."""
    c = {v: 0 for v in TCP_STATES.values()}
    hexport = f"{port:04X}"
    for fn in ("tcp", "tcp6"):
        try:
            with open(f"/proc/{pid}/net/{fn}") as f:
                next(f)
                for line in f:
                    parts = line.split()
                    if parts[1].split(":")[1] == hexport and parts[3] in TCP_STATES:
                        c[TCP_STATES[parts[3]]] += 1
        except Exception:
            pass
    return c


def netstat_counters(pid):
    """ListenOverflows/ListenDrops/SyncookiesSent (TcpExt) and RetransSegs (Tcp) of the netns."""
    out = {}
    for fn, keys in (("netstat", ("ListenOverflows", "ListenDrops", "SyncookiesSent")), ("snmp", ("RetransSegs",))):
        try:
            with open(f"/proc/{pid}/net/{fn}") as f:
                lines = f.read().splitlines()
            for i in range(0, len(lines) - 1, 2):
                hdr, val = lines[i].split(), lines[i + 1].split()
                for k in keys:
                    if k in hdr:
                        out[k] = int(val[hdr.index(k)])
        except Exception:
            pass
    return out


def host_veth(container, network="tb_edge"):
    """Host-side veth peer of the container's interface on `network`."""
    pid = sh(f"docker inspect -f '{{{{.State.Pid}}}}' {container}")
    mac = sh(f"docker inspect -f '{{{{(index .NetworkSettings.Networks \"{network}\").MacAddress}}}}' {container}")
    for iface in sh(f"nsenter -t {pid} -n ip -o link").splitlines():
        if mac in iface:
            idx = re.search(r"@if(\d+)", iface).group(1)
            name = sh(f"ip -o link | awk -F': ' '$1=={idx} {{print $2}}'").split("@")[0]
            return name
    return None


def qdisc_stats(dev):
    s = sh(f"tc -s qdisc show dev {dev}")
    m = re.search(r"dropped (\d+)", s)
    b = re.search(r"backlog (\d+)b", s)
    return (int(m.group(1)) if m else 0, int(b.group(1)) if b else 0)


class DBProbe:
    """Persistent mysql client inside the DB container; polled once per second."""

    def __init__(self, container, client, user, pw):
        self.p = subprocess.Popen(["docker", "exec", "-i", container, client, f"-u{user}", f"-p{pw}", "-N", "-B", "-n"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
        self.vals = {"threads_connected": "", "threads_running": "", "aborted_connects": ""}
        self.lock = threading.Lock()
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self):
        for line in self.p.stdout:
            parts = line.strip().split("\t")
            if len(parts) == 2:
                with self.lock:
                    self.vals[parts[0].lower()] = parts[1]

    def poll(self):
        try:
            self.p.stdin.write("SHOW GLOBAL STATUS WHERE Variable_name IN "
                               "('Threads_connected','Threads_running','Aborted_connects');\n")
            self.p.stdin.flush()
        except Exception:
            pass
        with self.lock:
            return dict(self.vals)

    def close(self):
        try:
            self.p.stdin.close(); self.p.terminate()
        except Exception:
            pass


DB = {"shop": ("tb-shop-db-1", "mariadb", "root", "tbroot"),
      "lms": ("tb-lms-db-1", "mariadb", "root", "tbroot"),
      "book": ("tb-book-db-1", "mysql", "root", "tbroot")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--app", required=True, choices=DB)
    ap.add_argument("--extra", default="", help="comma-separated extra containers (generators)")
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    app_c, db_c = f"tb-{a.app}-app-1", DB[a.app][0]
    containers = [app_c, db_c] + [c for c in a.extra.split(",") if c]
    ids = {c: sh(f"docker inspect -f '{{{{.Id}}}}' {c}") for c in containers}
    cgs = {c: cgroup_dir(i) for c, i in ids.items() if i}
    app_pid = sh(f"docker inspect -f '{{{{.State.Pid}}}}' {app_c}")
    veth = host_veth(app_c)
    db = DBProbe(*DB[a.app])
    last = {c: cpu_usec(cg) for c, cg in cgs.items()}
    t_last = time.time()
    hdr = ["t", "series", "cpu_pct", "mem_mb", "procs", "tcp_estab", "tcp_synrecv", "tcp_timewait", "tcp_closewait",
           "listen_overflows", "listen_drops", "retrans_segs", "syncookies_sent", "rx_bytes", "tx_bytes",
           "rx_packets", "rx_dropped", "tx_dropped", "qdisc_drops", "qdisc_backlog",
           "threads_connected", "threads_running", "aborted_connects"]
    t_end = time.time() + a.duration
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(hdr)
        while time.time() < t_end:
            time.sleep(max(0.0, 1.0 - (time.time() - t_last)))
            now = time.time(); dt = now - t_last; t_last = now
            for c in list(cgs):
                cg = cgs[c]
                if not cg or not os.path.isdir(cg):      # container recreated/renamed: re-resolve
                    cg = cgroup_dir(ids.get(c, ""))
                    cgs[c] = cg
                if not cg:
                    continue
                try:
                    u = cpu_usec(cg)
                    cpu = (u - last.get(c, u)) / (dt * 1e6) * 100.0
                    last[c] = u
                    procs = len(open(f"{cg}/cgroup.procs").read().split())
                    mem = read_int(f"{cg}/memory.current") / 2 ** 20
                except (FileNotFoundError, ProcessLookupError):
                    continue
                row = {"t": f"{now:.3f}", "series": c, "cpu_pct": f"{cpu:.1f}",
                       "mem_mb": f"{mem:.1f}", "procs": procs}
                w.writerow([row.get(k, "") for k in hdr])
            tc = tcp_counts(app_pid)
            ns = netstat_counters(app_pid)
            row = {"t": f"{now:.3f}", "series": "app_net",
                   "tcp_estab": tc["estab"], "tcp_synrecv": tc["synrecv"], "tcp_timewait": tc["timewait"],
                   "tcp_closewait": tc["closewait"], "listen_overflows": ns.get("ListenOverflows", ""),
                   "listen_drops": ns.get("ListenDrops", ""), "retrans_segs": ns.get("RetransSegs", ""),
                   "syncookies_sent": ns.get("SyncookiesSent", "")}
            if veth:
                st = f"/sys/class/net/{veth}/statistics"
                # host-side veth: its tx = traffic TO the app, its rx = traffic FROM the app
                row.update({"rx_bytes": read_int(f"{st}/tx_bytes"), "tx_bytes": read_int(f"{st}/rx_bytes"),
                            "rx_packets": read_int(f"{st}/tx_packets"), "rx_dropped": read_int(f"{st}/tx_dropped"),
                            "tx_dropped": read_int(f"{st}/rx_dropped")})
                row["qdisc_drops"], row["qdisc_backlog"] = qdisc_stats(veth)
            row.update(db.poll())
            w.writerow([row.get(k, "") for k in hdr])
            f.flush()
    db.close()


if __name__ == "__main__":
    main()
