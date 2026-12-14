"""Compare four models on fixed NYC chronological splits and register the validation winner."""
import hashlib
import json
import os
from pathlib import Path

import joblib
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
import yaml
from mlflow.tracking import MlflowClient
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, median_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed" / "nyc_tlc_yellow_2024_q1"
REPORTS = ROOT / "ml" / "reports"
SERVING = ROOT / "ml" / "serving"
FEATURES = ["PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday"]
TARGET = "duree_reelle_minutes"
REGISTRY_NAME = "DiniMeak_NYC_TLC_Duration_Experimental"
EXPERIMENT_NAME = "dini-meak-nyc-tlc-duration-experimental"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def metrics(y: pd.Series, predicted: np.ndarray) -> dict[str, float]:
    return {"mae_min": float(mean_absolute_error(y, predicted)),
            "median_ae_min": float(median_absolute_error(y, predicted)),
            "bias_min": float(np.mean(predicted - y.to_numpy()))}


def segment_rows(frame: pd.DataFrame, predicted: np.ndarray, model_name: str) -> list[dict]:
    result = frame.copy()
    result["predicted"] = predicted
    result["error_abs"] = (result["predicted"] - result[TARGET]).abs()
    result["error_signed"] = result["predicted"] - result[TARGET]
    segments = {
        "peak_hour": result["pickup_hour"].between(7, 9) | result["pickup_hour"].between(16, 19),
        "weekend": result["pickup_weekday"].ge(5),
        "same_zone": result["PULocationID"].eq(result["DOLocationID"]),
        "observed_over_180_min": result[TARGET].gt(180),
    }
    rows = []
    for segment, mask in segments.items():
        for label, subset in (("yes", result.loc[mask]), ("no", result.loc[~mask])):
            rows.append({"model": model_name, "segment": segment, "value": label, "n": len(subset),
                         "mae_min": float(subset["error_abs"].mean()) if len(subset) else None,
                         "bias_min": float(subset["error_signed"].mean()) if len(subset) else None,
                         "low_support": len(subset) < 30})
    return rows


def local_sensitivity(model: Pipeline, row: pd.DataFrame, reference: dict) -> dict:
    base = float(model.predict(row)[0])
    changes = []
    for feature in FEATURES:
        changed = row.copy()
        changed.loc[changed.index[0], feature] = reference[feature]
        alternate = float(model.predict(changed)[0])
        changes.append({"feature": feature, "reference_value": reference[feature],
                        "prediction_with_reference_min": alternate, "delta_min": base - alternate})
    return {"prediction_min": base, "method": "one_feature_at_a_time_reference_replacement",
            "additive": False, "features": changes}


def main():
    if not os.environ.get("AWS_ACCESS_KEY_ID") or not os.environ.get("AWS_SECRET_ACCESS_KEY"):
        raise RuntimeError("Load scripts/ml-shell-env.ps1 before training; MLflow artifacts use RustFS")
    params = yaml.safe_load((ROOT / "ml" / "params.yaml").read_text(encoding="utf-8"))
    prep_report = json.loads((PROCESSED / "preparation_report.json").read_text(encoding="utf-8"))
    frames = {name: pd.read_parquet(PROCESSED / f"{name}.parquet") for name in ("train", "validation", "test")}
    REPORTS.mkdir(parents=True, exist_ok=True)
    SERVING.mkdir(parents=True, exist_ok=True)
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(ROOT / 'ml' / 'mlflow.db').as_posix()}")
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient()
    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        experiment_id = client.create_experiment(EXPERIMENT_NAME,
            artifact_location="s3://dini-meak-mlflow/nyc-tlc-duration")
    else:
        experiment_id = experiment.experiment_id
        if not experiment.artifact_location.startswith("s3://dini-meak-mlflow/"):
            raise RuntimeError("Existing MLflow experiment has unexpected artifact store")
    constructors = {
        "simple_reference": DummyRegressor(strategy="median"),
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(**params["models"]["random_forest"], random_state=params["seed"]),
        "gradient_boosting": GradientBoostingRegressor(**params["models"]["gradient_boosting"], random_state=params["seed"]),
    }
    train = frames["train"]
    validation = frames["validation"]
    test = frames["test"]
    fitted = {}
    run_ids = {}
    model_uris = {}
    validation_rows = []
    for name, estimator in constructors.items():
        preprocessor = ColumnTransformer([
            ("zones", OneHotEncoder(handle_unknown="ignore"), ["PULocationID", "DOLocationID"]),
            ("time", StandardScaler(with_mean=False), ["pickup_hour", "pickup_weekday"]),
        ], sparse_threshold=1.0)
        model = Pipeline([("preprocess", preprocessor), ("regressor", estimator)])
        with mlflow.start_run(experiment_id=experiment_id, run_name=name) as run:
            mlflow.set_tags({"domain": "NYC_TLC", "validated_for_morocco": "false", "split": "chronological_2024_q1",
                             "selection_rule": "minimum_validation_MAE_minutes"})
            mlflow.log_params({"model_name": name, "seed": params["seed"],
                               "features": ",".join(FEATURES), "target": TARGET,
                               "train_rows": len(train), "validation_rows": len(validation), "test_rows": len(test)})
            for key, value in estimator.get_params().items():
                if isinstance(value, (str, int, float, bool)) and value is not None:
                    mlflow.log_param(f"model_{key}", value)
            for split in prep_report["splits"]:
                mlflow.log_param(f"{split['name']}_source_sha256", split["source_sha256"])
                mlflow.log_param(f"{split['name']}_processed_sha256", split["output_sha256"])
                mlflow.log_input(mlflow.data.from_pandas(frames[split["name"]][FEATURES + [TARGET]],
                    source=split["source_url"], name=f"nyc_tlc_{split['name']}"), context=split["name"])
            model.fit(train[FEATURES], train[TARGET])
            predicted = np.maximum(0.0, model.predict(validation[FEATURES]))
            result = metrics(validation[TARGET], predicted)
            mlflow.log_metrics({f"validation_{key}": value for key, value in result.items()})
            mlflow.log_artifact(str(PROCESSED / "preparation_report.json"), artifact_path="data")
            mlflow.log_artifact(str(ROOT / "ml" / "params.yaml"), artifact_path="config")
            model_info = mlflow.sklearn.log_model(model, name="model", input_example=train[FEATURES].head(2),
                metadata={"domain": "NYC_TLC", "validated_for_morocco": False,
                          "target_unit": "minutes", "features": FEATURES},
                skops_trusted_types=["sklearn.tree._tree.Tree"] if name in ("random_forest", "gradient_boosting") else None)
            run_ids[name] = run.info.run_id
            model_uris[name] = model_info.model_uri
            fitted[name] = model
            validation_rows.append({"model": name, **{f"validation_{key}": value for key, value in result.items()}})
            print(name, "validation MAE", result["mae_min"], "minutes")
    winner = min(validation_rows, key=lambda item: item["validation_mae_min"])["model"]
    comparison = []
    segments = []
    for row in validation_rows:
        name = row["model"]
        model = fitted[name]
        predicted = np.maximum(0.0, model.predict(test[FEATURES]))
        score = metrics(test[TARGET], predicted)
        comparison.append({**row, **{f"test_{key}": value for key, value in score.items()},
                           "selected_by_validation": name == winner, "run_id": run_ids[name]})
        segments.extend(segment_rows(test, predicted, name))
        predictions = test[["pickup_local", *FEATURES, TARGET]].copy()
        predictions["predicted_minutes"] = predicted
        predictions.to_csv(REPORTS / f"test_predictions_{name}.csv", index=False)
        with mlflow.start_run(run_id=run_ids[name]):
            mlflow.log_metrics({f"test_{key}": value for key, value in score.items()})
            mlflow.log_artifact(str(REPORTS / f"test_predictions_{name}.csv"), artifact_path="evaluation")
        print(name, "test MAE", score["mae_min"], "minutes")
    pd.DataFrame(comparison).to_csv(REPORTS / "comparison.csv", index=False)
    pd.DataFrame(segments).to_csv(REPORTS / "segment_errors.csv", index=False)
    reference = {feature: int(train[feature].mode().iloc[0]) for feature in FEATURES}
    examples = [local_sensitivity(fitted[winner], test[FEATURES].iloc[[index]], reference)
                for index in range(min(5, len(test)))]
    (REPORTS / "explanations.json").write_text(json.dumps({"model": winner,
        "method_note": "One-feature replacement sensitivity; deltas are not additive or causal explanations.",
        "reference": reference, "examples": examples}, indent=2), encoding="utf-8")
    model_version = mlflow.register_model(model_uris[winner], REGISTRY_NAME)
    client.set_registered_model_alias(REGISTRY_NAME, "candidate", model_version.version)
    client.set_model_version_tag(REGISTRY_NAME, model_version.version, "domain", "NYC_TLC")
    client.set_model_version_tag(REGISTRY_NAME, model_version.version, "validated_for_morocco", "false")
    model_path = SERVING / "model.joblib"
    fallback_path = SERVING / "fallback.joblib"
    joblib.dump(fitted[winner], model_path)
    joblib.dump(fitted["simple_reference"], fallback_path)
    metadata = {"registry_name": REGISTRY_NAME, "registry_version": model_version.version,
                "registry_alias": "candidate", "selected_model": winner,
                "selection_metric": "validation_mae_min", "domain": "NYC_TLC",
                "validated_for_morocco": False, "features": FEATURES,
                "model_sha256": sha256(model_path), "fallback_sha256": sha256(fallback_path),
                "fallback_name": "simple_reference", "reference_values": reference,
                "trained_on": "NYC TLC Yellow Taxi 2024 Q1", "target_unit": "minutes"}
    (SERVING / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    with mlflow.start_run(run_id=run_ids[winner]):
        mlflow.set_tag("selected_by_validation", "true")
        for path in (REPORTS / "comparison.csv", REPORTS / "segment_errors.csv", REPORTS / "explanations.json"):
            mlflow.log_artifact(str(path), artifact_path="evaluation")
        mlflow.log_artifact(str(SERVING / "metadata.json"), artifact_path="serving")
        mlflow.log_artifact(str(fallback_path), artifact_path="serving")
    (REPORTS / "run_summary.json").write_text(json.dumps({"winner": winner,
        "registry_name": REGISTRY_NAME, "registry_version": model_version.version,
        "experiment_id": experiment_id, "model_runs": run_ids,
        "comparison": comparison, "domain": "NYC_TLC", "validated_for_morocco": False}, indent=2), encoding="utf-8")
    print("Selected by validation:", winner, "registered version", model_version.version)


if __name__ == "__main__":
    main()
