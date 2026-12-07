# Testbed isolation check

**Result: PASS.** Recorded 2026-12-01 21:13 UTC on `gpu-node` (kernel 5.15.0-185), before any attack traffic.
Raw output: [isolation_check_output.txt](isolation_check_output.txt). Re-run with `sudo bash testbed/check_isolation.sh`.

## Rule (PROJECT_BRIEF Sec. 4)
Attack traffic stays inside the testbed. Every target is a testbed container, and no testbed traffic can leave the host.

## Design
| Network | Subnet | Docker `internal` | Members |
|---|---|---|---|
| `tb_edge` | 172.30.0.0/24 | true | legitimate-user generator, attack generators, app front-ends |
| `tb_shop` | 172.30.1.0/24 | true | online-store app + DB |
| `tb_lms` | 172.30.2.0/24 | true | learning-management app + DB |
| `tb_book` | 172.30.3.0/24 | true | booking app + DB |

- Traffic generators attach **only** to `tb_edge`. They have no interface on any network with a route out.
- With `internal: true`, Docker gives containers **no default route** and adds **no NAT/MASQUERADE** rule. It also adds `DOCKER-INTERNAL` DROP rules for any packet whose source or destination is outside the network's subnet.
- Monitoring runs on the host (cgroup files, `docker stats`, `/proc/net`, `tc -s`), so it needs no network access.
- Images are pulled or built by the Docker daemon *before* a run. Containers that run during experiments are never attached to a network with a route out.

## Evidence
For each `tb_*` network, a probe container attached only to that network:

| Probe | tb_edge | tb_shop | tb_lms | tb_book | Default bridge (control) |
|---|---|---|---|---|---|
| Routing table | own subnet only, no default | same | same | same | has default route |
| ICMP 1.1.1.1 | blocked | blocked | blocked | blocked | blocked\* |
| TCP 1.1.1.1:443 | blocked | blocked | blocked | blocked | blocked\* |
| HTTP archive.ubuntu.com | blocked | blocked | blocked | blocked | blocked\* |
| DNS lookup | blocked | blocked | blocked | blocked | blocked\* |
| IPv6 ICMP | blocked | blocked | blocked | blocked | blocked\* |
| VM uplink 10.30.6.64:22 | blocked | blocked | blocked | blocked | **REACHABLE** |
| Upstream gateway 10.30.6.11 | blocked | blocked | blocked | blocked | **REACHABLE** |

\* The VM has no IPv4 default route (only IPv6 is routed upstream), so these probes fail even from a non-isolated container. The decisive controls are the last two rows. The same probes reach the VM's physical uplink and the upstream gateway from a normal Docker network but are blocked from every testbed network. Testbed packets therefore cannot get as far as the physical NIC.

Host firewall: no NAT rule mentions 172.30.0.0/16. `DOCKER-INTERNAL` DROP rules are present for all four bridges (see raw output).

## Ongoing safeguards
- The orchestrator re-runs this check at the start of every batch and aborts if any `tb_*` probe is REACHABLE.
- Attack configs may only name targets inside 172.30.0.0/24. The orchestrator rejects any other address before launching a generator.
