from datetime import date, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.tree import DecisionTreeRegressor


VENUES = {
    "Library": {
        "capacity": 150,
        "weekday_hours": range(8, 22),
        "weekend_hours": range(8, 22),
        "hour_profile": {
            8: .25, 9: .38, 10: .53, 11: .65, 12: .60, 13: .49, 14: .64,
            15: .75, 16: .82, 17: .76, 18: .68, 19: .75, 20: .80, 21: .55,
        },
        "day_factors": [.86, .97, 1.0, 1.04, .94, .73, .58],
        "exam_factor": 1.27,
        "season_phase": .2,
    },
    "Food Canteen": {
        "capacity": 90,
        "weekday_hours": range(8, 19),
        "weekend_hours": range(9, 17),
        "hour_profile": {
            8: .25, 9: .36, 10: .30, 11: .48, 12: .82, 13: .94, 14: .60,
            15: .38, 16: .65, 17: .56, 18: .40,
        },
        "day_factors": [.90, .98, 1.0, 1.04, .94, .70, .46],
        "exam_factor": 1.04,
        "season_phase": 1.7,
    },
    "Fruit Canteen": {
        "capacity": 30,
        "weekday_hours": range(10, 19),
        "weekend_hours": range(10, 16),
        "hour_profile": {
            10: .34, 11: .49, 12: .65, 13: .60, 14: .68, 15: .78,
            16: .68, 17: .56, 18: .38,
        },
        "day_factors": [.92, .98, 1.0, 1.02, .96, .77, .60],
        "exam_factor": 1.02,
        "season_phase": 3.1,
    },
}

MODEL_FEATURES = [
    "venue", "hour_sin", "hour_cos", "weekday_sin", "weekday_cos",
    "is_weekend", "is_exam_period", "year_sin", "year_cos",
]
TARGET = "people_present"
DEFAULT_CAMPUS_START_HOUR = 8
DEFAULT_CAMPUS_END_HOUR = 18


def _is_exam_period(day):
    return (
        (day.month == 3 and 8 <= day.day <= 21)
        or (day.month == 5 and 10 <= day.day <= 24)
        or (day.month == 10 and 8 <= day.day <= 21)
        or (day.month == 12 and 1 <= day.day <= 15)
    )


def _calendar_features(day, venue, hour, campus_start_hour, campus_end_hour):
    config = VENUES[venue]
    year_length = 366 if pd.Timestamp(day).is_leap_year else 365
    year_position = (day.timetuple().tm_yday - 1) / year_length
    weekday_position = day.weekday() / 7
    return {
        "date": day.isoformat(),
        "venue": venue,
        "hour": hour,
        "day_of_week": day.strftime("%A"),
        "is_weekend": day.weekday() >= 5,
        "is_exam_period": _is_exam_period(day),
        "is_open": hour in _open_hours(
            day, config, campus_start_hour, campus_end_hour
        ),
        "capacity": config["capacity"],
        "hour_sin": np.sin(2 * np.pi * hour / 24),
        "hour_cos": np.cos(2 * np.pi * hour / 24),
        "weekday_sin": np.sin(2 * np.pi * weekday_position),
        "weekday_cos": np.cos(2 * np.pi * weekday_position),
        "year_sin": np.sin(2 * np.pi * year_position),
        "year_cos": np.cos(2 * np.pi * year_position),
    }


def _open_hours(day, config, campus_start_hour, campus_end_hour):
    venue_hours = config["weekend_hours"] if day.weekday() >= 5 else config["weekday_hours"]
    return range(max(campus_start_hour, venue_hours.start),
                 min(campus_end_hour, venue_hours.stop))


def _future_rows(start_date, days, campus_start_hour, campus_end_hour):
    rows = []
    for offset in range(days):
        day = start_date + timedelta(days=offset)
        for venue in VENUES:
            for hour in range(24):
                rows.append(_calendar_features(
                    day, venue, hour, campus_start_hour, campus_end_hour
                ))
    return pd.DataFrame(rows)


def generate_venue_crowd_dataset(
    start_date,
    end_date,
    seed=42,
    campus_start_hour=DEFAULT_CAMPUS_START_HOUR,
    campus_end_hour=DEFAULT_CAMPUS_END_HOUR,
):
    """Create reproducible hourly occupancy records for a synthetic campus."""
    start = pd.Timestamp(start_date).date()
    end = pd.Timestamp(end_date).date()
    if end < start:
        raise ValueError("end_date must be on or after start_date")
    if not 0 <= campus_start_hour < campus_end_hour <= 24:
        raise ValueError("Campus hours must satisfy 0 <= start < end <= 24")

    rng = np.random.default_rng(seed)
    rows = []
    for day in pd.date_range(start, end, freq="D").date:
        for venue, config in VENUES.items():
            daily_shock = rng.normal(0, .045)
            for hour in range(24):
                row = _calendar_features(
                    day, venue, hour, campus_start_hour, campus_end_hour
                )
                if not row["is_open"]:
                    row[TARGET] = 0
                    row["crowd_fraction"] = 0.0
                    row["crowd_level"] = "Closed"
                    row["data_origin"] = "synthetic schedule closure"
                    rows.append(row)
                    continue
                season_position = (day.timetuple().tm_yday - 1) / 365.25
                seasonal_factor = 1 + .055 * np.sin(
                    2 * np.pi * season_position + config["season_phase"]
                )
                exam_factor = config["exam_factor"] if row["is_exam_period"] else 1.0
                expected_fraction = (
                    config["hour_profile"][hour]
                    * config["day_factors"][day.weekday()]
                    * seasonal_factor
                    * exam_factor
                )
                expected = config["capacity"] * expected_fraction * (1 + daily_shock)
                observed = int(round(rng.normal(expected, max(2, config["capacity"] * .045))))
                row[TARGET] = int(np.clip(observed, 0, round(config["capacity"] * 1.1)))
                row["crowd_fraction"] = row[TARGET] / config["capacity"]
                row["crowd_level"] = crowd_level(row[TARGET], config["capacity"])
                row["data_origin"] = "synthetic"
                rows.append(row)

    return pd.DataFrame(rows).sort_values(
        ["date", "venue", "hour"], ignore_index=True
    )


def crowd_level(people, capacity):
    fraction = people / capacity
    if fraction < .35:
        return "Low"
    if fraction < .65:
        return "Moderate"
    if fraction < .85:
        return "High"
    return "Very high"


def _feature_matrix(frame, columns=None):
    matrix = pd.get_dummies(
        frame[MODEL_FEATURES], columns=["venue"], dtype=float
    )
    if columns is not None:
        matrix = matrix.reindex(columns=columns, fill_value=0)
    return matrix


def _metrics(actual, predicted):
    mse = mean_squared_error(actual, predicted)
    return {
        "MAE": mean_absolute_error(actual, predicted),
        "MSE": mse,
        "RMSE": mse ** .5,
        "R2": r2_score(actual, predicted) if len(actual) > 1 else np.nan,
        "n_eval": len(actual),
    }


def train_venue_crowd_model(history, forecast_start, forecast_days=7,
                            n_estimators=120,
                            campus_start_hour=DEFAULT_CAMPUS_START_HOUR,
                            campus_end_hour=DEFAULT_CAMPUS_END_HOUR):
    """Evaluate chronologically, then fit on all history for future forecasts."""
    if history.empty:
        raise ValueError("Crowd history must not be empty")
    frame = history.copy()
    frame["date"] = pd.to_datetime(frame["date"])
    if "is_open" not in frame:
        raise ValueError("Crowd history must include an is_open schedule column")
    frame["is_open"] = frame["is_open"].astype(bool)
    open_frame = frame[frame["is_open"]].copy()
    unique_dates = sorted(frame["date"].unique())
    if len(unique_dates) < 70:
        raise ValueError("At least 70 distinct dates are required for time-based evaluation")

    split_index = max(1, min(len(unique_dates) - 1, int(len(unique_dates) * .8)))
    cutoff = unique_dates[split_index]
    train = open_frame[open_frame["date"] < cutoff].copy()
    test = open_frame[open_frame["date"] >= cutoff].copy()
    if train.empty or test.empty:
        raise ValueError("Could not create chronological train and evaluation periods")

    x_train = _feature_matrix(train)
    x_test = _feature_matrix(test, x_train.columns)
    y_train = train[TARGET].astype(float)
    y_test = test[TARGET].astype(float)
    estimators = {
        "LinearRegression": LinearRegression(),
        "DecisionTree": DecisionTreeRegressor(
            max_depth=12, min_samples_leaf=5, random_state=42
        ),
        "RandomForest": RandomForestRegressor(
            n_estimators=n_estimators,
            min_samples_leaf=4,
            max_features=.9,
            random_state=42,
            n_jobs=1,
        ),
    }
    predictions_by_model = {}
    for model_name, estimator in estimators.items():
        estimator.fit(x_train, y_train)
        predictions_by_model[model_name] = np.clip(
            estimator.predict(x_test), 0, test["capacity"].to_numpy() * 1.1
        )

    by_venue_hour_day = train.groupby(
        ["venue", "hour", "day_of_week"]
    )[TARGET].mean()
    by_venue_hour = train.groupby(["venue", "hour"])[TARGET].mean()
    overall_mean = float(y_train.mean())
    baseline_predictions = np.asarray([
        by_venue_hour_day.get((row.venue, row.hour, row.day_of_week),
                              by_venue_hour.get((row.venue, row.hour), overall_mean))
        for row in test.itertuples()
    ])

    result_rows = []
    prediction_rows = []
    predictions_by_model = {
        "same_venue_hour_weekday_mean": baseline_predictions,
        **predictions_by_model,
    }
    for model_name, predictions in predictions_by_model.items():
        for scope, mask in [("All venues", np.ones(len(test), dtype=bool))] + [
            (venue, test["venue"].to_numpy() == venue) for venue in VENUES
        ]:
            scores = _metrics(y_test.to_numpy()[mask], predictions[mask])
            train_count = len(train) if scope == "All venues" else int(
                train["venue"].eq(scope).sum()
            )
            result_rows.append({
                "scope": scope,
                "model": model_name,
                "n_train": train_count,
                "test_start": pd.Timestamp(test.loc[mask, "date"].min()).strftime("%Y-%m-%d"),
                "test_end": pd.Timestamp(test.loc[mask, "date"].max()).strftime("%Y-%m-%d"),
                **scores,
            })
        prediction_rows.append(pd.DataFrame({
            "date": test["date"].dt.strftime("%Y-%m-%d").to_numpy(),
            "venue": test["venue"].to_numpy(),
            "hour": test["hour"].to_numpy(),
            "actual_people": y_test.to_numpy(),
            "predicted_people": np.rint(predictions).astype(int),
            "residual": np.rint(predictions).astype(int) - y_test.to_numpy(),
            "capacity": test["capacity"].to_numpy(),
            "model": model_name,
        }))

    final_model = RandomForestRegressor(
        n_estimators=n_estimators,
        min_samples_leaf=4,
        max_features=.9,
        random_state=42,
        n_jobs=1,
    ).fit(_feature_matrix(open_frame), open_frame[TARGET].astype(float))
    future = _future_rows(
        pd.Timestamp(forecast_start).date(), forecast_days,
        campus_start_hour, campus_end_hour,
    )
    future_matrix = _feature_matrix(future, x_train.columns)
    open_future = future["is_open"]
    future["predicted_people"] = 0
    future.loc[open_future, "predicted_people"] = np.rint(
        np.clip(final_model.predict(future_matrix.loc[open_future]), 0, None)
    ).astype(int)
    future["crowd_fraction"] = future["predicted_people"] / future["capacity"]
    future["crowd_level"] = [
        crowd_level(people, capacity) if is_open else "Closed"
        for people, capacity, is_open in zip(
            future["predicted_people"], future["capacity"], future["is_open"]
        )
    ]
    future["data_origin"] = np.where(
        future["is_open"], "synthetic forecast", "synthetic schedule closure"
    )

    importance = pd.DataFrame({
        "feature": x_train.columns,
        "importance": final_model.feature_importances_,
    }).sort_values("importance", ascending=False, ignore_index=True)

    model_bundle = {
        "model": final_model,
        "feature_columns": list(x_train.columns),
        "input_features": MODEL_FEATURES,
        "training_data_origin": "synthetic",
        "model_name": "RandomForest",
        "parameters": {
            "n_estimators": n_estimators,
            "min_samples_leaf": 4,
            "max_features": .9,
            "random_state": 42,
        },
    }
    return (
        pd.DataFrame(result_rows),
        pd.concat(prediction_rows, ignore_index=True),
        future.sort_values(["date", "venue", "hour"], ignore_index=True),
        importance,
        model_bundle,
        pd.Timestamp(test["date"].min()).strftime("%Y-%m-%d"),
        pd.Timestamp(test["date"].max()).strftime("%Y-%m-%d"),
    )


def write_synthetic_crowd_outputs(as_of=None, history_days=730, forecast_days=7):
    """Generate the demo data, train/evaluate the model, and persist its artifacts."""
    as_of = pd.Timestamp(as_of or date.today()).date()
    assumptions_path = Path(__file__).resolve().parents[2] / "config" / "assumptions.yaml"
    assumptions = yaml.safe_load(assumptions_path.read_text(encoding="utf-8"))
    campus_start_hour = int(str(assumptions["day_start"]).split(":")[0])
    campus_end_hour = int(str(assumptions["day_end"]).split(":")[0])
    history_start = as_of - timedelta(days=history_days)
    history_end = as_of - timedelta(days=1)
    history = generate_venue_crowd_dataset(
        history_start, history_end,
        campus_start_hour=campus_start_hour,
        campus_end_hour=campus_end_hour,
    )
    results, validation, forecast, features, model_bundle, test_start, test_end = (
        train_venue_crowd_model(
            history, as_of, forecast_days,
            campus_start_hour=campus_start_hour,
            campus_end_hour=campus_end_hour,
        )
    )

    import os
    os.makedirs("data/synthetic", exist_ok=True)
    os.makedirs("outputs", exist_ok=True)
    os.makedirs("models", exist_ok=True)
    history.to_csv("data/synthetic/venue_crowd_history.csv", index=False)
    results.to_csv("outputs/venue_crowd_model_results.csv", index=False)
    validation.to_csv("outputs/venue_crowd_validation.csv", index=False)
    forecast.to_csv("outputs/venue_crowd_forecast.csv", index=False)
    features.to_csv("outputs/venue_crowd_model_features.csv", index=False)
    joblib.dump(model_bundle, "models/venue_crowd_model.joblib")
    return {
        "history_rows": len(history),
        "test_start": test_start,
        "test_end": test_end,
        "forecast_rows": len(forecast),
        "results": results,
    }
