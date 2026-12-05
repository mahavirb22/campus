# CampusFlow Project Report

## 1. Summary

CampusFlow combines two distinct analyses:

1. **Timetable analytics:** clean and audit the extracted timetable; derive
   schedule-based room use, free periods, faculty assignments, transitions,
   congestion, and constrained what-if moves.
2. **Synthetic venue crowd forecasting:** generate hourly attendance-like
   records for the library and two canteens, compare regressors with a
   chronological holdout, and forecast future venue counts.

The timetable describes scheduled activity, not measured attendance. Venue
crowd data is simulated; it does not represent actual campus observations.

## 2. Source and processing

The source workbook is `data/raw/timetable.xlsx`, sheet `timetable_long`
(256 rows). The pipeline retains the source rows, normalizes/checks fields,
records a row-level audit, expands intervals into hourly bins, and regenerates
CSV analysis outputs. `python run_all.py` prints the data-quality summary,
model metrics and features, suggested moves, and the Thursday 10:00/11:00
events.

## 3. Data cleaning and validation

| Item | Count | Outcome |
|---|---:|---|
| Raw rows / clean rows | 256 / 256 | All event rows preserved |
| Rows removed | 0 | No timetable events removed |
| Exact duplicate rows flagged | 0 | No exact duplicates found |
| Source rows with no batch / course detail / room | 107 / 211 / 42 | Missing values preserved; course detail is not required for the schedule model |
| Missing-room values changed to `UNASSIGNED` | 42 | Retained; no room guessed |
| `329` changed to `1329` | 1 | Based on adjacent same-division/day evidence; verify with source |
| Distinct rows with changed values | 43 | 42 room placeholders and one room correction |
| Changed-value audit entries | 43 | Each entry is in `outputs/cleaning_log.csv` |
| Sunday rows needing source verification | 34 | Retained as Sunday |
| Lab rows missing a batch label | 10 | Retained and flagged; no batch inferred |
| Non-standard batch `B8` | 1 | Retained and flagged |
| Existing source review flags | 21 | Carried forward |
| Valid / review / invalid rows | 158 / 98 / 0 | 98 rows require review |

Validation categories overlap, so their counts do not sum to the unique review
row count. No exact duplicates were removed. The current workspace contains no
source PDF; consequently, it is not possible to confirm whether the 34 Sunday
labels should be Monday. The row-level details and generated counts are in
`outputs/cleaning_log.csv`, `outputs/cleaning_rule_counts.csv`,
`outputs/validation_issue_counts.csv`, and `outputs/data_quality_summary.csv`.
See also [the data change ledger](./CHANGELOG_DATA.md).

## 4. Data-derived analysis and assumptions

- The hourly grid includes each hour bin overlapped by a session interval.
- Room utilization uses the Monday–Saturday teaching week (60 possible
  room-hours per room); Sunday records do not inflate the denominator.
- Faculty identities separated by `/` are treated as individual co-teachers.
- Conflicts use half-open interval overlap, so a session ending at 10:00 does
  not conflict with one beginning at 10:00. Distinct simultaneous lab batches
  in the same division are allowed; room and individual-faculty clashes are
  still checked.
- 66 students per division and 22 per lab event are assumptions, not counts
  from attendance. Room capacity, room-to-wing mapping, and movement values
  are also assumptions.
- The Campus Congestion Score (CCS) is a five-component, equally weighted
  min-max composite scaled to 0–100. It is schedule pressure, not measured
  crowding.

## 5. EDA findings

The pipeline ranks Tuesday 12:00 highest in the current timetable (CCS 58.17;
198 assumed scheduled students; seven occupied rooms). The top five are
Tuesday 12:00, Wednesday 12:00, Friday 12:00, Friday 10:00, and Thursday
10:00. The interactive **Explore data** page charts the schedule by weekday,
hour, course code, and room utilization.

### Thursday 10:00 and 11:00

Each hour has five listed events, 198 assumed scheduled students, five
occupied rooms, and CCS 53.17. The source rows printed by the pipeline are:

| Hour | Row | Division | Course | Type / batch | Room | Faculty | Assumed students |
|---|---|---|---|---|---|---|---:|
| 10:00 | R0023 | CS-A | MM0705-DM | Theory | 401 | SSD | 66 |
| 10:00 | R0062 | CS-B | CS2305-DS-I | Lab / no batch | 1323-A | NRB/RAS | 22 |
| 10:00 | R0063 | CS-B | CS2302-LDAM | Lab / B2 | 1326 | VVK/SDS | 22 |
| 10:00 | R0064 | CS-B | CS2303-OOP | Lab / B3 | 1321-A | DSJ/SYD | 22 |
| 10:00 | R0239 | CS-F | CS2305-DS-I | Theory | 3825 | PPG | 66 |
| 11:00 | R0024 | CS-A | CS2303-OOP | Theory | 401 | AVD | 66 |
| 11:00 | R0065 | CS-B | CS2305-DS-I | Lab / no batch | 1323-A | NRB/RAS | 22 |
| 11:00 | R0066 | CS-B | CS2302-LDAM | Lab / B2 | 1326 | VVK/SDS | 22 |
| 11:00 | R0067 | CS-B | CS2303-OOP | Lab / B3 | 1321-A | DSJ/SYD | 22 |
| 11:00 | R0240 | CS-F | CS2303-OOP | Theory | 1325 | SNU | 66 |

The 22-student lab headcount is assumed, including the unlabelled-batch lab
rows, which remain flagged. The complete rows are in
`outputs/thursday_peak_events.csv`.

## 6. Timetable-derived model evaluation

The targets are `students_in_class` and `free_students`. Each target uses only
`hour_sin`, `hour_cos`, `day_sin`, and `day_cos`. The model excludes
`rooms_occupied`, `num_divisions_active`, `num_labs_active`, room density, and
target-derived lag features. These exclusions avoid using direct components
of the target as predictors. Results use leave-one-day-out evaluation across
the timetable's seven day groups. The same-hour-previous-day baseline has 60
evaluated slots because the Monday observations have no previous timetable
day; the other methods cover 70.

| Target | Model | MAE | MSE | RMSE | R² | Evaluated |
|---|---|---:|---:|---:|---:|---:|
| students_in_class | same_hour_mean | 80.98 | 9,709.58 | 98.54 | -0.181 | 70 |
| students_in_class | previous_hour | 52.17 | 7,578.06 | 87.05 | 0.078 | 70 |
| students_in_class | same_hour_previous_day | 96.43 | 15,705.80 | 125.32 | -1.018 | 60 |
| students_in_class | Ridge | 72.43 | 8,075.59 | 89.86 | 0.018 | 70 |
| students_in_class | RandomForest | 81.94 | 10,513.43 | 102.54 | -0.279 | 70 |
| students_in_class | GradientBoosting | 84.48 | 10,861.97 | 104.22 | -0.321 | 70 |
| free_students | same_hour_mean | 77.94 | 9,849.40 | 99.24 | -0.201 | 70 |
| free_students | previous_hour | 63.17 | 11,138.91 | 105.54 | -0.358 | 70 |
| free_students | same_hour_previous_day | 95.70 | 15,463.80 | 124.35 | -1.266 | 60 |
| free_students | Ridge | 77.30 | 9,739.88 | 98.69 | -0.187 | 70 |
| free_students | RandomForest | 85.76 | 10,943.34 | 104.61 | -0.334 | 70 |
| free_students | GradientBoosting | 88.24 | 11,222.23 | 105.94 | -0.368 | 70 |

The previous-hour baseline has lower MAE than every fitted model for
`students_in_class`. R² values at or below zero for most comparisons show
limited generalization from only seven timetable day groups. These are
schedule-derived tests, not predictions of real attendance.

## 7. Synthetic venue crowd model

The generator creates 52,560 rows: three venues × 730 dates × 24 hours.
Scheduled closed hours are set to zero by rule. The target is
`people_present`; it is excluded from the input features. Inputs are venue,
cyclical hour and weekday values, weekend/exam-period flags, and cyclical
year values. All predictions and metrics below are synthetic-only.

The latest evaluation uses one chronological 80/20 date split. It trained on
15,684 open venue-hours and tested on 3,924 open venue-hours dated 2026-07-12
through 2026-12-04.

| Model | MAE | MSE | RMSE | R² | Train | Test |
|---|---:|---:|---:|---:|---:|---:|
| Same venue/hour/weekday mean | 5.131 | 53.816 | 7.336 | 0.948 | 15,684 | 3,924 |
| Linear Regression | 10.843 | 196.717 | 14.026 | 0.809 | 15,684 | 3,924 |
| Decision Tree | 4.557 | 39.380 | 6.275 | 0.962 | 15,684 | 3,924 |
| Random Forest | 4.307 | 34.646 | 5.886 | 0.966 | 15,684 | 3,924 |

The Random Forest has the best aggregate score, while the historical baseline
slightly outperforms it for the Food Canteen. The dashboard compares all four
methods and shows the selected venue/date/hour prediction, validation
predictions, residuals, and feature importance. The next seven days of
forecasts are generated as 504 hourly rows. Synthetic capacities and
attendance patterns are assumptions; the reported scores are not real-campus
accuracy estimates.

## 8. What-if scenarios

The What-If page supports scenario history and displays the five best
same-room suggested moves. Each attempted move is saved, including rejected
ones. The validator rejects out-of-window moves and room, faculty, and
division conflicts; it permits distinct simultaneous lab batches. Suggestions
are hypothetical and do not modify the source timetable. The current top
suggestion moves R0028 to Monday 13:00 in room 1316-A, changing the weekly
peak CCS from 58.17 to 56.33 (-1.83). The next suggestions include other
Monday start times for R0028 and a move for R0029. Core tests cover constraint
rejection, persisted history, and fractional-hour duration preservation.

## 9. Dashboard pages and smoke test

The React dashboard includes Overview, Find a room, Timetable, Congestion,
Crowd forecast, Campus flow, Free periods, Faculty, Data & cleaning, Explore
data, Process data, Train & evaluate, What-if, and Methodology pages. The
React smoke test server-renders each page component with a dashboard data
fixture using `npm --prefix web run smoke`. Python tests also smoke-test the
legacy Streamlit pages.

## 10. Limitations

- The timetable contains scheduled events, not observed attendance.
- Sunday labels remain unverified because the original PDF is unavailable in
  this workspace.
- The data covers one timetable, so it is insufficient for claims about
  generalization to future semesters.
- Missing rooms and unresolved source flags reduce confidence in room and
  movement analysis.
- Synthetic venue estimates must be replaced with privacy-safe measured
  occupancy data before they are used for operational decisions.

## 11. Run the project

From the repository root:

```powershell
python run_all.py
python -m pytest
```

For the React dashboard, install web dependencies once in `web`, run the API
with `python -m uvicorn src.campusflow.api:app --host 127.0.0.1 --port 8000`,
and run `npm run dev` from `web`. The built dashboard is served by the API
after `npm run build`. The legacy interface remains available with
`streamlit run app/streamlit_app.py`.
