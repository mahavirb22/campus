import os
import pandas as pd
import matplotlib.pyplot as plt
import plotly.express as px

from src.campusflow.ingest import load_raw, sheet_profile
from src.campusflow.clean import clean_timetable
from src.campusflow.model import build_hourly_grid, build_slot_features, build_flows
from src.campusflow.metrics import room_features, division_day_features, faculty_features, clash_tables
from src.campusflow.ml import room_clusters, slot_clusters, anomalies, train_demand
from src.campusflow.synthetic_crowd import (
    MODEL_FEATURES as CROWD_MODEL_FEATURES,
    TARGET as CROWD_TARGET,
    write_synthetic_crowd_outputs,
)
from src.campusflow.whatif import suggest_moves


def write_figures(raw, clean, slot, room, division, faculty):
    os.makedirs("outputs/figures", exist_ok=True)
    fig, ax = plt.subplots()
    clean["day"].value_counts().reindex(
        ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        fill_value=0).plot(kind="bar", ax=ax)
    ax.set_title("Events per day"); ax.set_xlabel("Day"); ax.set_ylabel("Events")
    fig.tight_layout(); fig.savefig("outputs/figures/events_per_day.png"); plt.close(fig)

    overall = slot[slot["wing"].eq("ALL")]
    pivot = overall.pivot_table(index="day", columns="hour", values="CCS",
                                aggfunc="mean")
    fig = px.imshow(pivot, aspect="auto", color_continuous_scale="YlOrRd",
                    labels={"color": "CCS"}, title="Day x hour CCS heatmap")
    fig.write_html("outputs/figures/ccs_heatmap.html")

    fig, ax = plt.subplots()
    room.sort_values("utilization", ascending=False).head(15).plot(
        x="room", y="utilization", kind="bar", ax=ax, legend=False)
    ax.set_title("Top room utilization"); ax.set_ylabel("Utilization")
    fig.tight_layout(); fig.savefig("outputs/figures/room_utilization.png"); plt.close(fig)

    fig, ax = plt.subplots()
    clean["wing"].value_counts().plot(kind="bar", ax=ax)
    ax.set_title("Events per wing"); ax.set_xlabel("Wing"); ax.set_ylabel("Events")
    fig.tight_layout(); fig.savefig("outputs/figures/events_per_wing.png"); plt.close(fig)


def main():
    os.makedirs("data/raw", exist_ok=True)
    os.makedirs("data/processed", exist_ok=True)
    os.makedirs("outputs", exist_ok=True)
    os.makedirs("docs", exist_ok=True)
    raw = load_raw()
    profile = sheet_profile(raw)
    profile.to_csv("outputs/profile_raw.csv", index=False)
    clean, audit = clean_timetable(raw)
    exact_duplicate_rows = int(raw.duplicated(keep=False).sum())
    clean.to_csv("data/processed/clean_timetable.csv", index=False)
    audit.to_csv("outputs/cleaning_log.csv", index=False)
    removed = pd.DataFrame(columns=["row_id", "reason"])
    removed.to_csv("outputs/removed_rows.csv", index=False)
    rule_counts = audit.groupby("rule", dropna=False).size().rename("items").reset_index()
    rule_counts = pd.concat([
        rule_counts,
        pd.DataFrame([{"rule": "exact_duplicate_rows_flagged", "items": exact_duplicate_rows}])
    ], ignore_index=True)
    rule_counts.to_csv("outputs/cleaning_rule_counts.csv", index=False)
    validation_issue_counts = (
        clean.loc[clean["validation_issues"].ne(""), "validation_issues"]
        .str.split("; ")
        .explode()
        .value_counts()
        .rename_axis("issue")
        .rename("rows")
        .reset_index()
    )
    validation_issue_counts.to_csv("outputs/validation_issue_counts.csv", index=False)

    grid = build_hourly_grid(clean)
    grid.to_csv("data/processed/hourly_grid.csv", index=False)
    slot = build_slot_features(clean, grid)
    slot.to_csv("data/processed/slot_features.csv", index=False)
    flows = build_flows(clean, grid)
    flows.to_csv("data/processed/flows.csv", index=False)
    room = room_features(clean, grid)
    room.to_csv("data/processed/room_features.csv", index=False)
    division = division_day_features(clean, grid, flows)
    division.to_csv("data/processed/division_day_features.csv", index=False)
    faculty = faculty_features(clean)
    faculty.to_csv("data/processed/faculty_features.csv", index=False)
    room_clashes, faculty_clashes, division_clashes = clash_tables(clean)
    room_clashes.to_csv("outputs/room_clashes.csv", index=False)
    faculty_clashes.to_csv("outputs/faculty_clashes.csv", index=False)
    division_clashes.to_csv("outputs/division_clashes.csv", index=False)

    overall_slot = slot[slot["wing"].eq("ALL")].copy()
    top = overall_slot.sort_values("CCS", ascending=False).head(5)
    top.to_csv("outputs/top_congested_slots.csv", index=False)
    thursday_peak_events = []
    for hour in (10, 11):
        events = clean[(clean["day"] == "Thursday") &
                       (clean["start_hour"] <= hour) &
                       (clean["end_hour"] > hour)].copy()
        events.insert(1, "active_hour", hour)
        thursday_peak_events.append(events)
    thursday_peak_events = pd.concat(thursday_peak_events, ignore_index=True)
    thursday_peak_events.to_csv("outputs/thursday_peak_events.csv", index=False)
    room_clusters_df, cluster_silhouette = room_clusters(room)
    room_clusters_df.to_csv("outputs/room_clusters.csv", index=False)
    cluster_silhouette.to_csv("outputs/cluster_metrics.csv", index=False)
    slot_clusters_df = slot_clusters(slot)
    slot_clusters_df.to_csv("outputs/slot_clusters.csv", index=False)
    anomaly_df = anomalies(division, slot)
    anomaly_df.to_csv("outputs/anomalies.csv", index=False)
    suggested_moves = suggest_moves(clean, top_n=5)
    suggested_moves.to_csv("outputs/suggested_moves.csv", index=False)
    model_results, predictions, importance = train_demand(slot)
    model_results.to_csv("outputs/model_results.csv", index=False)
    predictions.to_csv("outputs/predictions.csv", index=False)
    importance.to_csv("outputs/feature_importance.csv", index=False)
    crowd_summary = write_synthetic_crowd_outputs()

    sensitivity = []
    for pct in (-20, -10, 0, 10, 20):
        top_ids = overall_slot.assign(sensitivity=overall_slot["students_in_class"] * (1 + pct/100)
                                      ).sort_values("sensitivity", ascending=False).head(5)[["day", "hour"]]
        sensitivity.append({"headcount_change_pct": pct,
                            "top_slots": "; ".join(f"{r.day} {r.hour}:00" for r in top_ids.itertuples())})
    pd.DataFrame(sensitivity).to_csv("outputs/headcount_sensitivity.csv", index=False)

    changed_audit = audit[audit["old_value"].astype(str) != audit["new_value"].astype(str)]
    quality = pd.DataFrame([{
        "rows_before": len(raw),
        "rows_after": len(clean),
        "exact_duplicates_removed": 0,
        "exact_duplicate_rows_flagged": exact_duplicate_rows,
        "valid_rows": int(clean["validation_status"].eq("valid").sum()),
        "review_rows": int(clean["validation_status"].eq("review").sum()),
        "invalid_rows": int(clean["validation_status"].eq("invalid").sum()),
        "rows_changed": int(changed_audit["row_id"].nunique() if not changed_audit.empty else 0),
        "change_records": int(len(changed_audit)),
        "rows_removed": 0,
        "missing_room_rows": int(clean["unassigned_room"].sum()),
        "rows_flagged": int(clean["needs_review"].sum()),
        "missing_room_pct": float(clean["unassigned_room"].mean() * 100),
        "trusted_pct": float((~clean["needs_review"]).mean() * 100),
        "flagged_pct": float(clean["needs_review"].mean() * 100),
    }])
    quality.to_csv("outputs/data_quality_summary.csv", index=False)

    metrics_summary = pd.DataFrame([{
        "avg_room_utilization": room["utilization"].mean(),
        "peak_slot_ccs": overall_slot["CCS"].max(),
        "room_clashes": len(room_clashes),
        "faculty_clashes": len(faculty_clashes),
        "division_clashes": len(division_clashes),
        "total_student_movement": flows["students"].sum() if not flows.empty else 0,
    }])
    metrics_summary.to_csv("outputs/metrics_summary.csv", index=False)
    write_figures(raw, clean, slot, room, division, faculty)

    print("BEFORE/AFTER", len(raw), len(clean))
    print("INVARIANT: grid occupancy rows", len(grid),
          "raw event-hours", int((clean["end_hour"] - clean["start_hour"]).clip(lower=0).sum()))
    print("QUALITY", quality.to_dict("records")[0])
    print("TOP CONGESTED")
    print(top[["day", "hour", "CCS", "students_in_class"]].to_string(index=False))
    print("MODEL RESULTS")
    print(model_results.to_string(index=False))
    print("MODEL FEATURES BY TARGET")
    print(pd.read_csv("outputs/model_features.csv").to_string(index=False))
    print("SYNTHETIC CROWD MODEL FEATURES BY TARGET")
    print(f"{CROWD_TARGET}: {', '.join(CROWD_MODEL_FEATURES)}")
    print("TOP SUGGESTED MOVES")
    print(suggested_moves.to_string(index=False))
    print("CLEANING COUNTS BY RULE")
    print(rule_counts.to_string(index=False))
    for hour in (10, 11):
        events = clean[(clean["day"] == "Thursday") &
                       (clean["start_hour"] <= hour) &
                       (clean["end_hour"] > hour)]
        print(f"THURSDAY {hour}:00 EVENTS")
        print(events[["row_id", "division", "batch", "course_code", "session_type",
                      "room", "faculty_code", "headcount", "needs_review",
                      "slot_start", "slot_end"]]
              .to_string(index=False))
    print(f"PHASE SUMMARY: {len(raw)} raw rows preserved; cleaning audit written.")
    print("PHASE SUMMARY: hourly grid, flows and core metrics regenerated.")
    print("PHASE SUMMARY: clustering, anomalies and demand baselines completed.")
    print("SYNTHETIC VENUE CROWD")
    print(f"{crowd_summary['history_rows']} hourly records; "
          f"chronological holdout {crowd_summary['test_start']} to "
          f"{crowd_summary['test_end']}; "
          f"{crowd_summary['forecast_rows']} upcoming hourly forecasts.")
    print(crowd_summary["results"].query("scope == 'All venues'").to_string(index=False))


if __name__ == "__main__":
    main()
