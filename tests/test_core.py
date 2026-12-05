import pandas as pd
import pytest
from src.campusflow.metrics import clash_tables, division_day_features, faculty_features
from src.campusflow.ml import train_demand
from src.campusflow.model import build_flows, build_hourly_grid, build_slot_features
from src.campusflow.clean import clean_timetable
from src.campusflow.whatif import append_scenario, apply_move, scenario_report
from streamlit.testing.v1 import AppTest


def tiny_events():
    return pd.DataFrame([
        {"row_id": "R1", "division": "A", "day": "Monday", "start_hour": 8,
         "end_hour": 10, "duration_h": 2, "room": "1321-A", "wing": "Wing-A",
         "faculty": "F1", "headcount": 66, "batch": None, "event_type": "lecture",
         "subject": "S1", "slot_start": "08:00", "slot_end": "10:00"},
        {"row_id": "R2", "division": "B", "day": "Monday", "start_hour": 9,
         "end_hour": 10, "duration_h": 1, "room": "1324", "wing": "Wing-A",
         "faculty": "F2", "headcount": 66, "batch": None, "event_type": "lecture",
         "subject": "S2", "slot_start": "09:00", "slot_end": "10:00"},
    ])


def test_hourly_grid_sum_matches_event_hours():
    events = tiny_events()
    grid = build_hourly_grid(events)
    assert len(grid) == 3


def test_hourly_grid_includes_each_partially_overlapped_hour():
    events = tiny_events()
    events["start_hour"] = events["start_hour"].astype(float)
    events["end_hour"] = events["end_hour"].astype(float)
    events.loc[0, ["start_hour", "end_hour"]] = [8.5, 9.5]
    grid = build_hourly_grid(events)
    assert set(grid.loc[grid["event_id"] == "R1", "hour"]) == {8, 9}


def test_unassigned_room_does_not_count_as_occupied_or_create_flow():
    events = tiny_events()
    events.loc[0, ["end_hour", "duration_h", "room", "wing"]] = [
        9, 1, "UNASSIGNED", "UNASSIGNED"
    ]
    events.loc[1, ["start_hour", "end_hour", "duration_h", "division"]] = [
        9, 10, 1, "A"
    ]
    grid = build_hourly_grid(events)
    slots = build_slot_features(events, grid)
    monday_8 = slots.query("day == 'Monday' and hour == 8 and wing == 'ALL'").iloc[0]
    assert monday_8["rooms_occupied"] == 0
    assert monday_8["room_density"] == 0
    assert build_flows(events, grid).empty


def test_gap_finder():
    events = tiny_events()
    grid = build_hourly_grid(events)
    features = division_day_features(events, grid, pd.DataFrame())
    assert "num_gaps" in features.columns


def test_interval_conflicts_are_pairwise_and_split_co_taught_faculty():
    events = tiny_events()
    events.loc[1, ["room", "faculty", "division"]] = ["1321-A", "F1/F3", "A"]
    rooms, faculty, divisions = clash_tables(events)
    assert len(rooms) == 1
    assert faculty["faculty"].tolist() == ["F1"]
    assert len(divisions) == 1
    assert rooms.loc[0, "start_hour"] == 9
    assert rooms.loc[0, "end_hour"] == 10


def test_touching_intervals_are_not_conflicts():
    events = tiny_events()
    events.loc[1, ["start_hour", "end_hour"]] = [10, 11]
    room_clashes, faculty_clashes, division_clashes = clash_tables(events)
    assert room_clashes.empty
    assert faculty_clashes.empty
    assert division_clashes.empty


def test_distinct_lab_batches_of_one_division_are_not_a_clash():
    events = tiny_events()
    events.loc[1, ["division", "event_type", "batch"]] = ["A", "lab", "B2"]
    events.loc[0, ["event_type", "batch"]] = ["lab", "B1"]
    _, _, division_clashes = clash_tables(events)
    assert division_clashes.empty


def test_faculty_features_split_co_teachers_and_count_overlaps():
    events = tiny_events()
    events.loc[1, "faculty"] = "F1/F3"
    result = faculty_features(events)
    f1 = result[result["faculty"] == "F1"].iloc[0]
    assert f1["hours_per_day"] == 3
    assert f1["clash_flags"] == 1


def test_timetable_baselines_report_non_placeholder_error_metrics(tmp_path, monkeypatch):
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    rows = []
    for day_index, day in enumerate(days):
        for hour in range(8, 18):
            students = day_index * 7 + hour * 3 + (day_index * hour % 13)
            rows.append({
                "day": day,
                "hour": hour,
                "wing": "ALL",
                "students_in_class": students,
                "free_students": 500 - students,
            })
    (tmp_path / "outputs").mkdir()
    monkeypatch.chdir(tmp_path)
    results, _, _ = train_demand(pd.DataFrame(rows))
    for target in ("students_in_class", "free_students"):
        target_rows = results[results["target"] == target]
        baselines = target_rows[target_rows["model"].isin([
            "same_hour_mean", "previous_hour", "same_hour_previous_day",
        ])]
        assert len(baselines) == 3
        assert baselines["RMSE"].gt(0).all()
        assert baselines["MSE"].gt(0).all()
        assert not baselines["R2"].eq(0).all()
        assert (baselines["RMSE"] ** 2).sub(baselines["MSE"]).abs().lt(1e-8).all()


def test_room_faculty_and_division_clash_rule():
    events = tiny_events()
    moved, error = apply_move(events, "R1", "Monday", 9, "1324")
    assert error == "Move rejected: room clash."


def test_no_op_whatif_zero_delta():
    events = tiny_events()
    moved, error = apply_move(events, "R1", "Monday", 8, "1321-A")
    assert error == ""
    assert moved.equals(events)


def test_whatif_preserves_fractional_session_duration():
    events = tiny_events()
    events["duration_h"] = events["duration_h"].astype(float)
    events["end_hour"] = events["end_hour"].astype(float)
    events.loc[0, "duration_h"] = 1.5
    events.loc[0, "end_hour"] = 9.5
    moved, error = apply_move(events, "R1", "Monday", 10, "1325")
    assert error == ""
    assert moved.loc[0, "end_hour"] == 11.5
    assert moved.loc[0, "slot_end"] == "11:30"


def test_faculty_clash_uses_individual_faculty_names():
    events = tiny_events()
    events.loc[1, "faculty"] = "F1/F3"
    moved, error = apply_move(events, "R1", "Monday", 9, "1325")
    assert moved is None
    assert error == "Move rejected: faculty clash."


def test_whatif_rejects_division_overlap_but_allows_distinct_lab_batches():
    events = tiny_events()
    events.loc[1, ["division", "room"]] = ["A", "1325"]
    moved, error = apply_move(events, "R1", "Monday", 9, "1326")
    assert moved is None
    assert error == "Move rejected: division clash."

    events.loc[0, ["event_type", "batch"]] = ["lab", "B1"]
    events.loc[1, ["event_type", "batch"]] = ["lab", "B2"]
    moved, error = apply_move(events, "R1", "Monday", 9, "1326")
    assert error == ""
    assert moved is not None


def test_329_correction_requires_adjacent_same_day_evidence():
    rows = []
    for start, end, room in [("12:00", "13:00", "329"),
                             ("13:00", "14:00", "1329")]:
        rows.append({
            "division": "Second Year CS-A", "day": "Tuesday",
            "slot_start": start, "slot_end": end, "course_code": "CS2304-DBMS",
            "batch": "B1", "course_detail": None, "session_type": "Lab",
            "room": room, "faculty_code": "F1", "time_inferred": False,
            "needs_review": False, "page": 1,
        })
    clean, log = clean_timetable(pd.DataFrame(rows))
    assert clean.loc[0, "room"] == "1329"
    assert "ocr_room_correction" in set(log["rule"])

    rows[1]["slot_start"], rows[1]["slot_end"] = "15:00", "16:00"
    clean, log = clean_timetable(pd.DataFrame(rows))
    assert clean.loc[0, "room"] == "329"
    assert "ocr_room_correction" not in set(log["rule"])


def test_lab_without_batch_is_flagged_but_retained():
    raw = pd.DataFrame([{
        "division": "Second Year CS-A", "day": "Thursday",
        "slot_start": "10:00", "slot_end": "11:00",
        "course_code": "CS2305-DS-I", "batch": None,
        "course_detail": None, "session_type": "Lab", "room": "1323-A",
        "faculty_code": "F1", "time_inferred": False,
        "needs_review": False, "page": 1,
    }])
    clean, log = clean_timetable(raw)
    assert len(clean) == 1
    assert clean.loc[0, "needs_review"]
    assert clean.loc[0, "headcount"] == 22
    assert "missing_batch" in set(log["rule"])


def test_cleaning_retains_duplicates_and_supports_duplicate_source_indexes():
    row = {
        "division": "Second Year CS-A", "day": "Monday",
        "slot_start": "10:00", "slot_end": "11:00",
        "course_code": "CS2305", "batch": None, "course_detail": None,
        "session_type": "Theory", "room": "1323-A", "faculty_code": "F1",
        "needs_review": False,
    }
    clean, log = clean_timetable(pd.DataFrame([row, row], index=[8, 8]))
    assert clean["row_id"].tolist() == ["R0001", "R0002"]
    assert clean["validation_status"].eq("review").all()
    assert log["rule"].eq("exact_duplicate").sum() == 2


@pytest.mark.parametrize("start,end", [
    ("8:00", "09:00"),
    ("10:00", "10:00"),
    ("11:00", "10:00"),
])
def test_cleaning_flags_malformed_and_nonpositive_intervals(start, end):
    raw = pd.DataFrame([{
        "division": "Second Year CS-A", "day": "Monday",
        "slot_start": start, "slot_end": end, "course_code": "CS2305",
        "batch": None, "course_detail": None, "session_type": "Theory",
        "room": "1323-A", "faculty_code": "F1", "needs_review": False,
    }])
    clean, _ = clean_timetable(raw)
    assert clean.loc[0, "validation_status"] == "invalid"
    assert "invalid_time_interval" in clean.loc[0, "validation_issues"]


def test_invalid_whatif_is_reported_and_recorded(tmp_path):
    events = tiny_events()
    result = scenario_report(events, "R1", "Monday", 9, "1324")
    assert result == {"valid": False, "reason": "Move rejected: room clash."}
    path = tmp_path / "scenarios.csv"
    append_scenario("R1", "Monday", 9, "1324", result, str(path))
    history = pd.read_csv(path)
    assert len(history) == 1
    assert not history.loc[0, "valid"]


@pytest.mark.parametrize("page", [
    "Overview", "Data & Cleaning", "Rooms", "Flow", "Free Time",
    "Faculty", "Timetable Explorer", "ML Insights", "Predict",
    "What-If Simulator", "Methodology",
])
def test_dashboard_page_smoke(page):
    app = AppTest.from_file("app/streamlit_app.py", default_timeout=30).run()
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
