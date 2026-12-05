from datetime import datetime
import math
import os
import uuid

import pandas as pd

ALLOWED_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]


def _faculty_set(value):
    if pd.isna(value):
        return set()
    return {name.strip() for name in str(value).split("/") if name.strip()}


def _duration_hours(event):
    duration = event.get("duration_h")
    if pd.isna(duration) or float(duration) <= 0:
        return 1.0
    return float(duration)


def _format_time(hour):
    minutes = round(float(hour) * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def validate_move(events, event_id, new_day, new_hour, new_room):
    if not event_id:
        return "Move rejected: event ID is required."
    candidate = events[events["row_id"] == event_id]
    if candidate.empty:
        return "Move rejected: event not found."
    if new_day not in ALLOWED_DAYS:
        return "Move rejected: day must be Mon-Sat."
    try:
        new_hour = int(new_hour)
    except (TypeError, ValueError):
        return "Move rejected: hour must be an integer."
    if not 8 <= new_hour < 18:
        return "Move rejected: hour is outside the teaching window."
    event = candidate.iloc[0]
    duration = _duration_hours(event)
    new_end = new_hour + duration
    if new_end > 18:
        return "Move rejected: session extends outside the teaching window."
    new_room = str(new_room).strip().upper()
    if not new_room or new_room == "UNASSIGNED":
        return "Move rejected: choose an assigned room."

    others = events[(events["row_id"] != event_id) &
                    (events["day"] == new_day) &
                    (events["start_hour"] < new_end) &
                    (events["end_hour"] > new_hour)]
    for _, other in others.iterrows():
        if str(other["room"]).strip().upper() == new_room:
            return "Move rejected: room clash."
        if _faculty_set(event["faculty"]) & _faculty_set(other["faculty"]):
            return "Move rejected: faculty clash."
        if event["division"] == other["division"]:
            event_batch = event["batch"]
            other_batch = other["batch"]
            separate_lab_batches = (
                event["event_type"] == "lab"
                and other["event_type"] == "lab"
                and pd.notna(event_batch)
                and pd.notna(other_batch)
                and str(event_batch) != str(other_batch)
            )
            if not separate_lab_batches:
                return "Move rejected: division clash."
    return ""


def apply_move(events, event_id, new_day, new_hour, new_room):
    error = validate_move(events, event_id, new_day, new_hour, new_room)
    if error:
        return None, error
    moved = events.copy()
    row_index = moved.index[moved["row_id"] == event_id][0]
    old_room = str(moved.at[row_index, "room"]).strip().upper()
    room = str(new_room).strip().upper()
    duration = _duration_hours(moved.loc[row_index])
    moved.at[row_index, "day"] = new_day
    moved.at[row_index, "start_hour"] = int(new_hour)
    moved.at[row_index, "end_hour"] = int(new_hour) + duration
    if "slot_start" in moved.columns:
        moved.at[row_index, "slot_start"] = _format_time(new_hour)
    if "slot_end" in moved.columns:
        moved.at[row_index, "slot_end"] = _format_time(int(new_hour) + duration)
    moved.at[row_index, "room"] = room
    if room != old_room:
        room_wings = events.drop_duplicates("room").set_index("room")["wing"].to_dict()
        moved.at[row_index, "wing"] = room_wings.get(room, "Wing-Unknown")
    return moved, ""


def _ccs_by_slot(events):
    days = ["Monday", "Tuesday", "Wednesday", "Thursday",
            "Friday", "Saturday", "Sunday"]
    hours = range(8, 18)
    records = events.to_dict("records")
    known_rooms = {str(row["room"]) for row in records
                   if str(row["room"]) != "UNASSIGNED"}
    all_divisions = {row["division"] for row in records}
    on_campus = {
        day: {row["division"] for row in records
              if row["day"] == day and pd.notna(row["start_hour"])
              and pd.notna(row["end_hour"]) and row["end_hour"] > row["start_hour"]}
        for day in days
    }
    active_by_slot = {}
    raw = []
    for day in days:
        for hour in hours:
            active = [row for row in records if row["day"] == day and
                      pd.notna(row["start_hour"]) and pd.notna(row["end_hour"]) and
                      float(row["start_hour"]) < hour + 1
                      and float(row["end_hour"]) > hour]
            active_by_slot[(day, hour)] = active
            previous = active_by_slot.get((day, hour - 1), [])
            active_by_division = {}
            previous_by_division = {}
            for row in active:
                active_by_division.setdefault(row["division"], []).append(row)
            for row in previous:
                previous_by_division.setdefault(row["division"], []).append(row)
            cross_wing = 0
            transition_load = 0
            for division, current_rows in active_by_division.items():
                previous_rows = previous_by_division.get(division)
                if previous_rows:
                    transition_load += sum(int(row["headcount"]) for row in current_rows)
                    if current_rows[0]["wing"] != previous_rows[0]["wing"]:
                        cross_wing += sum(int(row["headcount"]) for row in current_rows)
            occupied_rooms = {
                str(row["room"]) for row in active
                if str(row["room"]).strip().upper() != "UNASSIGNED"
            }
            raw.append({
                "day": day,
                "hour": hour,
                "students_in_class": sum(int(row["headcount"]) for row in active),
                "transition_load_in": transition_load,
                "btb_penalty": cross_wing * 6,
                "free_students": 66 * len(on_campus[day] -
                                           set(active_by_division)),
                "room_density": (len(occupied_rooms) / len(known_rooms)
                                 if known_rooms else 0.0),
            })
    scores = pd.DataFrame(raw)
    components = ["students_in_class", "transition_load_in", "btb_penalty",
                  "free_students", "room_density"]
    score = 0
    for column in components:
        values = scores[column]
        spread = values.max() - values.min()
        score = score + ((values - values.min()) / spread if spread else 0)
    scores["CCS"] = score * 20
    return scores[["day", "hour", "CCS"]]


def _peak_ccs(events):
    return float(_ccs_by_slot(events)["CCS"].max())


def scenario_report(events, event_id, new_day, new_hour, new_room):
    moved, error = apply_move(events, event_id, new_day, new_hour, new_room)
    if error:
        return {"valid": False, "reason": error}
    before_peak = _peak_ccs(events)
    after_peak = _peak_ccs(moved)
    delta = after_peak - before_peak
    if delta < 0:
        verdict = f"Peak CCS improved from {before_peak:.2f} to {after_peak:.2f}."
    elif delta > 0:
        verdict = f"Peak CCS worsened from {before_peak:.2f} to {after_peak:.2f}."
    else:
        verdict = "No peak CCS change."
    return {
        "valid": True,
        "reason": "Hard constraints passed.",
        "before_peak_ccs": before_peak,
        "after_peak_ccs": after_peak,
        "delta_peak_ccs": delta,
        "verdict": verdict,
    }


def append_scenario(event_id, new_day, new_hour, new_room, result,
                    path="outputs/scenarios.csv"):
    record = {
        "scenario_id": str(uuid.uuid4()),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "event_id": event_id,
        "new_day": new_day,
        "new_hour": int(new_hour),
        "new_room": new_room,
        "valid": result["valid"],
        "reason": result["reason"],
        "before_peak_ccs": result.get("before_peak_ccs"),
        "after_peak_ccs": result.get("after_peak_ccs"),
        "delta_peak_ccs": result.get("delta_peak_ccs"),
        "verdict": result.get("verdict", ""),
    }
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if os.path.exists(path):
        history = pd.read_csv(path)
        if list(history.columns) != list(record):
            history = history.reindex(columns=list(record))
            history.to_csv(path, index=False)
    pd.DataFrame([record]).to_csv(
        path, mode="a", header=not os.path.exists(path), index=False)
    return record


def suggest_moves(events, top_n=5, exact_candidates=40):
    """Search free same-room slots, then exactly score the best CCS candidates."""
    overall = _ccs_by_slot(events)
    current_ccs = {(r.day, int(r.hour)): float(r.CCS)
                   for r in overall.itertuples()}
    peak_slots = set(overall.nlargest(5, "CCS")[["day", "hour"]]
                     .itertuples(index=False, name=None))
    sources = []
    for _, event in events.iterrows():
        if (pd.isna(event["start_hour"]) or pd.isna(event["end_hour"])
                or float(event["end_hour"]) <= float(event["start_hour"])):
            continue
        start = float(event["start_hour"])
        end = float(event["end_hour"])
        if any((event["day"], hour) in peak_slots
               for hour in range(math.floor(start), math.ceil(end))):
            sources.append(event)

    candidates = []
    for event in sources:
        room = str(event["room"]).strip().upper()
        if room == "UNASSIGNED":
            continue
        duration = _duration_hours(event)
        origin = current_ccs.get((event["day"], int(event["start_hour"])), 0.0)
        for day in ALLOWED_DAYS:
            last_start = math.floor(18 - duration)
            for hour in range(8, last_start + 1):
                if day == event["day"] and hour == int(event["start_hour"]):
                    continue
                reason = validate_move(events, event["row_id"], day, hour, room)
                if reason:
                    continue
                destination = current_ccs.get((day, hour), 0.0)
                if destination < origin:
                    candidates.append({
                        "event_id": event["row_id"],
                        "new_day": day,
                        "new_hour": hour,
                        "new_room": room,
                        "screening_ccs_reduction": origin - destination,
                    })

    candidates.sort(key=lambda item: item["screening_ccs_reduction"], reverse=True)
    results = []
    for candidate in candidates[:exact_candidates]:
        result = scenario_report(
            events, candidate["event_id"], candidate["new_day"],
            candidate["new_hour"], candidate["new_room"])
        if result["valid"]:
            results.append({**candidate, **result})
    results.sort(key=lambda item: item["delta_peak_ccs"])
    return pd.DataFrame(results[:top_n])
