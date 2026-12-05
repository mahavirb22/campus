# Data dictionary

| name | meaning | formula/source | why it matters | assumption |
|---|---|---|---|---|
| students_in_class | Scheduled students in an hour | Sum event headcount | Measures timetable load | Yes |
| rooms_occupied | Distinct rooms occupied | Count room IDs in hourly grid | Measures room pressure | No |
| room_density | Fraction of known rooms occupied | rooms_occupied / rooms_total | Normalizes use across wings | No |
| free_students | Divisions on campus without class | Sum headcount for divisions without an active event | Proxy for shared-area pressure | Yes |
| transition_load_in | Students entering or continuing into a slot | Division movement to current slot | Measures transition pressure | Yes |
| cross_wing_moves | Students moving between wings | Count by consecutive-room wing change | Quantifies walking burden | Yes |
| btb_penalty | Back-to-back walking burden | Cross-wing moves × walking minutes | Penalizes difficult transitions | Yes |
| CCS | Campus Congestion Score | Equal-weight min-max blend of five pressure features, 0–100 | Headline schedule pressure metric | Partly |
| utilization | Room occupied fraction | Occupied room-hours / available room-hours | Identifies idle capacity | No |
| longest_gap | Largest gap in a division day | Hours without class between first and last class | Finds poor distribution | No |
| max_consecutive_hours | Longest teaching run | Consecutive hourly grid events | Faculty/division fatigue indicator | No |
| validation_status | Cleaning validation state | `valid`, `review`, or `invalid` | Separates source records needing inspection | No |
| occupied_room_hours | Distinct occupied room/day/hour bins | Monday–Saturday hourly grid | Room utilization numerator | No |
| residual | Synthetic forecast error | Predicted people minus synthetic observed people | Holdout error inspection | Synthetic |

Timetable model targets use only the cyclical time features `hour_sin`,
`hour_cos`, `day_sin`, and `day_cos`. The separate synthetic venue target is
`people_present`; its inputs are venue and calendar/time features, never the
target or crowd-level label.
