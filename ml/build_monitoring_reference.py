"""Build an aggregate NYC input reference from the fixed DVC training partition."""
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/processed/nyc_tlc_yellow_2024_q1/train.parquet"
OUTPUT = ROOT / "ml/monitoring_reference.json"
FEATURES = ("PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday")


def main():
    frame = pd.read_parquet(SOURCE, columns=list(FEATURES))
    reference = {"domain": "NYC_TLC", "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                 "sample_rows": len(frame), "minimum_live_rows": 200, "psi_alert_threshold": 0.2,
                 "method": "categorical_PSI_with_half_count_smoothing", "features": {}}
    for feature in FEATURES:
        counts = frame[feature].value_counts()
        categories = [str(value) for value in (counts.nlargest(10).index if feature.endswith("LocationID") else sorted(counts.index))]
        bins = {category: int(counts.get(int(category), 0)) for category in categories}
        if feature.endswith("LocationID"):
            bins["other"] = len(frame) - sum(bins.values())
        reference["features"][feature] = {"categories": categories, "counts": bins}
    OUTPUT.write_text(json.dumps(reference, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reference written from {len(frame)} observed NYC training rows; no live drift computed")


if __name__ == "__main__":
    main()
