# Dataset understanding

The project goal is to turn the real college timetable into an auditable hourly campus-flow model. The raw workbook contains 256 event rows in `timetable_long`, with six divisions and 25 named rooms plus missing rooms.

The loader maps `course_code` to subject, `faculty_code` to faculty, `session_type` to event type, `room` to room, `slot_start/slot_end` to time, and `batch` to lab batch. The planned hourly grid expands every session into one row per occupied hour.
