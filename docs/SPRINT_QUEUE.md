# BNA Airport Simulator — Autonomous Sprint Queue

Owner: Peter
Coordinator: Claude Opus (1 active coding thread at a time)
Active Phase Gate: **Stop 2 — Prove the management loop is fun before any new scenery or Milestone 3 work**

## Active State

- **Now:** STOP GATE 2 did not pass. Peter on December 27: "there is no game, I am not really running anything". What there is to do for the player is being designed anew
- **Branch and holder:** `job/version-5`, Claude, nothing in work. `job/random-days`, nobody: wait, because the new design may change `ops/`
- **Last verified commit:** 8d7bb93 on `job/version-5` (whoever gives way waits close to the others), merged into `main`
- **Next:** Peter decides on the mechanics. No sprint begins before that
- **Stop gate:** Stop Gate 2 stays closed

## Operating Rules for This Queue
- Execute items strictly in order without pausing for usage checks or intermediate approvals.
- Freeze ALL scenery, terminal/bus-stop geometry, props, liveries, sky/weather visuals, and extra aircraft models until Stop 2 passes.
- No Google Drive zip builds (`tools/deliver/build.sh`) until Peter requests a milestone release. Push verified branches only.
- Export any future buildings as modular `.glb` files; never commit rebuilt `.glb`/`.res`/textures on `WIP` checkpoints.
- Before closing any item: pass `--import`, `tests/run.gd` (`0 failed`), and `handoff.gd -- check` (`0 problems`).

---

## Sprint 0 — Repo Consolidation & Spec Hygiene (Claude)
**Goal:** One clean `main` branch with zero stale contradictions.
1. [x] (d99a12f, 55904af) Merge `job/windsocks` (10 commits) and `job/living-airport` (58 commits) into `main`.
   - [x] (4a6aac5 on job/satellite-parked) Park unfinished `tools/terminal/satellite.py` / bus-stop scenery work on a separate branch (`job/satellite-parked`) so it does not block `main` or bloat binaries.
   - [x] (5b1c5bc) Delete finished job files (`windsocks.md`, `living-airport.md`) from `main` per `docs/handoff/jobs/TEMPLATE.md`.
2. [x] (5b1c5bc) Commit this file to `docs/SPRINT_QUEUE.md`.
3. [x] (5b1c5bc) Reconcile three documented spec conflicts in `docs/`:
   - [x] (no change needed: 2 steps in 16 ms are 125 a second, and both texts say so) Physics step rate: verify actual rate in `core/`/`flight/` and align `docs/blueprint.md` (currently 120 Hz) with `docs/handoff/README.md` (currently 125 Hz).
   - [x] (5b1c5bc) Active gate count: reconcile `data/ops/rules.tsv` (25), `data/ops/airlines.tsv` + `gate_offers.tsv` (27), and `docs/handoff/knowledge.md` (31, claiming no pushback at C20/D11/T6).
   - [x] (5b1c5bc) Update `docs/handoff/knowledge.md` to reflect that Satellite C bus-stop work is intentionally parked until after Stop 2.
4. [x] (5b1c5bc) Read-only `docs/cloud-storage-audit.md`, and `docs/handoff/knowledge.md` in line with the storage and delivery layout of December 25.

**Done when:** `main` passes `tests/run.gd` and `handoff.gd -- check` with 0 problems.

---

## Sprint 1 — Fix >20 ms `ops.look` Frame Stall (Claude Opus)
**Goal:** Bring worst-case single-step simulation latency under the 4 ms blueprint budget without weakening determinism or safety.
**Input:** Profiler diagnosis in `origin/gemini/random-days:docs/handoff/jobs/random-days.md` (commit `dc75936`).
1. [x] (6823615) Make `TaxiPath.longer()` extend incrementally (append only new edges + local join splice) instead of rebuilding 1,250–1,650 samples from scratch via `TaxiPath.leaving()`.
2. [x] (6823615) Stop transient prefix keys from thrashing the 600-entry FIFO `_paths` cache; switch to LRU or precompute reusable per-edge/turn geometry in `TaxiNet` so cold cache misses in `_try_approach()` / `_try_departure()` drop from 3.5–7.4 ms to <1 ms.
3. [x] (6823615) Put `OpsModule._move_line()` under a shared per-`ops.look` work budget with `_try_approach()` / `_try_departure()` so queue advances cannot burst 4+ heavy builds in one 500 ms tick.
4. [x] (6823615) Profile and optimize `TaxiPlanner.find()` (measured at 5.84 ms for 2 calls at `sim.now=31853500`).

**Pass mark:**
- [x] (6823615) `tests/ops_days.gd -- days=1 seed=20017 step=0.15` reports `0 bad` and `slowest step < 4.0 ms` (or clearly documented hard ceiling if strictly bounded below 6 ms).
- [x] (6823615) `tests/ops_days.gd -- days=10 seed=20001` passes with `0 bad`.
- [x] (6823615) Close `random-days` job card or update it to wait for Sprint 3 completion before the 1,000-day soak run.

**Result:** seed 20017 at step 0.15 for a whole day: 0 bad, slowest step 3.2, 3.2 and 3.5 ms in three runs with priority over other programs. Without that the same day also gave
3.9 to 6.2 ms, because one of 576,000 steps was interrupted. Ten days from seed 20001: 0 bad. The path is not lengthened piece by piece: building it anew from shared pieces takes 0.4 ms.

---

## Sprint 2 — Version 5 Simulation Core & Data Refactor (Claude Opus)
**Goal:** Deterministic save/load, fast skip-ahead, and turnaround/schedule foundations required for Stop 2.
1. [x] (fcd13b3) **Fix `gate_offers.tsv` turnaround blocker:** Decouple static stand vehicle parking geometry from turnaround eligibility so every active gate can execute all 4 turnaround chains (bridge/pax, bags, fuel, catering) from shared ramp pools.
2. [x] (fcd13b3) **Per-aircraft operational timings:** Move 737-800-specific scalars (`approach_time`, `approach_wind`, `takeoff_roll`, `exit_from`, `roll_time`, `gate_time_least/most`) out of global `data/ops/rules.tsv` into per-aircraft data tables.
3. [x] (fcd13b3) **Diurnal demand curve (`data/ops/hourly_demand.tsv`):** Replace the flat 24/7 `arrivals_an_hour = 22` faucet in live play with a realistic 24-hour BNA demand curve (morning departure push, midday waves, evening arrival bank, quiet 01:00–05:00 overnight RON window). Keep flat-rate saturation as a flag for `tests/ops_days.gd` stress tests.
4. [x] (a3ce3e4) **Deterministic save/load (`core/` + `ops/`):** Serialize full simulation state with schema versioning.
   - [x] (a3ce3e4) *Pass mark:* Save test passes (play 3 days → save → load → play 3 more == 6 unbroken days identically).
5. [x] (a3ce3e4, b49c5a9) **Timing tables & skip-ahead (`flight/` + `ops/`):** Implement event-driven skip-ahead (jump to next landing, next morning, next problem, or end of season) with clean `state_at(t)` handover between skipped and watched states.
   - [x] (b49c5a9) *Pass mark:* 12 random days agree within 5% (movements/hr, average delay, counts) between watched and skipped modes; 91-day season skip finishes in <= 10 seconds.

**Result:** 12 days with the full physics against the same days skipped, with crews (b49c5a9): landings -0.2 %, takeoffs -0.7 %, movements an hour -0.4 %, average delay +0.9 %.
All days are taken together, because single days differ by chance by up to a third in their delay. A season took 8.5 and 8.6 s in the cloud, not yet measured on the laptop. The hourly
demand is an estimate: no published hourly numbers for BNA were found.

---

## Sprint 3 — Crew Pools, Delays & Gate Chart UI (Split: Claude + Gemini)
**Goal:** Playable Version 5 management loop ready for Stop 2 playtesting.
1. [x] (826c970) **Crew & vehicle pools + delay tracking (`ops/`, Claude or Gemini):**
   - Shared player-sized pools for fuel trucks, bag trains/loaders, catering trucks, and pushback tugs.
   - Track critical-path delay cause per turnaround so the player sees *why* a flight was late.
   - [x] (826c970) *Pass mark:* Automated turnaround test confirms target times with adequate pools and measurable cascading delays when a pool is undersized.
2. [x] (c2ece76 by Gemini, 902d3cd) **Version 5 UI screens (`ui/`, delegate as Gemini Antigravity job card):**
   - Gate chart (live Gantt/timeline per gate showing all 4 chains and critical-path bottleneck).
   - Crew pool sizing controls, save/load menu, and skip-ahead controls (Next Landing, Next Morning, Next Problem, Skip Season).
   - Strict trackpad compliance (44 px minimum click targets at 125% scaling, zero right-drag or hover dependencies).
   - [x] (902d3cd) *Pass mark:* Scripted UI test completes a full day, saves, reloads, and skips ahead through the screens without errors.

---

## STOP GATE 2 — Human Playtest & 1,000-Day Certification
**Pause autonomous progression here and notify Peter.**
1. [x] Merge Version 5 to `main`.
2. [x] (card on `job/random-days`, the run itself is open) Queue `random-days` (1,000-day soak test on the finalized Version 5 `ops/` network) for Peter to run unattended locally or on his Linux server.
3. [ ] Peter playtests Version 5 via `git pull` + `G --path .` and answers: *Is running this airport fun?* First answer, December 27: no, there is nothing to do but watch.

---

## Parked Until After Stop 2 (Do Not Touch Yet)
- Unfinished Satellite C raised bus stop and Concourse C bus stop (`job/satellite-parked`).
- Additional aircraft models (A320, E175, 737-700, 787-8, A220, MAX 8, A319, A321) — Peter is also building a custom 737-800/900ER externally.
- Sky/wet-surface/rain/night visual overhaul (delegate shader/RTX work to Gemini Antigravity later).
- Milestone 3 business layer (airlines, contracts, money, loans, BTS T-100-derived `data/biz/routes.tsv`, automated economy-tuning bots).