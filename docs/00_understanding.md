# Dataset and architecture

The project has two separate data paths that meet only in the dashboard:

```text
Timetable workbook → validation/cleaning → hourly schedule features
                   → room, flow, congestion, faculty and what-if analysis ┐
                                                                          ├→ React dashboard
Synthetic venue generator → calendar features → chronological model tests ┘
                           → future venue forecasts
```

The timetable path describes scheduled events. The venue path is an explicitly
synthetic demonstration for the Library, Food Canteen and Fruit Canteen; its
attendance-like target is not measured campus data. The two datasets are not
joined.

The raw workbook contains 256 event rows in `timetable_long`, with six
divisions and 25 named rooms, plus rows without room assignments. The loader
maps `course_code` to subject, `faculty_code` to faculty, `session_type` to
event type, `room` to room, `slot_start/slot_end` to time, and `batch` to lab
batch. The pipeline expands each session into every hourly bin it overlaps
and records cleaning changes and validation issues without deleting source
events.
