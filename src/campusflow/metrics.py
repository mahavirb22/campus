import pandas as pd
import numpy as np


def room_features(events, grid):
    operational_days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
    rooms = sorted(events.loc[events["room"] != "UNASSIGNED", "room"].unique())
    rows = []
    operating_hours = 10
    available = len(operational_days) * operating_hours
    operational_grid = grid[grid["day"].isin(operational_days)]
    for room in rooms:
        occupied = operational_grid[operational_grid["room"] == room]
        active_hours = occupied[["day", "hour"]].drop_duplicates().shape[0]
        wing = occupied["wing"].iloc[0] if not occupied.empty else "UNASSIGNED"
        floor = events.loc[events["room"] == room, "floor"].dropna().head(1)
        floor = floor.iloc[0] if not floor.empty else "Unknown"
        peak_share = float(occupied.groupby(["day", "hour"]).size().max() / occupied.shape[0]) if not occupied.empty else 0
        rows.append({"room": room, "utilization": active_hours / available,
                     "utilization_pct": active_hours / available * 100,
                     "occupied_room_hours": active_hours,
                     "available_room_hours": available,
                     "idle_hours": available - active_hours,
                     "peak_hour_share": peak_share,
                     "avg_headcount": occupied["headcount"].mean() if not occupied.empty else 0,
                     "distinct_divisions": occupied["division"].nunique(),
                     "lab_share": (occupied["event_type"] == "lab").mean() if not occupied.empty else 0,
                     "wing": wing, "floor": floor,
                     "over_capacity_flag": False})
    return pd.DataFrame(rows)


def division_day_features(events, grid, flows):
    rows = []
    for (division, day), active in events.groupby(["division", "day"]):
        occupied = grid[(grid["division"] == division) & (grid["day"] == day)]
        hours = sorted(occupied["hour"].unique())
        gaps = max(0, len(hours) - 1)
        gaps = sum(1 for h in range(min(hours), max(hours) + 1) if h not in hours) if hours else 0
        longest = 0
        run = 0
        for h in range(min(hours), max(hours) + 1) if hours else []:
            if h not in hours:
                run += 1
                longest = max(longest, run)
            else:
                run = 0
        consecutive = 1
        max_consecutive = 0
        for a, b in zip(hours, hours[1:]):
            if b == a + 1:
                consecutive += 1
            else:
                consecutive = 1
            max_consecutive = max(max_consecutive, consecutive)
        if not flows.empty and {"division", "day", "from_wing", "to_wing"} <= set(flows.columns):
            cross = len(flows[(flows["division"] == division) & (flows["day"] == day) &
                              (flows["from_wing"] != flows["to_wing"])])
        else:
            cross = 0
        rows.append({"division": division, "day": day,
                     "class_hours": len(hours), "num_gaps": gaps,
                     "longest_gap": longest,
                     "first_hour": min(hours) if hours else None,
                     "last_hour": max(hours) if hours else None,
                     "cross_wing_moves": cross,
                     "walking_penalty": cross * 6,
                     "max_consecutive_hours": max(max_consecutive, 1 if hours else 0)})
    return pd.DataFrame(rows)


def faculty_features(events):
    assignments = []
    for _, event in events.iterrows():
        if pd.isna(event["start_hour"]) or pd.isna(event["end_hour"]):
            continue
        start, end = float(event["start_hour"]), float(event["end_hour"])
        if end <= start:
            continue
        for faculty in {
            name.strip() for name in str(event["faculty"]).split("/") if name.strip()
        }:
            assignments.append({
                "faculty": faculty,
                "day": event["day"],
                "row_id": event["row_id"],
                "start_hour": start,
                "end_hour": end,
            })
    assigned = pd.DataFrame(assignments)
    if assigned.empty:
        return pd.DataFrame(columns=[
            "faculty", "day", "hours_per_day", "max_consecutive", "clash_flags"
        ])

    rows = []
    for (faculty, day), active in assigned.groupby(["faculty", "day"]):
        intervals = sorted(zip(active["start_hour"], active["end_hour"]))
        duration = sum(end - start for start, end in intervals)
        merged = []
        for start, end in intervals:
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))
        max_consecutive = max((end - start for start, end in merged), default=0)
        clash_flags = 0
        records = active.to_dict("records")
        for index, first in enumerate(records):
            for second in records[index + 1:]:
                if (first["start_hour"] < second["end_hour"]
                        and second["start_hour"] < first["end_hour"]):
                    clash_flags += 1
        rows.append({
            "faculty": faculty,
            "day": day,
            "hours_per_day": duration,
            "max_consecutive": max_consecutive,
            "clash_flags": clash_flags,
        })
    return pd.DataFrame(rows)


def clash_tables(events):
    room_clashes, faculty_clashes, division_clashes = [], [], []
    valid = events[
        events["start_hour"].notna()
        & events["end_hour"].notna()
        & (events["end_hour"] > events["start_hour"])
    ]
    for day, day_events in valid.groupby("day"):
        records = day_events.to_dict("records")
        for index, first in enumerate(records):
            for second in records[index + 1:]:
                overlap_start = max(float(first["start_hour"]), float(second["start_hour"]))
                overlap_end = min(float(first["end_hour"]), float(second["end_hour"]))
                if overlap_start >= overlap_end:
                    continue
                pair = {
                    "day": day,
                    "start_hour": overlap_start,
                    "end_hour": overlap_end,
                    "event_id_1": first["row_id"],
                    "event_id_2": second["row_id"],
                }
                first_room = str(first["room"]).strip().upper()
                second_room = str(second["room"]).strip().upper()
                if first_room != "UNASSIGNED" and first_room == second_room:
                    room_clashes.append({
                        **pair, "room": first_room, "event_count": 2,
                    })

                first_faculty = {
                    name.strip() for name in str(first["faculty"]).split("/")
                    if name.strip()
                }
                second_faculty = {
                    name.strip() for name in str(second["faculty"]).split("/")
                    if name.strip()
                }
                for faculty in sorted(first_faculty & second_faculty):
                    faculty_clashes.append({
                        **pair, "faculty": faculty, "event_count": 2,
                    })

                same_division = first["division"] == second["division"]
                separate_lab_batches = (
                    first["event_type"] == "lab"
                    and second["event_type"] == "lab"
                    and pd.notna(first["batch"])
                    and pd.notna(second["batch"])
                    and str(first["batch"]) != str(second["batch"])
                )
                if same_division and not separate_lab_batches:
                    division_clashes.append({
                        **pair, "division": first["division"], "event_count": 2,
                    })
    return (pd.DataFrame(room_clashes), pd.DataFrame(faculty_clashes),
            pd.DataFrame(division_clashes))
