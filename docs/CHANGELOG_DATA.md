# Data change ledger

| Rule | Count | Result |
|---|---:|---|
| Raw timetable_long rows | 256 | 256 |
| Clean event rows | 256 | 256 |
| Missing-room rows | 42 | `UNASSIGNED`, kept |
| `329` → `1329` | 1 | Corrected; human verification recommended |
| Invalid/unknown batch (`B8`) | 1 | Kept and flagged |
| Lab rows without batch labels | 10 | Kept and flagged; no batch inferred |
| Sunday-labelled rows | 34 | Kept as Sunday; PDF verification pending |
| Exact duplicate rows removed | 0 | No removals |
| Distinct rows with actual value changes | 43 | 42 room placeholders and one room correction |
| Rows flagged after cleaning | 61 | 27 non-Sunday and 34 Sunday rows |

The 21 raw `needs_review` flags are retained. The final 61 flagged rows include overlap with the original flags, Sunday review flags, and missing-batch flags; rule counts are not additive where flags overlap. Row-level details are in `outputs/cleaning_log.csv`, and rule-level counts are regenerated in `outputs/cleaning_rule_counts.csv`.
