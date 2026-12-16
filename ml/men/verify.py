"""Validate the packaged region candidate without networking or credentials."""
import hashlib
import json
from pathlib import Path
import joblib

folder = Path(__file__).resolve().parent
snapshot = folder/"region.joblib"
candidate = json.loads((folder/"candidate.json").read_text())
if hashlib.sha256(snapshot.read_bytes()).hexdigest() != candidate["sha256"]:
    raise ValueError("Checksum mismatch")
model = joblib.load(snapshot)
label = model.predict(["02 rue ait baha commune sidi belyout"])[0]
if label != "Casablanca-Settat" or len(model.classes_) != 12:
    raise ValueError("Prediction check failed")
print(candidate["name"], "v" + candidate["version"], "SHA256 OK", "classes", len(model.classes_))
print("Test MENPS | observed Casablanca-Settat | predicted", label)
