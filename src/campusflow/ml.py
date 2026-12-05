import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans, DBSCAN
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest, RandomForestRegressor, GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.inspection import permutation_importance
import joblib


def room_clusters(room_features, max_k=6):
    numeric = ["utilization", "idle_hours", "peak_hour_share", "avg_headcount",
               "distinct_divisions", "lab_share"]
    data = room_features[numeric].fillna(0)
    scaled = StandardScaler().fit_transform(data)
    ks = list(range(2, min(max_k, len(data)) + 1))
    elbow, silhouettes = [], []
    from sklearn.metrics import silhouette_score
    labels_by_k = {}
    for k in ks:
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = model.fit_predict(scaled)
        labels_by_k[k] = labels
        elbow.append(model.inertia_)
        silhouettes.append(silhouette_score(scaled, labels) if k < len(data) else 0)
    best_k = ks[int(np.argmax(silhouettes))] if ks else 2
    final = KMeans(n_clusters=best_k, random_state=42, n_init=10)
    labels = final.fit_predict(scaled)
    db = DBSCAN(eps=1.4, min_samples=3).fit_predict(scaled)
    pca = PCA(n_components=2).fit_transform(scaled)
    return pd.DataFrame({"room": room_features["room"], "cluster": labels,
                         "dbscan": db, "pca1": pca[:, 0], "pca2": pca[:, 1]}), \
           pd.DataFrame({"k": ks, "inertia": elbow, "silhouette": silhouettes})


def slot_clusters(slot_features):
    overall = slot_features[slot_features["wing"].eq("ALL")].copy()
    numeric = ["students_in_class", "transition_load_in", "btb_penalty",
               "free_students", "room_density", "CCS"]
    data = overall[numeric].fillna(0)
    scaled = StandardScaler().fit_transform(data)
    model = KMeans(n_clusters=min(3, len(overall)), random_state=42, n_init=10)
    labels = model.fit_predict(scaled)
    pca = PCA(n_components=2).fit_transform(scaled)
    db = DBSCAN(eps=1.5, min_samples=3).fit_predict(scaled)
    result = overall[["day", "hour", "CCS"]].copy()
    result["cluster"] = labels
    result["dbscan"] = db
    result["pca1"] = pca[:, 0]
    result["pca2"] = pca[:, 1]
    return result


def anomalies(division_features, slot_features):
    numeric = ["class_hours", "num_gaps", "longest_gap", "cross_wing_moves",
               "walking_penalty", "max_consecutive_hours"]
    data = division_features[numeric].fillna(0)
    scaled = StandardScaler().fit_transform(data)
    iso = IsolationForest(contamination=.1, random_state=42).fit_predict(scaled)
    zscore = ((data - data.mean()).abs() > 2 * data.std()).any(axis=1).astype(int)
    zscore = pd.Series(np.where(zscore == 1, -1, 1), index=data.index)
    result = division_features[["division", "day"]].copy()
    result["isolation_forest"] = iso
    result["zscore_iqr"] = zscore.values
    result["reason"] = [
        "; ".join([c for c in numeric if abs((data.iloc[i][c] - data[c].mean()) /
                                             (data[c].std() or 1)) > 1.5])
        for i in range(len(data))
    ]
    return result


def train_demand(slot_features):
    overall = slot_features[slot_features["wing"].eq("ALL")].copy()
    day_order = ["Monday", "Tuesday", "Wednesday", "Thursday",
                 "Friday", "Saturday", "Sunday"]
    overall["hour_sin"] = np.sin(2 * np.pi * overall["hour"] / 24)
    overall["hour_cos"] = np.cos(2 * np.pi * overall["hour"] / 24)
    day_code = pd.Categorical(overall["day"], categories=day_order).codes
    overall["day_sin"] = np.sin(2 * np.pi * day_code / 7)
    overall["day_cos"] = np.cos(2 * np.pi * day_code / 7)
    features_by_target = {
        "students_in_class": ["hour_sin", "hour_cos", "day_sin", "day_cos"],
        "free_students": ["hour_sin", "hour_cos", "day_sin", "day_cos"],
    }
    estimators = [
        ("Ridge", Ridge()),
        ("RandomForest", RandomForestRegressor(n_estimators=100, random_state=42)),
        ("GradientBoosting", GradientBoostingRegressor(random_state=42)),
    ]
    logo = LeaveOneGroupOut()
    groups = overall["day"]
    rows = []
    predictions = []
    importance_rows = []
    best_model = None
    best_mae = float("inf")

    def metrics(actual, predicted):
        nonzero = actual != 0
        mse = mean_squared_error(actual, predicted)
        return {
            "MAE": mean_absolute_error(actual, predicted),
            "MSE": mse,
            "RMSE": mse ** .5,
            "R2": r2_score(actual, predicted),
            "MAPE": (np.abs((actual[nonzero] - predicted[nonzero]) /
                            actual[nonzero]).mean() * 100) if nonzero.any() else np.nan,
            "n_eval": len(actual),
        }

    for target, features in features_by_target.items():
        X = overall[features].fillna(0)
        y = overall[target].astype(float)
        model_oof = {}
        mean_oof = np.full(len(overall), np.nan)

        for train, test in logo.split(X, y, groups):
            train_by_hour = overall.iloc[train].groupby("hour")[target].mean()
            mean_oof[test] = overall.iloc[test]["hour"].map(train_by_hour).fillna(
                y.iloc[train].mean()).to_numpy()
            for name, estimator in estimators:
                estimator.fit(X.iloc[train], y.iloc[train])
                if name not in model_oof:
                    model_oof[name] = np.full(len(overall), np.nan)
                model_oof[name][test] = estimator.predict(X.iloc[test])

        hour_lookup = overall.set_index(["day", "hour"])[target]
        previous_day = dict(zip(day_order[1:], day_order[:-1]))
        previous_hour = []
        previous_day_values = []
        for row in overall.itertuples():
            previous_hour.append(
                float(hour_lookup.get((row.day, row.hour - 1), 0.0))
                if row.hour > 8 else 0.0
            )
            previous = previous_day.get(row.day)
            previous_day_values.append(
                hour_lookup.get((previous, row.hour), np.nan)
                if previous is not None else np.nan
            )
        baselines = {
            "same_hour_mean": (mean_oof, np.isfinite(mean_oof)),
            "previous_hour": (np.asarray(previous_hour), np.ones(len(overall), dtype=bool)),
            "same_hour_previous_day": (
                np.asarray(previous_day_values, dtype=float),
                np.isfinite(previous_day_values)),
        }
        for name, (predicted, valid) in baselines.items():
            result = metrics(y.to_numpy()[valid], predicted[valid])
            rows.append({"target": target, "model": name, **result})
            predictions.append(pd.DataFrame({
                "day": overall.loc[valid, "day"].to_numpy(),
                "hour": overall.loc[valid, "hour"].to_numpy(),
                "actual": y.to_numpy()[valid], "predicted": predicted[valid],
                "target": target, "model": name,
            }))

        for name, predicted in model_oof.items():
            result = metrics(y.to_numpy(), predicted)
            rows.append({"target": target, "model": name, **result})
            predictions.append(pd.DataFrame({
                "day": overall["day"].to_numpy(), "hour": overall["hour"].to_numpy(),
                "actual": y.to_numpy(), "predicted": predicted,
                "target": target, "model": name,
            }))
            if target == "students_in_class" and result["MAE"] < best_mae:
                best_mae = result["MAE"]
                best_model = (name, estimators[[n for n, _ in estimators].index(name)][1])

        if target == "students_in_class":
            final_name, final_template = best_model
            final_model = final_template.fit(X, y)
            if hasattr(final_model, "feature_importances_"):
                importance_values = final_model.feature_importances_
            else:
                importance_values = np.abs(final_model.coef_)
            importance_rows.extend([
                {"target": target, "feature": feature, "importance": float(value)}
                for feature, value in zip(features, importance_values)
            ])

    import os
    os.makedirs("models", exist_ok=True)
    joblib.dump(final_model, "models/demand_model.joblib")
    feature_rows = [
        {"target": target, "feature": feature, "direct_target_component": False}
        for target, features in features_by_target.items()
        for feature in features
    ]
    pd.DataFrame(feature_rows).to_csv("outputs/model_features.csv", index=False)
    return (pd.DataFrame(rows), pd.concat(predictions, ignore_index=True),
            pd.DataFrame(importance_rows))
