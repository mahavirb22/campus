import pandas as pd
import pytest
from src.campusflow.metrics import division_day_features
from src.campusflow.model import build_hourly_grid
from src.campusflow.clean import clean_timetable
from src.campusflow.whatif import append_scenario, apply_move, scenario_report
from streamlit.testing.v1 import AppTest


def tiny_events():
    return pd.DataFrame([
        {"row_id": "R1", "division": "A", "day": "Monday", "start_hour": 8,
         "end_hour": 10, "duration_h": 2, "room": "1321-A", "wing": "Wing-A",
         "faculty": "F1", "headcount": 66, "batch": None, "event_type": "lecture",
         "subject": "S1"},
        {"row_id": "R2", "division": "B", "day": "Monday", "start_hour": 9,
         "end_hour": 10, "duration_h": 1, "room": "1324", "wing": "Wing-A",
         "faculty": "F2", "headcount": 66, "batch": None, "event_type": "lecture",
         "subject": "S2"},
    ])


def test_hourly_grid_sum_matches_event_hours():
    events = tiny_events()
    grid = build_hourly_grid(events)
    assert len(grid) == 3


def test_gap_finder():
    events = tiny_events()
    grid = build_hourly_grid(events)
    features = division_day_features(events, grid, pd.DataFrame())
    assert "num_gaps" in features.columns


def test_room_faculty_and_division_clash_rule():
    events = tiny_events()
    moved, error = apply_move(events, "R1", "Monday", 9, "1324")
    assert error == "Move rejected: room clash."


def test_no_op_whatif_zero_delta():
    events = tiny_events()
    moved, error = apply_move(events, "R1", "Monday", 8, "1321-A")
    assert error == ""
    assert moved.equals(events)


def test_faculty_clash_uses_individual_faculty_names():
    events = tiny_events()
    events.loc[1, "faculty"] = "F1/F3"
    moved, error = apply_move(events, "R1", "Monday", 9, "1325")
    assert moved is None
    assert error == "Move rejected: faculty clash."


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
