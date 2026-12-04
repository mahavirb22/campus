# EDA findings

- The timetable has 256 events across six divisions, with Tuesday and Wednesday carrying the highest event counts.
- 42 rows (16.4%) have no room; they are retained as `UNASSIGNED` and excluded from room/flow calculations.
- `Sunday` contains 34 rows and remains an extraction ambiguity requiring human verification.
- The common rooms are 1321-A, 1316-D and 1316-A; room 329 occurs once and was corrected to 1329 because of adjacent 1329 evidence.
- B8 occurs once and is flagged as impossible because known batches are B1-B3.
- Thursday 10:00 and 11:00 are among the highest CCS slots in the default equal-weight model.
