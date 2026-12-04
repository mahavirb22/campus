import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(page_title="CampusFlow", layout="wide")

@st.cache_data
def load(name):
    return pd.read_csv(f"data/processed/{name}.csv")

clean = load("clean_timetable")
slot = load("slot_features")
room = load("room_features")
division = load("division_day_features")
faculty = load("faculty_features")
flows = load("flows")
quality = pd.read_csv("outputs/data_quality_summary.csv")
top = pd.read_csv("outputs/top_congested_slots.csv")
model_results = pd.read_csv("outputs/model_results.csv")
predictions = pd.read_csv("outputs/predictions.csv")
importance = pd.read_csv("outputs/feature_importance.csv")
clusters = pd.read_csv("outputs/room_clusters.csv")
anomalies = pd.read_csv("outputs/anomalies.csv")
cleaning = pd.read_csv("outputs/cleaning_log.csv")

st.sidebar.title("CampusFlow")
page = st.sidebar.radio("Menu", [
    "Overview", "Data & Cleaning", "Rooms", "Flow",
    "Free Time", "Faculty", "Timetable Explorer", "ML Insights",
    "Predict", "What-If Simulator", "Methodology"
])
st.caption("How to read: values from the timetable are factual; headcount and walking metrics are assumption-based.")

def download(df, label):
    st.download_button(f"Download {label} CSV", df.to_csv(index=False),
                       f"{label.lower().replace(' ', '_')}.csv", "text/csv")

if page == "Overview":
    st.title("CampusFlow Overview")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Events", len(clean))
    c2.metric("Rooms", room["room"].nunique())
    c3.metric("Divisions", clean["division"].nunique())
    c4.metric("Avg room utilization", f"{room['utilization'].mean():.1%}")
    peak = top.iloc[0]
    c5.metric("Peak CCS slot", f"{peak['day']} {peak['hour']}:00")
    c6.metric("Trusted data", f"{quality.iloc[0]['trusted_pct']:.1f}%")
    overall = slot[slot["wing"] == "ALL"]
    pivot = overall.pivot_table(index="day", columns="hour", values="CCS", aggfunc="mean")
    st.plotly_chart(px.imshow(pivot, aspect="auto", color_continuous_scale="YlOrRd",
                              title="Day x hour CCS heatmap",
                              labels={"x": "Hour", "y": "Day", "color": "CCS"}),
                    use_container_width=True)
    st.plotly_chart(px.bar(top, x="day", y="CCS", color="hour",
                           title="Top 5 congested slots",
                           labels={"day": "Day", "CCS": "Campus Congestion Score"}),
                    use_container_width=True)
    download(top, "Top congested slots")

elif page == "Data & Cleaning":
    st.title("Data & Cleaning")
    st.write(f"Raw rows: {quality.iloc[0]['rows_before']} | Clean rows: {quality.iloc[0]['rows_after']}")
    st.metric("Rows without a room", f"{quality.iloc[0]['missing_room_pct']:.1f}%")
    st.plotly_chart(px.pie(names=["Trusted", "Needs review"],
                           values=[quality.iloc[0]["trusted_pct"], quality.iloc[0]["flagged_pct"]],
                           title="Data quality"), use_container_width=True)
    rule = st.selectbox("Filter cleaning rule", ["All"] + sorted(cleaning["rule"].dropna().unique()))
    shown = cleaning if rule == "All" else cleaning[cleaning["rule"] == rule]
    st.dataframe(shown)
    download(shown, "Cleaning log")

elif page == "Rooms":
    st.title("Rooms")
    wings = st.multiselect("Wing", sorted(room["wing"].dropna().unique()), default=sorted(room["wing"].dropna().unique()))
    filtered = room[room["wing"].isin(wings)]
    st.plotly_chart(px.bar(filtered.sort_values("utilization", ascending=False),
                           x="room", y="utilization", title="Room utilization",
                           labels={"x": "Room", "utilization": "Occupied fraction"}),
                    use_container_width=True)
    st.plotly_chart(px.bar(filtered.sort_values("idle_hours", ascending=False),
                           x="room", y="idle_hours", title="Idle room-hours"),
                    use_container_width=True)
    cluster_view = clusters.merge(filtered, on="room", how="inner")
    st.dataframe(cluster_view)
    download(cluster_view, "Room analysis")

elif page == "Flow":
    st.title("Student Flow")
    day = st.selectbox("Day", sorted(flows["day"].unique()))
    hour = st.slider("Hour", 8, 17, 10)
    subset = flows[(flows["day"] == day) & (flows["from_hour"] == hour)]
    if not subset.empty:
        counts = subset.groupby(["from_wing", "to_wing"])["students"].sum().reset_index()
        labels = list(pd.unique(counts[["from_wing", "to_wing"]].values.ravel()))
        index = {v: i for i, v in enumerate(labels)}
        import plotly.graph_objects as go
        fig = go.Figure(go.Sankey(
            node=dict(label=labels),
            link=dict(source=[index[a] for a in counts["from_wing"]],
                      target=[index[b] for b in counts["to_wing"]],
                      value=counts["students"])))
        fig.update_layout(title=f"Wing-to-wing movement: {day} {hour}:00")
        st.plotly_chart(fig, use_container_width=True)
    st.dataframe(subset)
    download(subset, "Flow")

elif page == "Free Time":
    st.title("Free Time / Canteen & Library Pressure")
    overall = slot[slot["wing"] == "ALL"]
    st.plotly_chart(px.line(overall, x="hour", y="free_students", color="day",
                            markers=True, title="Assumption-based free students by hour",
                            labels={"hour": "Hour", "free_students": "Free students"}),
                    use_container_width=True)
    st.plotly_chart(px.histogram(division, x="longest_gap", nbins=10,
                                 title="Division gap length distribution"),
                    use_container_width=True)
    st.caption("Assumption-based badge: free-student counts use 66 students per division.")
    download(overall, "Free student data")

elif page == "Faculty":
    st.title("Faculty")
    st.plotly_chart(px.bar(faculty.groupby("faculty", as_index=False)["hours_per_day"].sum(),
                           x="faculty", y="hours_per_day", title="Faculty teaching hours"),
                    use_container_width=True)
    st.dataframe(faculty.sort_values("max_consecutive", ascending=False))
    download(faculty, "Faculty load")

elif page == "Timetable Explorer":
    st.title("Timetable Explorer")
    selector = st.radio("Select by", ["Division", "Faculty", "Room"], horizontal=True)
    field = {"Division": "division", "Faculty": "faculty", "Room": "room"}[selector]
    value = st.selectbox(selector, sorted(clean[field].dropna().astype(str).unique()))
    shown = clean[clean[field].astype(str).eq(value)]
    grid = shown.groupby(["day", "start_hour"]).size().reset_index(name="sessions")
    st.dataframe(shown.sort_values(["day", "start_hour"]))
    download(shown, "Timetable selection")

elif page == "ML Insights":
    st.title("ML Insights")
    st.plotly_chart(px.scatter(clusters, x="pca1", y="pca2", color="cluster",
                               hover_name="room", title="PCA room clusters"),
                    use_container_width=True)
    st.dataframe(anomalies)
    st.plotly_chart(px.bar(model_results, x="model", y="MAE", color="target",
                           barmode="group", title="Model comparison: MAE"),
                    use_container_width=True)
    st.plotly_chart(px.bar(importance.sort_values("importance", ascending=True),
                           x="importance", y="feature", orientation="h",
                           title="Permutation feature importance"),
                    use_container_width=True)
    st.caption("These models learn timetable structure; they do not forecast observed behaviour.")
    download(model_results, "Model results")

elif page == "Predict":
    st.title("Predict")
    day = st.selectbox("Day", sorted(slot["day"].unique()))
    hour = st.number_input("Hour", 8, 17, 10)
    wing = st.selectbox("Wing", sorted(slot["wing"].unique()))
    row = slot[(slot["day"] == day) & (slot["hour"] == hour) & (slot["wing"] == wing)]
    if not row.empty:
        c1, c2 = st.columns(2)
        c1.metric("Predicted/structured students", int(row.iloc[0]["students_in_class"]))
        c2.metric("Free students (assumption-based)", int(row.iloc[0]["free_students"]))
    download(slot, "Demand predictions")

elif page == "What-If Simulator":
    st.title("What-If Simulator")
    event_id = st.selectbox("Event", clean["row_id"].tolist())
    day = st.selectbox("New day", ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"])
    hour = st.slider("New hour", 8, 17, 10)
    room_id = st.text_input("New room", "1324")
    if st.button("Run scenario"):
        from src.campusflow.whatif import append_scenario, scenario_report
        result = scenario_report(clean, event_id, day, hour, room_id)
        append_scenario(event_id, day, hour, room_id, result)
        if result["valid"]:
            st.metric("Peak CCS delta", f"{result['delta_peak_ccs']:.2f}")
            st.success(result["verdict"])
        else:
            st.error(result["reason"])
    st.subheader("Suggested moves")
    if st.button("Suggest top 5 moves"):
        from src.campusflow.whatif import suggest_moves
        suggestions = suggest_moves(clean, top_n=5)
        st.session_state["suggested_moves"] = suggestions
    if "suggested_moves" in st.session_state:
        suggestions = st.session_state["suggested_moves"]
        st.dataframe(suggestions)
        download(suggestions, "Suggested moves")
    st.subheader("Scenario history")
    scenarios = pd.read_csv("outputs/scenarios.csv") if Path("outputs/scenarios.csv").exists() else pd.DataFrame()
    st.dataframe(scenarios)
    download(scenarios, "Scenarios")

else:
    st.title("Methodology")
    report = Path("docs/PROJECT_REPORT.md")
    st.markdown(report.read_text() if report.exists() else "Run python run_all.py to generate the report.")
    dictionary = Path("docs/data_dictionary.md")
    st.markdown(dictionary.read_text() if dictionary.exists() else "Data dictionary not yet generated.")
