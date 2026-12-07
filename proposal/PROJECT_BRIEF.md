# Project Brief: Task-Level Disruption and Cost of DDoS-Induced Service Degradation

> **For Claude:** Read this whole file before doing anything. It records what the project is, what the instructor required in her feedback, what has been decided, and what to do next. You'll work with Samia (the student) on a testbed she gives you access to: setting it up, running experiments, collecting and analyzing data, and drafting the paper. Explain your choices so Samia can defend every method and number. Ask before any step that can't be undone.

---

## 1. Status

| Item | Status |
|---|---|
| Original proposal (Nov 22, 2026) | Sent. The instructor asked for revisions. |
| Revised proposal (Nov 25, 2026) | Written in a Claude doc ("Revised Proposal: Task-Level Disruption and Cost of DDoS-Induced Service Degradation"). Check with Samia whether it was approved or needs more changes. |
| Testbed access | Not yet given |
| Experiments, analysis, paper | Not started |

---

## 2. Instructor feedback (constraints for the whole project)

The instructor said the first proposal promised more than its data could show. Every part of the project must respect these points:

1. **Specific novelty.** Economic DDoS research already exists. Our contribution must be stated precisely (see Section 3).
2. **Narrow human cost.** Without human participants we may only *estimate* extra waiting time, retries, failed tasks, and time spent repeating work. We must **not** claim to measure frustration, actual abandonment, learning loss, or downstream consequences.
3. **Mirkovic et al. (2009) does not validate us.** They tested their metrics against human ratings in their own settings. Applying their thresholds does not validate human experience in our workloads. Say this explicitly in the paper.
4. **One app ≠ three sectors.** One generic app with three sets of financial numbers gives cost *scenarios*, not three sector-specific degradation curves. Use distinct apps or workloads, and name them carefully.
5. **The cost model must not double-count.** Keep delay, permanent loss, and extra expense separate. Explain how user hours relate to organizational dollars, and report them separately.
6. **Calibration ≠ validation.** The testbed calibrates the attack-to-degradation link. It does **not** validate the economic assumptions. Sensitivity analysis shows how much assumptions matter, not whether they're accurate.
7. **Rigor.** Design around **tasks and bottlenecks**. Include no-attack baselines, randomized run order, the same starting state for every run, and monitoring of the target, the network, **and** the traffic generators. Justify every design choice.

---

## 3. Research question and contribution

**RQ:** How does DDoS attack intensity affect the completion of user tasks across representative workloads, and what user time loss and organizational costs follow from that disruption?

**Contribution:** a task-level method for measuring DDoS impact. It:
- measures what happens to specific user tasks under graded attack intensity (not just network metrics or total downtime)
- explains the degradation through measured bottlenecks
- turns the measured disruption into separate, non-overlapping cost categories
- reports user time and organizational dollars as two distinct results

Downtime-based economic models (e.g., downtime × revenue per minute) miss partial degradation. Capturing it is the gap we fill.

### Objectives
1. Measure task completion time, retries, and failures under 5 attack intensities, for 3 workload profiles.
2. Identify the bottleneck (network link, connection table, application workers, database) behind each degradation pattern.
3. Convert the measured disruption into user time loss plus three non-overlapping organizational cost categories.
4. Use sensitivity analysis to show which economic assumptions most affect the estimates.

### Out of scope (say so in the paper)
- detection and mitigation algorithms
- perceived experience, frustration, abandonment, learning loss (future work: a user study)
- any claim about real-world sector costs beyond labelled scenarios

---

## 4. Hard rules (ethics and safety)

- **Attack traffic only inside Samia's isolated testbed.** Never target public IPs, third-party services, or anything on the open internet. Before the **first** attack run, verify and record:
  - every target IP/hostname is inside the testbed network
  - attack traffic can't route out (check routes, firewall/NAT rules, and network mode, e.g., Docker `internal: true` networks)
  - stop and ask Samia if isolation can't be confirmed
- Use standard open-source load/traffic tools only (`hping3`, `wrk2`, `k6`, `locust`, `slowhttptest`, etc.). Don't write botnet or malware code.
- No human-subject data.
- **Never invent references, numbers, or results.** Check every citation (DOI, dblp, arXiv, publisher page). Every parameter value needs a source or is labelled as an assumption.

---

## 5. Testbed design

### 5.1 Access Claude needs from Samia
Ask for these at the start of the session and check each one:
- Shell access (SSH or a terminal) to the testbed host(s), with sudo or root, or an equivalent setup
- Docker + Docker Compose (preferred) or VMs, with enough resources for: the target app, a database, attack generator(s), a legitimate-traffic generator, and monitoring. Ideally the generators run on different hosts/VMs from the target, so a generator isn't the bottleneck.
- Ability to install packages (apt/pip/npm) inside the testbed
- A place to store data and code (a git repo is preferred)
- Note: Claude's own cloud workspace can't reach the open internet beyond package registries. The testbed must be reachable through the tools Samia provides (e.g., the VS Code terminal on her machine or a remote SSH session).

If resources are limited, fall back in this order: (1) three apps on separate hosts → (2) three apps on one host with CPU/memory limits per container → (3) one app with three task workloads (call these "workload profiles" in the paper, never "sectors").

### 5.2 Workload profiles (one open-source app each, to be confirmed)
| Profile | Candidate app | Scripted user tasks | Likely bottleneck |
|---|---|---|---|
| Online store | an open-source e-commerce app (e.g., WooCommerce, PrestaShop, or a lightweight demo shop) | browse → search → add to cart → checkout (DB writes) | DB connections, PHP/app workers |
| Learning management | Moodle | log in → open course → upload file → submit quiz | sessions, file upload, DB |
| Booking/scheduling | an open-source booking app (e.g., Easy!Appointments) | search slots → book → confirm | DB locks, app workers |

Pick apps that deploy reliably in Docker. Record versions. Seed every app with the same synthetic data in every run.

### 5.3 Attacks
| Class | Attack | Tool (example) | Resource exhausted |
|---|---|---|---|
| Protocol | SYN flood | `hping3` | connection table / backlog |
| Volumetric | UDP flood | `hping3` / `iperf3` | link bandwidth |
| Application | HTTP GET/POST flood | `wrk2` / `k6` | app workers, DB |
| Application | Slow-request (Slowloris-style) | `slowhttptest` | connection slots |

- **Intensities:** L0 (none) to L4. Set them as fractions of capacity measured in a calibration step (e.g., 25%, 50%, 100%, 200% of the load that saturates the bottleneck). Document how capacity was measured.
- **Mitigation condition:** repeat a subset with rate limiting (and SYN cookies for SYN flood) to show how disruption changes.

### 5.4 Protocol (instructor requirement, follow exactly)
- **Baselines:** L0 runs for every workload, the same number of repetitions as attack runs.
- **Randomized run order:** generate a randomized schedule of all (workload × attack × intensity × repetition) runs from a seeded random generator, and save the seed.
- **Same starting state:** before each run, reset containers and the DB from a snapshot, clear caches, restart services, then do a fixed warm-up.
- **Phases for each run:** warm-up → attack → cool-down (e.g., 60 s / 120 s / 120 s). Measure recovery time in cool-down.
- **Repetitions:** at least 5 per condition. Report means with 95% CIs.
- **Three-point monitoring:**
  - target: CPU, memory, open connections, worker/pool use, DB connections, locks, slow queries
  - network: link use, packet drops, retransmissions
  - **traffic generators:** CPU, memory, achieved vs. intended rate. Mark a run invalid if a generator saturated.
- **Run log:** for every run, save the config, timestamps, tool versions, seed, and a validity flag.
- **Pilot first:** run one full condition end to end (collect → process → plot) before scaling up.

---

## 6. Metrics

### 6.1 Task-level (primary)
For each task attempt: start/end time, success/failure, number of retries, and error type.
- task completion time (p50/p95/p99)
- task failure rate
- retries per task
- **extra waiting time** = completion time − baseline completion time
- **repeat-work time** = time spent on failed attempts before success (or before giving up, using the scripted retry policy)

### 6.2 Human cost (narrow definition, instructor requirement)
**User-minutes lost per 1,000 task attempts** = extra waiting + repeat-work time, summed. Also report the task-disruption rate (% of tasks delayed beyond threshold or failed).
- Thresholds for an acceptable task time follow Mirkovic et al.'s transaction-level method. **Say explicitly that their human validation does not transfer to our workloads.**
- Retry behaviour is a **scripted policy** (e.g., up to 2 retries with backoff). Present it as an assumption, not observed human behaviour.

### 6.3 System-level (to explain bottlenecks)
Request latency, error rates, throughput, resource use (Section 5.4), and recovery time.

---

## 7. Cost model

Every measured task outcome goes into **exactly one** category:

| Category | Definition | Unit | Measured or assumed |
|---|---|---|---|
| **Delay** | task completed, but late | user-minutes | measured |
| **Permanent loss** | task failed and was not recovered | lost transactions → $ | failure measured; recovery rate **assumed** |
| **Extra expense** | organizational spending caused by the attack | $ | **assumed** (staff response hours × rate, mitigation cost) |

```
For workload w, attack a, intensity i, attack duration T, task arrival rate λ_w:

UserTime(w,a,i)  = λ_w · T · [ E[extra_wait] + E[repeat_work] ]               # user-minutes (measured)
PermLoss(w,a,i)  = λ_w · T · FailRate(i) · (1 − r_w) · V_w                     # $; r_w = recovery rate (assumed), V_w = value per task
ExtraExp(w,a,i)  = h_resp · c_staff + C_mitigation                             # $ (assumed)
OrgCost          = PermLoss + ExtraExp                                         # $ — reported separately from UserTime
Optional scenario only: UserTime × VOT_w  (value of time, clearly labelled assumption; never added silently)
```

Rules:
- A delayed-but-completed task is **never** also counted as lost revenue (prevents double counting).
- Report **UserTime** and **OrgCost** as separate results in all tables and figures.
- Every parameter (λ, r, V, h_resp, c_staff, C_mitigation, VOT) goes in `model/params.yaml` with its value, range, source, and an `assumed: true/false` flag.
- **Optional extension:** Annualized Loss Expectancy (ALE = annual rate of occurrence × single-event OrgCost) and mitigation break-even, both clearly labelled as scenarios.

### Validity (wording to use in the paper)
- Testbed results = **measured findings**.
- Dollar figures = **scenario estimates** from measured disruption plus sourced parameters.
- Sensitivity analysis (one-at-a-time sweeps + a tornado chart; optionally Monte Carlo) = **which assumptions matter most**, not proof that they're accurate.
- **Sanity check** (not validation): compare outputs with a published DDoS cost case study (Keskin et al. 2018, distance learning).

---

## 8. Repository layout

```
/testbed/          # setup docs, network diagram, docker-compose files, isolation checks
/apps/             # app deployment configs, seed data, DB snapshots
/workloads/        # task scripts for each profile (locust/k6)
/experiments/      # attack configs, randomized schedule + seed, run orchestrator
/monitoring/       # collectors for target, network, generators
/data/raw/         # raw logs and metrics (never edit by hand)
/data/processed/   # cleaned CSVs
/model/            # cost model code + params.yaml
/analysis/         # scripts/notebooks producing every figure and table
/paper/            # LaTeX (IEEE conference template) or Markdown draft
/figures/
PROJECT_BRIEF.md
```

---

## 9. Paper outline (IEEE conference format, about 6 to 8 pages)

1. **Abstract**
2. **Introduction:** DDoS growth; downtime-based cost models miss partial, task-level disruption; contributions
3. **Background and related work:** threat model; attack taxonomy (Table T1); DoS impact metrics (Mirkovic et al.); economic DDoS models; testbed methods; comparison table (T2)
4. **Method:** task-level measurement; workload profiles; definition of human cost; cost model with three categories (T3 parameters)
5. **Experimental setup:** testbed, apps, attacks, intensities, protocol (baselines, randomization, reset, monitoring), isolation and ethics
6. **Results:** task disruption by intensity; bottleneck analysis; user time vs. organizational cost; mitigation comparison; sensitivity analysis
7. **Discussion:** what organizations should take from it; when partial degradation costs more than it looks
8. **Limitations and threats to validity:** no human participants; thresholds not validated for these workloads; scripted retry policy; testbed scale; assumed economic parameters
9. **Ethics statement** and **artifact availability**
10. **Conclusion and future work** (user study on perceived impact and abandonment)
11. **References**

### Planned figures and tables
| # | Item | Shows |
|---|---|---|
| F1 | Task completion time vs. intensity | p50/p95 per task, per workload, one line per attack type |
| F2 | Task failure rate vs. intensity | per workload and attack |
| F3 | Time series of one run | warm-up / attack / cool-down, with bottleneck resource and recovery marked |
| F4 | Bottleneck attribution | which resource saturates first for each workload × attack |
| F5 | User-minutes lost per 1,000 attempts | by workload and intensity |
| F6 | Organizational cost breakdown | permanent loss vs. extra expense (kept separate from F5) |
| F7 | Mitigation comparison | with vs. without rate limiting |
| F8 | Tornado chart | sensitivity of OrgCost to each assumed parameter |
| T1 | Attack taxonomy | class, resource exhausted, tool, tested |
| T2 | Related-work comparison | prior work vs. this paper |
| T3 | Model parameters | symbol, meaning, value/range, source, assumed? |
| T4 | Experimental conditions | workloads × attacks × intensities × reps, run counts |

---

## 10. References (verified; check any new one before adding it)

1. Cloudflare, "2025 Q4 DDoS threat report: A record-setting 31.4 Tbps attack caps a year of massive DDoS assaults," Feb. 2026. https://blog.cloudflare.com/ddos-threat-report-2025-q4/
2. A. Apostu et al., "Detecting and Mitigating DDoS Attacks with AI: A Survey," arXiv:2503.17867, 2025.
3. J. Mirkovic, A. Hussain, S. Fahmy, P. Reiher, R. K. Thomas, "Accurately Measuring Denial of Service in Simulation and Testbed Experiments," IEEE TDSC 6(2):81–95, 2009. doi:10.1109/TDSC.2008.73
4. L. Bitzki et al., "NetSecBed: A Container-Native Testbed for Reproducible Cybersecurity Experimentation," arXiv:2604.04121, 2026.
5. O. Keskin, U. Tatar, O. Poyraz, A. Pinto, A. Gheorghe, "Economics-Based Risk Management of Distributed Denial of Service Attacks: A Distance Learning Case Study," ICCWS 2018, pp. 343–352.
6. C. Álvarez, "Estimating the Societal Cost of DDoS Attacks: A Dual-Lens Model for National Impact Assessment," GFCE Discussion Paper, Jul. 2025.
7. I. Arapakis, S. Park, M. Pielot, "Impact of Response Latency on User Behaviour in Mobile Web Search," ACM CHIIR 2021. arXiv:2101.09086
8. J. Mirkovic et al., "Automating DDoS Experimentation," DETER Community Workshop, 2007.

---

## 11. First steps when the session starts

1. Read this file. Ask Samia about: approval or feedback on the revised proposal, the deadline, the presentation date, and the paper format.
2. Get testbed access (Section 5.1). Inventory hosts, OS, CPU/RAM, network, and tools.
3. **Check isolation** (Section 4) and record the evidence in `/testbed/isolation_check.md`.
4. Choose and deploy the three apps (or the fallback). Write task scripts for each workload.
5. Build the monitoring for target, network, and generators.
6. Calibrate the capacity of each workload and set the intensity levels L1–L4.
7. Propose the full experiment matrix with total run time. Get Samia's approval.
8. **Pilot:** one workload × one attack × all intensities × 2 reps, end to end through plots. Review with Samia.
9. Generate the randomized schedule and run the full matrix with automatic resets.
10. In parallel: fill `params.yaml` with sourced values. Draft the related work and method sections.

---

## 12. Open decisions (confirm with Samia)

- [ ] Is the revised proposal approved? Any further changes?
- [ ] Three apps vs. the one-app fallback (depends on testbed resources)
- [ ] Final app choices and versions
- [ ] Retry policy used in the task scripts (assumption, documented)
- [ ] Paper format: LaTeX (IEEE template) or Word/Docs
- [ ] Target venue, if submitting beyond the course
- [ ] Deadline and presentation date
- [ ] Include the ALE / break-even extension, or leave it out to keep the scope tight
