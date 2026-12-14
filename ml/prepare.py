"""Prepare observed NYC durations on strictly chronological, separated windows."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import yaml

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "nyc_tlc_yellow_2024_q1"
PROCESSED = ROOT / "data" / "processed" / "nyc_tlc_yellow_2024_q1"
PARAMS = yaml.safe_load((ROOT / "ml" / "params.yaml").read_text(encoding="utf-8"))
COLUMNS = ["tpep_pickup_datetime", "tpep_dropoff_datetime", "PULocationID", "DOLocationID"]


def file_sha256(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def prepare_one(name: str, month: str) -> dict:
    path = RAW / f"yellow_tripdata_2024-{month}.parquet"
    if not path.is_file():
        raise FileNotFoundError(f"DVC data missing: {path}; run dvc pull")
    source = pq.read_table(path, columns=COLUMNS).to_pandas()
    start, end = [pd.Timestamp(value) for value in PARAMS["windows_local_nyc"][name]]
    pickup = pd.to_datetime(source["tpep_pickup_datetime"], errors="coerce")
    dropoff = pd.to_datetime(source["tpep_dropoff_datetime"], errors="coerce")
    minutes = (dropoff - pickup).dt.total_seconds() / 60.0
    valid = (pickup >= start) & (pickup < end) & (dropoff < end) & (dropoff >= start)
    valid &= minutes.gt(0) & np.isfinite(minutes)
    valid &= source["PULocationID"].between(1, 263) & source["DOLocationID"].between(1, 263)
    selected = source.loc[valid, ["PULocationID", "DOLocationID"]].copy()
    selected["pickup_local"] = pickup.loc[valid]
    selected["duree_reelle_minutes"] = minutes.loc[valid]
    available = len(selected)
    sample_rows = int(PARAMS["sample_rows"][name])
    if available < sample_rows:
        raise ValueError(f"{name}: only {available} valid rows; requested {sample_rows}")
    rng = np.random.default_rng(int(PARAMS["seed"]) + {"train": 1, "validation": 2, "test": 3}[name])
    indices = np.sort(rng.choice(available, size=sample_rows, replace=False))
    selected = selected.iloc[indices].sort_values("pickup_local").reset_index(drop=True)
    selected["pickup_hour"] = selected["pickup_local"].dt.hour.astype("int8")
    selected["pickup_weekday"] = selected["pickup_local"].dt.day_of_week.astype("int8")
    selected["PULocationID"] = selected["PULocationID"].astype("int16")
    selected["DOLocationID"] = selected["DOLocationID"].astype("int16")
    target = PROCESSED / f"{name}.parquet"
    selected.to_parquet(target, index=False)
    return {"name": name, "source_url": next(item["url"] for item in json.loads((RAW / "source_manifest.json").read_text(encoding="utf-8"))["files"] if item["month"] == f"2024-{month}"),
            "source_sha256": file_sha256(path), "source_rows": len(source), "valid_rows_in_window": available,
            "sample_rows": len(selected), "first_pickup_local_nyc": str(selected["pickup_local"].min()),
            "last_pickup_local_nyc": str(selected["pickup_local"].max()),
            "target_min_minutes": float(selected["duree_reelle_minutes"].min()),
            "target_median_minutes": float(selected["duree_reelle_minutes"].median()),
            "target_max_minutes": float(selected["duree_reelle_minutes"].max()),
            "output_sha256": file_sha256(target)}


def main():
    PROCESSED.mkdir(parents=True, exist_ok=True)
    records = [prepare_one("train", "01"), prepare_one("validation", "02"), prepare_one("test", "03")]
    (PROCESSED / "preparation_report.json").write_text(json.dumps({
        "domain": "NYC TLC yellow taxi; experimental; not validated for Morocco",
        "target": "(dropoff local datetime - pickup local datetime) / 60, positive observed values only",
        "features_known_before_departure": ["PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday"],
        "excluded_leakage_columns": ["tpep_dropoff_datetime", "trip_distance", "fare_amount", "total_amount", "tip_amount"],
        "split_method": "chronological non-overlapping months with gaps; March begins after NYC DST change",
        "sampling": "fixed-seed without replacement inside each chronological window",
        "source_license_note": "NYC public data policy; verify any dataset-specific terms before redistribution",
        "splits": records}, indent=2), encoding="utf-8")
    for record in records:
        print(record["name"], record["sample_rows"], "rows; target median", record["target_median_minutes"])


if __name__ == "__main__":
    main()
