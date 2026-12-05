import pandas as pd


DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
HOURS = list(range(8, 18))


def build_hourly_grid(events):
    grid = []
    for _, event in events.iterrows():
        if pd.isna(event["start_hour"]) or pd.isna(event["end_hour"]):
            continue
        start = float(event["start_hour"])
        end = float(event["end_hour"])
        if end <= start:
            continue
        first_hour = int(start)
        last_hour = int(end - 1e-9)
        for hour in range(first_hour, last_hour + 1):
            if 8 <= hour < 18 and start < hour + 1 and end > hour:
                grid.append({
                    "day": event["day"], "hour": hour, "room": event["room"],
                    "division": event["division"], "batch": event["batch"],
                    "faculty": event["faculty"], "subject": event["subject"],
                    "headcount": event["headcount"], "event_type": event["event_type"],
                    "wing": event["wing"], "event_id": event["row_id"],
                })
    return pd.DataFrame(grid, columns=[
        "day", "hour", "room", "division", "batch", "faculty", "subject",
        "headcount", "event_type", "wing", "event_id",
    ])


def build_slot_features(events, grid):
    rooms = sorted(events.loc[events["room"] != "UNASSIGNED", "room"].unique())
    wings = sorted(events["wing"].unique())
    rows = []
    all_divisions = sorted(events["division"].unique())
    divisions_on_campus = {}
    for day in DAYS:
        for division in all_divisions:
            div_hours = grid.loc[
                (grid["division"] == division) & (grid["day"] == day), "hour"
            ].unique()
            divisions_on_campus[(day, division)] = len(div_hours) > 0
    for day in DAYS:
        for hour in HOURS:
            active = grid[(grid["day"] == day) & (grid["hour"] == hour)]
            students = int(active["headcount"].sum())
            occupied_rooms = active.loc[
                active["room"] != "UNASSIGNED", "room"
            ].nunique()
            labs = int((active["event_type"] == "lab").sum())
            lectures = int((active["event_type"] == "lecture").sum())
            divisions_active = active["division"].nunique()
            faculties = set()
            for value in active["faculty"].dropna():
                faculties.update(str(value).split("/"))
            on_campus = [division for division in all_divisions
                         if divisions_on_campus.get((day, division), False)]
            active_divisions = set(active["division"])
            free_students = sum(
                22 if False else (66 if division not in active_divisions else 0)
                for division in on_campus)
            transition_in = 0
            transition_out = 0
            cross_wing = 0
            prev_rooms = grid[(grid["day"] == day) & (grid["hour"] == hour - 1)]
            for division in active_divisions:
                cur = active[active["division"] == division]
                prev = prev_rooms[prev_rooms["division"] == division]
                if not cur.empty and not prev.empty:
                    transition_in += int(cur["headcount"].sum())
                    if cur.iloc[0]["wing"] != prev.iloc[0]["wing"]:
                        cross_wing += int(cur["headcount"].sum())
            for division in set(prev_rooms["division"]) if not prev_rooms.empty else set():
                cur = active[active["division"] == division]
                if cur.empty:
                    transition_out += int(prev_rooms[prev_rooms["division"] == division]["headcount"].sum())
            rows.append({
                "day": day, "hour": hour, "wing": "ALL",
                "students_in_class": students, "rooms_occupied": occupied_rooms,
                "rooms_total": len(rooms), "room_density": occupied_rooms / len(rooms) if rooms else 0,
                "num_divisions_active": divisions_active, "num_labs_active": labs,
                "num_lectures_active": lectures, "transition_load_in": transition_in,
                "transition_load_out": transition_out, "cross_wing_moves": cross_wing,
                "btb_penalty": cross_wing * 6, "free_students": free_students,
                "faculty_teaching": len(faculties), "prev_hour_load": 0,
                "next_hour_load": 0, "load_change": 0,
                "is_peak_hour": False, "day_of_week": DAYS.index(day),
                "is_post_lunch": hour >= 13, "CCS": 0.0,
            })
    overall_rows = rows
    slot = pd.DataFrame(overall_rows)
    wing_rows = []
    if not slot.empty:
        for wing in wings:
            if wing == "UNASSIGNED":
                continue
            wing_rooms = sorted(events.loc[(events["wing"] == wing) &
                                           (events["room"] != "UNASSIGNED"), "room"].unique())
            for day in DAYS:
                for hour in HOURS:
                    active = grid[(grid["day"] == day) & (grid["hour"] == hour) &
                                  (grid["wing"] == wing)]
                    occupied = active["room"].nunique()
                    students = int(active["headcount"].sum())
                    labs = int((active["event_type"] == "lab").sum())
                    lectures = int((active["event_type"] == "lecture").sum())
                    slot.loc[(slot["day"] == day) & (slot["hour"] == hour), "prev_hour_load"] = \
                        slot.loc[(slot["day"] == day) & (slot["hour"] == hour - 1), "students_in_class"].fillna(0).sum()
                    slot.loc[(slot["day"] == day) & (slot["hour"] == hour), "next_hour_load"] = \
                        slot.loc[(slot["day"] == day) & (slot["hour"] == hour + 1), "students_in_class"].fillna(0).sum()
                    wing_rows.append({
                        "day": day, "hour": hour, "wing": wing,
                        "students_in_class": students, "rooms_occupied": occupied,
                        "rooms_total": len(wing_rooms),
                        "room_density": occupied / len(wing_rooms) if wing_rooms else 0,
                        "num_divisions_active": active["division"].nunique(),
                        "num_labs_active": labs, "num_lectures_active": lectures,
                        "transition_load_in": 0, "transition_load_out": 0,
                        "cross_wing_moves": 0, "btb_penalty": 0,
                        "free_students": slot.loc[(slot["day"] == day) &
                                                  (slot["hour"] == hour),
                                                  "free_students"].sum() if False else 0,
                        "faculty_teaching": active["faculty"].nunique(),
                        "prev_hour_load": 0, "next_hour_load": 0, "load_change": 0,
                        "is_peak_hour": False, "day_of_week": DAYS.index(day),
                        "is_post_lunch": hour >= 13, "CCS": 0.0,
                    })
    slot = pd.concat([slot, pd.DataFrame(wing_rows)], ignore_index=True)
    overall = slot[slot["wing"] == "ALL"].copy()
    if not overall.empty:
        vals = ["students_in_class", "transition_load_in", "btb_penalty",
                "free_students", "room_density"]
        def minmax(s):
            return (s - s.min()) / (s.max() - s.min()) if s.max() != s.min() else pd.Series(0.0, index=s.index)
        overall["CCS"] = sum(.2 * minmax(overall[c]) for c in vals) * 100
        overall["CCS"] = overall["CCS"].round(2)
        overall["is_peak_hour"] = overall["CCS"] >= overall["CCS"].nlargest(5).min()
        slot.loc[slot["wing"] == "ALL", "CCS"] = overall["CCS"].values
        slot.loc[slot["wing"] == "ALL", "is_peak_hour"] = overall["is_peak_hour"].values
    return slot


def build_flows(events, grid):
    rows = []
    for day in DAYS:
        for hour in range(8, 17):
            cur = grid[(grid["day"] == day) & (grid["hour"] == hour)]
            nxt = grid[(grid["day"] == day) & (grid["hour"] == hour + 1)]
            for division in set(cur["division"]) & set(nxt["division"]):
                from_room = cur[cur["division"] == division].iloc[0]["room"]
                to_room = nxt[nxt["division"] == division].iloc[0]["room"]
                if (from_room != "UNASSIGNED" and to_room != "UNASSIGNED"
                        and from_room != to_room):
                    headcount = nxt[nxt["division"] == division].iloc[0]["headcount"]
                    rows.append({"day": day, "from_hour": hour, "to_hour": hour + 1,
                                 "division": division, "from_room": from_room,
                                 "to_room": to_room,
                                 "from_wing": cur[cur["division"] == division].iloc[0]["wing"],
                                 "to_wing": nxt[nxt["division"] == division].iloc[0]["wing"],
                                 "students": int(headcount)})
    return pd.DataFrame(rows)
