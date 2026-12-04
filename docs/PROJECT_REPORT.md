# CampusFlow: Project Report

## 1. Project summary
CampusFlow analyzes a real college timetable as a campus scheduling and movement problem. It cleans the Excel extraction, expands sessions into hourly occupancy, calculates room, flow and faculty metrics, and computes a 0–100 Campus Congestion Score. It also clusters rooms and time slots, detects anomalies, compares demand models and provides a constrained what-if engine. The dashboard presents facts, assumptions and model estimates separately. No canteen, library, attendance or electricity outcome data was generated.

## 2. Dataset and extraction
The source is `data/raw/timetable.xlsx`, sheet `timetable_long`. It contains 256 rows and 13 columns. The effective mapping is division, day, slot_start/slot_end, course_code→subject, batch, session_type→event type, room, and faculty_code. The workbook also includes a weekly grid, occupancy sheet, division metadata and QA-review sheet.

## 3. Data cleaning
The raw and clean tables both contain 256 rows. No timetable events were removed. The row-level audit is in `outputs/cleaning_log.csv`; `outputs/cleaning_rule_counts.csv` contains the rule-by-rule counts.

| Cleaning item | Count | Action |
|---|---:|---|
| Rows with no room | 42 | Room set to `UNASSIGNED`; no room guessed |
| Room `329` → `1329` | 1 | Corrected from adjacent same-division/day room evidence; needs human verification |
| Batch `B8` | 1 | Retained and flagged; not changed to another batch |
| Lab rows without batch labels | 10 | Retained and flagged; no batch inferred |
| Sunday-labelled rows | 34 | Retained as Sunday and flagged; the PDF is unavailable to verify the day |
| Exact duplicate rows removed | 0 | No exact duplicates found |
| Rows changed by cleaning | 43 | 42 missing-room markers plus the one room correction |
| Rows with source `needs_review` flag | 21 | Carried from the raw extraction; overlaps the Sunday/B8 flags |

The 34 Sunday rows and 27 other rows produce 61 unique flagged rows (23.8%). There are 195 trusted rows (76.2%). The 42 missing-room records are **rows without a room**, not missing rooms out of a room inventory. Categories overlap: some Sunday and missing-batch rows were already marked `needs_review` in the source.

| Measure | Raw | Clean |
|---|---:|---:|
| Rows | 256 | 256 |
| Rows with no room | 42 | 42 |
| Missing-room share | 16.4% | 16.4% |
| Trusted rows | — | 76.2% |
| Flagged rows | — | 23.8% |

## 4. Assumptions
- 66 students per division.
- 22 assumed students per lab event (including lab rows with a missing batch label, which remain flagged).
- Same-room walking 0 minutes, same-wing 2, cross-wing 6, cross-building 10.
- Wing/floor mappings are inferred from room IDs.
- Default room capacity is 66 only where no real capacity is available.
Every headcount-dependent output is labelled assumption-based.

## 5. Feature engineering
The hourly grid has one row for each occupied day/hour/room. Slot, room, division-day, faculty and flow tables are in `data/processed/`. The data dictionary defines every feature and its assumption dependency.

Rejected features: raw OCR course-detail text and `page` are not model features because they are extraction metadata, not student-demand structure.

## 6. EDA findings
Tuesday and Wednesday have high event counts, while Saturday is sparse. The busiest rooms are concentrated in the 13xx wing. 42 rows (16.4%) have no room. The top CCS slots are Tuesday 12:00, Friday 12:00, Wednesday 12:00, Friday 10:00 and Tuesday 11:00.

Thursday 10:00 and 11:00 each have five events and 198 assumption-based scheduled students: three CS-B lab events at 22 each, plus one CS-A theory and one CS-F event at 66 each. The CS2305-DS-I lab event has no batch label, so it uses the lab-batch headcount assumption and remains flagged. Both hours score 53.17 CCS: the same three lab groups continue in the same five rooms with matching scheduled load.

## 7. Metrics and CCS
CCS uses five equal 20% weights: scheduled students, transition load, back-to-back penalty, free students and room density. Every term is min-max normalized across timetable slots and multiplied to 0–100. A three-slot hand example can be repeated from `outputs/top_congested_slots.csv`; numbers in that file come directly from the pipeline.

Headcount sensitivity at ±10% and ±20% is saved in `outputs/headcount_sensitivity.csv`. This is a ranking stability check, not an observed-demand forecast.

## 8. Models
Targets are timetable-derived and were evaluated with leave-one-day-out cross-validation. The only model features for each target are `hour_sin`, `hour_cos`, `day_sin` and `day_cos`. These encode time and do not directly compose either target. Counts such as `num_divisions_active`, `num_labs_active`, `rooms_occupied`, `room_density`, and previous-hour target load were excluded from the models to avoid target leakage.

Baselines are calculated using out-of-fold training means or prior scheduled values. The previous-hour baseline uses 0 at the first teaching hour (08:00). The same-hour-previous-day baseline only covers Tuesday through Sunday because Monday has no preceding day in this timetable week. Its coverage is 60 rows; other methods cover all 70 day/hour rows.

| Target | Model | MAE | RMSE | R² | Rows |
|---|---|---:|---:|---:|---:|
| students_in_class | same_hour_mean | 80.98 | 98.54 | -0.1809 | 70 |
| students_in_class | previous_hour | 52.17 | 87.05 | 0.0783 | 70 |
| students_in_class | same_hour_previous_day | 96.43 | 125.32 | -1.0179 | 60 |
| students_in_class | Ridge | 72.43 | 89.86 | 0.0178 | 70 |
| students_in_class | RandomForest | 81.94 | 102.54 | -0.2787 | 70 |
| students_in_class | GradientBoosting | 84.48 | 104.22 | -0.3211 | 70 |
| free_students | same_hour_mean | 77.94 | 99.24 | -0.2005 | 70 |
| free_students | previous_hour | 63.17 | 105.54 | -0.3577 | 70 |
| free_students | same_hour_previous_day | 95.70 | 124.35 | -1.2660 | 60 |
| free_students | Ridge | 77.30 | 98.69 | -0.1872 | 70 |
| free_students | RandomForest | 85.76 | 104.61 | -0.3338 | 70 |
| free_students | GradientBoosting | 88.24 | 105.94 | -0.3678 | 70 |

No fitted model beats the previous-hour baseline for `students_in_class`; these small-data results do not support claiming a useful predictive model. They do not validate real attendance or canteen/library usage.

## 9. What-if engine
The engine copies an event, applies a day/hour/room move and rejects room, faculty or division clashes and teaching-window violations. Scenario attempts, including rejected moves, are recorded in `outputs/scenarios.csv`. The dashboard includes scenario history and a greedy helper that screens moves from top-CCS slots into free same-room slots, then recomputes exact CCS for the leading candidates.

On the current timetable, the best screened move is event R0028 (Second Year CS-A, CS2305-DS-I, batch B1) from Tuesday 12:00 to Monday 13:00 in room 1316-A. The recomputed weekly peak CCS changes from 58.17 to 58.00 (-0.17); the suggestion is hypothetical and is not applied to the clean timetable.

## 10. Dashboard guide
Overview, cleaning, rooms, flow, free time, faculty, timetable explorer, ML, predict, what-if and methodology pages are available in Streamlit. Assumption-based figures are clearly captioned and tables support CSV download.

## 11. Limitations
The timetable is scheduled, not observed. Headcounts, capacities, wings and walking times are assumptions. Missing rooms reduce movement accuracy. Sunday labels need original-PDF verification. One semester is not enough for longitudinal generalization.

## 12. How to run
`pip install -r requirements.txt`

`python run_all.py`

`streamlit run app/streamlit_app.py`

## 13. Viva cheat-sheet
1. Did you create synthetic outcome data? No. Only documented assumptions are used.
2. What is CCS? A normalized combination of load, movement, distance, free-student pressure and room density.
3. Why not use random train-test splits? Schedule days are grouped to reduce leakage.
4. Why can the model look strong? The target is directly derived from timetable structure.
5. What does free_students mean? Scheduled divisions with no class in an hour, using assumed headcount.
6. What happens to missing rooms? They remain `UNASSIGNED` and are flagged.
7. Why is Sunday flagged? The workbook uses Sunday but its PDF-day alignment is not independently verified.
8. What is the model conclusion? No fitted model beats the previous-hour baseline; Ridge is best among the fitted students-in-class models by MAE.
9. What does the what-if validate? Room, faculty and division clashes plus window constraints.
10. What would improve real-world accuracy? Actual strengths, room capacities, walking routes and anonymized occupancy counts.
