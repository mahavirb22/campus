# EDA findings

- The source has 256 schedule rows across six divisions. Explore daily and
  hourly distributions in the React dashboard's **Explore data** page.
- 42 rows (16.4%) have no room. They are retained as `UNASSIGNED`; room
  utilization counts named rooms only, while room availability cannot infer an
  unlisted assignment.
- `Sunday` contains 34 rows and remains an extraction ambiguity requiring
  human verification. No source PDF is present in the workspace.
- The room value `329` occurs once and was normalized to `1329` based on
  adjacent same-division/day room evidence; review the source before treating
  that correction as authoritative.
- `B8` occurs once and is flagged because the known batch labels are B1–B3.
- Thursday 10:00 and 11:00 each have five events, 198 assumed scheduled
  students, and CCS 53.17. See the complete event list in
  `outputs/thursday_peak_events.csv` and the report.
- Regenerated counts and model scores are documented in
  `docs/PROJECT_REPORT.md`; machine-readable quality counts are in
  `outputs/data_quality_summary.csv` and `outputs/validation_issue_counts.csv`.
