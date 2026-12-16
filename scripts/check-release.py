"""Static CI gate for records that are public to a clean Git checkout."""
from pathlib import Path
import json
import csv
import math

ml = Path(__file__).resolve().parents[1]/"ml"
data = json.loads((ml/"men/results.json").read_text())
winner = max(data,key=lambda entry:entry["val_f1_macro"])
version = json.loads((ml/"men/candidate.json").read_text())
if version["run_id"] != winner["run_id"] or not 0 <= winner["val_f1_macro"] <= 1:
    raise ValueError("Inconsistent MENPS selection")
with (ml.parent/"validation/nyc-release.csv").open() as stream:
    models = list(csv.DictReader(stream))
if len(models)!=4 or not all(math.isfinite(float(row["validation_mae_min"])) and float(row["validation_mae_min"]) >= 0 for row in models):
    raise ValueError("Invalid validation comparison")
best=min(models,key=lambda row:float(row["validation_mae_min"]))
if [m for m in models if m["selected_by_validation"]=="True"] != [best]:
    raise ValueError("Duration selection inconsistent")
print("Selected by validation:",winner["model"],best["model"])
