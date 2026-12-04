import pandas as pd
import numpy as np


def room_features(events, grid):
    days = 6
    rooms = sorted(events.loc[events["room"] != "UNASSIGNED", "room"].unique())
    rows = []
    available = days * 10
    for room in rooms:
        occupied = grid[grid["room"] == room]
        active_hours = len(set(zip(occupied["day"], occupied["hour"])))
        wing = occupied["wing"].iloc[0] if not occupied.empty else "UNASSIGNED"
        floor = occupied.merge(events[["room", "floor"]].drop_duplicates(), on="room", how="left")["floor"].iloc[0] if not occupied.empty else "Unknown"
        peak_share = float(occupied.groupby(["day", "hour"]).size().max() / occupied.shape[0]) if not occupied.empty else 0
        rows.append({"room": room, "utilization": active_hours / available,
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
        hours = set()
        for _, event in active.iterrows():
            if pd.notna(event["start_hour"]) and pd.notna(event["end_hour"]):
                hours.update(range(int(event["start_hour"]), int(event["end_hour"])))
        hours = sorted(hours)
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
    rows = []
    for (faculty, day), active in events.groupby(["faculty", "day"]):
        hours = set()
        for _, event in active.iterrows():
            if pd.notna(event["start_hour"]) and pd.notna(event["end_hour"]):
                hours.update(range(int(event["start_hour"]), int(event["end_hour"])))
        hours = sorted(hours)
        clash_count = 0
        for hour in hours:
            n = sum(int(e["start_hour"]) <= hour < int(e["end_hour"])
                    for _, e in active.iterrows())
            if n > 1:
                clash_count += 1
        longest = 0
        run = 0
        for hour in hours:
            if run == 0 or hour == hours[hours.index(hour)-1] + 1:
                run += 1
            else:
                run = 1
            longest = max(longest, run)
        rows.append({"faculty": faculty, "day": day, "hours_per_day": len(hours),
                     "max_consecutive": longest, "clash_flags": clash_count})
    return pd.DataFrame(rows)


def clash_tables(events):
    room_clashes, faculty_clashes, division_clashes = [], [], []
    for (day, hour), active in events.assign(hour=events["start_hour"]).groupby(["day", "hour"]):
        pass
    for day in events["day"].unique():
        for hour in range(8, 18):
            active = events[(events["day"] == day) &
                            (events["start_hour"] <= hour) &
                            (events["end_hour"] > hour)]
            for room, group in active.groupby("room"):
                if room != "UNASSIGNED" and len(group) > 1:
                    room_clashes.append({"day": day, "hour": hour, "room": room,
                                         "event_count": len(group)})
            for division, group in active.groupby("division"):
                lectures = group[group["event_type"] != "lab"]
                if len(lectures) > 1:
                    division_clashes.append({"day": day, "hour": hour,
                                             "division": division,
                                             "event_count": len(lectures)})
            for faculty, group in active.groupby("faculty"):
                if "/" not in str(faculty) and len(group) > 1:
                    faculty_clashes.append({"day": day, "hour": hour,
                                            "faculty": faculty,
                                            "event_count": len(group)})
    return (pd.DataFrame(room_clashes), pd.DataFrame(faculty_clashes),
            pd.DataFrame(division_clashes))
