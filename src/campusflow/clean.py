import pandas as pd
import re


DAYS = {"MON": "Monday", "MONDAY": "Monday", "TUE": "Tuesday", "TUESDAY": "Tuesday",
        "WED": "Wednesday", "WEDNESDAY": "Wednesday", "THU": "Thursday",
        "THURSDAY": "Thursday", "FRI": "Friday", "FRIDAY": "Friday",
        "SAT": "Saturday", "SATURDAY": "Saturday", "SUN": "Sunday", "SUNDAY": "Sunday"}
DIVISIONS = [f"Second Year CS-{x}" for x in "ABCDEF"]
BATCHES = {"B1", "B2", "B3"}


def clean_timetable(raw):
    df = raw.copy()
    df["row_id"] = [f"R{i+1:04d}" for i in range(len(df))]
    audit = []

    def add(row, column, old, new, rule, reason, confidence="high", review=False):
        audit.append({"log_id": f"L{len(audit)+1:05d}", "row_id": row,
                      "column": column, "old_value": old, "new_value": new,
                      "rule": rule, "reason": reason, "confidence": confidence,
                      "needs_human_check": review})

    for i, row in df.iterrows():
        rid = row["row_id"]
        for col in ["division", "day", "slot_start", "slot_end", "course_code",
                    "batch", "course_detail", "session_type", "room", "faculty_code"]:
            if col in df.columns and pd.notna(row[col]):
                old = str(row[col]).strip()
                new = re.sub(r"\s+", " ", old).strip()
                if col in ("division", "day", "batch", "session_type", "course_code", "faculty_code"):
                    new = new
                if new != old:
                    df.at[i, col] = new
                    add(rid, col, old, new, "trim_whitespace", "Standardize extracted text")

        day = str(row["day"]).strip().upper()
        day_name = DAYS.get(day, str(row["day"]).strip())
        if day_name != row["day"]:
            df.at[i, "day"] = day_name
            add(rid, "day", row["day"], day_name, "standardize_day", "Normalize day name")
        if day_name == "Sunday":
            df.at[i, "needs_review"] = True
            add(rid, "day", "Sunday", "Sunday", "verify_sunday", "Sunday remains Sunday; may be extracted Monday", "medium", True)

        room = df.at[i, "room"]
        if pd.isna(room) or str(room).strip() == "":
            df.at[i, "room"] = "UNASSIGNED"
            add(rid, "room", "", "UNASSIGNED", "missing_room", "Missing room kept rather than guessed")
        else:
            room = re.sub(r"\s+", "", str(room).upper())
            if room == "329":
                same_neighbour = df[(df["division"] == row["division"]) &
                                    (df["day"] == row["day"]) &
                                    (df["room"].astype(str).str.strip() == "1329") &
                                    ((df["slot_start"] == row["slot_end"]) |
                                     (df["slot_end"] == row["slot_start"]))]
                if len(same_neighbour) > 0:
                    df.at[i, "room"] = "1329"
                    add(rid, "room", "329", "1329", "ocr_room_correction",
                        "Adjacent hour for the same division/day uses room 1329",
                        "medium", True)
                else:
                    df.at[i, "room"] = room
            else:
                df.at[i, "room"] = room

        batch = df.at[i, "batch"]
        if pd.isna(batch) and "lab" in str(df.at[i, "session_type"]).lower():
            df.at[i, "needs_review"] = True
            add(rid, "batch", "", "", "missing_batch",
                "Lab session has no batch label; retained for review", "medium", True)
        elif pd.notna(batch):
            batch = str(batch).strip().upper()
            df.at[i, "batch"] = batch
            if batch not in BATCHES:
                df.at[i, "needs_review"] = True
                add(rid, "batch", batch, batch, "validate_batch",
                    "Batch is not in the known B1-B3 list; retained for review", "medium", True)

        start = str(df.at[i, "slot_start"]).strip()
        end = str(df.at[i, "slot_end"]).strip()
        try:
            sh = int(start.split(":")[0])
            eh = int(end.split(":")[0])
        except Exception:
            sh = eh = None
        df.at[i, "start_hour"] = sh
        df.at[i, "end_hour"] = eh
        df.at[i, "duration_h"] = (eh - sh) if sh is not None and eh is not None else 0

        st = str(df.at[i, "session_type"]).lower()
        batch_value = df.at[i, "batch"]
        event_type = "lab" if "lab" in st or pd.notna(batch_value) else (
            "tutorial" if "tutorial" in st else "lecture")
        df.at[i, "event_type"] = event_type

    df["subject"] = df["course_code"].astype(str).str.strip()
    df["faculty"] = df["faculty_code"].astype(str).str.strip()
    df["headcount"] = df.apply(
        lambda r: 22 if r["event_type"] == "lab" else 66, axis=1)
    df["faculty_count"] = df["faculty"].apply(
        lambda x: 0 if x in ("", "nan") else len(str(x).split("/")))

    def wing(room):
        if room in ("UNASSIGNED", ""):
            return "UNASSIGNED"
        s = str(room)
        if s.startswith("13") or s.startswith("401") or s.startswith("402"):
            return "Wing-A"
        if s.startswith("14") or s.startswith("410") or s.startswith("413"):
            return "Wing-B"
        if s.startswith("4") or s.startswith("3"):
            return "Wing-C"
        return "Wing-Unknown"

    df["wing"] = df["room"].apply(wing)
    df["floor"] = df["room"].apply(
        lambda r: "Unassigned" if r == "UNASSIGNED" else (
            str(r)[1] if str(r).startswith("13") and len(str(r)) >= 4 else
            str(r)[-2:-1] if len(str(r)) >= 4 else "Ground"))
    df["unassigned_room"] = df["room"].eq("UNASSIGNED")
    df["needs_review"] = df["needs_review"].fillna(False).astype(bool)
    df["needs_review"] = df["needs_review"] | df["day"].eq("Sunday")
    df["needs_review"] = df["needs_review"] | df["batch"].isin(["B8"])
    df["clean_notes"] = df.apply(
        lambda r: ("UNASSIGNED room; " if r["unassigned_room"] else "") +
                  ("needs human verification" if r["needs_review"] else "clean"), axis=1)

    audit_df = pd.DataFrame(audit, columns=[
        "log_id", "row_id", "column", "old_value", "new_value", "rule",
        "reason", "confidence", "needs_human_check"])
    return df, audit_df
