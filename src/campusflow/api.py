import json
import subprocess
import sys
from pathlib import Path

import pandas as pd
import yaml
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .whatif import append_scenario, scenario_report


ROOT = Path(__file__).resolve().parents[2]
app = FastAPI(title="CampusFlow API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


def read_csv(relative_path):
    path = ROOT / relative_path
    if not path.exists():
        raise HTTPException(status_code=503, detail=f"Missing project data: {relative_path}")
    return pd.read_csv(path)


def records(frame):
    return json.loads(frame.to_json(orient="records"))


def events_frame():
    return read_csv("data/processed/clean_timetable.csv")


class ScenarioRequest(BaseModel):
    event_id: str
    day: str
    hour: int = Field(ge=0, le=23)
    room: str = Field(min_length=1, max_length=40)


@app.get("/api/health")
def health():
    return {"status": "ok", "project": "CampusFlow"}


@app.get("/api/dashboard")
def dashboard_data():
    files = {
        "events": "data/processed/clean_timetable.csv",
        "slots": "data/processed/slot_features.csv",
        "rooms": "data/processed/room_features.csv",
        "flows": "data/processed/flows.csv",
        "division_days": "data/processed/division_day_features.csv",
        "faculty": "data/processed/faculty_features.csv",
        "quality": "outputs/data_quality_summary.csv",
        "cleaning_rules": "outputs/cleaning_rule_counts.csv",
        "cleaning_log": "outputs/cleaning_log.csv",
        "metrics": "outputs/metrics_summary.csv",
        "top_slots": "outputs/top_congested_slots.csv",
        "model_results": "outputs/model_results.csv",
        "model_features": "outputs/model_features.csv",
        "predictions": "outputs/predictions.csv",
        "suggested_moves": "outputs/suggested_moves.csv",
        "room_clusters": "outputs/room_clusters.csv",
        "anomalies": "outputs/anomalies.csv",
        "venue_crowd_results": "outputs/venue_crowd_model_results.csv",
        "venue_crowd_validation": "outputs/venue_crowd_validation.csv",
        "venue_crowd_forecast": "outputs/venue_crowd_forecast.csv",
        "venue_crowd_features": "outputs/venue_crowd_model_features.csv",
    }
    data = {key: records(read_csv(path)) for key, path in files.items()}
    crowd_history = read_csv("data/synthetic/venue_crowd_history.csv")
    data["venue_crowd_dataset"] = {
        "rows": len(crowd_history),
        "from": str(crowd_history["date"].min()),
        "through": str(crowd_history["date"].max()),
        "venues": sorted(crowd_history["venue"].unique().tolist()),
        "origin": "synthetic",
    }
    sample = pd.concat(
        group[group["is_open"]].tail(4)
        for _, group in crowd_history.groupby("venue", sort=True)
    ).sort_values(["date", "venue", "hour"])
    data["venue_crowd_sample"] = records(sample)
    config_path = ROOT / "config" / "assumptions.yaml"
    if not config_path.exists():
        raise HTTPException(status_code=503, detail="Missing config/assumptions.yaml")
    data["assumptions"] = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return data


@app.get("/api/search")
def search_events(q: str = Query(default="", max_length=100)):
    frame = events_frame()
    query = q.strip()
    if query:
        columns = ["row_id", "division", "day", "course_code", "subject",
                   "batch", "room", "faculty", "faculty_code"]
        mask = pd.Series(False, index=frame.index)
        for column in columns:
            mask |= frame[column].fillna("").astype(str).str.contains(
                query, case=False, regex=False)
        frame = frame[mask]
    return records(frame.head(60))


@app.get("/api/room-availability")
def room_availability(
    day: str = Query(min_length=3, max_length=10),
    hour: int = Query(ge=8, le=17),
    duration: int = Query(default=1, ge=1, le=4),
    wing: str = "",
    q: str = "",
):
    end_hour = hour + duration
    if end_hour > 18:
        raise HTTPException(status_code=422, detail="Requested time is outside the 08:00-18:00 window.")
    frame = events_frame()
    room_metrics = read_csv("data/processed/room_features.csv").set_index("room")
    rooms = frame[frame["room"].fillna("").ne("UNASSIGNED")].drop_duplicates("room")
    matching = []
    for _, room in rooms.iterrows():
        room_id = str(room["room"])
        if wing and wing != "All wings" and str(room["wing"]) != wing:
            continue
        if q and q.lower() not in room_id.lower():
            continue
        overlaps = frame[
            (frame["room"].astype(str) == room_id) &
            (frame["day"] == day) &
            (frame["start_hour"] < end_hour) &
            (frame["end_hour"] > hour)
        ]
        matching.append({
            "room": room_id,
            "wing": room["wing"],
            "floor": room["floor"],
            "available": overlaps.empty,
            "capacity": 66,
            "capacity_is_assumption": True,
            "utilization": float(room_metrics.loc[room_id, "utilization"])
            if room_id in room_metrics.index else 0.0,
            "conflicts": records(overlaps[[
                "division", "course_code", "start_hour", "end_hour", "faculty"
            ]]),
        })
    return sorted(matching, key=lambda row: (not row["available"], row["room"]))


@app.get("/api/scenarios")
def scenarios():
    path = ROOT / "outputs" / "scenarios.csv"
    if not path.exists():
        return []
    return records(pd.read_csv(path))


@app.post("/api/scenarios")
def create_scenario(request: ScenarioRequest):
    frame = events_frame()
    result = scenario_report(
        frame, request.event_id, request.day, request.hour, request.room)
    record = append_scenario(
        request.event_id, request.day, request.hour, request.room, result,
        str(ROOT / "outputs" / "scenarios.csv"))
    return {"result": result, "scenario": record, "history": scenarios()}


@app.post("/api/run-pipeline")
def run_pipeline():
    try:
        result = subprocess.run(
            [sys.executable, "run_all.py"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise HTTPException(
            status_code=504,
            detail="Pipeline exceeded the 10-minute limit. Check the process output and try again.",
        ) from error
    if result.returncode:
        raise HTTPException(
            status_code=500,
            detail=(result.stderr or result.stdout)[-8000:],
        )
    return {"status": "complete", "log": result.stdout[-12000:]}


dist = ROOT / "web" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="web")
