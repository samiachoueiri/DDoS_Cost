# Calibration: how the intensity levels L1–L4 were chosen

The brief asks that intensities be set "as fractions of capacity measured in a calibration step." We
first fixed the legitimate baseline load, then, for each attack, swept its knob until it reached and
then exceeded the point that saturates the target bottleneck. All calibration ran on the online store
(shop) with short windows; the chosen levels are then applied to all three apps.

## Baseline load
Smoke tests at the no-attack baseline complete every task (0 failures) for all three apps, with median
task time ~1.0 s (shop), ~0.7 s (lms), ~0.3 s (book). We set the per-run legitimate arrival rate to a
level the app serves comfortably (shop/lms 3 tasks/s, book 5 tasks/s), so that any degradation seen
under attack is caused by the attack, not by baseline overload.

## Per-attack calibration (shop, attack-phase medians)

| Attack | Knob | Mechanism observed | Chosen L1→L4 |
|---|---|---|---|
| SYN flood | ghost-source rate | Accept backlog (512) fills almost immediately; **threshold behaviour**: once full, p50 jumps 3 s→32 s and legitimate SYNs are dropped (millions of ListenDrops). Below the threshold there is little effect. Graded by SYN *rate*. | rate `u2000`→`u500`→(2 src)`u100`→flood |
| UDP flood | parallel streams | One stream reaches the app but does not fill the 100 Mbit cap; ~6 streams saturate it (2.5 M qdisc tail-drops), and legitimate per-request latency rises 0.12 s→1.12 s. Graded by stream count. | 2→4→8→16 streams |
| HTTP flood | GET concurrency | App workers + CPU saturate (CPU 389%→397% of 4 cores); p50 18.5 s→28 s, p95→36 s, failures appear at high concurrency. Cleanly graded. | 15→40→100→250 |
| Slow-request | held connections | Holds worker slots (Apache `MaxRequestWorkers`=150); workers peak at the limit, p95 rises to ~9 s, but legitimate tasks still squeeze through, so the effect is milder than SYN/HTTP. Graded by connection count. | 250→1000→2500→6000 |

### Key findings that shaped the design
1. **SYN flood is threshold-like.** On a modern kernel `tcp_syncookies=1` (default) defeats it
   entirely (no backlog state, no effect). We therefore run the no-mitigation condition with
   `tcp_syncookies=0` (a classic vulnerable server) and use **SYN cookies as the mitigation**
   condition, which matches the brief. Intensity is graded by SYN *rate*, since source count saturates
   the 512-entry backlog immediately.
2. **Spoofed sources must be in-subnet.** On the isolated bridge the target has no default route, so
   SYN-ACKs to random internet sources are unroutable and no half-open state forms. Spoofing to unused
   in-subnet "ghost" addresses reproduces the exact backlog-exhaustion mechanism. Noted as a testbed
   adaptation in the paper.
3. **Volumetric needs an emulated link.** A virtual bridge has no bandwidth limit, so we impose a
   100 Mbit `tc` cap (single tail-drop FIFO) on the app's interface, identical in baseline and attack
   runs. The UDP flood then saturates the cap and legitimate packets tail-drop.
4. **Each attack saturates a different resource**, which is the basis for the bottleneck-attribution
   result: SYN→accept backlog, UDP→link, HTTP→workers/CPU, Slow→worker slots.

Raw calibration runs are reproducible with `experiments/run_one.py` using the knob values above and
short windows (e.g. `--warmup 8 --attack-dur 18 --cooldown 10`).
