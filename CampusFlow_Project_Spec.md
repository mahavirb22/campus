# CampusFlow — Timetable Congestion & Flow Analytics

> Project specification for a human team and for an AI coding agent.
> Evolves the earlier "CampusPulse" prototype. Instead of forecasting simulated sensor data, it **analyzes the real timetable as a flow and scheduling problem**.

---

## 0. Instructions for the AI agent (read first)

1. Build **only from the real timetable**. Do NOT generate synthetic canteen, library, electricity or attendance data. Where an assumption is unavoidable (e.g., students per division), put it in `config/assumptions.yaml` and label every output that depends on it.
2. Every metric must be **deterministic and reproducible** from `data/raw/timetable.xlsx` plus `config/`.
3. Keep modules small and testable. Each module = one file in `src/campusflow/`, with unit tests in `tests/`.
4. Every cleaning step writes a row to `outputs/cleaning_log.csv` (what changed, why, row id). Never silently drop rows.
5. Build in the phase order in Section 12. Do not start ML (Phase 5) before the metrics (Phase 3) pass tests.
6. Separate **facts** (computed from the timetable) from **assumptions** (config) from **estimates** (models) in code, outputs and the dashboard.
7. When the timetable schema differs from Section 3, inspect the file, adapt the loader, and document the mapping. Do not guess silently.

---

## 1. Problem statement

A college timetable tells us who is scheduled where and when, but it is rarely analyzed as a **system**. Everyone moves at the same hour boundaries, so some wings, corridors and rooms are overloaded at certain times while other rooms sit empty. Students with free periods drift to the canteen and library in waves.

**Core question:** *Can we quantify congestion, movement load and idle capacity directly from the timetable, and can we test timetable changes before applying them?*

### Why this is a real use case
- The **timetable coordinator / HOD** needs to see overloaded slots, clashes and wasted rooms.
- **Administration** needs room-utilization numbers to justify space and cost.
- **Canteen / library staff** can plan staffing around predicted free-student waves.
- **Students and faculty** benefit from fewer long walks, fewer back-to-back cross-campus classes and fairer workload.

### Why it is not a simple prediction project
- It combines **graph modelling, scheduling analytics, unsupervised ML, anomaly detection and what-if simulation**.
- Its outputs are **exact computations on real data**, so they are defensible.
- It gives a decision tool (what-if / recommendations), not just a chart.

---

## 2. Objectives and research questions

| # | Objective |
|---|-----------|
| O1 | Clean and normalize the timetable into an auditable, hourly representation. |
| O2 | Build a **campus flow graph**: students moving between rooms/wings between consecutive slots. |
| O3 | Compute exact metrics: utilization, idle hours, peak congestion, movement burden, faculty load, clashes, student gaps. |
| O4 | Define a **Campus Congestion Score (CCS)** per hour and per wing. |
| O5 | Build a **what-if engine** to move a lecture/lab and measure the CCS change. |
| O6 | Apply ML: cluster rooms and time slots, detect anomalous days/slots, predict room demand for a new timetable. |
| O7 | Present everything in an interactive dashboard with a documented methodology. |

| RQ | Question |
|----|----------|
| RQ1 | Where and when is the campus most congested according to the timetable alone? |
| RQ2 | How much room capacity is idle, and is it concentrated by wing, floor or hour? |
| RQ3 | How much movement burden does the timetable impose (distance, back-to-back cross-wing classes)? |
| RQ4 | Do rooms and time slots form meaningful behavioural clusters? |
| RQ5 | Can a small set of schedule changes reduce peak congestion without creating clashes? |
| RQ6 | Can room demand for a new timetable be predicted from its structural features? |

---

## 3. Data

### 3.1 Source
- `data/raw/timetable.xlsx` (sheet previously used: `timetable_long`; about 256 rows, 25 rooms in the earlier run).
- Expected columns (verify and map in the loader):

| Field | Meaning |
|-------|---------|
| `division` | Class division, e.g. TY-N |
| `batch` | Lab batch, e.g. B1/B2/B3 (blank for full-division lectures) |
| `subject` | Subject name or code |
| `faculty` | Teacher (may be several) |
| `room` | Classroom / lab ID (may be missing) |
| `day` | Mon–Sat |
| `start_time`, `end_time` | Slot times |
| `type` | Lecture / Lab / Tutorial (derive if missing) |

### 3.2 Known data issues from the earlier run (carry over)
- Room `329` should be `1329` (adjacent-slot evidence).
- An extracted "Sunday" column should likely be Monday. This **must be verified against the original timetable**.
- Batch `B8` is probably an OCR artifact.
- About 42 rows have no room → keep as `UNASSIGNED` with a flag. Report this as a data-quality finding.
- About 21 rows flagged `needs_review`.

### 3.3 Assumptions (config, not data)
`config/assumptions.yaml`

```yaml
students_per_division: 66        # replace with real strength if available
students_per_lab_batch: 22
slot_length_minutes: 60
day_start: "08:00"
day_end: "18:00"
wing_map: { ... }                 # room prefix/floor → wing
walking_time_minutes: { same_room: 0, same_wing: 2, cross_wing: 6, cross_building: 10 }
room_capacity: { ... }            # per room, from admin if available
canteen_capacity: null            # optional
library_capacity: null            # optional
```

**All headcount-based metrics must display "assumption-based" when these values are defaults.** Provide a sensitivity analysis (see 7.6).

### 3.3.1 Deriving wings and floors
Room IDs like `1329` can be decoded: building/floor digit(s) + room number. Provide `wing_map` and `floor_of(room)` in `config`. Ask the team or admin for the real mapping. Until then, use the ID-prefix rule and label it as inferred.

---

## 4. System architecture

```
┌──────────────────────┐
│ timetable.xlsx (raw) │
└──────────┬───────────┘
           ▼
┌──────────────────────┐   cleaning_log.csv
│ 1. INGEST & CLEAN    │──────────────►  flags / audit
│ pandas + openpyxl    │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 2. STANDARD MODEL    │  clean_timetable.csv
│ events, rooms, wings │  rooms.csv, divisions.csv
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│ 3. HOURLY GRID       │  day × hour × room / division / faculty
│ occupancy matrix     │  (exact, no simulation)
└───────┬──────────┬───┘
        ▼          ▼
┌────────────┐  ┌──────────────────┐
│ 4. FLOW    │  │ 5. METRIC ENGINE │
│ GRAPH      │  │ utilization, gap,│
│ networkx   │  │ clash, load, CCS │
└─────┬──────┘  └────────┬─────────┘
      └────────┬─────────┘
               ▼
┌──────────────────────────────┐
│ 6. ML LAYER                  │
│ clustering • anomaly • demand│
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 7. WHAT-IF ENGINE            │
│ move/swap event → recompute  │
│ metrics → delta report       │
└──────────────┬───────────────┘
               ▼
┌──────────────────────────────┐
│ 8. DASHBOARD (Streamlit)     │
│ heatmaps • graph • scenarios │
└──────────────────────────────┘
```

### Data flow in one sentence
Raw timetable → cleaned events → an hourly occupancy grid → (a) a student-flow graph and (b) exact metrics → Congestion Score → ML insights and what-if simulation → dashboard and report.

---

## 5. Core data model

**Event table** (`events`): one row per scheduled session.

| column | description |
|--------|-------------|
| `event_id` | unique ID |
| `division`, `batch`, `subject`, `faculty_list`, `room`, `wing`, `floor` | identifiers |
| `day`, `start_hour`, `end_hour`, `duration_h` | timing |
| `type` | lecture/lab/tutorial |
| `headcount` | `students_per_division` or `students_per_lab_batch` (assumption) |
| `flags` | `unassigned_room`, `needs_review`, `out_of_window`, … |

**Hourly grid** (`grid`): index = (`day`, `hour`); one row per (day, hour, room) with `occupied`, `division`, `headcount`, `event_id`. Also a division-level and faculty-level grid.

**Flow table** (`flows`): one row per (day, from_hour → to_hour, from_room, to_room, students).

---

## 6. Module design (what to build)

```
campusflow/
├── config/
│   ├── assumptions.yaml
│   └── wing_map.yaml
├── data/
│   ├── raw/timetable.xlsx
│   └── processed/                # generated CSV/parquet
├── src/campusflow/
│   ├── ingest.py        # load Excel → raw DataFrame, schema mapping
│   ├── clean.py         # normalization, fixes, flags, cleaning_log
│   ├── model.py         # events, rooms, wings, grid builders
│   ├── flow.py          # student-flow graph + transition load
│   ├── metrics.py       # utilization, idle, gap, clash, load, CCS
│   ├── ml_cluster.py    # K-Means / DBSCAN on rooms and slots
│   ├── ml_anomaly.py    # Isolation Forest / z-score on day profiles
│   ├── ml_demand.py     # room-demand regression
│   ├── whatif.py        # scenario engine (move, swap, delta)
│   ├── optimize.py      # (optional) greedy / OR-Tools suggestions
│   └── viz.py           # plotting helpers
├── app/
│   ├── streamlit_app.py
│   └── pages/ (01_Overview, 02_Rooms, 03_Flow, 04_Gaps, 05_Faculty, 06_ML, 07_WhatIf, 08_Method)
├── tests/
├── notebooks/            # EDA and experiments
├── outputs/              # figures, reports, cleaning_log.csv
├── README.md
└── requirements.txt
```

---

## 7. Metrics (exact definitions)

Let `H` = set of hours in the teaching window, `R` = set of rooms, `D` = days.

### 7.1 Room utilization
```
utilization(r) = occupied_hours(r) / available_hours(r)
idle_room_hours(r) = available_hours(r) − occupied_hours(r)
```
Report by room, wing, floor and hour. A room-hour heatmap is the headline visual.

### 7.2 Seat utilization (optional, needs capacity)
```
seat_utilization(e) = headcount(e) / capacity(room(e))
```
Flag `over_capacity` (>1) and `under_used` (<0.4).

### 7.3 Peak-hour load
```
students_in_class(d,h) = Σ headcount of events active at (d,h)
peak_hour = argmax over (d,h)
```

### 7.4 Transition (movement) load
For each day and each consecutive slot pair (h → h+1), for every division/batch that has events in both slots (or leaves/enters campus rooms):
```
move(d,h) = [(division, from_room, to_room, headcount)]
transition_load(d,h, wingA→wingB) = Σ headcount for moves with from_wing=A, to_wing=B
```
This forms the **flow graph**: nodes = rooms (or wings), edge weight = students moving.

### 7.5 Back-to-back distance penalty
```
penalty(move) = headcount × walking_time(from_room, to_room)
BTB_penalty(d,h) = Σ penalty(move)
```
`walking_time` comes from `assumptions.yaml` (same wing / cross-wing / floor difference). Flag moves where `walking_time ≥ gap_available` (student cannot arrive on time).

### 7.6 Student gap / free-slot analysis
For each division × day, find hours with no class between first and last event:
```
free_students(d,h) = Σ headcount of divisions that are on campus that day but have no event at (d,h)
```
This is the **demand signal for canteen/library/common areas**: it is exact given the headcount assumption. Also report **gap length** (long gaps indicate poor timetabling) and **gap count per division**.
**Sensitivity analysis:** recompute with ±10% / ±20% headcount to show how conclusions change.

### 7.7 Faculty load and clashes
```
faculty_hours(f, d) = Σ event duration
max_consecutive(f, d) = longest run of back-to-back teaching hours
clash(f) = exists (d,h) with ≥2 events for the same faculty in different rooms
room_clash(r) = exists (d,h) with ≥2 events in the same room
division_clash(div) = exists (d,h) with ≥2 events for the same division (ignoring batch splits)
```
Report overload (e.g., >5 consecutive hours or >N hours/day) using thresholds in config.

### 7.8 Campus Congestion Score (CCS) — the headline contribution
A normalized composite, computed per (day, hour) and per (day, hour, wing):

```
CCS = w1·z(students_in_class)
    + w2·z(transition_load)
    + w3·z(BTB_penalty)
    + w4·z(free_students)        # pressure on shared areas
    + w5·z(room_density)         # occupied rooms / total rooms in wing
```
- `z()` = min-max or z-score normalization across the timetable.
- Default weights equal (0.2 each) and are configurable.
- Provide **weight sensitivity**: show that the top-5 congested slots are stable when the weights are perturbed. This is what makes the score defensible.
- Report CCS as 0–100 with bands (Low/Medium/High/Critical).

---

## 8. ML layer (applied where it genuinely fits)

### 8.1 Clustering rooms and slots (unsupervised)
- **Rooms:** features = utilization, peak-hour share, avg headcount, idle-hours, lab/lecture mix, number of distinct divisions. Algorithms: **K-Means** (choose k by silhouette and elbow), **DBSCAN** for outliers. Output: archetypes such as "heavily used lecture halls", "lab rooms with long idle blocks", "rarely used rooms".
- **Time slots:** features = students_in_class, transition_load, free_students, CCS. Output: slot archetypes such as "morning peak", "post-lunch lull", "transition spike".
- Visualize with PCA/t-SNE and a cluster-profile table.

### 8.2 Anomaly detection
- Build a vector per (division × day) or per day: hours of class, number of gaps, cross-wing moves, total walking penalty, max consecutive hours.
- Use **Isolation Forest** and a simple **z-score / IQR baseline**; compare both.
- Output: "unusual days/slots" such as a day with 3 cross-wing moves and 2 long gaps. Show each flagged item with a **reason** (which feature drove the score).

### 8.3 Room-demand prediction for a new timetable
- Target: `students_in_class` per (day, hour, wing) or `room_occupied` per (room, hour).
- Features: the structural features of the timetable (hour, day, number of divisions in the slot, number of labs, previous-hour load, wing).
- Models: Linear Regression / Random Forest / XGBoost; **grouped cross-validation by day** (leave-one-day-out). Do not use a random split.
- **Honest framing:** the target is derived from the timetable, so it can look near-perfect. Treat this as a "can structure alone explain demand" study, and compare with a naive baseline (same hour previous day). The main value is **the feature importance analysis** and **generalization to a modified timetable** (train on the original, test on what-if variants). Do not oversell it.

### 8.4 Optional: optimization
- A greedy local search or **OR-Tools CP-SAT** model that suggests event moves to reduce CCS subject to hard constraints (no room/faculty/division clash, room available, within the teaching window).
- Output: top-N suggested moves with predicted CCS delta.

---

## 9. What-if engine

**Input:** scenario(s), e.g. `move event E from (Tue 11:00, Room 1329) to (Tue 14:00, Room 1329)`, or swap two events, or change a room.

**Process:**
1. Copy the events table → apply the change.
2. **Validate hard constraints** (room/faculty/division clashes, room availability, teaching window). Reject and explain if violated.
3. Rebuild the grid, flows and metrics.
4. Compute delta tables.

**Output (delta report):**
- Peak CCS before/after; hours/wings that improved or got worse.
- Change in free_students for 12:00–14:00 (canteen pressure), transition load, BTB penalty.
- New clashes (should be 0) and any faculty overload introduced.
- A one-line verdict: "Peak CCS 78 → 64 (−18%); Wing C 11:00 improved; Wing A 14:00 worsened by 6 points."

Keep a **scenario log** (`outputs/scenarios.csv`) so results are reproducible.

---

## 10. Dashboard (Streamlit)

| Page | Content |
|------|---------|
| Overview | KPIs: rooms, events, avg utilization, peak CCS slot, clash count, data-quality score |
| Rooms | Room × hour heatmap, utilization ranking, idle-hours, cluster membership |
| Flow | Wing-to-wing flow (Sankey or network graph) with an hour/day slider |
| Gaps | Free-students per hour (canteen/library pressure curve), gap length per division |
| Faculty | Load, consecutive-hours and clash tables |
| ML | Cluster scatter + profiles, anomaly list with reasons, demand-model results |
| What-if | Pick an event → choose a new slot/room → see the delta report |
| Method | Definitions, formulas, assumptions, limitations, cleaning log |

Design rules: show an **"assumption-based"** badge wherever headcounts matter; allow downloading CSVs; no unexplained numbers.

---

## 11. Tech stack

| Layer | Tool |
|-------|------|
| Language | Python 3.10+ |
| Data | pandas, numpy, openpyxl, (pyarrow/parquet optional) |
| Config | PyYAML, pydantic (validation) |
| Graph | networkx (optionally pyvis for display) |
| ML | scikit-learn (K-Means, DBSCAN, Isolation Forest, PCA, RF), xgboost (optional) |
| Optimization (optional) | OR-Tools (CP-SAT) |
| Visualization | plotly (heatmaps, Sankey, scatter), matplotlib/seaborn (report figures) |
| App | Streamlit |
| Testing | pytest |
| Quality | ruff/black, pre-commit (optional) |
| Versioning | Git + GitHub; `requirements.txt` pinned |
| Reproducibility | one command to rebuild: `python -m campusflow.run_all` |

---

## 12. Build plan (phases for the agent)

| Phase | Deliverable | Done when |
|-------|-------------|-----------|
| 1. Ingest & clean | `clean_timetable.csv`, `cleaning_log.csv` | Row count preserved, every fix logged, tests pass |
| 2. Model & grid | `events`, `rooms`, hourly grids | Grid sums match raw event hours |
| 3. Core metrics | utilization, idle, gaps, clashes, faculty load | Hand-checked on 3 sample days |
| 4. Flow graph + CCS | `flows.csv`, CCS table, heatmaps | Weight-sensitivity check passes |
| 5. ML | clusters, anomalies, demand model | Silhouette/CV results reported with baselines |
| 6. What-if | scenario engine + constraint validation | Moving an event updates metrics, invalid moves rejected |
| 7. Dashboard | Streamlit app, all pages | Runs from a clean clone |
| 8. Report & slides | methodology, literature review, results | See Section 13 |

**Suggested timeline:** Phases 1–3 (first third), Phase 4 and 6 (middle), Phase 5 and 7 (last third), report throughout.

### Testing essentials
- Unit tests for the clash detector, gap finder and transition-load calculation using a tiny hand-made timetable.
- Invariant tests: total occupied hours in the grid equals total event hours; flow totals ≤ headcount; what-if with a no-op change gives zero delta.

---

## 13. Literature review plan (target 12–15 papers, in a comparison table)

Organize by theme; for each paper record **data, method, result, limitation, how CampusFlow differs**.

1. **University course timetabling (UCTP):** constraint programming, genetic algorithms, simulated annealing, ITC competitions (e.g., Socha/Knowles/Sampels; Burke et al.; Müller on UniTime).
2. **Classroom assignment and utilization:** space-utilization studies in higher education; IoT-based room-use prediction (e.g., Sutjarittham et al., 2019).
3. **Pedestrian / crowd movement on campuses:** flow modelling, peak-time walking congestion.
4. **Occupancy estimation and prediction:** systematic reviews (e.g., Caballero-Peña et al., 2024); Wi-Fi-based occupancy.
5. **Campus energy forecasting:** Chou & Nguyen (2024); LSTM-based campus energy (Faiq et al., 2023). Use as motivation for the future-work extension.
6. **ML methods used:** K-Means, DBSCAN, Isolation Forest (Liu et al.), XGBoost (Chen & Guestrin, 2016).
7. **Graph models for scheduling and mobility:** network analysis of student movement.

**Verify every reference (title, year, DOI) before citing; do not cite anything unchecked.**

**Stated research gap:** *Existing work either solves timetable generation or uses sensors to measure occupancy. Few studies use only the timetable to quantify campus-wide congestion and movement burden and test schedule changes before deployment.*

---

## 14. Evaluation and validation

- **Correctness:** hand-verification of metrics on sampled days; invariant tests.
- **Robustness:** headcount sensitivity (±20%), CCS weight sensitivity, ranking stability of top congested slots.
- **ML:** silhouette/Davies-Bouldin for clustering; anomaly agreement between Isolation Forest and the z-score baseline; leave-one-day-out CV with naive baselines for the demand model.
- **What-if:** show 3–5 scenarios with before/after tables; verify no hard-constraint violations.
- **Optional real-world check (strongly recommended):** 30–50 manual counts at the canteen/library across two days, correlated with the `free_students` curve. Even this small check turns an assumption into evidence.

---

## 15. Limitations (state them upfront)

- Headcounts are assumptions (66 per division, 22 per batch) unless real strengths are provided.
- The timetable shows **scheduled**, not actual, attendance or movement. Students may skip classes or take different routes.
- Walking times and wing mapping are assumed.
- Rows with missing rooms (~16%) reduce flow accuracy; results should be reported with and without them.
- One semester's timetable; no longitudinal validation.
- Demand prediction is structure-derived; it is not forecasting observed behaviour.

## 16. Future scope

- Add real signals (anonymized Wi-Fi association counts, canteen POS counts, meter readings) and calibrate the model.
- Walk-forward validation across semesters.
- Full timetable optimization with student-preference constraints.
- Energy-aware room allocation (consolidate classes to switch off idle wings).

---

## 17. Expected contributions (for the abstract)

1. A reproducible, auditable pipeline from a raw timetable to an hourly campus model.
2. A **Campus Congestion Score** that combines load, movement, distance and free-time pressure.
3. A **what-if engine** to evaluate schedule changes before rollout.
4. Unsupervised ML insights (room/slot archetypes, anomalous days) and an honest study of demand predictability.

---

## 18. Likely viva questions and short answers

| Question | Answer |
|----------|--------|
| Is any data synthetic? | No outcome data is simulated. Only headcounts and walking times are assumptions, kept in config and tested by sensitivity analysis. |
| What is your novelty? | Timetable-only congestion scoring plus a what-if engine, rather than sensor-based prediction or timetable generation. |
| Why ML at all? | For structure discovery (clusters, anomalies) where labels do not exist, and to test whether schedule structure explains demand. The core metrics are deterministic. |
| How do you validate without sensors? | Hand-checked metrics, invariants, sensitivity analysis, and a small manual-count check. |
| What if the timetable is wrong? | The cleaning log and flags make every correction visible and reversible. |
| Why this CCS formula? | Each term measures a distinct pressure (load, movement, distance, shared-area demand, room density); weights are configurable and tested for rank stability. |

---

## 19. Quick start for the agent

```bash
python -m venv .venv && source .venv/bin/activate
pip install pandas numpy openpyxl pyyaml pydantic networkx scikit-learn xgboost plotly matplotlib streamlit pytest
python -m campusflow.run_all        # ingest → clean → grid → metrics → CCS → ML → outputs
streamlit run app/streamlit_app.py
pytest -q
```

**First task for the agent:** open `data/raw/timetable.xlsx`, print the sheet names, columns, dtypes and 10 sample rows, then propose the exact column mapping to Section 3.1 before writing `ingest.py`.
