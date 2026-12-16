"""Reusable data checks shown by the KNIME workflow node."""
import hashlib
import json
from pathlib import Path

import pandas as pd


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(part)
    return sha.hexdigest()


def split_audit(repository_root: Path) -> pd.DataFrame:
    directory = repository_root / "data" / "processed" / "nyc_tlc_yellow_2024_q1"
    report = json.loads((directory / "preparation_report.json").read_text(encoding="utf-8"))
    rows = []
    for split in report["splits"]:
        path = directory / f"{split['name']}.parquet"
        frame = pd.read_parquet(path)
        columns = {"PULocationID", "DOLocationID", "pickup_hour", "pickup_weekday", "duree_reelle_minutes"}
        schema_ok = columns.issubset(frame.columns)
        observed_positive = bool((frame["duree_reelle_minutes"] > 0).all()) if schema_ok else False
        rows.append({"split": split["name"], "rows": int(len(frame)),
                     "expected_rows": int(split["sample_rows"]),
                     "row_count_matches": len(frame) == int(split["sample_rows"]),
                     "schema_ok": schema_ok,
                     "target_positive": observed_positive,
                     "sha256_matches": digest(path) == split["output_sha256"],
                     "target_median_minutes": float(frame["duree_reelle_minutes"].median()) if schema_ok else float("nan"),
                     "domain": "NYC_TLC_experimental_not_Morocco"})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(split_audit(Path(__file__).resolve().parents[3]).to_string(index=False))


def menps_audit(repository_root: Path) -> pd.DataFrame:
    path = repository_root / "ml/men/addresses.csv"
    data = pd.read_csv(path, keep_default_na=False)
    if digest(path) != "7b6d16a9af839efff16a381a485addf8814c2123ac672572b3b44ad5ac592796":
        raise ValueError("Unexpected MENPS snapshot")
    if not data.address.is_unique or data.region.nunique() != 12:
        raise ValueError("Invalid addresses or region count")
    rows = []
    for key, count in (("train", 5315), ("validation", 1139), ("test", 1140)):
        part = data[data.split == key]
        if len(part) != count or part.region.nunique() != 12:
            raise ValueError("Unexpected MENPS partition")
        rows.append({"split": key, "addresses": len(part), "regions": part.region.nunique(),
                     "smallest_class": int(part.region.value_counts().min())})
    return pd.DataFrame(rows)
