from datetime import date

import pandas as pd

from src.campusflow.synthetic_crowd import (
    MODEL_FEATURES,
    generate_venue_crowd_dataset,
    train_venue_crowd_model,
)


def test_synthetic_venue_history_is_repeatable_and_labeled():
    first = generate_venue_crowd_dataset(date(2025, 1, 1), date(2025, 1, 7), seed=8)
    second = generate_venue_crowd_dataset(date(2025, 1, 1), date(2025, 1, 7), seed=8)

    pd.testing.assert_frame_equal(first, second)
    assert set(first["venue"]) == {"Library", "Food Canteen", "Fruit Canteen"}
    assert set(first["data_origin"]) <= {
        "synthetic", "synthetic schedule closure"
    }
    assert first["people_present"].ge(0).all()
    assert set(first["crowd_level"]) <= {
        "Closed", "Low", "Moderate", "High", "Very high"
    }
    assert first.groupby(["date", "venue"]).size().eq(24).all()
    closed = first[~first["is_open"]]
    assert closed["people_present"].eq(0).all()
    assert set(closed["crowd_level"]) == {"Closed"}
    assert first.loc[first["is_open"], "hour"].between(8, 17).all()
    assert "people_present" not in MODEL_FEATURES
    assert "crowd_level" not in MODEL_FEATURES


def test_venue_forecast_uses_later_dates_and_reports_validation():
    history = generate_venue_crowd_dataset(date(2025, 1, 1), date(2025, 3, 31))
    results, validation, forecast, features, model_bundle, test_start, test_end = (
        train_venue_crowd_model(
            history, date(2025, 4, 1), forecast_days=3, n_estimators=12
        )
    )

    assert test_start > history["date"].min()
    assert test_end == history["date"].max()
    assert pd.to_datetime(validation["date"]).max() <= pd.to_datetime(test_end)
    assert pd.to_datetime(forecast["date"]).min() > pd.to_datetime(test_end)
    assert forecast.groupby(["date", "venue"]).size().eq(24).all()
    forecast_closed = forecast[~forecast["is_open"]]
    assert forecast_closed["predicted_people"].eq(0).all()
    assert set(forecast_closed["crowd_level"]) == {"Closed"}
    assert set(results["model"]) == {
        "same_venue_hour_weekday_mean", "LinearRegression",
        "DecisionTree", "RandomForest",
    }
    assert set(results["scope"]) == {
        "All venues", "Library", "Food Canteen", "Fruit Canteen"
    }
    assert forecast["predicted_people"].ge(0).all()
    assert validation["hour"].between(8, 17).all()
    assert validation["residual"].eq(
        validation["predicted_people"] - validation["actual_people"]
    ).all()
    assert {"MAE", "MSE", "RMSE", "R2", "n_train", "n_eval"} <= set(results.columns)
    assert results["n_train"].gt(0).all()
    assert results["n_eval"].gt(0).all()
    assert not features.empty
    assert model_bundle["training_data_origin"] == "synthetic"
